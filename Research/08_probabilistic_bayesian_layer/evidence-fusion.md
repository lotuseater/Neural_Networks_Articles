# Evidence Fusion: Combining Many Weak Signals into One Belief

## What it is

A frozen LLM, wrapped in the augmentation stack, produces *many* partial signals about whether its own answer is trustworthy: a calibrated token-logprob, a self-consistency vote share, a semantic-entropy / SEP hallucination score, a verbalized confidence number, retrieval hits, a verifier's verdict. Each is noisy and incomplete on its own. **Evidence fusion** is the layer that combines them into a single posterior belief — and, critically, into a single **verdict** the control loop can act on. It is the operational heart of band L5: where [[jaynes-foundations.md]] gives the *rule* for combining plausibilities (additive log-odds) and [[calibration-and-uncertainty.md]] makes each input *trustworthy*, evidence fusion *does the combining* and emits `{deliver | replan | abstain}`. Two local repos already implement this exact node — **Cognos** as a Kalman-style `EvidenceFusionEngine` producing a `FusionVerdict`, and **Wizard_Erasmus** as a decibel log-odds accumulator in `bayesian_confidence` — so this is documented prior art, not speculation.

## How it works

There are two mathematically-related fusion engines in the stack; the design uses both, for different signal shapes.

**1. Log-odds (decibel) accumulation — for signals expressed as evidence *for/against* a proposition.** This is Jaynes' odds-form Bayes made additive. Start from a MaxEnt prior in decibels (`prior_db = 0` ⇔ `p = 0.5`). Convert each signal to a *likelihood ratio in decibels* and **add it to the ledger**:

```
ledger_db  = prior_db
for each independent signal s:
    e_db    = 10 * log10( p(s | H) / p(s | ¬H) )   # decibels of evidence (Jaynes Ch.4)
    ledger_db += w_s * e_db                          # learned per-source weight w_s
p_fused    = 1 / (1 + 10^(-ledger_db / 10))          # back to probability
```

This is *literally* the Cognos implementation: `JaynesianConfidence::update_belief(prior_db, evidence_db)` returns `prior_db + evidence_db`, `get_evidence_weight(L_H, L_¬H)` returns `10·log10(L_H/L_¬H)`, and `prob_to_db`/`db_to_prob` are the conversions above (`Cognos/src/core/probability.cpp`). Wizard's `bayesian_confidence` (`wizard_mcp_reasoning_tools.py`) does the same: it seeds each hypothesis with `prior_db`, then for each evidence item adds `likelihood_db` (positive for supporting evidence, `−strength/(n−1)` spread across competitors for refuting evidence), accumulating `posterior_db`. The decibel scale is what makes this ergonomic and auditable — a controller can log "retrieval +6 dB, contradicting sample −4 dB, net +2 dB ⇒ p≈0.61" as a human-readable evidence trail.

**2. Kalman-style estimate+uncertainty fusion — for signals that are *noisy point estimates with a variance*.** When each signal is "my estimate of P(grounded) is 0.7, with uncertainty 0.3" rather than a clean likelihood ratio, the natural combiner is a scalar Kalman update that weights each reading by its *inverse uncertainty*. Cognos' `EvidenceFusionEngine::fuse` (`src/orchestration/evidence_fusion.cpp`) does exactly this, per competing hypothesis:

```
gain        = prior_variance / (prior_variance + measurement_variance)
estimate   += gain * (reading.value − estimate)        # move toward the reading, scaled by gain
variance    = (1 − gain) * prior_variance              # uncertainty shrinks with each reading
```

A *confident* reading (small `measurement_variance`) gets a large gain and moves the estimate a lot; a *vague* reading barely nudges it. After folding in all `SensorReading`s across the hypotheses `{grounded_answer, needs_replan, stop_or_abstain, command_help_certainty}`, the engine ranks them, computes the **separation** between the top two, and emits a `FusionVerdict`:

- top = `grounded_answer` → `DeliverGroundedAnswer` ("deliver_grounded_answer")
- top = `needs_replan` → `ReplanBeforeAnswer` ("replan_before_answer")
- top = `stop_or_abstain` → `StopOrAbstain` ("stop_or_abstain")

This **three-way verdict** — *not* a binary answer/abstain — is the design's most reusable move: it inserts a **"replan" middle gear** (re-retrieve, re-decompose, sample more) between "answer" and "give up," wiring the belief node straight into the control loop's `escalate & loop back to route` branch. The `separation` between the leading and runner-up hypothesis is itself a usable confidence-in-the-verdict signal: a razor-thin lead should trigger escalation rather than delivery.

**3. The correlation discount (the load-bearing caveat).** Both engines, taken naively, **over-count correlated evidence**. Jaynes' additive rule assumes the signals are *conditionally independent*; but `K` samples from *one frozen model* are strongly correlated — they share the model's biases — so adding their decibels as if independent inflates the ledger and produces over-confidence (inbox: *"naive multiplication overcounts evidence and becomes over-confident; needs a correlation-discounted fusion rule"*). The fix is an **effective-sample-size discount**: instead of summing `K` votes' worth of decibels, sum an effective `K_eff < K` worth, where `K_eff` shrinks as inter-sample agreement-beyond-chance rises. Equivalently, give *the entire self-consistency channel* a single capped weight `w_SC` rather than letting each of `K` correlated samples contribute full independent decibels. Cognos approximates this structurally by treating self-consistency as *one* `SensorReading` channel into the Kalman fuser (its variance encodes the vote's noisiness) rather than `K` independent log-odds additions. The principled `K_eff` estimator is the inbox's #1 open question; a defensible interim is a **Dirichlet/Beta posterior over the votes** (below) plus a conservative per-channel weight cap.

**4. Dirichlet/Beta posteriors over votes — so K=3 agreement ≠ K=30 agreement.** A bare vote *fraction* throws away sample size: 3/3 and 30/30 both read "100%." Cognos' `BeliefEngine` keeps a **Beta(α, β)** per proposition (`reinforce` increments `α` for supporting evidence, `β` for contradicting, each scaled by `source_reliability`; `probability = α/(α+β)`). This yields a posterior *mean plus a credible interval*: 3/3 gives Beta(4,1) (mean 0.8, wide), 30/30 gives Beta(31,1) (mean ~0.97, tight). The fusion layer can then **expose the posterior mean and the interval** and abstain when the credible interval *straddles* the decision threshold — a far more honest gate than thresholding a point estimate (inbox augmentation idea). This also gives the correlation discount a natural home: down-weight the increments (`weighted_strength` in `reinforce`) when the evidence is correlated.

**5. Per-source weights and reliability.** Not all signals deserve equal voice. A calibrated SEP on a local model may be worth more than a gameable verbalized number; a retrieval hit from a trusted corpus outweighs a parametric guess. Both repos carry a **source-reliability factor** (`SensorReading.uncertainty` / `provenance` in Cognos; `source_reliability` clamped to [0.05, 1.0] in `BeliefEngine::reinforce`). Weights can be hand-set from domain knowledge or *learned* by logistic regression on the held-out calibration set used in [[calibration-and-uncertainty.md]] — which conveniently makes the *whole fusion map a single profile-guided pass*, fit once offline, applied at near-zero runtime cost (the compilers-analogy framing: a PGO pass for belief).

## Cost / quality & when to use

Fusion itself is **almost free** — a handful of multiplies, adds, and one `log10` per decision; Cognos' whole `fuse` is O(number of readings). The cost lives entirely **upstream** in the signals it consumes: a fusion that only ever combines single-pass signals (calibrated logprob + SEP + verbalized) stays at ~1× latency; one that folds in `K`-sample self-consistency or semantic entropy pays the 5-10× cost of *those* signals. So the cost knob is *which signals you choose to fuse*, governed by the tiered router of [[confidence-in-decibels.md]].

