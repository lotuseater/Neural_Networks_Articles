# Skill & Adapter Routing: Pick the Skill, Not the Model

## What it is

Instead of routing a query to a *bigger model* ([[model-routing]]), route it to a **specialist skill** hot-swapped onto the *same* frozen base: a **LoRA adapter** (a tiny low-rank weight-delta) selected per query and applied at inference. The base weights never change; a 1-100 MB adapter is loaded, fused or applied, and the model temporarily *becomes* a domain expert (SQL, medical, a particular tool's calling convention). The frugality is structural: a single frozen 7B model plus a *library* of adapters covers many specialties at the storage cost of the adapters and the compute cost of one model. The systems realizations are mature — **S-LoRA serves thousands of concurrent LoRA adapters on one GPU** (Sheng et al., arXiv:2311.03285) with unified paged memory; **LoRAHub composes ~20 adapters via gradient-free weighting to generalize to unseen tasks** (Huang et al., arXiv:2307.13269); **mixture-of-LoRA-experts** routes per-token or per-query among several adapters. This is the explicit bridge from parameter-efficient overlays ([[../02_parameter_efficient_overlays/lora-qlora]]) through routing (this group) to the kernel metaphor of **runtime-loadable, sandboxed skill modules** ([[../14_systems_software_lessons/linux-kernel]]). **Boundary-case flag (mandatory per the brief):** a LoRA adapter *is* a trained weight-delta — this technique *does* touch weights, unlike pure inference-time methods. It earns its place here because the adapter is a **swappable, additive overlay** trained once and reused indefinitely, never a modification of the base model; the routing/serving machinery around it is entirely inference-time. The cost is justified when the same specialty is needed repeatedly and prompt-only steering ([[../03_activation_representation_engineering/steering-vectors]]) is too weak.

## How it works

The pipeline has two halves: **the skill library** and **the router that selects from it**.

**The skill library (the overlay layer).** Each skill is a LoRA: for a base weight matrix `W`, the adapter stores low-rank factors `B (d×r)` and `A (r×k)` with `r ≪ d`, and the effective weight is `W + (α/r)·BA` (Hu et al., *LoRA: Low-Rank Adaptation of Large Language Models*, arXiv:2106.09685). Because `BA` is a small additive term, adapters can be **stored cheaply, loaded on demand, and even algebraically combined**. QLoRA (Dettmers et al., arXiv:2305.14314) shows the *base* can be 4-bit quantized while the adapter trains in higher precision — so the whole specialist library sits atop a single quantized frozen core (see [[../06_decoding_and_speed/quantization-and-formats]]).

**Routing among skills.** Three granularities:

```
# Skill routing, schematic — NOT runnable system code
# (1) Discrete per-query selection
skill = router(embed(query))            # classifier over query -> adapter id
y = base_model.with_adapter(skill)(query)

# (2) LoRAHub-style composition (gradient-free)
w = optimize_weights(few_shot_examples) # black-box search over a simplex
A_c, B_c = sum(w_i * A_i), sum(w_i * B_i)   # compose ~20 adapters
y = base_model.with_adapter((A_c, B_c))(query)

# (3) Mixture-of-LoRA-experts (learned gate, per-token)
g = gate(hidden_state)                  # softmax over experts, like MoE
delta = sum(g_e * (B_e @ A_e))          # weighted blend of expert deltas
```

- **(1) Discrete selection** is the simplest: a cheap classifier (the same kind of router as [[model-routing]]) maps the query to one adapter id. Best when skills are cleanly separated (one adapter per known domain/tool).
- **(2) LoRAHub composition** treats adapters as a *basis*: a gradient-free optimizer (Shiwa/CMA-ES over a few labelled examples) finds a weighting that **composes ~20 existing adapters to handle an *unseen* task**, no new training — the PEFT analogue of "compose skills by arithmetic" (kin to task-vector arithmetic, [[../03_activation_representation_engineering/task-and-function-vectors]]).
- **(3) Mixture-of-LoRA-experts (MoLE / X-LoRA)** adds a learned **gating network** that blends adapter deltas per token, exactly like a sparse MoE layer but over *overlays* on a frozen backbone — the most expressive and the most compute-heavy.

**Serving many adapters (S-LoRA).** Naively, each adapter = a separate fused model (huge memory). S-LoRA keeps the **single base in memory** and applies adapters with a custom batched kernel (MBGMM/MBGMV) plus **unified paging** of adapter weights and KV-cache, serving **thousands of adapters concurrently** with high throughput. This is the operational heart of "pick the skill": adapters are swapped like the OS swaps pages, and a request carries its adapter id the way a process carries its address space ([[../14_systems_software_lessons/operating-systems]]).

**The kernel-skill bridge.** The §14 thesis maps **eBPF / loadable kernel modules → runtime-verified, hot-pluggable skills** ([[../14_systems_software_lessons/linux-kernel]]). A LoRA adapter is the concrete weight-space realization of that LKM: a verified, signed, hot-loadable capability added to a running frozen "kernel" without rebooting (re-training) it. Skill routing is the dispatcher that decides which module handles a given "syscall" (query).

## Cost / quality & when to use

**Cost.** *Storage:* each LoRA is small — often **<1% of base parameters** (e.g. tens of MB for a 7B model). *Inference:* applying one adapter adds a small matmul (`BA`); S-LoRA shows the per-adapter serving overhead can be kept low even at thousands of adapters. *Routing:* one cheap classifier pass (discrete) or a learned gate (MoLE, per-token, costlier). *Up-front:* you must **train each adapter once** — this is the boundary cost; amortized over many uses it is negligible, but it is not zero and not inference-time.

**Quality.** LoRA matches full fine-tuning quality on the target task at a fraction of the trainable parameters (the core LoRA result). LoRAHub recovers much of per-task fine-tuning on *unseen* tasks via composition with only a few examples. The honest caveat: **adapter interference and routing error**. Composing or blending adapters can degrade if their subspaces conflict; a mis-routed query gets the *wrong* specialist and may do worse than the generalist base. Mixture-of-LoRA gating mitigates but adds cost and its own training.

**When it wins:** a **fixed set of recurring specialties** (domains, tools, formats) where prompt-only methods underperform, and you can afford a one-time per-skill training pass; on-device, where one frozen base + a swappable skill library beats shipping many full models. **When it doesn't:** one-off or open-ended tasks (no recurring specialty to amortize the training); when prompt engineering or a steering vector already suffices (cheaper, truly weight-free, [[../03_activation_representation_engineering/steering-vectors]]); when adapter interference makes composition unreliable. Compared to *model* routing: skill routing keeps you on **one cheap base** (no big-model bill) but pays the adapter-training cost and risks mis-selection.

## How it augments a FROZEN local LLM

Skill routing is a **two-band augmentation: the adapter library plugs into L0/L1 (it modifies the effective weights/decoding of the frozen core as a swappable overlay), and the selector lives in L7 (routing)**. The base model is frozen; adapters are *added*, never merged into the base. The router **reads** the query embedding (and optionally a difficulty/uncertainty signal — a low-confidence generalist answer can *trigger* loading a specialist, tying skill routing to the cascade gate, [[cascades-and-frugality]]) and **writes** an adapter-selection decision; the serving layer **reads** the adapter weights from a paged store and applies them for that request only. Adjacent layers: it is the weight-space sibling of activation steering (L-mid, [[../03_activation_representation_engineering/steering-vectors]]) — both add a per-query capability to a frozen model, one via a trained low-rank delta, one via a vector add; it composes with quantization (the base is 4-bit, the adapter higher-precision — QLoRA, [[../06_decoding_and_speed/quantization-and-formats]]); and it sits under the same L7 orchestrator that does tier routing, so "which skill?" and "which tier?" are one unified dispatch. In the outer loop (§17), skill selection is part of the **route** step, chosen alongside the compute budget.

## Connections

- Sibling: [model-routing](model-routing.md) — same router machinery; the choice is *skill* vs *tier* (pick the skill, not the model).
- Sibling: [cascades-and-frugality](cascades-and-frugality.md) — a low-confidence generalist answer can trigger loading a specialist adapter (escalate-to-skill).
- Sibling: [mixture-of-agents](mixture-of-agents.md) — an "ensemble of skills" (several adapters) is the overlay analogue of an ensemble of samples.
- [lora-qlora](../02_parameter_efficient_overlays/lora-qlora.md) and [peft-overview](../02_parameter_efficient_overlays/peft-overview.md) — the overlay this doc routes among; **the boundary-case (weights-touched) home**.
- [task-and-function-vectors](../03_activation_representation_engineering/task-and-function-vectors.md) — LoRAHub "compose skills by arithmetic" parallels task-vector arithmetic.
- [steering-vectors](../03_activation_representation_engineering/steering-vectors.md) — the cheaper, truly weight-free alternative when a full adapter is overkill.
- [quantization-and-formats](../06_decoding_and_speed/quantization-and-formats.md) — QLoRA: adapter library over a 4-bit frozen core.
- [linux-kernel](../14_systems_software_lessons/linux-kernel.md) — the **§16/§14 metaphor**: a LoRA = a verified, hot-loadable kernel module / eBPF skill injected into a running frozen "kernel"; skill routing = the module dispatcher.
- [operating-systems](../14_systems_software_lessons/operating-systems.md) — S-LoRA paging adapters mirrors the OS paging address spaces; an adapter id is like a process's page table.
- **§15 prior-art:** Wizard_Erasmus skill/procedure injection (`record_procedure`, compiled-procedure routing) is the same "pick the cached skill" pattern in procedure space; see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).
- **§18 measure:** [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
- [adapters prefix llama adapter](../02_parameter_efficient_overlays/adapters-prefix-llama-adapter.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [serving and throughput](../06_decoding_and_speed/serving-and-throughput.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
## How to measure it

The central claim is **"one frozen base + routed skills ≈ many specialist models, at a fraction of the cost,"** so measure three things. (1) **Per-skill quality vs a single generalist and vs full fine-tuning**: on each target domain, compare the routed-adapter model against (a) the bare frozen base and (b) a fully fine-tuned model, to show the adapter recovers most of the specialist gain at <1% parameters (the LoRA result, replicated on *your* tasks). (2) **Routing accuracy and the mis-routing penalty**: measure the selector's top-1 accuracy *and* the quality drop when it picks wrong (route-to-wrong-adapter vs route-to-base) — the mis-selection risk, not average accuracy, is what bounds the technique. (3) **Composition generalization** (for LoRAHub/MoLE): hold out a task unseen by any single adapter and measure the composed model's few-shot accuracy vs training a fresh adapter (target: LoRAHub-style recovery without new training). Report **serving cost** — adapters loaded, memory, throughput at N concurrent adapters (the S-LoRA regime, [[../18_evaluation_and_measurement/cost-quality-and-latency-eval]]) — and an **interference ablation**: blend two conflicting adapters and quantify the degradation, since silent interference is the quiet failure mode of skill composition.

## Sources

- Hu et al., *LoRA: Low-Rank Adaptation of Large Language Models*, arXiv:2106.09685 (on-disk: `First_Articles/LORA -- LOW-RANK ADAPTATION OF LARGE LAN.pdf`). Low-rank additive weight-delta matching full fine-tuning quality. **Boundary-case caveat:** trains a weight-delta — not pure inference-time; justified as a reusable swappable overlay.
- Dettmers et al., *QLoRA: Efficient Finetuning of Quantized LLMs*, arXiv:2305.14314 (on-disk: `First_Articles/QLORA - Efficient Finetuning of Quantized LLMs.pdf`). Adapter over a 4-bit frozen base.
- Sheng et al., *S-LoRA: Serving Thousands of Concurrent LoRA Adapters*, arXiv:2311.03285. Unified paging + batched kernels; thousands of adapters on one GPU. **Caveat:** serving complexity; adapter-load overhead must be measured per deployment.
- Huang et al., *LoRAHub: Efficient Cross-Task Generalization via Dynamic LoRA Composition*, arXiv:2307.13269. Gradient-free composition of ~20 adapters to unseen tasks. **Caveat:** composition can degrade under adapter-subspace interference.
- *X-LoRA / Mixture-of-LoRA-Experts* (per-token learned gating over adapters; e.g. arXiv:2402.07148). **Caveat:** gating adds training + per-token cost.
- *Parameter-Efficient Fine-Tuning Methods for...* (on-disk PEFT survey, `First_Articles/Parameter-Efficient Fine-Tuning Methods for.pdf`) — the unifying overlay taxonomy.
- Repo: `Wizard_Erasmus` `record_procedure` / compiled-procedure routing (the "pick the cached skill" pattern in procedure space).
