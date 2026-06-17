# Steering Vectors: Activation Space as a Programmable Interface

## What it is

A **steering vector** is a single direction in a frozen model's residual stream that, when added to the hidden state during generation, pushes the model's behavior toward (or, with a negative coefficient, away from) some target — honesty, a persona, refusal, a writing style, a topic. The remarkable fact that makes this a first-class augmentation technique is the **economics**: the vector is *built once, offline,* from a few hundred contrastive examples, and *applied online* as one element-wise addition per token at one layer. There are **zero weight updates and essentially zero added latency** — a forward hook adds a precomputed tensor and gets out of the way. For a frozen local LLM this is the cheapest "control panel" available: a library of directions, each a slider, bolted onto a brain you are not allowed to retrain.

The conceptual claim underneath is the **linear representation hypothesis**: many human-interpretable concepts are encoded, at least approximately, as linear directions in activation space. If that holds for a behavior, then *controlling* the behavior is vector addition, *removing* it is projection, and *composing* behaviors is a weighted sum. Linear algebra becomes the API to cognition. The four canonical realizations — **CAA, ITI, RepE, and ActAdd** — differ mainly in *what* slice of activations they read and *where* they write, but they all share this recipe and this hypothesis (and, as [representation-engineering-survey.md](representation-engineering-survey.md) details at length, its failure modes).

## How it works

The universal recipe — **Contrastive Activation Addition (CAA)**, the clearest blueprint (Rimsky et al., ACL 2024) — is four steps:

```
# OFFLINE (build the vector), once per behavior:
for each contrastive pair (pos_prompt, neg_prompt):     # e.g. sycophantic vs honest answer
    a_pos = residual_stream(model, pos_prompt)[layer L, last token]
    a_neg = residual_stream(model, neg_prompt)[layer L, last token]
v_steer = mean_over_pairs(a_pos - a_neg)                # the steering direction at layer L

# ONLINE (apply), every generation step:
def hook(resid_stream):           # forward hook at layer L, all post-prompt positions
    return resid_stream + c * v_steer    # c = signed strength coefficient
```

A few hundred pairs suffice; the mean difference cancels everything the positive and negative cases share and isolates the axis along which they differ. CAA adds the vector at a **single middle layer** (empirically the most steerable band — early layers are too token-bound, late layers too committed to the output distribution) and at **all post-prompt token positions** so the nudge persists through generation. Coefficient `c` is the strength knob: small `c` nudges, large `c` dominates but **degrades coherence** — high-magnitude steering produces fluent-but-broken or repetitive text. CAA on Llama-2-Chat gives strong, roughly *monotonic* control over both multiple-choice and open-ended behavior (sycophancy, corrigibility, refusal, hallucination) with minimal capability loss at moderate coefficients.

The variants change *what is read/written*:

- **Inference-Time Intervention (ITI)** (Li et al., NeurIPS 2023) reads **a sparse set of individual attention heads** rather than the whole residual stream. It trains a linear probe per head on a labeled truthful/untruthful set, ranks heads by probe accuracy, and at inference shifts activations along the truthful direction in only the **top-K most truth-relevant heads**. Because it touches a handful of heads, not the entire stream, it is **less collateral** than whole-stream steering. Its headline result is the canonical number for this whole field: **TruthfulQA truthfulness rose from 32.5% to 65.1%** on Alpaca with only a few hundred examples — a doubling of truthfulness from a cheap inference-time hook. ITI also exposes the field's recurring trade-off explicitly: **truthfulness vs. helpfulness**, tunable by intervention strength.

- **Representation Engineering (RepE)** (Zou et al., 2023) is the **top-down umbrella**: read a concept's population-level representation via contrastive stimuli (**RepReading**, often with PCA / Linear Artificial Tomography to extract the direction), then steer with it (**RepControl**). Its distinctive contribution is treating the *same* direction as both a **monitor** (project the live hidden state onto it → a scalar concept readout) and an **actuator** (add it to steer). One direction, two uses — sensor and knob.

