# Calibration & Uncertainty Quantification for a Frozen LLM

## What it is

Calibration is the discipline of making a model's stated confidence **match its empirical accuracy**: when a calibrated system says "70% sure," it is right about 70% of the time. A frozen LLM is natively *not* calibrated. Its raw softmax probabilities are systematically over-confident — the foundational result is Guo et al. (2017), who showed modern deep nets place far more probability mass on their top prediction than their accuracy warrants, and the disease is worse, not better, in large RLHF'd LLMs: Tian et al. (2023) found that after RLHF the *conditional token probabilities* become badly mis-calibrated, while a number the model simply *speaks aloud* ("Confidence: 80%") is often better calibrated. This doc is the **empirical grounding layer** that sits under [[jaynes-foundations.md]]: Jaynes' calculus tells you how to *combine* plausibilities, but only calibration tells you that a given raw signal *is* a plausibility worth 0.7 and not 0.95. It also covers the modern uncertainty-quantification toolkit — semantic entropy, semantic-entropy probes, conformal prediction, and the selective-prediction policy — that produces *honest* uncertainty signals for the belief ledger. It is authored before [[confidence-in-decibels.md]] because the dB gate is only as trustworthy as the calibrated signals feeding it.

## How it works

The layer extracts uncertainty signals, *re-scales each one to match reality*, and produces a defensible answer/abstain decision. Cheapest signals first.

**1. Post-hoc scalar calibration (near-zero cost).** Collect a small held-out set of `(prompt, answer, correct?)` tuples — a few hundred to a few thousand — from the *frozen* model. Then fit a tiny re-scaling map from raw confidence to calibrated probability:

- **Temperature scaling** (Guo 2017): divide the pre-softmax logits by a single learned scalar `T`, fit by minimizing NLL on the held-out set. `T > 1` softens the distribution (the usual over-confidence fix). It is **accuracy-preserving** — a single positive scalar is monotone, so it never changes the *ranking* of answers, only their confidence magnitudes. One scalar, one 1-D optimization, one extra multiply at runtime.
- **Platt scaling**: a 2-parameter logistic `σ(a·s + b)` mapping a score `s` to a probability — slightly more expressive, still trivial.
- **Isotonic regression / histogram binning**: non-parametric monotone maps that can fix more complex distortions, at the cost of needing more calibration data and risking over-fit on small sets.

The measured outcome is **Expected Calibration Error (ECE)** — bin predictions by confidence, take the weighted average gap between confidence and accuracy per bin. Temperature scaling "reliably cuts ECE, often by ~50%+, at essentially zero inference cost" (Guo 2017). **Hard limit:** scalar calibration only *rescales an existing ordering*; it cannot fix a *wrong confidence ranking* (if the model is more confident on items it gets wrong, no monotone `T` repairs that), and a single global `T` is weak under distribution shift and for RLHF models whose logits are distorted in non-uniform ways — hence per-domain bins or the richer signals below.

**2. Verbalized confidence (a few extra tokens).** Ask the model directly: append "Confidence: 0-100%" or elicit a linguistic hedge, then map the answer to a probability. Tian et al. (2023, "Just Ask for Calibration") established that for strong RLHF models this *beats logprob-based confidence*, with up to ~50% relative ECE reduction on TriviaQA / SciQ / TruthfulQA. **Caveats (the inbox is emphatic):** still over-confident in absolute terms; answers cluster at round numbers (90%, 95%); it degrades for tool-using / web-browsing agents and for long reasoning chains; and it is *gameable by prompt wording*. So verbalized confidence is treated as **one evidence source, re-calibrated with the same Platt/isotonic map**, never as ground truth — and the open question (inbox) is whether it even adds independent information once calibrated logprobs and probes are already in the ledger.

