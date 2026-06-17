# Training-Free Context Extension

## What it is

The methods in [position-interpolation-and-yarn](position-interpolation-and-yarn.md) rescale RoPE and — at their best (YaRN) — lean on a short fine-tune. **Training-free context extension is the strictly-frozen corner of long-context: change *how attention is computed at inference*, touch zero weights, and never run a single gradient step.** These techniques are the purest expression of this corpus's thesis — *intelligence (here, a wider effective window) added as an outer wrapper around a fixed inference engine.* They fall into two complementary jobs:

1. **Make the model keep producing coherent text past its trained length forever** (unbounded streaming) — without claiming to *remember* the far past: **StreamingLLM / attention sinks** and **LM-Infinite**.
2. **Let the model actually attend to and use a moderately-longer-than-trained context** (real recall extension, no training) — **Self-Extend (grouped attention)** and **dynamic-NTK**.

The distinction matters and is routinely conflated: sink-based methods give you *infinite fluency on a finite working set*; Self-Extend/NTK give you a *genuinely larger window* up to a point. A serious system uses both, for different reasons.

## How it works

**Attention sinks / StreamingLLM (Xiao et al., 2309.17453).** The discovery: autoregressive transformers dump a large, content-independent chunk of attention onto the **first few tokens** — they act as an "attention sink," a place for the softmax to put probability mass when no other token is a good match. Naïvely sliding a window (evict the oldest tokens to bound the KV cache) **also evicts the sink**, and the moment those initial tokens leave the cache, perplexity explodes. StreamingLLM's fix is one line of bookkeeping: **always keep the first *k* tokens (k≈4) in the KV cache** as permanent sinks, plus a sliding recent window of the last *N* tokens. With sinks pinned, a 4k-trained model streams **millions of tokens** with stable perplexity and ~constant memory.

```
keep = KV[:4]                 # the attention sinks (never evicted)
window = KV[-N:]              # recent context
attend over concat(keep, window)   # evict everything in between
```

**The crucial honesty:** StreamingLLM does **not** extend the model's *memory* — the dropped middle is *gone*. It buys **unbounded, fluent generation on a constant working set**, not recall of arbitrary earlier content. It is a streaming/efficiency mechanism (it lives mostly in §06's KV-cache story), included here because it is universally mistaken for context extension.

**LM-Infinite (Han et al., 2308.16137).** Independently and concurrently, the same core idea with a cleaner geometric framing: a **Λ-shaped (lambda) attention mask** — keep a small **global** block at the start plus a **local** band near the current token — combined with a **distance ceiling** on the relative position (clamp the effective position offset so RoPE never sees an angle outside its trained range). This lets a frozen LLaMA generalize to **>32k tokens with no fine-tuning**, recovering the perplexity that naive extrapolation loses, and gives a modest throughput win by skipping the masked-out attention.

**Self-Extend (Jin et al., 2401.01325).** The strongest *training-free real-recall* method. Its trick: a model breaks at long range because **unseen large relative positions** produce out-of-distribution rotation angles. Self-Extend uses **grouped (floor-division) attention** for distant tokens — map a far-away relative position *p* to *⌊p/G⌋* (a group size G), so a 20k-distant token is assigned a relative position the model *was* trained on — while keeping **exact, ungrouped** positions inside a **neighbor window** *w* so local detail is preserved. Two integer knobs (G, w), **no training, no new parameters**:

```
def relpos(i, j, w, G):
    d = i - j
    if d < w:  return d            # near tokens: exact position
    else:      return w + (d-w)//G  # far tokens: grouped/coarsened
```

Self-Extend roughly **doubles-to-quadruples** the usable window (e.g. Llama-2 4k → 16k, Mistral 7B to 16k–25k) with strong needle-in-haystack and LongBench numbers, and on some tasks **matches fine-tuned long-context models** — all at inference time. It is the headline result of this doc: a frozen model genuinely *reading* 4× its training length, purely by re-indexing positions.

