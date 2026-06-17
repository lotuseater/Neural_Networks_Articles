# LoRA and QLoRA: Low-Rank Weight Deltas as Detachable Skill Cartridges

## What it is

**LoRA (Low-Rank Adaptation)** adapts a frozen model by learning a *low-rank* additive delta to selected weight matrices: instead of updating the `d×k` matrix `W₀`, you learn two thin matrices `B∈ℝ^{d×r}` and `A∈ℝ^{r×k}` with `r ≪ min(d,k)`, and the effective weight becomes `W = W₀ + BA`. Only `A` and `B` train; `W₀` is frozen. Because the product `BA` can be **folded back into `W₀` before serving**, a deployed LoRA model has *exactly* the base model's architecture, FLOPs, and latency — the delta is invisible at inference. That mergeability is the single property that made LoRA the de-facto production PEFT method over adapters.

**QLoRA** is LoRA plus aggressive quantization of the frozen base: the base weights are stored in **4-bit NormalFloat (NF4)**, the LoRA adapters stay in 16-bit, and gradients backpropagate *through* the 4-bit frozen model into the 16-bit adapters. The result: a 65B-parameter finetune that previously needed >780GB of GPU memory fits on a **single 48GB GPU**, with no measurable quality loss versus 16-bit fine-tuning.

Both live in the *reparameterized* branch of the [PEFT taxonomy](peft-overview.md). They are the corpus's archetypal "cheap, swappable weight-delta": a per-task cartridge measured in megabytes, hot-swappable over one shared frozen core.

## How it works

