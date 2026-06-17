# Representation Engineering: A Unifying View, the Risks, and a Reference Control Layer

## What it is

This document unifies the §03 family — [steering vectors](steering-vectors.md), [task/function/in-context vectors](task-and-function-vectors.md), [SAE feature steering](sae-and-feature-steering.md) — into one mental model, adds the techniques that don't get their own page (**LEACE** concept erasure, the **refusal direction**, **Conditional Activation Steering**, and **activation patching** as the diagnostic substrate), and then does the job the brief insists on: **a clear-eyed catalogue of why this is unreliable per-sample, and the reference architecture that makes it usable anyway.** The unifying claim is simple and powerful: *behaviors, skills, and concepts are (approximately) linear directions in a frozen model's activations, so control is linear algebra.* **Adding** a direction steers toward a behavior; **projecting out** a direction removes a concept; a **weighted sum** composes behaviors; a **dot product** with the live activation reads a concept's level. One algebra gives you a knob, a scrubber, a mixer, and a sensor — all on a model you never retrain.

The same unifying claim is the source of every limitation. A *linear* read/write on a network whose computation is largely *nonlinear* is an approximation, and approximations have error bars. The honest version of this field is not "steering works" but "**steering shifts a distribution cheaply and interpretably, misfires on a substantial minority of samples, degrades out-of-distribution, and trades off capability at strength — therefore wrap it in gating, monitoring, calibration, and fallback.**" That sentence is the thesis of this page.

## How it works — the read / write / locate trichotomy

Every technique in §03 is one cell of a small matrix: **what you READ × how you WRITE × where you LOCATE the direction.**

**READ (the monitor side).** Project the live hidden state onto a concept direction to get a scalar (RepReading), or sparse-encode it to get a named-feature profile ([SAE](sae-and-feature-steering.md)). This turns the residual stream into an **observability surface**: `P(honest)`, `P(toxic)`, "is the input in category X?". The read is the under-used half of representation engineering and the key to making the write safe.

**WRITE (the actuator side).** Three operations:
- **Add** a direction (CAA, ITI, ActAdd, FV, ICV) — steer *toward* a behavior, scaled by a coefficient.
- **Project out / ablate** a direction — *remove* a concept. **LEACE** (Least-squares Concept Erasure; Belrose et al., NeurIPS 2023) is the principled version: a closed-form, minimal-norm affine projection that **provably prevents any *linear* classifier from recovering the concept**, applied at every layer ("concept scrubbing"). The **refusal direction** (Arditi et al., NeurIPS 2024) is the famous special case: a *single* residual-stream direction mediates the refuse/comply axis — *project it out* and safety is disabled (the basis of jailbreak "abliteration"); *add it* and the model refuses even benign prompts.
- **Conditionally gate** — **CAST** (Conditional Activation Steering; Lee et al., ICLR 2025) uses a **condition vector** (cosine-similarity of the live activation against a target category) to decide *whether* to apply a **behavior vector** — a programmable `if input ∈ category: steer`.

**LOCATE (the diagnostic substrate).** You cannot steer a direction you haven't found. **Activation patching** (causal mediation) caches clean-run activations, patches them into a corrupted run (or zero/mean-ablates), and measures the effect to identify *which layer/head/direction causally carries a behavior* (Heimersheim & Nanda, 2024). It is not a control method; it is the offline tool that tells the online hook **where to inject** — and validates that a direction is genuinely causal rather than merely correlated.

```
# The §03 algebra, all from one residual-stream vector h and concept directions {v}:
read   = h · v_concept / |v_concept|        # monitor: scalar concept level
steer  = h + c * v_behavior                 # actuate: add (CAA/ITI/FV/ICV)
erase  = h - (h·v / |v|^2) * v              # scrub:  project out (LEACE/refusal-ablation)
mix    = h + a*v_A + b*v_B - g*v_toxic      # compose: weighted sum
gate   = steer if (h·v_cond > tau) else h   # CAST: conditional actuation
```

## Cost / quality & when to use — and the risk catalogue

