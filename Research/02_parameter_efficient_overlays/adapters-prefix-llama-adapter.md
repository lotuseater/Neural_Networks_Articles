# Adapters, Prefix-Tuning, and LLaMA-Adapter: The Additive PEFT Branch

## What it is

This is the *additive* branch of [PEFT](peft-overview.md): rather than learning a low-rank delta to existing weights (the [LoRA/QLoRA](lora-qlora.md) approach), these methods **insert brand-new small modules or trainable vectors** into a frozen network and train only those. Three landmark methods span the design space:

- **Adapters** (Houlsby et al., ICML 2019): tiny bottleneck MLPs inserted *inside* each transformer block, after the attention and feed-forward sub-layers.
- **Prefix-Tuning** (Li & Liang, ACL 2021): trainable continuous "virtual token" vectors prepended to the **keys and values at every attention layer** — steering the frozen model through its own attention conditioning rather than adding modules.
- **LLaMA-Adapter** (Zhang et al., ICLR 2024): learnable *adaption prompts* injected into the top layers, fused via a **zero-initialized, zero-gated attention** branch that lets instruction-tuning start from a clean no-op and grow gently — 1.2M params, ~1 hour to instruction-tune LLaMA-7B.

All three keep the base weights frozen and ship a small per-task artifact; they differ in *where* the new parameters sit and *how* they combine with the frozen computation. He et al.'s "unified view" (ICLR 2022) shows all three — plus LoRA — are instances of learning a modification `Δh` to a hidden state, differing only in **functional form** (insertion point, modified representation, composition function).

## How it works

**Adapters (bottleneck modules).** After a sub-layer produces hidden state `h∈ℝ^d`, an adapter computes `h ← h + W_up · σ(W_down · h)`, where `W_down∈ℝ^{m×d}` projects *down* to a small bottleneck `m≪d`, a nonlinearity `σ` applies, and `W_up∈ℝ^{d×m}` projects back up; a residual skip wraps it. Parameters per adapter ≈ `2md + d + m`. The decisive trick is **near-identity initialization**: `W_up`/`W_down` start near zero (init std ≈ 10⁻²), so a freshly-inserted adapter is approximately the identity function and training begins without disturbing the pretrained model. (Houlsby et al. confirm the necessity by ablation: *remove* the adapters entirely and the model collapses to predicting the majority class — the adapters carry all the task-specific computation.) Two adapters are inserted per transformer layer; the method also learns layer-norm parameters.

**Prefix-Tuning (continuous prompts).** Prepend `L` trainable vectors `P∈ℝ^{L×d}` to the sequence — but unlike a discrete prompt, these are *free continuous parameters* optimized by gradient descent, and they're added to the key/value sequence at **every** layer (not just the input embedding). The frozen LM attends to these "virtual tokens" as if they were real context, so the prefix acts as a learned, task-specific instruction the model can condition on. Two stabilizers matter: (1) directly optimizing `P` is unstable, so it's **reparametrized through a small MLP** (`P = MLP(P')`) during training and the MLP is **dropped afterward** — you keep only the resulting `P`; (2) **real-word initialization** (seed the prefix from the embeddings of actual vocabulary words) dramatically beats random init. Prompt-Tuning (Lester et al.) is the simpler cousin: a prefix only at the input layer, which catches up to full FT only at very large scale.

**LLaMA-Adapter (zero-initialized attention).** To instruction-tune a frozen LLaMA, prepend `K=10` learnable *adaption prompts* to the keys/values of the **last `L=30` layers** (where high-level semantics live). The crucial innovation: the new prompt's attention contribution is multiplied by a **learnable gating factor `gₗ` initialized to zero** and passed through `tanh`. So at step 0 the adaption branch contributes *exactly nothing* — the model is byte-for-byte the pretrained LLaMA — and the gate **opens gradually** as training finds useful signal, injecting the new instruction-following knowledge without the early-training noise that random-init prompts inflict. Formally the attention softmax is split into the (frozen) original-token part and the (zero-gated) adaption-prompt part: `gₗ · softmax(adaption scores) + softmax(original scores)`. The same zero-init-attention idea extends to **multimodal** conditioning (feed CLIP image features through the adaption prompt) and to ViT/RoBERTa.

## Cost / quality & when to use

