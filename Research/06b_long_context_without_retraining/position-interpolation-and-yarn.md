# Position Interpolation, NTK-aware Scaling, and YaRN

## What it is

Most open local LLMs (LLaMA, Llama-2/3, Mistral, Qwen) encode token position with **Rotary Position Embeddings (RoPE)** (Su et al., *RoFormer*, 2104.09864). RoPE rotates each query/key pair by an angle proportional to its absolute position, so the dot product between positions *m* and *n* depends only on their **relative** distance *m−n* — an elegant property that, in principle, should let a model extrapolate to distances it never saw. In practice it does the opposite: a model trained with a 4k context produces **catastrophic, off-distribution attention logits** the instant you feed it position 4097, and perplexity explodes (Chen et al. report perplexity jumping from ~7 to >1000 past the training length, 2306.15595). The model has simply never seen those high-frequency rotation phases.

**Position Interpolation (PI), NTK-aware scaling, and YaRN are the family of RoPE-rescaling tricks that move a frozen (or barely-touched) model to a longer context by *re-mapping the position indices* rather than retraining from scratch.** The insight is that you do not need new positions — you need the *old* positions, densely re-used. This is the single most important "extend the window" lever for a local model, because the cheapest variants are **pure inference-time edits to the rotation frequencies** (zero training), and even the strongest variant (YaRN) needs only a *tiny* fine-tune — making it a clean PEFT-style boundary case under this corpus's "no base-weight retraining" rule.

## How it works

RoPE assigns dimension-pair *i* a wavelength via the base frequency θ_i = base^(−2i/d) (base = 10000 by default). The rotation angle at position *m* is *m·θ_i*. Three strategies rescale this:

**1. Position Interpolation (PI; Chen et al., Meta, 2306.15595; also kaiokendev's "linear scaling" concurrently).** To go from trained length *L* to target *L′*, divide every position by the scale factor *s = L′/L* before applying RoPE: feed *m/s* instead of *m*. This **compresses** all positions back into the trained range [0, *L*), so every rotation phase the model sees is one it was trained on — interpolating *between* known integer positions rather than extrapolating beyond them. Pseudocode:

```
s = target_len / train_len            # e.g. 8192/2048 = 4
def rope_pi(x, pos):  return rope(x, pos / s)   # the ONLY change
```

PI works with **zero training** but degrades short-context quality (everything is squashed); Chen et al. recover full quality with **1000 fine-tuning steps** — small, but a weight touch. Crucially, PI scales *all* frequencies uniformly, which over-compresses the **high-frequency** dimensions that encode local/positional detail.

**2. NTK-aware scaling ("NTK-by-parts", bloc97 on reddit/LocalLLaMA, 2023).** From a Neural-Tangent-Kernel view, uniformly stretching all frequencies destroys the high-frequency information the network is most sensitive to. NTK-aware instead **changes the base** (base → base·s^(d/(d−2))), which **stretches low frequencies a lot and high frequencies almost not at all** — a non-linear interpolation that preserves local resolution. Its headline property: it extends context **with no fine-tuning at all** (a pure config change), at the cost of some perplexity drift at the extreme tail.

**3. Dynamic-NTK.** A refinement that picks the scale *s* **per sequence at inference time** from the *actual* current length, so short sequences are untouched (s=1, no degradation) and the stretch grows only as the sequence does. This removes PI's short-context tax entirely and is the default in many `transformers` configs (`rope_scaling={"type":"dynamic"}`). Still zero training.

**4. YaRN (Yet another RoPE extensioN; Peng et al., 2309.00071).** YaRN is the synthesis and current sweet spot. It combines: (a) **NTK-by-parts** interpolation (a ramp that interpolates low-frequency dims, leaves high-frequency dims as-is, and blends a middle band); and (b) a **temperature/attention-scaling** correction — multiply attention logits by a length-dependent factor `t = 0.1·ln(s)+1` to counter the entropy increase that longer contexts cause in the softmax. YaRN reaches a target length with **~10× fewer tokens and ~2.5× fewer training steps** than PI-style fine-tuning, and a **400-step** continued-pretraining pass extends Llama-2 7B/13B to **64k–128k** with strong perplexity. YaRN can also be applied **training-free** (just the frequency + temperature transform), where it already beats training-free PI; the short fine-tune simply closes the remaining gap.

## Cost / quality & when to use

| Method | Training? | Inference cost | Quality at target len |
|---|---|---|---|
| Naive RoPE extrapolation | none | none | **Broken** — PPL → 1000s past *L* |
| PI (linear) | best with ~1k steps | none extra | Good; mild short-ctx loss |
| NTK-aware (fixed) | **none** | none | Decent; tail PPL drift |
| Dynamic-NTK | **none** | tiny (recompute θ per len) | Good; **no short-ctx tax** |
| **YaRN** | **~400 steps (tiny) or none** | one temperature scalar | **Best**; 64k–128k strong |

**Latency/throughput**: all of these are essentially **free at inference** — they change only the rotation angles (and, for YaRN, a single softmax-temperature multiply). The real cost of a longer window is the **quadratic attention + linear KV-cache growth** of actually using it, which lives in §06 (KV cache, PagedAttention) and §06b's [training-free-extension](training-free-extension.md), not in the rescaling itself.

**The honest caveat — extension ≠ usable recall.** Rescaling makes the model *accept* 32k–128k tokens without perplexity blow-up, but perplexity is a weak proxy. Models extended this way still suffer **"lost in the middle"** (Liu et al., 2307.03172) and degrade on **needle-in-a-haystack** and **RULER** (Hsieh et al., 2404.06654) far below their nominal window — RULER repeatedly shows "32k-claimed" models with an *effective* length of 4k–16k. **Use rescaling to unlock the window; verify the real working length with a recall benchmark before trusting it** ([long-context-retrieval-and-recall](long-context-retrieval-and-recall.md)).

**When to use which:** need a longer window *today*, no training pipeline → **dynamic-NTK** (config flag, zero cost, no short-ctx regression). Need the **best** long-context quality and can afford a few hundred GPU-hours of continued pretraining → **YaRN** (the de-facto standard; Mistral-7B-Instruct-v0.2's 32k, many Qwen/Yi long variants use YaRN-style scaling). Want to understand the floor → PI is the baseline everything is measured against.

## How it augments a FROZEN local LLM

These methods sit at **L2 (context assembly)** in the stack — specifically the *long-context* sub-lever — and reach **down to L0/L1** because they modify the serving runtime's RoPE computation. The "extra layer" is concretely a **position-index remapper** wedged between tokenization and the attention kernels: it **reads** the current sequence length and the per-dimension base frequencies, and **writes** rescaled rotation angles (and, for YaRN, an attention-temperature scalar) into the forward pass. No attention weights, MLP weights, or embeddings change.

This is the **frozen-friendly** end of long-context: **dynamic-NTK and training-free YaRN keep the model strictly frozen** (they are runtime config, exactly like swapping a sampler). **PI-with-fine-tune and YaRN-with-fine-tune cross into PEFT territory** — they touch weights, but only via a short continued-pretraining pass (hundreds of steps, often LoRA-able). Per the brief this is an **explicitly-flagged boundary case**: the tiny adapt step is justified when training-free scaling leaves too large a recall gap at your target length, and you have the compute; otherwise stay training-free. It composes directly with [training-free-extension](training-free-extension.md) (you can run Self-Extend *on top of* an NTK-rescaled base), with §06's KV-cache/StreamingLLM work (which makes the now-longer window affordable), and with the [rag-as-virtual-memory](../04_retrieval_augmentation/rag-as-virtual-memory.md) alternative (retrieve-then-read instead of natively widening).

## Connections

- [training-free-extension](training-free-extension.md) — Self-Extend / LM-Infinite / attention-sinks extend context with **zero** weight touch; dynamic-NTK is the rescaling member of that same training-free toolkit and they stack.
- [long-context-retrieval-and-recall](long-context-retrieval-and-recall.md) — the recall benchmarks (lost-in-the-middle, NIAH, RULER) that reveal the gap between a rescaled *nominal* window and the *effective* one.
- [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) and [serving-and-throughput](../06_decoding_and_speed/serving-and-throughput.md) — the quadratic-attention / KV-growth cost of *using* the widened window; PagedAttention makes it fit.
- [peft-overview](../02_parameter_efficient_overlays/peft-overview.md) and [lora-qlora](../02_parameter_efficient_overlays/lora-qlora.md) — YaRN's optional short fine-tune is a PEFT-style boundary touch; LoRA can carry the continued-pretraining delta.
- [rag-as-virtual-memory](../04_retrieval_augmentation/rag-as-virtual-memory.md) — retrieval as the *alternative* to natively widening the window (working-set paging vs. a bigger address space).
- **§16 metaphor:** [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — RoPE rescaling is a **change of coordinates / units** on the position axis (NTK "wavelength" framing); compressing indices to a trained range is interpolation in a fixed basis. See also the OS analogy in [operating-systems](../14_systems_software_lessons/operating-systems.md): extending the window is like widening the **virtual address space** while physical attention cost still grows.
- **§15 prior-art:** none directly (the local repos wrap APIs/cloud models and do not re-implement RoPE kernels); the frozen-extension idea pairs with their context-management layers in [context-reducer-lab](../15_prior_art_local_repos/context-reducer-lab.md).

## How to measure it

The central claim — *"rescaling extends the usable window without retraining"* — is measured on two axes, because perplexity alone over-claims:

1. **Perplexity vs. position** on a long-document corpus (PG-19, GovReport, or proof-pile), sliding the evaluation window out to the target length. Pass criterion: PPL stays flat (no blow-up) out to *L′*, vs. the naive-extrapolation baseline that diverges past *L*. This proves "accepts the window."
2. **Effective-length recall**, the load-bearing test: **RULER** (Hsieh et al., 2404.06654) across its 13 synthetic tasks (multi-key NIAH, variable tracking, aggregation) **and** the **needle-in-a-haystack** sweep at 8k/16k/32k/64k/128k. Report the largest length at which accuracy stays ≥ a threshold (RULER uses 85%). The decisive comparison is **dynamic-NTK vs. PI vs. YaRN vs. a continued-pretrained baseline at the *same* target length** — YaRN should dominate training-free PI on RULER, and the gap to a fully-trained model quantifies what the "tiny adapt step" buys. See [benchmarks-and-tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md) (LongBench/RULER) and [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) for the paired-ablation protocol.

## Sources

- Su et al., **RoFormer: Enhanced Transformer with Rotary Position Embedding**, arXiv:2104.09864 — the RoPE formulation being rescaled.
- Chen, Wong, Chen, Tian (Meta), **Extending Context Window of Large Language Models via Position Interpolation**, arXiv:2306.15595 — PI; the PPL-blowup result and the 1000-step recovery fine-tune.
- bloc97, **NTK-Aware Scaled RoPE** (r/LocalLLaMA, 2023) and the **Dynamic-NTK** follow-up — training-free base-rescaling; community origin, later folded into HF `transformers` (`rope_scaling`).
- Peng, Quesnelle, Fan, Shippole, **YaRN: Efficient Context Window Extension of Large Language Models**, arXiv:2309.00071 — NTK-by-parts + attention temperature; 64k–128k Llama-2 with ~400 steps / 10× fewer tokens. *Caveat:* the headline efficiency numbers include a short continued-pretraining pass — the fully training-free variant is strong but not equal.
- Liu et al., **Lost in the Middle: How Language Models Use Long Contexts**, arXiv:2307.03172 — *caveat source*: extended windows still under-use mid-context content.
- Hsieh et al., **RULER: What's the Real Context Size of Your Long-Context Language Models?**, arXiv:2404.06654 — *caveat source*: nominal ≫ effective length; the recall benchmark that adjudicates the central claim.
