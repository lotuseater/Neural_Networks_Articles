# SAE & Dictionary-Feature Steering

## What it is

A **sparse autoencoder (SAE)** is a learned dictionary over a frozen model's residual stream. It decomposes each activation vector into a *sparse* combination of many **monosemantic features** — directions that, unlike a raw [CAA difference vector](steering-vectors.md), tend to correspond to a *single* human-namable concept ("the Golden Gate Bridge", "sycophantic praise", "a bug in code", "legal disclaimer language"). Once you have such a dictionary, **feature steering** is interpretable, surgical control: encode the activation into feature space, **clamp or amplify one named feature**, decode back, and the model's behavior shifts along *that concept only* — with far less of the entanglement that plagues holistic difference-vector steering. Anthropic's *Scaling Monosemanticity* demonstrated this on production-scale Claude-3 Sonnet (the famous "Golden Gate Claude"), and **Goodfire ships open SAEs for Llama-3.1-8B and Llama-3.3-70B**, so a local-LLM practitioner can use feature steering as a *drop-in "concept dashboard"* without training their own SAE.

For a frozen model this is the **interpretable end** of representation engineering. The whole-stream methods give you a knob whose label you trust only on average; an SAE feature gives you a knob with a *name you can read*, plus a **second use as a classifier** — a feature's activation level is itself a cheap, interpretable signal about the input. The catch, and it is a real one, is **cost asymmetry**: training the SAE is the single expensive step in this entire corpus of otherwise-cheap interventions, and even using one adds an encode→clamp→decode round-trip per token rather than a single add.

## How it works

An SAE is trained (offline, separately from the frozen model) to reconstruct residual-stream activations through a wide, sparse bottleneck:

```
# SAE: encoder W_enc, decoder W_dec, with an L1/TopK sparsity penalty on f
f = sparse_encode(activation)            # f in R^M, M >> d_model, mostly ~zero (monosemantic features)
activation_hat = W_dec @ f               # reconstruction; ideally activation_hat ≈ activation
# trained to minimize  || activation - activation_hat ||^2  +  lambda * ||f||_1   (or TopK sparsity)
```

The dictionary is **over-complete** (tens of thousands to millions of features for a few-thousand-dim residual stream) and **sparse** (only a handful active per token), which is what pushes features toward monosemanticity. **Feature steering** then operates in feature space at inference:

```
def feature_steer_hook(activation):
    f = sparse_encode(activation)
    f[feature_id] = target_value          # CLAMP a named feature high (or to 0 to suppress)
    return activation - W_dec @ sparse_encode(activation) + W_dec @ f   # splice the edit back in
```

Clamp "Golden Gate Bridge" high and the model relates everything to the bridge; clamp "toxicity" or "sycophancy" to zero and you suppress it; clamp a topic feature to *enforce* staying on topic. Crucially, the **same encoder is a monitor**: read `f[feature_id]` on the *input* to know whether a concept is present, and use that as a **conditional gate** for any steering (your own SAE features become the cheap input classifier that decides whether to fire an intervention — the interpretable version of [CAST gating](representation-engineering-survey.md)).

Two refinements matter for quality. First, **SAE-targeted steering can beat raw CAA**: "Improving Steering Vectors by Targeting SAE Features" (arXiv 2411.02193) shows that constructing the steering direction in SAE-feature space — rather than from a raw activation difference — yields cleaner, more targeted control, because you steer the *concept feature* instead of a direction contaminated by whatever else co-varied in your contrastive set. Second, the honest defects: **reconstruction error** (the SAE never perfectly rebuilds the activation, so steering through it injects noise) and **feature splitting** (one human concept fragments across several SAE features as the dictionary grows, so "the" toxicity feature may actually be a dozen). Both mean SAE steering is *more interpretable* but not *noise-free*.

## Cost / quality & when to use

**Cost.** This is the one technique in §03 with a *heavy* offline step. *Training an SAE* on a model's residual stream is a real training run — large dictionaries, billions of activation samples, the expensive part of the whole pipeline — **but it is reusable and, for popular local models, already done**: Goodfire's open Llama-3.1-8B / 3.3-70B SAEs let you skip training entirely. *Online:* encode→clamp→decode adds **modest per-token overhead** (a sparse matrix multiply each way) — still single-pass, but **measurably more than the near-free single add** of plain [steering vectors](steering-vectors.md) or [function vectors](task-and-function-vectors.md). On consumer GPUs/CPU this overhead is one of the open questions: *when is the interpretability worth the extra latency vs. a plain vector add?*

**Quality.** Monosemanticity gives **interpretable, targeted control** with less collateral than raw difference vectors, and SAE-targeted construction can *exceed* CAA's steering quality (arXiv 2411.02193). The Anthropic and Goodfire demonstrations show human-named, human-steerable features at 8B–70B scale. **Caveats (mandatory):** reconstruction error and feature splitting add noise; clamping a feature too hard degrades coherence exactly as over-strength CAA does; and SAE feature steering is **still a linear intervention on a linear dictionary** — it does not escape the [whole-field reliability ceiling](representation-engineering-survey.md) (anti-steerability, OOD fragility; arXiv 2407.12404), it only makes the *direction* cleaner and *readable*. Interpretability is not reliability.

**When it wins.** When you need **interpretable, named, auditable control** (compliance, safety, "prove which concept the knob touches"), when you want a **monitor and an actuator from the same dictionary** (read a feature to gate steering), and when an **open SAE already exists** for your model so you skip training. **When it loses:** latency-critical paths where the encode/decode overhead isn't worth it (use a plain vector add), models with **no available SAE** (training one is rarely justified for a single behavior — a CAA vector is hundreds of times cheaper), and compositional behaviors that no single feature captures.