**Dynamic-NTK** (covered in detail in [position-interpolation-and-yarn](position-interpolation-and-yarn.md)) belongs here too as the training-free *rescaling* member: it stretches RoPE base frequencies per-sequence, untouched at short lengths. Self-Extend and dynamic-NTK are **composable** — group the far field *and* NTK-stretch the frequencies.

## Cost / quality & when to use

| Method | Touches weights? | Extends *recall*? | Unbounded stream? | Extra cost |
|---|---|---|---|---|
| StreamingLLM (sinks) | No | **No** (drops middle) | **Yes** (∞ tokens, const mem) | trivial (pin 4 tokens) |
| LM-Infinite (Λ-mask) | No | Partial (local+global) | Yes (>32k) | cheaper (sparse mask) |
| **Self-Extend** | **No** | **Yes** (2–4×) | No (bounded by G·w) | one floor-div per pair |
| Dynamic-NTK | No | Yes (modest) | No | recompute θ per len |

**Numbers worth quoting:** StreamingLLM streams **4M+ tokens** at stable PPL on a 4k model (2309.17453); LM-Infinite holds quality past **32k** with zero training (2308.16137); Self-Extend lifts Llama-2-7B from a 4k window to **16k** and reports needle-retrieval and LongBench scores competitive with *trained* extensions (2401.01325).

**Where they fail (mandatory caveats):**
- **Sinks ≠ memory.** StreamingLLM/LM-Infinite *forget the middle by construction* — never use them for long-document QA where a fact lives 40k tokens back. That is exactly the [long-context-retrieval-and-recall](long-context-retrieval-and-recall.md) failure mode, and the cue to switch to RAG.
- **Self-Extend's grouping is lossy.** Coarsening far positions blurs *ordering* among distant tokens; it degrades on tasks needing precise long-range *positional* reasoning (e.g. "the 3rd of seven items 30k tokens ago"), and the G/w knobs need per-model, per-length tuning. Push G too high and quality collapses.
- **All training-free extension still bends to "lost in the middle."** Extending the window does not make the model *use* the window uniformly (Liu et al., 2307.03172).
- **It is not free at high batch / long window:** the underlying attention is still quadratic; sink/Λ masking helps, but the KV and compute story (§06) is what actually pays for using the window.

**When to use:** unbounded chat / log-tailing / streaming agent that only needs *recent* coherence → **StreamingLLM sinks** (or LM-Infinite). Need a frozen model to *read* a 16k–32k doc *right now* with no training and decent recall → **Self-Extend** (+ dynamic-NTK). Need true 64k–128k with the best recall and you can afford a short fine-tune → cross over to **YaRN** (boundary case, [position-interpolation-and-yarn](position-interpolation-and-yarn.md)). Need *arbitrary* recall over *arbitrary* length → stop extending the window and **retrieve** ([advanced-rag](../04_retrieval_augmentation/advanced-rag.md)).

## How it augments a FROZEN local LLM

These sit at **L2 (context assembly)**, reaching into **L1/L0** because they rewrite the **attention mask and the position-index map** inside the forward pass. The "extra layer" is a **position-and-mask rewriter**: it **reads** each query/key pair's positions and the running sequence length, and **writes** (a) which KV entries are visible (sink + window mask) and (b) the *effective* relative position fed to RoPE (grouped or distance-clamped). Embeddings, attention projections, and MLPs are byte-for-byte unchanged — this is the **strictest frozen-model technique in the long-context family**, with *no* boundary asterisk (unlike YaRN-with-fine-tune).

It is the down-stack partner of [position-interpolation-and-yarn](position-interpolation-and-yarn.md) (rescale *and* regroup), the up-stack partner of §06's [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) (StreamingLLM *is* a KV-eviction policy), and the alternative to L2-retrieval [rag-foundations](../04_retrieval_augmentation/rag-foundations.md): widen the native window vs. page facts in on demand. The control loop (§17) should treat "native long-ctx vs. chunk-and-retrieve" as a **routing decision** keyed on whether the task needs *recall of specific facts* (→ RAG) or *coherence over recent state* (→ sinks/Self-Extend).

## Connections