- **ActAdd / Activation Addition** is the minimalist cousin: derive the direction from a *single* contrastive prompt pair (e.g. "love" minus "hate") at a chosen layer and add it. No probing, no training set — just one pair and a scale. It is the proof that the mechanism is almost embarrassingly simple, and the natural on-ramp before investing in CAA's averaged, more robust vectors.

## Cost / quality & when to use

**Cost.** Offline: one forward pass over a few hundred contrastive pairs (minutes on a consumer GPU; ITI additionally fits cheap per-head probes). Online: **one vector add per token at one layer ≈ free** — no measurable latency, no extra memory beyond a few KB per stored vector. This is the cheapest non-trivial intervention in the entire corpus; it is in the same "pay compute once offline, reuse near-free online" economic class as [KV/prompt caching](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) and [speculative decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md).

**Quality.** ITI's 32.5%→65.1% TruthfulQA gain and CAA's monotonic behavior control are real and reproducible. **But the central caveat must travel with every claim:** steering is a *linear approximation* and is **unreliable per-sample — 29–43% of samples can move in the WRONG direction** ("anti-steerability"), it **generalizes poorly out-of-distribution**, and **high strength trades off capability** (Tan et al., "Analyzing the Generalization and Reliability of Steering Vectors", arXiv 2407.12404). A direction that works on the calibration distribution can misfire on a third of inputs elsewhere. This is why steering is a *control* layer, never a *correctness* layer: it shifts a distribution, it does not guarantee an outcome.

**When it wins.** When (a) the target behavior is well-separated as a *linear* direction (style, persona, sycophancy, the refuse/comply axis), (b) you want a cheap, swappable knob rather than a baked-in change, and (c) you can tolerate per-sample variance because a **monitor** and a **gate** catch the misfires. **When it loses:** multi-step compositional behaviors that aren't one direction, hard OOD shifts, and any setting where you need the intervention to be *reliable on every sample* rather than *on average*. For those, gate it ([Conditional Activation Steering](representation-engineering-survey.md)) and fall back when the monitor reads danger.

## How it augments a FROZEN local LLM

**The concrete extra layer:** a **forward hook** registered at the frozen model's best middle layer, backed by a **vector library** — one precomputed `.pt` direction per behavior (honesty, caution, persona-A, JSON-style, "avoid topic X"). At request time a controller selects which vectors to apply and at what signed strength, the hook adds `Σ cᵢ · vᵢ` to the residual stream, and generation proceeds unchanged. **What it reads:** the live residual-stream activation (and, in the RepReading variant, projects it onto the concept direction to emit a live scalar the controller can act on). **What it writes:** the steered residual stream. Nothing on disk, nothing about the weights, changes.

**Where it sits (L0–L7):** this plugs in at **L7 (skills/overlays that plug into the stack)** as an *activation-space* sibling of the [parameter-efficient overlays](../02_parameter_efficient_overlays/peft-overview.md) — but it physically *acts* at the boundary between **L1 (decoding controller)** and the model internals, mutating hidden states mid-forward-pass. It is complementary to context-window methods ([L2](../04_retrieval_augmentation/rag-foundations.md)): a system prompt asks nicely in token space, a steering vector reaches into the residual stream and *pushes*, and the two **stack** (CAA explicitly composes on top of system prompts and fine-tuning). Adjacent-layer interactions: the **monitor** read feeds [L5 the probabilistic/belief layer](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) (a RepReading projection is a live `P(honest)`-style scalar); the **decide** step of the [control loop](../17_synthesis_architecture/composition-and-control-loop.md) chooses whether to apply, escalate, or abstain when the monitor crosses threshold. The honest framing for a production build: ship steering as a *gated, monitored* control plane, never an always-on global edit.

## Connections