**Adapters (Houlsby).** GLUE score **80.0 vs 80.4** full FT — within **0.4%** — while training only **~3.6%** of parameters; total model size grows just **1.3×** vs **9×** if you stored a full fine-tune per task. SQuAD: size-64 adapters (2% params) reach **F1 90.4 vs 90.7** full FT; even size-2 adapters (0.1%) get **89.9**. The cost is at **inference**: the bottleneck MLPs are *extra sequential FLOPs* that can't be merged away — on GPT-2 medium, batch 1 / seq 128, full-FT and LoRA are **19.8 ms** while AdapterL is **+20.7%** and AdapterH **+30.3%** slower. Adapters also showed training instability (5 reruns to stabilize). They prioritize *higher* layers (closer to the output).

**Prefix-Tuning (Li & Liang).** Only **~0.1%** task-specific params — **1000× less storage** (250K params vs 345M for a GPT-2 full FT). On table-to-text E2E, **PREFIX(0.1%) 69.7 BLEU**, beating **ADAPTER(0.1%) by +4.1**; in low-data settings prefix beats fine-tuning by **+2.9 BLEU** and extrapolates better to unseen topics. On summarization (XSUM) it trails full FT (**PREFIX 2% → 36.05 ROUGE-L vs FT 37.25**) — abstractive summarization wants more capacity. Optimal prefix length is task-dependent: ~**200** for summarization, ~**10** for table-to-text, with diminishing/declining returns past the threshold. Inference cost: the prefix **consumes context-window tokens** (a fixed tax on every request) but adds no extra modules.