- [position-interpolation-and-yarn](position-interpolation-and-yarn.md) — the RoPE-rescaling sibling; dynamic-NTK is shared, and Self-Extend stacks on top of an NTK-scaled base. YaRN is the fine-tuned escalation when training-free recall is insufficient.
- [long-context-retrieval-and-recall](long-context-retrieval-and-recall.md) — quantifies the "sinks forget the middle" and "lost in the middle" failures that bound these methods, and defines when to switch to retrieval.
- [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — StreamingLLM/H2O are KV-eviction policies; this doc and §06 describe the same mechanism from the recall vs. throughput angles respectively.
- [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) and [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) — retrieval is the alternative to natively widening the window; the routing choice between them.
- [working-set-and-eviction](../12_context_management/working-set-and-eviction.md) — sink+window is a context working-set/eviction policy; same paging logic at the prompt level.
- **§16 metaphor:** [operating-systems](../14_systems_software_lessons/operating-systems.md) — StreamingLLM is a **fixed-size working set with a pinned page** (the sink) and LRU-style eviction of the middle; Self-Extend is **address aliasing** (coarsening far addresses onto a trained range). See [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) for the change-of-coordinates framing of position remapping.
- **§15 prior-art:** none re-implement these kernels; pairs with the context-management layer of [context-reducer-lab](../15_prior_art_local_repos/context-reducer-lab.md).

## How to measure it

The central claim splits cleanly by method, so the measurement must too — conflating them is the classic mistake:

1. **For sinks (StreamingLLM/LM-Infinite) — fluency, not recall.** Stream **≫ training length** (e.g. 1M+ tokens) on PG-19/concatenated text and plot **perplexity vs. position**: pass = flat PPL out to arbitrary length, vs. the sliding-window-without-sink baseline that diverges the instant the sinks are evicted. **Do NOT** score these on NIAH for the dropped middle — failing that is *expected*, and reporting it would mis-measure the technique.
2. **For Self-Extend / dynamic-NTK — real recall.** Run **needle-in-a-haystack** at 8k/16k/32k and **RULER** (2404.06654) / **LongBench** (Bai et al., 2308.14508), reporting the largest length holding accuracy above threshold. The decisive comparison: **Self-Extend (training-free) vs. a fine-tuned long-context model of the same base at the same target length** — Self-Extend matching or approaching the fine-tuned model is the headline result; the residual gap quantifies what a fine-tune (YaRN) would buy. Ablate **G and w** to show the lossy-grouping trade-off.

See [benchmarks-and-tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md) for the dataset set and [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) for the paired protocol (fix the query set, vary only the extension method).

## Sources

- Xiao, Tian, Chen, Han, Lewis, **Efficient Streaming Language Models with Attention Sinks (StreamingLLM)**, arXiv:2309.17453 — attention-sink discovery; 4M-token stable streaming. *Caveat carried:* extends *generation length*, not *memory* — the middle is evicted.
- Han, Wang, Xu, Lee, Mao, **LM-Infinite: Simple On-the-Fly Length Generalization for LLMs**, arXiv:2308.16137 — Λ-shaped mask + distance ceiling; >32k with zero fine-tuning. *Caveat:* local+global only, not full mid-range recall.
- Jin, Han, Yang, Jiang, Liu, Chang, Chen, Hu, **LLM Maybe LongLM: Self-Extend LLM Context Window Without Tuning**, arXiv:2401.01325 — grouped (floor-div) attention; 2–4× window, training-free. *Caveat:* grouping is lossy for precise long-range ordering; G/w need tuning.
- Liu, Lin, Hewitt, Paranjape, Bevilacqua, Petroni, Liang, **Lost in the Middle: How Language Models Use Long Contexts**, arXiv:2307.03172 — *caveat source*: a wider window is not uniformly used.
- Hsieh et al., **RULER: What's the Real Context Size of Your Long-Context Language Models?**, arXiv:2404.06654 — effective-length measurement for the recall claim.
- Bai et al., **LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding**, arXiv:2308.14508 — task suite for the recall measurement.
- bloc97, **Dynamic-NTK scaled RoPE** (r/LocalLLaMA, 2023) — the training-free rescaling member, detailed in [position-interpolation-and-yarn](position-interpolation-and-yarn.md).