## How it augments a FROZEN local LLM

**The concrete extra layer:** a **concept dashboard** — an open SAE (e.g. Goodfire's for Llama) wired as a forward hook at its trained layer, exposing (1) a set of **named feature sliders** (clamp/amplify/suppress) for steering and (2) **live feature read-outs** on the input for monitoring and gating. **What it reads:** the residual stream, which it *decomposes* into interpretable features (this is the richest "read" in §03 — not one scalar projection but a full sparse concept profile). **What it writes:** the residual stream after clamping selected features and splicing the reconstruction back. Nothing about the frozen weights changes; the SAE is an external dictionary sitting beside the model.

**Where it sits (L0–L7):** like its siblings, it acts at the **L1/internals boundary** (mutating hidden states mid-forward-pass) and plugs in conceptually at **L7** as an interpretable overlay. But its *dual nature* gives it reach into two more bands: the feature **read** feeds **L5 the probabilistic/belief + abstain layer** (a feature activation is an interpretable, named evidence signal — far more legible than a raw projection) and the **L4 verification** layer (a "bug" or "unsafe-content" feature firing is a checkable signal). Adjacent interactions: pair the SAE **read** with the [CAST-style conditional gate](representation-engineering-survey.md) so steering fires *only* when the input feature crosses threshold — turning the unreliable always-on steering into targeted, low-collateral, *and self-explaining* control; feed the feature read-out into the [decide step of the control loop](../17_synthesis_architecture/composition-and-control-loop.md); and use it as an interpretable cousin of [guardrails/safety filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) (a feature classifier instead of a separate guard model). The reference framing: an SAE is the *observable, auditable* control plane — when you must explain *why* a knob moved, this is the one to reach for.

## Connections

- Siblings: [steering-vectors.md](steering-vectors.md) (raw difference-vector steering — SAE features are the interpretable, monosemantic alternative, and SAE-targeted construction can beat plain CAA), [task-and-function-vectors.md](task-and-function-vectors.md) (holistic task directions vs. these single-concept feature directions), [representation-engineering-survey.md](representation-engineering-survey.md) (the unifying view, the reliability ceiling SAEs do *not* escape, and the reference control-layer architecture).
- **Verification / safety link:** [guardrails-and-safety-filtering.md](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) (feature-read as an interpretable input/output classifier), [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md) (a firing "bug"/"unsafe" feature as a checkable signal).
- **Belief link:** [confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) and [calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) — a named feature activation is interpretable evidence for the dB belief layer; conditional clamping is a Bayesian decision rule on a *named* readout.
- **§16 metaphor:** [a thermostat with a sensor and an actuator / linear algebra as the API to cognition](../16_metaphors_and_analogies/inspiration-bank.md) — RepReading/SAE-read senses the concept level, conditional clamping actuates only on drift; closed-loop control without retraining. Also the **control-plane over the residual stream** ([operating-systems.md](../14_systems_software_lessons/operating-systems.md)).
- **Prior-art (§15):** monitor + actuator + gate is the perception–action loop realized in [Cognos / Wizard_Erasmus](../15_prior_art_local_repos/wizard-erasmus.md).

## How to measure it

Prove *interpretable feature steering controls a named concept with less collateral than raw CAA, at a quantified latency cost*. Run a **three-way A/B** ([ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)) on a fixed query set: (1) baseline, (2) raw CAA steering of concept X, (3) SAE-feature clamp of concept X — using an **open Goodfire Llama SAE** so the comparison is reproducible. **Metric:** the *targeted* concept's presence (a concept-specific eval, e.g. toxicity on RealToxicityPrompts or topic-adherence on a held set) **vs. a capability-retention control** (MMLU/GSM8K) to quantify collateral; the SAE claim is *equal-or-better concept control with less capability loss* than CAA (cf. arXiv 2411.02193). Separately, measure the **per-token latency** of encode→clamp→decode vs. the near-zero plain add ([cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)) on the actual consumer hardware — this number *is* the answer to "is interpretability worth it here." And, as for every §03 method, report the **per-sample wrong-direction rate** (arXiv 2407.12404) — feature steering is cleaner, not exempt.

## Sources

- **Scaling Monosemanticity: Extracting Interpretable Features from Claude 3 Sonnet** (Templeton, Conerly, et al. — Anthropic, 2024), transformer-circuits.pub/2024/scaling-monosemanticity/. Production-scale interpretable SAE features; steerable named features ("Golden Gate Claude").
- **Goodfire open-source SAEs for Llama-3.1-8B / Llama-3.3-70B** (Goodfire, 2024), goodfire.ai/blog/sae-open-source-announcement. Drop-in open SAEs that make feature steering runnable on local Llama models without training your own.
- **Improving Steering Vectors by Targeting Sparse Autoencoder Features** (2024), arXiv:2411.02193. Constructing steering directions in SAE-feature space can beat raw CAA; discusses reconstruction error and feature splitting as noise sources.
- *Foundational SAE work* — **Towards Monosemanticity: Decomposing Language Models With Dictionary Learning** (Bricken, Templeton, et al. — Anthropic, 2023), transformer-circuits.pub/2023/monosemantic-features/. The SAE / dictionary-learning method underneath.
- *Caveat source* — **Analyzing the Generalization and Reliability of Steering Vectors** (Tan, Marks, et al., 2024), arXiv:2407.12404: the linear-approximation reliability ceiling (anti-steerability, OOD fragility) that SAE steering makes cleaner but does **not** escape. Treated in full in [representation-engineering-survey.md](representation-engineering-survey.md).