**The low-rank hypothesis.** LoRA rests on the empirical finding (Aghajanyan et al.'s intrinsic-dimension work, generalized by Hu et al.) that the *change* a model needs to learn for a downstream task has very low "intrinsic rank" — even when the model is huge. The full-FT update `ΔW` is approximately representable by a rank-`r` matrix for small `r`. So LoRA parametrizes `ΔW = BA` directly. Initialization is asymmetric and deliberate: `A` is random Gaussian, `B` is **zero**, so at the start `BA = 0` and the model is unchanged — training begins exactly at the pretrained point and the adapter only ever adds what it learns. The update is scaled by `α/r` (α a constant), which keeps the effective learning rate roughly stable as you vary `r`, so you rarely need to re-tune the LR when sweeping rank.

The forward pass during training:
```
h = W₀ x + (α/r) · B (A x)      # W₀ frozen; only A,B get gradients
```
At deploy: `W ← W₀ + (α/r)·BA`, then serve `h = W x` — identical cost to the base.

**Where to put it.** Hu et al. find that adapting just the attention **query and value** projections (`W_q`, `W_v`) at very low rank is enough; on GPT-3 175B, `r=4` on `W_q,W_v` matches full fine-tuning. QLoRA later showed that for *quantized* bases you should instead apply LoRA to **all linear layers** (q,k,v,o, plus the MLP up/down/gate) — this is critical to recover full quality when the base is only 4-bit.

**QLoRA's three innovations** (Dettmers et al. 2023):
1. **4-bit NormalFloat (NF4):** an information-theoretically optimal datatype for the (roughly zero-mean Gaussian) distribution of neural-net weights. Each quantization bin holds an equal expected number of weights, so NF4 carries more usable signal per bit than int4 or FP4.
2. **Double Quantization (DQ):** the per-block quantization *constants* are themselves quantized, saving ~0.37 bits/parameter — about 3GB on a 65B model — at negligible accuracy cost.
3. **Paged Optimizers:** optimizer states live in unified CPU/GPU memory and page to CPU on GPU-memory spikes (e.g., long sequences), preventing the OOM crashes that otherwise kill long-context finetuning runs — a direct application of the OS demand-paging idea (see [operating-systems](../14_systems_software_lessons/operating-systems.md)).

During a QLoRA forward/backward, the 4-bit weights are **dequantized to the compute dtype (BF16) just-in-time** for each matmul, the matmul runs in BF16, and gradients flow only into the 16-bit LoRA adapters — the 4-bit base is never updated.

## Cost / quality & when to use

**LoRA, GPT-3 175B (the headline numbers):**
- Trainable parameters reduced **~10,000×** (e.g. 175B → ~18M for `r=4` on `W_q,W_v`).
- VRAM during training cut **~3×**: ~1.2TB → ~350GB (no optimizer state/gradients for frozen weights).
- Per-task checkpoint **350GB → 35MB** — so a library of 100 task LoRAs costs ~354GB, not ~35TB.
- **~25% training throughput gain** (32.5 → 43.1 tokens/s on V100) vs full FT.
- **Zero added inference latency** after merge.
- Quality on par with or above full FT: GPT-3 175B WikiSQL accuracy FT **73.8** vs LoRA **74.0**; consistent parity on RoBERTa, DeBERTa, GPT-2.
- *Limitation:* if you **merge** the adapter you lose the ability to batch *different* tasks' adapters in one forward pass; multi-tenant serving keeps adapters **unmerged** and pays a small overhead (the regime [skill-and-adapter-routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) optimizes).

**QLoRA:**
- Finetune **65B on one 48GB GPU** (>780GB → <48GB); a 7B fits in well under a consumer card's memory (4-bit base ≈ 5048MB; gradients ≈ 567MB; LoRA adapters ≈ 26MB for 7B).
- **Guanaco** (QLoRA-tuned LLaMA): the 65B model reaches **99.3% of ChatGPT's score** on the Vicuna benchmark after **24 hours** on one GPU; Guanaco-7B fits in **5GB** and beats a 26GB Alpaca by **>20 points**.
- **No quality loss from 4-bit:** NF4 + DQ matches 16-bit (BF16) full-finetuning quality on MMLU; plain FP4 trails by ~1 point — i.e., the *datatype* matters, not just the bit-width.
- LoRA adapters for a 7B model ≈ **0.2%** of the base weights.

**When LoRA/QLoRA win:** you want to *bake in* a stable behavior (format, persona, domain dialect, tool protocol) or a moderate amount of domain knowledge, you have ~10²–10⁴ supervised examples, and you want the result to cost **zero extra inference latency** (merge) or to **co-serve many task variants** over one base (don't merge; hot-swap). QLoRA specifically unlocks finetuning a *large* model on *local/consumer* hardware — the central enabler for "make my local LLM smarter without a cluster."

**When they lose:** the target knowledge is volatile or you need *guaranteed* freshness (use [RAG](../04_retrieval_augmentation/rag-foundations.md)); you have <~100 examples (use [prompting](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) or [steering vectors](../03_activation_representation_engineering/steering-vectors.md)); you need to fix a *single fact* (use [knowledge editing](model-knowledge-editing.md)); or you cannot afford even a short training run. LoRA also can't add reasoning the base fundamentally lacks — low rank means small, in-subspace adjustments.

## How it augments a FROZEN local LLM

LoRA/QLoRA is an **L7 overlay that rewrites L0** (the served weights) — the most literal "skill cartridge" in the stack. The concrete extra layer is a `~10–100MB` adapter file per skill. At serve time you have two modes, matching two L0 strategies:

- **Merged (single-skill node):** fold `BA` into `W₀` once; the node is now permanently specialized with *no* runtime cost. Best for a dedicated single-purpose endpoint.
- **Hot-swapped (multi-skill node):** keep the frozen 4-bit base resident once, attach/detach LoRA adapters per request. A router (see [model-routing](../11_routing_cascades_ensembles/model-routing.md)) picks the adapter; serving stacks like **S-LoRA** hold *thousands* of adapters over one base and batch heterogeneous requests, and **LoRAHub** *composes* several adapters into an ad-hoc skill. This is how one frozen local model becomes a whole library of specialists for the price of one base's VRAM plus a shelf of MB-sized cartridges.

QLoRA also sets the **L0 substrate**: because the base is 4-bit, the same machine can both *host* and *adapt* a large model — the overlay and the quantization (see [quantization-and-formats](../06_decoding_and_speed/quantization-and-formats.md)) are co-designed.

**Honest caveats (the boundary flag):** (1) it still trains weights and still needs labeled data + a (short) training run — not weight-neutral, not free. (2) Merging buys zero-latency but forfeits multi-task batching; you can't have both at once on one matrix. (3) 4-bit dequant-on-the-fly adds a little compute per matmul (paid back many times over by the memory savings). (4) Catastrophic forgetting is *reduced* but not eliminated — an aggressive LoRA can still dent base behavior, so always regression-test the un-adapted skills.

## Connections

- [PEFT overview](peft-overview.md) — the taxonomy and boundary framing this doc instantiates (reparameterized branch).
- [Adapters, Prefix-Tuning, LLaMA-Adapter](adapters-prefix-llama-adapter.md) — the additive alternatives LoRA out-competes on latency.
- [When overlays beat pure inference](when-overlays-vs-pure-inference.md) — the decision to reach for a LoRA at all.
- [Skill & adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — S-LoRA / LoRAHub multi-adapter serving and composition.
- [Model routing](../11_routing_cascades_ensembles/model-routing.md) — selecting which adapter/skill to attach per request.
- [Quantization & formats](../06_decoding_and_speed/quantization-and-formats.md) — NF4/4-bit context; the L0 substrate QLoRA rides on.
- [Operating systems](../14_systems_software_lessons/operating-systems.md) — Paged Optimizers as demand paging (the canonical OS-paging metaphor home).
- [RAG foundations](../04_retrieval_augmentation/rag-foundations.md) — the knowledge-side alternative to baking facts into a delta.
- **§16 metaphor:** [myth, literature & magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) — the low-rank delta as a *thin enchantment* layered on an unchanged blade; QLoRA as *shrinking the tome so it fits in a pocket spellbook*.
- **§15 prior-art:** [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md) — local repos hot-swap *compiled procedures/skills*, not LoRA adapters; LoRA is the weight-level analogue of that skill library.
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [position interpolation and yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md)
- [model knowledge editing](model-knowledge-editing.md)
## How to measure it

The two claims to prove, each with a clean experiment:
1. **"Matches full FT at ~0.1–1% params."** Fix LLaMA-7B (or RoBERTa-large) frozen; run full-FT vs LoRA at `r∈{1,2,4,8,16,64}` on a target task (E2E/WebNLG for NLG, MMLU 5-shot for knowledge, a held-out instruction set for chat). Plot trainable-params (log) vs metric; the proof is LoRA's curve meeting the full-FT line by `r≈4–8`. Ablate *which* matrices (q,v only vs all-linear) — expect all-linear to matter more under quantization.
2. **"Zero inference latency after merge; no quality loss from 4-bit."** Measure tokens/s and p50/p99 latency for {base, LoRA-merged, LoRA-unmerged, QLoRA-4bit}; merged must equal base within noise, unmerged shows the multi-tenant overhead. Separately, hold the adapter fixed and vary base dtype {BF16, NF4+DQ, FP4} on MMLU — the proof of NF4's value is NF4+DQ ≈ BF16 while FP4 trails ~1pt. Report peak training VRAM and wall-clock-to-converge (QLoRA's "65B in 48GB / 24h" headline). See [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md) and [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md).

## Sources

- Hu, Shen, Wallis, Allen-Zhu, Li, Wang, Wang, Chen. *LoRA: Low-Rank Adaptation of Large Language Models.* arXiv:2106.09685, 2021. (On disk: `First_Articles/LORA -- LOW-RANK ADAPTATION OF LARGE LAN.pdf`.) — `W=W₀+BA`, B=0/A=Gaussian init, α/r scaling, 10,000× params, 3× VRAM, 25% speedup, no merged latency, WikiSQL 73.8→74.0.
- Dettmers, Pagnoni, Holtzman, Zettlemoyer. *QLoRA: Efficient Finetuning of Quantized LLMs.* arXiv:2305.14314, 2023. (On disk: `First_Articles/QLORA - Efficient Finetuning of Quantized LLMs.pdf`.) — NF4, Double Quantization, Paged Optimizers; 65B in <48GB; Guanaco 99.3% of ChatGPT in 24h; LoRA-on-all-linear; NF4+DQ ≈ BF16.
- Aghajanyan, Zettlemoyer, Gupta. *Intrinsic Dimensionality Explains the Effectiveness of Language Model Fine-Tuning.* ACL 2021, arXiv:2012.13255. — the low-intrinsic-dimension basis for the low-rank hypothesis.
- Sheng et al. *S-LoRA: Serving Thousands of Concurrent LoRA Adapters.* arXiv:2311.03285, 2023. — multi-adapter hot-swap serving (cross-referenced for the unmerged regime).
- Huang et al. *LoRAHub: Efficient Cross-Task Generalization via Dynamic LoRA Composition.* arXiv:2307.13269, 2023. — composing multiple LoRA adapters into one skill.