**LLaMA-Adapter (Zhang).** **1.2M** learnable params on frozen LLaMA-7B, **<1 hour** on 8×A100 (vs Alpaca's ~3 hours full FT), reaching instruction-following quality **comparable to Alpaca**. Stored adapter ≈ **4.7–4.9 MB** vs the 13 GB full model. The zero-init gate is *load-bearing*: on ScienceQA it gives **+43.08%** over a random-init prompt (zero-init reaches ~83–85% where random-init lands ~40.77%); multimodal LLaMA-Adapter hits **85.19%** on ScienceQA.

**Choosing among them:** **Prefix/prompt** when you want the smallest possible artifact, good low-data behavior, and don't mind spending context tokens — and especially for *generation* tasks. **Adapters** when you want robust quality near full FT and can tolerate +20–30% latency (or use AdapterDrop/parallel variants to claw it back). **LLaMA-Adapter** when instruction-tuning a large frozen decoder fast and cheaply, or when adding *multimodal* conditioning to a frozen LM. **LoRA** ([its own doc](lora-qlora.md)) when zero merged latency is the priority. The unified view says you can even **mix** them (MAM-Adapter = prefix at attention + scaled parallel adapter at FFN).

## How it augments a FROZEN local LLM

These are **L7 overlays** that act on different layers of the stack:
- An **adapter** is an L0-adjacent module library: small `.bin` modules attached inside the frozen network; a router activates the task's adapters (AdapterFusion composes several). The concrete extra layer is a per-task bottleneck-MLP set the runtime hooks into each block.
- A **prefix/prompt** lives at **L2 (context)**: it's a learned tensor *prepended to the KV cache*, i.e., a trained instruction that occupies context but needs no architecture change — the closest PEFT analogue to a [soft system-prompt](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md), except optimized by gradient rather than written by hand.
- **LLaMA-Adapter** is a top-layers gated overlay: it reads the instruction (and optionally an image) and *gently steers* the last 30 layers, with the gate giving a built-in "do no harm until proven useful" safety margin — the most frozen-model-respectful of the three by construction.

The zero/near-identity initialization across all three is the recurring frozen-model virtue: **the overlay starts as a no-op and only ever adds signal it has earned**, so the base capability is preserved by default. This is the same "additive, reversible, low-risk" property that makes [steering vectors](../03_activation_representation_engineering/steering-vectors.md) attractive — except here the steering is *trained* on task data instead of derived from activation contrasts.

**Honest caveats (boundary flags):** (1) adapters add un-mergeable inference latency — the very cost LoRA was designed to avoid; (2) prefixes permanently consume context budget and are finicky to optimize (need MLP reparam + real-word init); (3) all still require labeled task data and a training run — not weight-neutral, not free; (4) prefix-tuning underperforms full FT on high-capacity-demanding tasks like abstractive summarization.

## Connections

- [PEFT overview](peft-overview.md) — the additive branch placed in the full taxonomy + the unified-view framing.
- [LoRA & QLoRA](lora-qlora.md) — the reparameterized branch these methods are benchmarked against (latency, low-data).
- [When overlays beat pure inference](when-overlays-vs-pure-inference.md) — when to reach for a trained additive overlay at all.
- [Decomposition & prompt-as-program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) — prefixes as *learned* soft prompts vs hand-written ones.
- [Steering vectors](../03_activation_representation_engineering/steering-vectors.md) — the *training-free* additive-nudge cousin of prefix/adapter steering.
- [Multimodal & tool grounding](../09_grounding_world_models/multimodal-grounding.md) — LLaMA-Adapter's zero-init attention as a route to add vision to a frozen LM.
- [Skill & adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — activating/fusing many task adapters (AdapterFusion) over one base.
- **§16 metaphor:** [myth, literature & magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) — adapters as *small inserted gears* in a fixed machine; the zero gate as *a rune that stays dormant until it has earned the right to act*.
- **§15 prior-art:** [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md) — the local "compiled procedure / skill" pattern mirrors AdapterFusion's composable task modules, but without weight training.

## How to measure it

Prove **near-full-FT quality at tiny param budgets** *and* **expose the latency trade** the additive branch carries:
1. **Quality-vs-params:** fix a frozen base; sweep {adapter size∈[2,8,64,256], prefix len∈[10,200], prompt-tuning, LLaMA-Adapter} against full FT on GLUE/SQuAD (adapters), E2E+XSUM (prefix, to show the generation-vs-summarization split), and ScienceQA (LLaMA-Adapter). Plot params (log) vs metric; replicate Houlsby Fig. 1 (curve within 0.4% of FT) and the prefix E2E +4.1-over-adapter result.
2. **Latency tax:** measure inference latency at batch 1 / seq 128 for {base, full-FT, LoRA-merged, AdapterH, AdapterL, prefix-len-200}; reproduce the +20.7% / +30.3% adapter overhead and quantify the prefix's context-token cost (tokens/request × $/token).
3. **Ablate the zero/identity init:** LLaMA-Adapter with zero-gate vs random-init prompt on ScienceQA — the proof is the **+43%** gap. Report seed variance (adapters' instability) per [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md). Full protocol in [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).

## Sources

- Houlsby, Giurgiu, Jastrzebski, Morrone, de Laroussilhe, Gesmundo, Attariyan, Gelly. *Parameter-Efficient Transfer Learning for NLP.* ICML 2019, arXiv:1902.00751. (On disk: `First_Articles/Parameter-Efficient Transfer Learning for NLP.pdf`.) — bottleneck adapters, near-identity init, GLUE 80.0 vs 80.4 at 3.6% params, SQuAD F1 numbers, majority-class ablation.
- Li & Liang. *Prefix-Tuning: Optimizing Continuous Prompts for Generation.* ACL 2021, arXiv:2101.00190. (On disk: `First_Articles/Optimizing Continuous Prompts for Generation.pdf`.) — 0.1% params / 1000× storage, MLP reparam, real-word init, E2E 69.7 BLEU (+4.1 vs adapter), XSUM 36.05 vs 37.25, prefix-length thresholds, low-data +2.9 BLEU.
- Zhang, Han, Liu, Gao, Zhao, Qiao, Yang, Li, Gao, et al. *LLaMA-Adapter: Efficient Fine-tuning of Large Language Models with Zero-initialized Attention.* ICLR 2024, arXiv:2303.16199. (On disk: `First_Articles/LLAMA-ADAPTER-- EFFICIENT FINE-TUNING OF LARGE LANGUAGE MOD.pdf`.) — 1.2M params, K=10 prompts on last L=30 layers, zero-init gating with tanh, <1hr tuning, 4.7–4.9MB adapter, +43.08% zero-init vs random, multimodal 85.19% ScienceQA.
- He, Zhou, Ma, Berg-Kirkpatrick, Neubig. *Towards a Unified View of Parameter-Efficient Transfer Learning.* ICLR 2022, arXiv:2110.04366. — adapters/prefix/LoRA as `Δh` modifications differing in insertion form/representation/composition; MAM-Adapter.
- Lester, Al-Rfou, Constant. *The Power of Scale for Parameter-Efficient Prompt Tuning.* EMNLP 2021, arXiv:2104.08691. — prompt-tuning (input-only prefix) catching full FT at scale.
- Xu et al. *Parameter-Efficient Fine-Tuning Methods for Pretrained Language Models.* arXiv:2312.12148, 2023. (On disk: `First_Articles/Parameter-Efficient Fine-Tuning Methods for.pdf`.) — survey placement of additive methods, AdapterFusion/AdapterDrop/(IA)³.
