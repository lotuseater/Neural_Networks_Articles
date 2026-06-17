# Parameter-Efficient Fine-Tuning: The "No Full Retrain" Boundary

## What it is

Parameter-Efficient Fine-Tuning (PEFT) is the family of methods that adapt a large pretrained language model to a new task or behavior by training a **tiny, swappable set of extra parameters** while the original weights stay frozen — typically 0.01%–5% of the model's parameter count. PEFT sits exactly on the boundary that this corpus draws around "no retraining of base weights." Pure inference-time augmentation (retrieval, sampling, verification, steering, memory) never changes a single weight; full fine-tuning rewrites all of them. PEFT is the **narrow, explicitly-flagged middle ground**: it *does* learn new weights, but so few, so cheaply, and so modularly that the result behaves operationally like a frozen core plus a detachable cartridge. The frozen-model lens still applies — the base checkpoint you serve is untouched and shared; what you ship per task is a small delta you can load, unload, or hot-swap at will.

This doc is the **group overview**: it frames *why* PEFT deserves a chapter in a "frozen LLM" corpus, lays out the taxonomy that the sibling docs ([LoRA/QLoRA](lora-qlora.md), [Adapters/Prefix/LLaMA-Adapter](adapters-prefix-llama-adapter.md)) detail, and states the boundary ruling that [when-overlays-vs-pure-inference](when-overlays-vs-pure-inference.md) turns into a decision procedure. Surgical *weight editing* (ROME/MEMIT) is a separate, even sharper boundary covered in [model-knowledge-editing](model-knowledge-editing.md).

## How it works

The unifying mechanism: **freeze `W₀`, inject a small learnable function, train only that function by backpropagation, then store/serve the small function as a per-task artifact.** Where the small function lives is what distinguishes the sub-families. The *Parameter-Efficient Fine-Tuning Methods for Pretrained Language Models* survey (Xu et al. 2023, arXiv:2312.12148) gives the canonical taxonomy, which I compress here:

**1. Additive — insert new modules/parameters.**
- *Adapter-based:* small bottleneck MLPs (`down → nonlinearity → up`, with a residual) inserted after attention/FFN sub-layers. Original Houlsby adapters add ~3.6% params and land within 0.4% of full fine-tuning on GLUE. Variants: Parallel Adapter, AdapterFusion (compose many task adapters), AdapterDrop (skip layers for speed), Tiny-Attention Adapter, (IA)³ (just three learned scaling vectors per block).
- *Soft-prompt / prefix-based:* prepend trainable continuous vectors ("virtual tokens") to the input embeddings (Prompt-Tuning), to every layer's attention keys/values (Prefix-Tuning, ~0.1% params), or as adaption prompts gated into the last layers (LLaMA-Adapter, 1.2M params). These steer the frozen model purely through its attention conditioning.

**2. Reparameterized — learn a low-rank delta to existing weights.**
- *LoRA* (Hu et al. 2021, arXiv:2106.09685): `W = W₀ + BA` with `rank(BA) = r ≪ d`. The delta is **merged into `W₀` at deploy time**, so inference latency is identical to the base model — the property that made LoRA win over adapters in production. Intrinsic-SAID is the conceptual ancestor (adaptation lives on a low intrinsic dimension); KronA swaps low-rank for a Kronecker product; AdaLoRA/DyLoRA/IncreLoRA adjust the rank dynamically; **QLoRA** (Dettmers et al. 2023, arXiv:2305.14314) backprops through a 4-bit-quantized frozen base into 16-bit LoRA adapters, fitting a 65B finetune on one 48GB GPU.

**3. Partial — train a chosen subset of existing weights.**
- *BitFit* trains only bias terms (~0.08% of BERT) and recovers a surprising fraction of full-FT quality on small tasks. Pruning-mask methods (Diff-Pruning, FISH-Mask, LT-SFT, Child-Tuning) learn a sparse binary mask selecting which weights to update.

**4. Hybrid / unified — combine the above.** MAM-Adapter, UniPELT, Compacter, AutoPEFT search over or fuse adapter + prefix + LoRA placements. He et al.'s "unified view of PEFT" (*Towards a Unified View of Parameter-Efficient Transfer Learning*, ICLR 2022) shows adapters, prefix-tuning, and LoRA are all instances of *learning a modification `Δh` to a hidden representation* — they differ only in **insertion form** (sequential vs parallel), **modified representation** (attention vs FFN vs hidden state), and **composition** (add vs gate vs scale).

Pseudocode for the shared training loop (illustrative, not a runnable system):