**3. Semantic entropy (multi-sample; the leading hallucination detector).** Naive token-level entropy fails for free-form text because *many different surface strings mean the same thing* ("Paris" / "It's Paris" / "The capital is Paris" are one answer, not three). Semantic entropy (Kuhn, Gal, Farquhar, ICLR 2023; Farquhar et al., **Nature 2024**) fixes this: sample `K` answers, **cluster them by bidirectional entailment** using a small NLI model (two answers are equivalent iff each entails the other), then compute entropy over the *cluster* probabilities. High semantic entropy = the model's parallel selves disagree *in meaning* = likely **confabulation**. The Nature 2024 result: this detects confabulations markedly better than token-entropy and verbalized baselines across multiple models and datasets. **Caveats:** needs `K` generations *plus* an entailment-clustering pass (≈5-10× compute and an extra NLI model), and it only catches *confabulation-type* errors — the variable, made-up kind — **not** systematic falsehoods the model *consistently* believes (if all `K` samples confidently agree on the same wrong fact, semantic entropy is low and the detector is blind). This blind spot is a load-bearing honest limit for the whole confidence layer.

**4. Semantic-entropy probes (SEP) — the cheap single-pass approximation (most actionable for a local model).** Because we *own the weights and activations* of a local model, we can train a lightweight **linear probe on the frozen model's hidden states** to predict semantic entropy from a *single* generation (Kossen et al., 2024, arXiv:2406.15927). This removes the `K`-sample cost: one forward pass + a tiny linear read-out gives a semantic-entropy-grade hallucination score. The probe approaches full semantic-entropy detection quality at roughly **1/10 the cost**. It is the single most relevant technique here precisely *because* the model is local. **Limit:** the probe must be trained per-model, per-layer on a labeled set and generalizes imperfectly off-distribution — so it is best used as the *cheap screen* that decides whether to escalate to full `K`-sample semantic entropy only for borderline cases (the tiered router of [[confidence-in-decibels.md]]).

**5. Conformal prediction / conformal abstention (distribution-free guarantees).** Conformal prediction (Vovk et al.; for LLMs: Yadkori et al. 2024 "Mitigating LLM Hallucinations via Conformal Abstention"; Su et al. 2024 "API Is Enough") converts a calibration set + a *nonconformity score* into a formal coverage guarantee. Pick the score threshold so the prediction *set* (or the answer/abstain decision) contains the truth with user-set probability `1 − α` — **no distributional assumptions**. "Conformal abstention bounds hallucination risk while minimizing the abstention rate." Crucially, **nonconformity scores can be logit-free** (answer-frequency or semantic-similarity across samples), so this works even API-only (Su et al.). **Caveats (mandatory):** the guarantee is **marginal** — on average over the exchangeable calibration distribution, not conditional on a given hard input; it **breaks under distribution shift**; and for open-ended generation the "prediction set" is an awkward object (a *set of sampled answers*). The inbox flags as an open question how badly the bound degrades under realistic local-deployment shift and whether cheap online recalibration patches it.

**6. Selective prediction (the decision the rest feeds).** A **reject option**: answer only when the (fused, calibrated) confidence clears a threshold; otherwise output "I don't know" / defer. This trades **coverage** (fraction answered) for **accuracy-on-answered** and is the main lever for reducing hallucination harm (Wen et al., "Know Your Limits," TACL 2024). It is cheap (a comparison) but **only as good as the confidence signal feeding it** — a mis-calibrated score yields a bad risk-coverage curve, which is exactly why steps 1-5 exist. Its mechanics as a dB gate are developed in [[confidence-in-decibels.md]]; its consumption of *fused* multi-signal evidence in [[evidence-fusion.md]].

## Cost / quality & when to use

A **tiered budget** is the whole design point, because the signals span four orders of magnitude in cost:

| signal | extra generations | added quality | when |
|---|---|---|---|
| Temperature/Platt on logprobs | 0 | ECE −~50% (Guo 2017) | always, if logprobs available |
| Verbalized confidence | 0 (a few tokens) | ECE −~50% on RLHF models (Tian 2023) | API/RLHF models, multi-step answers |
| SEP (hidden-state probe) | 0 (1 forward pass) | ~semantic-entropy quality at ~1/10 cost (Kossen 2024) | **local models — the sweet spot** |
| Self-consistency vote | K (5-40) | confidence + accuracy (see [[evidence-fusion.md]]) | discrete-answer reasoning, borderline cases |
| Semantic entropy | K + NLI clustering | best black-box confabulation detector (Nature 2024) | open-ended QA, contested cases only |
| Conformal threshold | 0 at runtime (cal-set offline) | formal `1−α` coverage bound | when a *guaranteed* hallucination rate is required |

So: **single-pass signals (calibrated logprob + SEP + verbalized) on every query; escalate to `K`-sample self-consistency / semantic entropy only in a calibrated "uncertain band"; abstain if still uncertain.** This caps *average* latency near 1× while reserving the 5-10× cost for genuinely borderline cases — the inbox's "tiered courtroom" framing (single-pass = probable-cause screen; `K`-sample = the trial; conformal = the reasonable-doubt standard).

**Honest negative results, collected:** scalar calibration can't fix wrong *orderings* or shift; verbalized confidence clusters and is gameable; semantic entropy misses *consistent* falsehoods and costs `K`× + NLI; SEPs need per-model training and drift OOD; conformal coverage is only marginal and shift-fragile. None of these is fatal, but each must be carried as a caveat on the number it produces.

## How it augments a FROZEN local LLM

This is the **measurement + grounding sub-layer of band L5**. It adds a thin calibration shell and (optionally) one or two *small auxiliary models* — a quantized NLI/DeBERTa for entailment clustering, and a per-layer linear probe trained once — none of which touch the base LLM's weights. It **reads**: the base model's logprobs (L1), its hidden activations (for SEPs — only possible *because* the model is local), and `K` sampled outputs (L3) when escalated. It **writes**: a *calibrated* per-answer probability + a hallucination-risk score + an answer/abstain/escalate decision, handed to the **decide** step of the control loop and into memory (L6) as the epistemic-status tag. Adjacent layers: it is the consumer of decoding (L1) and reasoning (L3) signals and the *supplier of trustworthy numbers* to the fusion engine ([[evidence-fusion.md]]) and the dB gate ([[confidence-in-decibels.md]]); when it abstains it signals routing (L7) to escalate to a larger model or to retrieval (the "abstain-or-retrieve" decision, [[../04_retrieval_augmentation/rag-foundations.md]]).

## Connections