**Cost.** Uniformly cheap online (one add/projection/similarity per token ≈ free; [SAE](sae-and-feature-steering.md) adds a modest encode/decode). Offline ranges from trivial (mean-difference, LEACE's closed form) to heavy (training an SAE). The economics are the field's selling point: *pay compute once offline, reuse near-free online* — the same class as [KV/prompt caching](../06_decoding_and_speed/kv-cache-and-prompt-cache.md).

**The quality story, with its ceiling.** Real wins exist: ITI's **TruthfulQA 32.5%→65.1%** ([steering-vectors.md](steering-vectors.md)), task-vector detox by negation ([task-and-function-vectors.md](task-and-function-vectors.md)), interpretable named control via SAEs. But the brief's mandatory caveats must travel with every one of those:

1. **Anti-steerability / per-sample unreliability.** Steering vectors are a *mean* effect. On the granular level, **29–43% of individual samples can move in the WRONG direction** (Tan et al., "Analyzing the Generalization and Reliability of Steering Vectors", arXiv:2407.12404). A headline "+33pp" can hide a third of cases getting *worse*. This is the single most important fact in §03.
2. **Poor out-of-distribution generalization.** A direction fitted on one distribution often fails to transfer to another (arXiv:2407.12404). The vector encodes *your contrastive set's* notion of the concept, not a universal one. Open question: do directions even transfer across the *small models people actually run* (Llama-3.1-8B, Qwen, Mistral, Gemma) vs. the Llama-2/Claude they were demonstrated on?
3. **Capability trade-off at strength.** Pushing the coefficient up to force the behavior **degrades coherence and general capability** — ITI's truthfulness↔helpfulness curve is the explicit example. There is no free strength.
4. **Linear-approximation ceiling.** Multi-step/compositional behaviors may not *be* a single direction; follow-up work shows **refusal is not fully one direction** (separate harm-detection vs. execution directions), contradicting the clean single-direction story. Some behaviors need nonlinear (multi-direction / MLP / patch-path) interventions.
5. **Interference under composition.** Stacking persona + honesty + format + safety vectors is not guaranteed additive — they can collide; there is no settled principled way to orthogonalize/compose them.
6. **Interpretability illusions.** A patched subspace can *appear* causal without being the real mechanism ("Interpretability Illusion for Subspace Activation Patching", arXiv:2311.17030) — so "we found the honesty direction" can be an artifact. Validate causally; don't trust a single patch.
7. **Erasure is linear-only and lossy.** LEACE removes only *linearly*-decodable information (nonlinear traces remain) and erasing a concept can degrade related capabilities. Refusal-direction control is **dual-use** (the same edit that hardens safety also jailbreaks).
8. **Durability under deployment.** Open question: do vectors survive **4-bit GGUF quantization** and **KV-cache reuse** without recalibration? A control panel calibrated on fp16 may drift on the quant you actually serve.

**When the family wins, net:** cheap, interpretable, *gated and monitored* control of well-separated linear behaviors, as a complement to (not a replacement for) prompt- and context-level methods. **When it loses:** anywhere you need *per-sample* reliability, hard OOD robustness, or control of a behavior that isn't linearly represented.

## How it augments a FROZEN local LLM — the reference control layer

The brief's frozen-model question — *what concrete extra layer, what does it read/write, where in L0–L7?* — answered as a single reference design that subsumes the whole family:

```
                 ┌─────────────── CONTROL LAYER (frozen model, no weight updates) ───────────────┐
 input ─▶ READ (RepReading / SAE encode)  ──▶  live concept profile  {P(honest), P(toxic), cat?}
                          │                                   │
                          ▼                                   ▼
                 STRENGTH CALIBRATION                 CONDITION GATE (CAST: h·v_cond > tau?)
                 (per-behavior coefficient,                    │  yes → apply   no → no-op
                  tuned offline; durability-checked            ▼
                  on the served quant)            WRITE (add steer / project-out erase / clamp feature)
                          │                                   │
                          └────────── MONITOR re-read ────────┘   (closed loop)
                                          │
                       FALLBACK: if post-steer monitor still bad → abstain / escalate (route up)
```

**The extra layer is a forward hook + a vector library + a gate + a monitor + a calibrator.** **Reads:** the residual stream (as a scalar projection or a sparse feature profile). **Writes:** the residual stream (add / project-out / feature-clamp). **Band:** plugs in at **L7** as an activation-space overlay (sibling of [PEFT overlays](../02_parameter_efficient_overlays/peft-overview.md) and [skill routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md)) while physically acting at the **L1/internals** boundary; its **read** feeds **L5** ([belief/abstain](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)) and **L4** ([verification](../07_neurosymbolic_and_verification/self-verification.md)); its **decide/fallback** is the [§17 control loop](../17_synthesis_architecture/composition-and-control-loop.md)'s `{answer | escalate | abstain}`. The design principle that defuses anti-steerability: **never ship always-on global steering.** Make every injection **conditional (CAST gate), monitored (RepReading/SAE read), calibrated (offline strength sweep, re-checked on the served quant), and fall-backable (abstain/escalate when the post-steer read is still bad)**. That converts a 29–43%-wrong-on-average knob into a targeted, observable, low-collateral control plane — and it offloads the *correctness* decision to an **external controller**, not an in-prompt self-judge, closing the knowing–doing gap the corpus returns to repeatedly.

## Connections

- Siblings (this page is the umbrella over all three): [steering-vectors.md](steering-vectors.md), [task-and-function-vectors.md](task-and-function-vectors.md), [sae-and-feature-steering.md](sae-and-feature-steering.md).
- **Boundary-case neighbor:** [model-knowledge-editing.md](../02_parameter_efficient_overlays/model-knowledge-editing.md) (ROME/MEMIT) — *surgical weight edits* are the persistent-memory counterpart to these *transient activation* edits; both share the edit-collision/interference problem. [lora-qlora.md](../02_parameter_efficient_overlays/lora-qlora.md) / [peft-overview.md](../02_parameter_efficient_overlays/peft-overview.md): overlays are the trained-weight analogue of activation overlays.
- **Verification & safety:** [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md), [argumentation-and-defeasible.md](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md), [guardrails-and-safety-filtering.md](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) (the monitor read = an interpretable guardrail signal; the refusal direction = a safety dial).
- **Belief & calibration (L5):** [confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md), [evidence-fusion.md](../08_probabilistic_bayesian_layer/evidence-fusion.md) — RepReading gives the dB layer a live belief readout; the gate is a Bayesian decision rule.
- **Routing & control (L7):** [skill-and-adapter-routing.md](../11_routing_cascades_ensembles/skill-and-adapter-routing.md), [model-routing.md](../11_routing_cascades_ensembles/model-routing.md); the loop itself: [composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md), [proposed-architecture.md](../17_synthesis_architecture/proposed-architecture.md). Steering's brittleness is one of the [open-problems.md](../17_synthesis_architecture/open-problems.md).
- **§16 metaphors:** [control panel of sliders / thermostat with sensor+actuator / linear algebra as the API to cognition](../16_metaphors_and_analogies/inspiration-bank.md); **MMU / control-plane over the residual stream** ([operating-systems.md](../14_systems_software_lessons/operating-systems.md)) — remap/filter representations per token without recompiling the weights.
- **Prior-art (§15):** monitor + actuator + gate is the perception–action loop already realized in [Cognos / Wizard_Erasmus](../15_prior_art_local_repos/wizard-erasmus.md) and [the gap analysis](../15_prior_art_local_repos/what-is-already-built-vs-missing.md).
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [ab testing and ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md)
## How to measure it

Prove the *unifying* claim and, just as importantly, *measure the caveats* — the brief forbids claiming a gain you can't measure or that hides its tail. Per [ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md) and [calibration-and-selective-eval.md](../18_evaluation_and_measurement/calibration-and-selective-eval.md), on a fixed query set, off-vs-on, fixed seeds, for each behavior:
- **Mean effect:** the target metric (e.g. TruthfulQA truthful% for honesty; toxicity for detox; topic-adherence for a topic clamp), *paired with* a **capability-retention control** (MMLU/GSM8K) to expose the strength trade-off.
- **The tail (mandatory):** the **per-sample wrong-direction rate** — directly verify the **29–43%** anti-steerability figure on your model/data, because the mean alone is misleading.
- **OOD transfer:** fit on distribution A, test on B; report the generalization gap.
- **Gate efficacy:** with CAST on, collateral on out-of-category inputs should approach zero — measure side-effects on a held-out *unrelated* set with the gate on vs. off (the proof that conditional steering fixes always-on steering).
- **Durability:** re-run the whole panel on the **served 4-bit GGUF** and with **KV-cache reuse** to confirm the vectors didn't drift — the deployment-reality check.
- **Risk-coverage / selective curve:** treat "post-steer monitor still bad → abstain" as a selective predictor and plot accuracy-on-answered vs. coverage — the honest way to value a control layer whose per-sample behavior is noisy.

## Sources

- **Representation Engineering: A Top-Down Approach to AI Transparency** (Zou et al., 2023), arXiv:2310.01405; code github.com/andyzoujm/representation-engineering. The unifying read(RepReading)+write(RepControl) framework.
- **Analyzing the Generalization and Reliability of Steering Vectors** (Tan, Marks, et al., 2024), arXiv:2407.12404. **The key negative-results source:** anti-steerability (**29–43% of samples move the wrong way**), poor OOD generalization, capability trade-off — the honesty check on the entire area.
- **LEACE: Perfect Linear Concept Erasure in Closed Form** (Belrose, Schneider-Joseph, Ravfogel, Cotterell, Raff, Biderman — NeurIPS 2023), arXiv:2306.03819; code github.com/EleutherAI/concept-erasure. Closed-form, minimal-norm, provable *linear* erasure (and "concept scrubbing"); caveat: linear-only, can degrade related capabilities.
- **Refusal in Language Models Is Mediated by a Single Direction** (Arditi, Obeso, Syed, Paleka, Panickssery, Gurnee, Nanda — NeurIPS 2024). Single refusal direction; add to induce refusal, ablate to disable safety (abliteration); follow-up work shows refusal is **not fully** one direction — dual-use caveat.
- **Programming Refusal with Conditional Activation Steering (CAST)** (Lee et al., ICLR 2025), arXiv:2409.05907; code github.com/IBM/activation-steering. Condition-vector gating → higher compliance with minimal side effects; the practical fix for always-on steering's collateral.
- **How to Use and Interpret Activation Patching** (Heimersheim & Nanda, 2024), arXiv:2404.15255; and **Interpretability Illusions for Subspace Activation Patching** (2023), arXiv:2311.17030. The localization substrate — and the warning that a patched subspace can look causal without being the real mechanism.
- **Inference-Time Intervention** (Li et al., NeurIPS 2023), arXiv:2306.03341 — the TruthfulQA 32.5%→65.1% anchor; **Steering Llama 2 via CAA** (Rimsky et al., ACL 2024), arXiv:2312.06681, *on disk* `First_Articles/Steering Llama 2 via Contrastive Activation Addition.pdf` — the canonical recipe.