The quality payoff: **ensembling/averaging reliably improves both accuracy and calibration** — it is the cheap frozen-model analogue of a Bayesian posterior over the network (Guo 2017 on ensembles improving calibration; self-consistency's +17.9% GSM8K, +11% SVAMP, Wang et al. 2022, *is* an evidence-fusion result). The decisive *additional* value over any single signal is **robustness**: a fused belief degrades gracefully when one channel is wrong, whereas a single-signal gate fails hard. **When it wins:** whenever ≥2 independent-ish signals are available and the decision (answer/escalate/abstain, gate a tool, weight retrieved-vs-parametric evidence) matters. **When it doesn't:** (a) when all signals are *the same signal in disguise* (correlated samples from one model) — fusion then adds confidence but not information, and *will* over-count without the discount; (b) when the cheapest single signal already clears the bar by a wide margin (don't pay for `K` samples to confirm a +25 dB answer).

**Honest limits, collected:** correlated-sample over-counting (the central one — naive addition is *wrong* here, not just suboptimal); the per-source weights/reliabilities are themselves estimated and can be mis-set; Kalman fusion assumes roughly Gaussian-ish noise that LLM signals only loosely satisfy; and fusion cannot rescue a *consistent* falsehood every channel agrees on (the semantic-entropy blind spot from [[calibration-and-uncertainty.md]] propagates straight through).

## How it augments a FROZEN local LLM

This is the **combiner sub-layer of band L5**. It adds *no weights and no forward passes*; it is pure arithmetic over signals other bands produced. It **reads** every available trustworthiness signal — calibrated logprob (L1), reasoning agreement (L3), verifier verdict (L4), retrieval evidence (L2/L4), SEP/semantic-entropy (L5 measurement) — each as a `(value, uncertainty, source-reliability)` reading or a likelihood ratio. It **maintains** the decibel ledger and/or the Kalman estimate per competing hypothesis. It **writes** downward: a single fused confidence **and** a three-way verdict to the control loop's **decide** step, where `DeliverGroundedAnswer` releases the answer, `ReplanBeforeAnswer` routes back to re-retrieve/re-reason (L7), and `StopOrAbstain` triggers the abstention path. It also writes the fused confidence + its evidence trail into memory (L6) as the epistemic-status of whatever gets stored. Adjacent layers: it is the *consumer* of all signal-producing bands and the *driver* of routing/escalation (L7) and the dB abstention gate ([[confidence-in-decibels.md]]).

## Connections

- [[jaynes-foundations.md]](./jaynes-foundations.md) — supplies the additive log-odds rule this engine implements; the independence assumption it must discount.
- [[calibration-and-uncertainty.md]](./calibration-and-uncertainty.md) — every signal must be calibrated *before* fusion, or the ledger is mis-scaled; supplies the held-out set that also fits the per-source weights.
- [[confidence-in-decibels.md]](./confidence-in-decibels.md) — thresholds the fused dB confidence into the answer/abstain gate; the tiered router decides which signals get fused.
- [[../01_inference_time_reasoning/self-consistency-and-ensembles.md]](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — self-consistency voting *is* an evidence-fusion special case; this layer is its principled aggregator with sample-size awareness.
- [[../11_routing_cascades_ensembles/mixture-of-agents.md]](../11_routing_cascades_ensembles/mixture-of-agents.md) — multi-agent / mixture outputs are heterogeneous signals fused here; the `ReplanBeforeAnswer` verdict drives the cascade.
- [[../11_routing_cascades_ensembles/cascades-and-frugality.md]](../11_routing_cascades_ensembles/cascades-and-frugality.md) — the three-way verdict's middle gear is the cascade's "escalate" branch.
- [[../07_neurosymbolic_and_verification/argumentation-and-defeasible.md]](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md) — defeaters are a *symbolic* refuting-evidence channel feeding the same ledger (Wizard fuses both).
- [[../04_retrieval_augmentation/rag-foundations.md]](../04_retrieval_augmentation/rag-foundations.md) — retrieved evidence enters the same fusion rule, weighted against parametric belief (the "retrieve-or-trust-yourself" decision).
- **§16 metaphor:** [[../16_metaphors_and_analogies/jaynes-robot-inference-engine.md]](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) — "fusion as the Kalman/Bayes update" (inbox); the robot integrating its sensors.
- **§15 prior art:** [[../15_prior_art_local_repos/cognos.md]](../15_prior_art_local_repos/cognos.md) — `Cognos/src/orchestration/evidence_fusion.{h,cpp}` (`EvidenceFusionEngine`, `FusionVerdict`) and `src/core/probability.cpp` (`BeliefEngine` Beta posteriors); [[../15_prior_art_local_repos/wizard-erasmus.md]](../15_prior_art_local_repos/wizard-erasmus.md) — `bayesian_confidence` log-odds accumulator.
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [physics and games](../16_metaphors_and_analogies/physics-and-games.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
## How to measure it

The central claim — *"fusing many calibrated signals beats any single one, robustly"* — is an **ablation** ([[../18_evaluation_and_measurement/ab-testing-and-ablations.md]] + [[../18_evaluation_and_measurement/calibration-and-selective-eval.md]]): on a fixed checkable-answer query set, compare the **risk-coverage curve and AUROC-for-error-detection** of (a) each single signal alone, (b) the *naively summed* ledger (no correlation discount), and (c) the *discounted/weighted* fusion. The decisive results are two: (1) fusion (c) **dominates** every single signal (a) on the risk-coverage Pareto front; and (2) the *naive* fusion (b) is **over-confident** — its reliability diagram bows below the diagonal and its ECE is *worse* than (c) — empirically demonstrating that the correlation discount is necessary, not optional. Report the realized `K_eff`/effective-sample-size to make the discount auditable.

## Sources

- **E. T. Jaynes, *Probability Theory: The Logic of Science*, CUP 2003** (`Books/JaynesProbabilityTheory.txt`) — odds-form Bayes, additive decibels of evidence (Ch. 4); product/sum rules (Ch. 2); the independence assumption fusion must respect.
- **Wang, Wei, Schuurmans, Le, Chi, Narang, Chowdhery, Zhou, "Self-Consistency Improves Chain of Thought Reasoning," ICLR 2023, arXiv:2203.11171** — multi-sample vote = Bayesian-style evidence fusion; +17.9% GSM8K, +11% SVAMP; the agreement fraction as posterior.
- **Guo, Pleiss, Sun, Weinberger, "On Calibration of Modern Neural Networks," ICML 2017, arXiv:1706.04599** — ensembling/averaging improves calibration (the fusion-improves-calibration evidence).
- **R. E. Kalman, "A New Approach to Linear Filtering and Prediction Problems," *Trans. ASME J. Basic Eng.* 82 (1960)** — the gain-weighted estimate+variance update Cognos' fuser implements.
- **Repo (prior art):** `Cognos/src/orchestration/evidence_fusion.cpp` & `.h` — `EvidenceFusionEngine::fuse` (Kalman `gain = prior_var/(prior_var+meas_var)`), `SensorReading`, `FusionVerdict {DeliverGroundedAnswer, ReplanBeforeAnswer, StopOrAbstain}`, top-two `separation`. `Cognos/src/core/probability.cpp` — `update_belief` (additive log-odds), `get_evidence_weight` (dB likelihood ratio), `BeliefEngine::reinforce` (Beta(α,β) with `source_reliability`). `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` — `bayesian_confidence` accumulating `posterior_db` from per-evidence `likelihood_db`. *Caveat:* both engines need the correlation discount of §3 added to avoid over-counting samples from one frozen model.