- Siblings in this group: [task-and-function-vectors.md](task-and-function-vectors.md) (the weight-space and ICL-compression cousins of the same direction-arithmetic idea), [sae-and-feature-steering.md](sae-and-feature-steering.md) (interpretable, near-monosemantic directions instead of raw difference vectors), [representation-engineering-survey.md](representation-engineering-survey.md) (the unifying view + the full risk catalog: anti-steerability, OOD failure, capability trade-off, conditional gating, the reference control-layer architecture).
- **§16 metaphor:** [linear algebra as the API to cognition / a control panel of sliders on a frozen brain](../16_metaphors_and_analogies/inspiration-bank.md) — behaviors are directions, control is addition, removal is projection, composition is a weighted sum. Also the **MMU / control-plane over the residual stream** framing in [operating-systems.md](../14_systems_software_lessons/operating-systems.md): the hook remaps and filters representations per token without recompiling the weights (page-table edits, not rewriting the program).
- **Bayesian/belief link:** [confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) — a RepReading projection is a live scalar belief readout; conditional steering is a Bayesian decision rule that fires the intervention only when the read crosses a threshold.
- **Prior-art (§15):** the monitor (read) + actuator (write) + gate (condition) pattern is a perception–action control loop, mirrored by [Cognos / Wizard_Erasmus](../15_prior_art_local_repos/wizard-erasmus.md)'s dual-role + evidence-gating machinery.
- **Token-economy link:** steering vectors are a residual-stream complement to [context-window methods](../04_retrieval_augmentation/rag-foundations.md) — function/in-context vectors ([task-and-function-vectors.md](task-and-function-vectors.md)) save prompt tokens by replacing few-shot demos, and steering stacks on top of system prompts.
- [peft overview](../02_parameter_efficient_overlays/peft-overview.md)
- [adapters prefix llama adapter](../02_parameter_efficient_overlays/adapters-prefix-llama-adapter.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [skill and adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md)
## How to measure it

Prove the central claim — *cheap activation steering shifts a target behavior with minimal capability loss* — with a **paired A/B on a fixed query set** (see [ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)): run the frozen model with the hook off vs. on, same seeds. **Dataset + metric:** for ITI's honesty claim, **TruthfulQA** (MC1/MC2 + the GPT-judge truthful%/informative%), targeting the 32.5%→65.1% regime; report **truthfulness AND helpfulness together** so the trade-off is visible, not hidden. Add a **capability-retention control** (MMLU or GSM8K) at the same coefficient to quantify collateral. Critically, also measure **per-sample reliability**, not just the mean: the fraction of samples that move the *wrong* way (the anti-steerability rate, expected 29–43% per arXiv 2407.12404) and **OOD transfer** (fit on distribution A, test on B). A mean improvement with a 35% wrong-direction tail is a very different product than the headline number suggests — measuring both is the honest bar.

## Sources

- **Steering Llama 2 via Contrastive Activation Addition** (Rimsky, Gabrieli, Schulz, Tong, MacDiarmid, Turner — ACL 2024), arXiv:2312.06681. *On disk:* `First_Articles/Steering Llama 2 via Contrastive Activation Addition.pdf`. The canonical CAA recipe (contrastive mean-difference + scaled add at a middle layer); strong monotonic control on Llama-2-Chat, coherence degradation at high magnitude.
- **Inference-Time Intervention: Eliciting Truthful Answers from a Language Model** (Li, Patel, Viégas, Pfister, Wattenberg — NeurIPS 2023), arXiv:2306.03341. Sparse, head-targeted honesty steering; **TruthfulQA 32.5%→65.1%** on Alpaca from a few hundred examples; truthfulness/helpfulness trade-off tuned by strength.
- **Representation Engineering: A Top-Down Approach to AI Transparency** (Zou et al., 2023), arXiv:2310.01405; code at github.com/andyzoujm/representation-engineering. RepReading (monitor) + RepControl (steer) for honesty, harmlessness, fairness; the read-and-write umbrella.
- **Activation Addition: Steering Language Models Without Optimization** (Turner, Thiergart, Udell, Leech, Mini, MacDiarmid — ActAdd, 2023), arXiv:2308.10248. Single-pair difference vectors; the minimalist proof of the mechanism.
- *Caveat source* — **Analyzing the Generalization and Reliability of Steering Vectors** (Tan, Marks, et al., 2024), arXiv:2407.12404: **anti-steerability (29–43% of samples move the wrong way), poor OOD generalization, capability trade-off at high strength.** This caveat applies to every claim above and is treated in full in [representation-engineering-survey.md](representation-engineering-survey.md).