```
freeze(model.parameters)               # base weights get no gradient
overlay = init_small_module(rank/bottleneck/prefix_len)   # 0.01–5% params
for batch in task_data:
    h = model.forward_with_hook(batch, overlay)   # overlay edits a hidden state
    loss = task_loss(h, batch.target)
    loss.backward()                     # gradients flow ONLY into overlay
    opt.step(overlay.parameters)
save(overlay)                           # the per-task cartridge (MBs, not GBs)
```

## Cost / quality & when to use

The economics are the whole point. **Storage:** LoRA on GPT-3 175B shrinks the per-task checkpoint from 350GB to ~35MB — a 10,000× reduction — so 100 task variants cost 350GB + 100×35MB ≈ 354GB instead of 35TB. **Training memory:** LoRA cuts VRAM ~3× (no optimizer state for frozen params; GPT-3 175B: 1.2TB → 350GB) and gives ~25% training speedup; QLoRA cuts a 65B finetune from >780GB to <48GB. **Training time:** LLaMA-Adapter instruction-tunes LLaMA-7B in ~1 hour on 8×A100 (vs Alpaca's 3 hours of full FT); QLoRA's Guanaco-7B trains in <12 hours on one consumer GPU. **Quality:** at the small-task scale PEFT typically matches full FT within noise (adapters 80.0 vs 80.4 GLUE; LoRA matches or beats FT on RoBERTa/DeBERTa/GPT-2/GPT-3; QLoRA-NF4 fully recovers 16-bit MMLU). **Inference cost:** LoRA = zero overhead once merged; adapters add sequential FLOPs (+20–30% latency at batch size 1, short sequences — see [adapters doc](adapters-prefix-llama-adapter.md)); prefix/prompt methods consume context-window tokens.

**When PEFT wins:** you have (a) a *stable, repeatable* task or persona, (b) a few hundred to a few thousand supervised examples, and (c) a need that pure prompting/retrieval can't reliably hit — a fixed output format, a domain dialect, a tone, a tool-call convention. PEFT bakes that behavior into a cartridge so you stop paying for it in every prompt's tokens.

**When PEFT loses (stay inference-only):** the knowledge is volatile (changes faster than you can retrain — use [RAG](../04_retrieval_augmentation/rag-foundations.md)); you have <~100 examples or none (use [few-shot prompting](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) / [steering vectors](../03_activation_representation_engineering/steering-vectors.md)); you need a *single fact* corrected (use [knowledge editing](model-knowledge-editing.md) or retrieval); or you can't tolerate any catastrophic-forgetting risk on the base behavior. PEFT also does not add genuinely *new* reasoning the base lacks — it re-weights what's already there.

## How it augments a FROZEN local LLM

In the L0–L7 stack, a PEFT overlay is an **L7 component** (routing/skills/overlays plug in here) that physically modifies **L0** (the served weights) or **L2** (the context, for prefix methods). Concretely, the extra layer is a *loadable skill cartridge*: at request time a router selects which adapter(s) to attach, the runtime applies them (merge for LoRA, gate for adapters/LLaMA-Adapter, prepend for prefix), and the otherwise-frozen model now speaks the task's dialect. It **reads** the task input and **writes** a per-task transformation of hidden states; it does not write back to the base checkpoint. This is what makes a *library of skills over one frozen core* feasible — exactly the multi-LoRA hot-swap serving that [skill-and-adapter-routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) operationalizes (S-LoRA serves thousands of adapters over one base; LoRAHub composes them). Adjacent layers: above it, [model-routing](../11_routing_cascades_ensembles/model-routing.md) decides *which* cartridge; alongside it, [quantization](../06_decoding_and_speed/quantization-and-formats.md) (QLoRA's 4-bit base) sets the L0 substrate the overlay rides on.

The honest caveat that justifies the "boundary case" flag: **every PEFT method still trains weights and still needs a labeled task signal and a training run.** It is not free, not instant, and not weight-neutral. The corpus's default remains pure inference-time augmentation; PEFT is the escape hatch you reach for only when an overlay's small fixed cost clearly beats paying for the behavior on every inference — the trade [when-overlays-vs-pure-inference](when-overlays-vs-pure-inference.md) quantifies.

## Connections

