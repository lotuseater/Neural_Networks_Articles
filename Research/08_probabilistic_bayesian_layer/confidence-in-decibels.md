# Confidence in Decibels: The Know-What-You-Don't-Know Gate

## What it is

This is the **runtime decision face** of the probabilistic layer: a single, linear, unbounded confidence axis — measured in **decibels of evidence** — on which the system reads off how strongly to act on its own answer, and a **gate** that turns that reading into one of three actions: *answer*, *escalate-and-loop*, or *abstain*. A frozen LLM will, by default, produce a fluent, confident-sounding answer to *every* prompt, including ones it has no business answering; it has no native "I don't know" reflex. The decibel-confidence gate supplies exactly that reflex. It is the consumer of everything the rest of band L5 builds: [[jaynes-foundations.md]] gives the dB scale and its additive update rule, [[calibration-and-uncertainty.md]] makes the inputs honest, and [[evidence-fusion.md]] collapses many signals into one fused dB ledger — and this doc thresholds that ledger. The framing throughout is a **"belief thermostat" bolted onto a frozen model: it doesn't change what the model says, only how strongly the system should act on it** (inbox metaphor).

## How it works

**1. The decibel ledger as the confidence axis.** Recall the scale from [[jaynes-foundations.md]]: `e = 10·log10[p/(1−p)]`, so 0 dB = 50/50, +10 dB = 10:1 odds (p≈0.91), +20 dB = 100:1, +30 dB = 1000:1, and the negatives mirror it. Every signal contributes signed decibels that *add* to a running ledger (Cognos `update_belief` = `prior_db + evidence_db`; Wizard's accumulating `posterior_db`). The decibel form is the point: confidence is now a quantity you can **reason about linearly** — "I have +14 dB of evidence; a single contradicting source worth −5 dB still leaves +9 dB, comfortably above my +6 dB answer bar" — instead of squinting at probabilities crushed against 1.0. This linearity is what makes the gate *tunable and auditable*: thresholds are dB numbers a human can set and a controller can log, and the evidence trail reads like a ledger of credits and debits.

**2. The three-band gate (answer / escalate / abstain).** A single threshold gives a binary answer/abstain; the design uses **two thresholds** to recover the middle "escalate-and-loop" gear that the control loop needs (and that Cognos' `FusionVerdict` already encodes as `DeliverGroundedAnswer` / `ReplanBeforeAnswer` / `StopOrAbstain`):

```
if ledger_db >= θ_answer:          deliver the answer            # high confidence
elif ledger_db <= θ_abstain:       output "I don't know" / defer  # confidently uncertain
else:                              escalate: gather more evidence, loop back to route
```

The **escalate band** between `θ_abstain` and `θ_answer` is where the tiered cost-amortization lives (next). A natural extra guard from [[evidence-fusion.md]]: also escalate (not deliver) when the *separation* between the top hypothesis and its runner-up is thin, or when the Beta credible interval around the ledger *straddles* `θ_answer` — i.e. abstain/escalate on *uncertain confidence*, not just low confidence.

**3. The tiered risk-router (how the gate caps average latency).** The strongest signals (self-consistency, semantic entropy) cost `K`× generations, so you cannot afford to compute them for every query. The router mirrors a **cache hierarchy**: cheap single-pass signals are the fast path; the expensive `K`-sample signals are only "fetched on a miss," i.e. only when the cheap ledger lands in the uncertain band.

```
# Tier 1 (every query, ~1x cost): cheap single-pass ledger
ledger = fuse(calibrated_logprob, SEP_score, verbalized_conf)
if ledger >= θ_answer or ledger <= θ_abstain:
    return gate(ledger)                      # decided cheaply — done
# Tier 2 (borderline only, ~Kx cost): pay for multi-sample evidence
ledger += fuse(self_consistency_vote, semantic_entropy)   # discounted weights (correlation!)
if ledger >= θ_answer or ledger <= θ_abstain:
    return gate(ledger)
# Tier 3: still uncertain -> escalate to a bigger model or retrieve, else abstain
return escalate_or_abstain(ledger)
```

This **caps average latency near 1×** while reserving the 5-10× cost for the genuinely contested minority — the inbox's *"tiered courtroom"*: single-pass signals are the probable-cause screen, `K`-sample semantic entropy is the trial you only convene for contested cases, and the conformal bound (next) is the reasonable-doubt standard. It is the same escalate-on-low-confidence logic as cascades ([[../11_routing_cascades_ensembles/cascades-and-frugality.md]]), but here the *trigger* is a principled, calibrated dB reading rather than a heuristic.

**4. Setting the thresholds: hand-set vs conformal.** The naive way is to *hand-pick* `θ_answer` (say +6 dB ≈ p 0.8) from domain intuition — fine for a first cut, but arbitrary and not tied to any guaranteed error rate. The principled upgrade is **conformal abstention** ([[calibration-and-uncertainty.md]]; Yadkori et al. 2024): calibrate `θ_answer` on a held-out set so that the *answered* decisions satisfy a chosen **hallucination-rate bound** (e.g. "answer only when the fused score is conformal-certain enough to keep errors-on-answered ≤ 5%"). This converts the hand-set decibel cutoff into a **defensible, tunable "I don't know" line** with a finite-sample, distribution-free guarantee — the single most valuable upgrade to the gate. **Caveat carried forward:** the conformal guarantee is *marginal* and *breaks under distribution shift*, so the bound is a contract over the calibration distribution, not an ironclad per-query promise; cheap online recalibration is the mitigation (open question).

**5. What "abstain" actually does (the action menu).** Abstention is not a dead end. Depending on deployment, `θ_abstain` can route to: (a) output an explicit "I don't know / insufficient evidence" (selective prediction); (b) **defer to a human** or a larger model (cascade escalation, [[../11_routing_cascades_ensembles/model-routing.md]]); (c) **trigger retrieval** — the "abstain-or-retrieve" decision, where low parametric confidence *causes* a RAG lookup, after which the retrieved evidence re-enters the fusion ledger ([[../04_retrieval_augmentation/rag-foundations.md]]); or (d) **gate a destructive action** — Cognos' `assess_action` already refuses to execute when `success_probability < 0.45` or `harm_probability ≥ 0.55` or `expected_utility ≤ 0`, i.e. the dB belief literally interlocks tool execution. This is the "safety interlock" face of the thermostat metaphor.

## Cost / quality & when to use

The gate itself is **negligible at runtime** — one or two threshold comparisons. Its *value* is that it makes the entire upstream investment *actionable*, and its *cost lever* is the tiered router: Tier 1 keeps ~all queries at ~1× latency; only the uncertain minority pays `K`× (Tier 2) and only the still-uncertain residue escalates (Tier 3). The headline quality effect is the **risk-coverage trade**: by declining the riskiest fraction of queries, accuracy-on-answered rises sharply while coverage drops modestly — the main lever for cutting hallucination harm (Wen et al., TACL 2024). Concretely, a well-calibrated selective gate on a QA task can take, say, accuracy from ~70% at 100% coverage to ~90%+ on the ~80% it chooses to answer, *with a formal bound on the errors it does make* if conformal — numbers that depend on the task and the quality of the calibrated signals, which is exactly why [[calibration-and-uncertainty.md]] is a prerequisite.

**When it wins:** any high-stakes local deployment where a wrong-but-confident answer is costlier than a "don't know" — medical/legal/financial assistants, tool-gating agents, anything autonomous. **When it's overkill:** low-stakes open-ended generation where every output is acceptable and there is no clean "answer" to gate (the gate has nothing to threshold and abstention has no value).

**Honest limits, collected:** (1) the gate is **only as good as the calibrated signal** feeding it — a mis-calibrated ledger gives a bad risk-coverage curve no matter how cleverly you threshold (this is *the* dependency); (2) conformal coverage is **marginal and shift-fragile**; (3) the gate inherits the **consistent-falsehood blind spot** — if every signal confidently agrees on the same wrong fact, the ledger reads high and the gate happily delivers the hallucination (semantic entropy can't see it, so neither can the gate); (4) thresholds are a **policy choice** trading coverage against safety — there is no free lunch, only a Pareto front to sit on; (5) over-abstention is its own failure mode (a gate set too conservative is useless), so `θ` must be tuned on the *actual* coverage/accuracy needs, not maximized for safety alone.

## How it augments a FROZEN local LLM

This is the **decision sub-layer of band L5** and the concrete realization of the control loop's **decide** step (`{answer | escalate & loop back to route | abstain}`). It adds *no weights and no forward passes of its own*. It **reads** the fused dB ledger + credible interval + top-two separation from [[evidence-fusion.md]] (and, via the tiered router, *requests* more-expensive signals only when needed). It **writes**: the final action (deliver / escalate / abstain) to the orchestrator, the verdict + dB confidence into memory (L6) as the stored answer's epistemic-status, and an escalation signal to routing (L7) — bigger model, more samples, or retrieval — when in the middle band. It is the layer that **closes the knowing-doing gap**: because the gate is an *external controller* thresholding an *auditable number*, the system's "I'm not sure" is wired to an actual change in behavior, not left as an in-prompt sentiment the model may or may not honor. Adjacent bands: it sits *above* fusion (L5) and *drives* routing/escalation (L7), retrieval (L2/L4 via abstain-or-retrieve), and memory writes (L6); it is the single place the whole augmentation stack's uncertainty becomes an action.

## Connections

- [[jaynes-foundations.md]](./jaynes-foundations.md) — defines the decibel scale and the additive update this gate thresholds.
- [[evidence-fusion.md]](./evidence-fusion.md) — produces the fused dB ledger, credible interval, and three-way verdict the gate acts on; the tiered router decides which signals it fuses.
- [[calibration-and-uncertainty.md]](./calibration-and-uncertainty.md) — prerequisite: an honest gate needs calibrated inputs and supplies the conformal threshold that replaces the hand-set cutoff.
- [[../11_routing_cascades_ensembles/cascades-and-frugality.md]](../11_routing_cascades_ensembles/cascades-and-frugality.md) — "escalate on low confidence" is the routing face of the middle band; the dB reading is the cascade trigger.
- [[../11_routing_cascades_ensembles/model-routing.md]](../11_routing_cascades_ensembles/model-routing.md) — abstention can defer to a larger model; the gate is the System-1/2 dispatch signal.
- [[../04_retrieval_augmentation/rag-foundations.md]](../04_retrieval_augmentation/rag-foundations.md) — the abstain-or-retrieve decision: low confidence triggers a lookup whose result re-enters fusion.
- [[../10_tool_use_and_agents/guardrails-and-safety-filtering.md]](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) — the gate as a *safety interlock* on tool/destructive-action execution (Cognos `assess_action`).
- [[../01_inference_time_reasoning/self-consistency-and-ensembles.md]](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — the K-sample signal the router pays for only in the uncertain band; adaptive-K (ReASC) is the cost-saver inside Tier 2.
- **§16 metaphor:** [[../16_metaphors_and_analogies/time-and-mind.md]](../16_metaphors_and_analogies/time-and-mind.md) — Camus/Sisyphus: bounded rationality and *graceful abstention* as the honest response to insufficient evidence; also [[../16_metaphors_and_analogies/jaynes-robot-inference-engine.md]](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) (abstention as the robot's safety interlock).
- **§15 prior art:** [[../15_prior_art_local_repos/cognos.md]](../15_prior_art_local_repos/cognos.md) — `FusionVerdict::StopOrAbstain` and `BeliefEngine::assess_action`'s execute/refuse gate; [[../15_prior_art_local_repos/wizard-erasmus.md]](../15_prior_art_local_repos/wizard-erasmus.md) — the dB `bayesian_confidence` level feeding a deliver/defer decision.
- [test time compute scaling](../01_inference_time_reasoning/test-time-compute-scaling.md)
- [steering vectors](../03_activation_representation_engineering/steering-vectors.md)
- [sae and feature steering](../03_activation_representation_engineering/sae-and-feature-steering.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [semantic and response caching](../04_retrieval_augmentation/semantic-and-response-caching.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [dual process system12](../13_cognitive_science_framings/dual-process-system12.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
## How to measure it

The central claim — *"a calibrated dB gate raises accuracy-on-answered and bounds hallucination at low coverage cost"* — is the **selective-prediction / risk-coverage evaluation** of [[../18_evaluation_and_measurement/calibration-and-selective-eval.md]]. On a fixed checkable-answer set (TriviaQA, GSM8K, or a domain QA set), sweep `θ_answer` and plot the **risk-coverage curve** (error-on-answered vs fraction-answered); the gate earns its keep iff that curve **dominates** the no-gate baseline (lower error at every coverage) and iff, when conformal-calibrated, the **realized error-on-answered ≤ the target `1−α`** on held-out data. Report **accuracy-on-answered at fixed coverage** (e.g. at 80% coverage) and the **area under the accuracy-coverage curve** as scalar summaries. Two ablations make the design's claims precise: (1) **tiered router vs always-K** — show the router matches the always-K accuracy-coverage curve at a fraction of the *average* generations (the latency Pareto win, and where the break-even sits on a 7-8B local model — inbox open question); (2) **conformal vs hand-set `θ`** — show conformal hits the target hallucination rate while a hand-set threshold misses it under a shifted split, quantifying the marginal-coverage caveat.

## Sources

- **E. T. Jaynes, *Probability Theory: The Logic of Science*, CUP 2003** (`Books/JaynesProbabilityTheory.txt`) — decibels of evidence and odds-form updating (Ch. 4); the linear confidence axis this gate thresholds.
- **Wen, Liu et al., "Know Your Limits: A Survey of Abstention in LLMs," TACL 2024** — selective prediction / reject option; accuracy-on-answered vs coverage; abstention as the main hallucination-harm lever.
- **Yadkori, Kuzborskij, György, Szepesvári, "Mitigating LLM Hallucinations via Conformal Abstention," 2024, arXiv:2405.01563** — turns the hand-set dB cutoff into a risk-bounded conformal gate; *caveat:* marginal coverage, shift-fragile.
- **Su, Cardie et al., "API Is Enough: Conformal Prediction for LLMs Without Logit-Access," 2024, arXiv:2403.01216** — the gate works even logit-free via frequency/semantic-similarity nonconformity scores.
- **Wang et al., "Self-Consistency Improves CoT Reasoning," ICLR 2023, arXiv:2203.11171** — the K-sample vote share the router consults in the uncertain band; agreement-as-confidence.
- **Farquhar, Kossen, Kuhn, Gal, "Detecting hallucinations in LLMs using semantic entropy," *Nature* 2024**; **Kossen et al., "Semantic Entropy Probes," arXiv:2406.15927** — Tier-1 SEP screen vs Tier-2 full semantic entropy; the consistent-falsehood blind spot the gate inherits.
- **Repo (prior art):** `Cognos/src/orchestration/evidence_fusion.{h,cpp}` — `FusionVerdict::{DeliverGroundedAnswer, ReplanBeforeAnswer, StopOrAbstain}` is the three-band gate realized; `Cognos/src/core/probability.cpp` — `prob_to_db`/`db_to_prob` (the dB axis), `assess_action` (the execute/refuse interlock: `should_execute` iff `success ≥ 0.45 && harm < 0.55 && expected_utility > 0`). `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` — `bayesian_confidence` emits a dB level + `jaynes_note` legend driving deliver/defer.