- [[jaynes-foundations.md]](./jaynes-foundations.md) — supplies the calculus; this doc supplies the *empirical grounding* (calibration = the empirical anchoring of Jaynes' plausibilities).
- [[evidence-fusion.md]](./evidence-fusion.md) — consumes each *calibrated* signal and combines them; calibration must happen before fusion or the ledger is mis-scaled.
- [[confidence-in-decibels.md]](./confidence-in-decibels.md) — the abstention gate that thresholds the calibrated, fused confidence (authored after this doc, by design).
- [[../01_inference_time_reasoning/self-consistency-and-ensembles.md]](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — self-consistency is both an accuracy method and the multi-sample confidence signal calibrated here.
- [[../07_neurosymbolic_and_verification/self-verification.md]](../07_neurosymbolic_and_verification/self-verification.md) — verifier/PRM scores are another signal that must be calibrated before entering the ledger.
- [[../03_activation_representation_engineering/sae-and-feature-steering.md]](../03_activation_representation_engineering/sae-and-feature-steering.md) — SEPs read hidden states for an uncertainty signal; SAEs read them for *feature* control — sibling uses of the same activation access a local model uniquely affords.
- [[../11_routing_cascades_ensembles/cascades-and-frugality.md]](../11_routing_cascades_ensembles/cascades-and-frugality.md) — "escalate on low confidence" is the routing face of selective prediction; the calibrated score is the cascade's trigger.
- **§16 metaphor:** [[../16_metaphors_and_analogies/jaynes-robot-inference-engine.md]](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) — "logprobs as raw sensor readings, calibration as sensor-fitting" (inbox framing).
- **§15 prior art:** [[../15_prior_art_local_repos/wizard-erasmus.md]](../15_prior_art_local_repos/wizard-erasmus.md) — `Wizard_Erasmus` logs every belief verdict to a calibration store (`calibration_stats` / `resolve_calibration` in `src/mcp/wizard_mcp_reasoning_tools.py`), a Brier-style self-calibration loop.
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [long context retrieval and recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [guardrails and safety filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md)
- [model routing](../11_routing_cascades_ensembles/model-routing.md)
- [mixture of agents](../11_routing_cascades_ensembles/mixture-of-agents.md)
- [dual process system12](../13_cognitive_science_framings/dual-process-system12.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [physics and games](../16_metaphors_and_analogies/physics-and-games.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
## How to measure it

The central claim — *"these signals make the model's confidence honest"* — is proven by the calibration + selective-prediction evaluation of [[../18_evaluation_and_measurement/calibration-and-selective-eval.md]]: on a checkable-answer set (TriviaQA, SciQ, or GSM8K), report **ECE and Brier score** before vs after each calibration map (target: temperature scaling roughly halves ECE, per Guo 2017), draw **reliability diagrams**, and plot **risk-coverage curves** (accuracy-on-answered vs coverage) for each uncertainty signal. For semantic entropy / SEP, the metric is **AUROC for confabulation detection** vs the token-entropy and verbalized baselines (the Nature 2024 comparison). For conformal abstention, verify **empirical coverage ≈ `1 − α`** on held-out data *and* report the realized abstention rate — and re-run under a deliberately shifted test split to expose the marginal-guarantee degradation.

## Sources

- **Guo, Pleiss, Sun, Weinberger, "On Calibration of Modern Neural Networks," ICML 2017, arXiv:1706.04599** — temperature/Platt scaling, ECE; ~50%+ ECE reduction at zero inference cost; accuracy-preserving monotonicity.
- **Tian, Mitchell, Zhou, Sharma, Rashkin, Yao, Manning, "Just Ask for Calibration," EMNLP 2023, arXiv:2305.14975** — verbalized confidence beats RLHF logprobs (~50% relative ECE cut on TriviaQA/SciQ/TruthfulQA); clusters at round numbers; gameable.
- **Kuhn, Gal, Farquhar, "Semantic Uncertainty," ICLR 2023, arXiv:2302.09664** — semantic entropy over entailment clusters.
- **Farquhar, Kossen, Kuhn, Gal, "Detecting hallucinations in large language models using semantic entropy," *Nature* 630 (2024)** — flagship confabulation detector; beats token-entropy & verbalized; *caveat:* detects confabulation, not consistent falsehoods.
- **Kossen, Han, Razzak, Schut, Malik, Gal, "Semantic Entropy Probes," 2024, arXiv:2406.15927** — single-pass hidden-state probe; ~1/10 cost; per-model/per-layer training; OOD drift caveat.
- **Yadkori, Kuzborskij, György, Szepesvári, "Mitigating LLM Hallucinations via Conformal Abstention," 2024, arXiv:2405.01563** — distribution-free, risk-bounded abstention; *caveat:* marginal coverage, shift-fragile.
- **Su, Cardie et al., "API Is Enough: Conformal Prediction for LLMs Without Logit-Access," 2024, arXiv:2403.01216** — logit-free nonconformity scores (frequency/semantic similarity).
- **Wen, Liu et al., "Know Your Limits: A Survey of Abstention in LLMs," TACL 2024** — selective prediction / abstention policy; only as good as its confidence signal.
- **Repo (prior art):** `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` — `calibration_stats` / `resolve_calibration` + `db().log_calibration(...)` implement a Brier-style self-calibration ledger over emitted confidences.