- [LoRA & QLoRA](lora-qlora.md) — the reparameterized branch in depth (low-rank hypothesis, NF4, merge-no-latency).
- [Adapters, Prefix-Tuning, LLaMA-Adapter](adapters-prefix-llama-adapter.md) — the additive branch + the unified PEFT view.
- [When overlays beat pure inference](when-overlays-vs-pure-inference.md) — the decision procedure this overview motivates.
- [Model knowledge editing](model-knowledge-editing.md) — the sharper surgical-edit boundary (single facts, not behaviors).
- [Skill & adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — serving/swapping many overlays over one frozen base (S-LoRA, LoRAHub).
- [Quantization & formats](../06_decoding_and_speed/quantization-and-formats.md) — the L0 substrate QLoRA's 4-bit overlay rides on.
- [Steering vectors](../03_activation_representation_engineering/steering-vectors.md) — the *training-free* alternative to a trained overlay for behavior nudges.
- [RAG foundations](../04_retrieval_augmentation/rag-foundations.md) — the *knowledge*-side alternative to baking facts into a cartridge.
- **§16 metaphor:** [myth, literature & magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) — the overlay as a *detachable enchantment / spell-cartridge* slotted onto a fixed artifact.
- **§15 prior-art:** the local repos use *memory + compiled procedures* rather than trained overlays to "learn" without weight updates — see [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md).
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [position interpolation and yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md)
## How to measure it

The central claim — *a 0.01–5% overlay matches full fine-tuning at a fraction of the cost* — is proven by a **paired parameter-vs-quality Pareto plot** on a fixed benchmark. Concretely: fix RoBERTa-large or LLaMA-7B as the frozen base; run {full FT, LoRA r∈{1,2,4,8}, adapter size∈{8,64,256}, prefix len∈{10,200}, BitFit} on GLUE (NLU) or MMLU 5-shot (knowledge) or E2E/WebNLG (NLG); plot **trainable-params (log x) vs task metric (y)**, normalized to full-FT performance. The proof is the curve flattening near the full-FT line two orders of magnitude to the left (Houlsby et al. Fig. 1; LoRA Fig. 2). Secondary metrics that make the cost story reproducible (see [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)): peak training VRAM, wall-clock to converge, per-task checkpoint size in MB, and **merged-vs-unmerged inference latency** (to confirm LoRA's zero-overhead claim and quantify adapters' sequential-FLOP penalty). Always report **seed variance** — adapters needed 5 reruns due to training instability — per [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md).

## Sources

- Xu, Xie, Qin, Tao, Wang. *Parameter-Efficient Fine-Tuning Methods for Pretrained Language Models: A Critical Review and Assessment.* arXiv:2312.12148, 2023. (On disk: `First_Articles/Parameter-Efficient Fine-Tuning Methods for.pdf`.) — the taxonomy (additive/partial/reparameterized/hybrid/unified) and per-method mechanisms.
- Hu, Shen, Wallis, Allen-Zhu, Li, Wang, Wang, Chen. *LoRA: Low-Rank Adaptation of Large Language Models.* arXiv:2106.09685, 2021. (On disk: `First_Articles/LORA -- LOW-RANK ADAPTATION OF LARGE LAN.pdf`.) — 10,000× checkpoint reduction, 3× VRAM, no inference latency.
- Dettmers, Pagnoni, Holtzman, Zettlemoyer. *QLoRA: Efficient Finetuning of Quantized LLMs.* arXiv:2305.14314, 2023. (On disk: `First_Articles/QLORA - Efficient Finetuning of Quantized LLMs.pdf`.) — 65B finetune in <48GB; NF4 recovers 16-bit.
- Houlsby et al. *Parameter-Efficient Transfer Learning for NLP.* ICML 2019, arXiv:1902.00751. (On disk: `First_Articles/Parameter-Efficient Transfer Learning for NLP.pdf`.) — adapters within 0.4% of full FT at 3.6% params.
- Li & Liang. *Prefix-Tuning: Optimizing Continuous Prompts for Generation.* ACL 2021, arXiv:2101.00190. (On disk: `First_Articles/Optimizing Continuous Prompts for Generation.pdf`.) — 0.1% params, 1000× less storage.
- Zhang et al. *LLaMA-Adapter: Efficient Fine-tuning of Large Language Models with Zero-initialized Attention.* ICLR 2024, arXiv:2303.16199. (On disk: `First_Articles/LLAMA-ADAPTER-- EFFICIENT FINE-TUNING OF LARGE LANGUAGE MOD.pdf`.) — 1.2M params, 1-hour tuning.
- He, Zhou, Ma, Berg-Kirkpatrick, Neubig. *Towards a Unified View of Parameter-Efficient Transfer Learning.* ICLR 2022, arXiv:2110.04366. — adapters/prefix/LoRA as one family (`Δh` modifications). *(Caveat: the "they're all the same" unification holds at the functional-form level; empirical behavior — latency, low-data robustness, mergeability — still differs sharply across the three, as the sibling docs show.)*
