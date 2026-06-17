# The Context Working Set: Register Allocation, Paging, and Eviction for the Prompt

## What it is

This doc treats the **context window as a managed memory hierarchy** and asks the systems-software question: *given a fixed, expensive budget of resident slots, what do you keep, what do you spill/evict, and how do you bring it back?* Two classic compiler/OS subsystems answer exactly this. **Register allocation** decides which of an unbounded set of values live in a tiny set of fast registers versus spilled to the stack — the direct analogy to deciding which facts/chunks occupy the limited context versus the slow RAG tier. **Demand paging** decides which pages are resident in RAM versus evicted to disk, with prefetch, working-set tracking, and page-faults — the direct analogy to retrieval, eviction, and "page the evicted middle back in on a miss." For a frozen local LLM this matters because the window is the binding constraint: attention is quadratic in length, the KV cache is linear-in-length GPU memory, and (per the lost-in-the-middle effect) the *middle* slots are a slow cache even when nominally resident. An explicit **MMU (memory-management unit) wrapped around the model** — page-in filter → packer/orderer → resident working set → evictor → page-fault retrieval — turns the window from a passive buffer into a scheduled resource. The canonical OS-paging↔RAG analogy is *defined once* in [operating-systems](../14_systems_software_lessons/operating-systems.md); this doc specializes it to context slots, eviction policy, and register-style spilling.

## How it works

### The two analogies, made concrete

**Register allocation → context budgeting.** A compiler builds an interference graph and colors it with $k$ registers; values that don't fit are *spilled* to memory and *reloaded* on use, with spill cost weighted by use frequency and loop depth (a value used in a hot loop is kept; a rarely-used one is spilled). The context analog: each retrieved chunk / memory / tool-result is a "value"; the few hundred high-value tokens are "registers" (resident); the rest are "spilled" to the vector store and "reloaded" (re-retrieved) on demand. **Spill cost = re-retrieval latency**, and **use frequency = expected attention mass** — keep the chunk the model will attend to often, spill the one it touches once. This is why importance scoring is a first-class layer, not an afterthought.

**Paging → retrieval + eviction.** The working set is the resident set; a retrieval miss is a page-fault that pages content in; eviction writes cold content out to the summary/RAG tier. The replacement policy is the heart of it, and the KV-cache literature gives several keyed differently:

```
# the context MMU loop (one turn)
resident ← pin(sinks) ∪ recent_window ∪ page_in(retrieve(query, budget))
resident ← pack_for_position(resident)          # head/tail = fast cache (lost-in-middle)
answer   ← frozen_LLM(resident)
on miss (model signals "insufficient"):          # page-fault
    resident ← resident ∪ page_in(retrieve(refined_query))
evict(resident, policy ∈ {sinks+recent, heavy_hitter, snapshot}) → summary/RAG tier
```

### Eviction policies (the real mechanisms)

- **StreamingLLM (attention sinks), ICLR 2024.** Keep the KV of the first ~4 tokens (the "sinks" that soak up excess attention mass) plus a sliding window of recent tokens; discard the middle. This is the OS pattern of **always-pinned kernel pages**: remove the sinks and the system destabilizes (perplexity blows up). It enables stable generation over **4M+ tokens** at up to **22.2× speedup** vs. sliding-window recompute, with bounded (constant) KV memory and **no finetuning**. **Honest limit — this is the important one:** it does *not* extend comprehension. The evicted middle is *gone*, so the model cannot answer questions about it; it is a *streaming / perplexity* fix, not a context extender. That gap is exactly why you bolt a retriever onto the evicted tier.
- **H2O (Heavy-Hitter Oracle), NeurIPS 2023.** A small set of tokens dominate attention ("heavy hitters"); keep a dynamic balance of heavy-hitters + recent tokens, evict the rest — framed as a submodular eviction problem. This is an **LFU/LRU page-replacement policy keyed on attention mass instead of access time.** Retains ~20% of KV with minimal accuracy drop, up to ~29× throughput and ~1.9× lower latency under memory pressure. Limit: importance is estimated *greedily* from past attention, so it can **mis-evict a token that only matters later**.
- **SnapKV / PyramidKV, NeurIPS 2024 / 2024.** SnapKV uses an end-of-prompt "observation window" to *predict* which prompt-KV positions each head will attend to during generation, then snapshots only those clustered positions — **prompt-time** working-set selection (run once after ingestion), giving **3.6× generation speed and 8.2× memory at 16K**, finetuning-free. PyramidKV allocates more KV budget to lower layers and less to higher ones (a pyramid) — **per-tier eviction granularity**, like giving lower-level caches more lines. Limit: tuned for long-prompt/short-answer; multi-turn or long-generation **drifts** away from the predicted working set and degrades (PyramidKV ~62.6 vs. Full 65.0; SnapKV 57.3 in one comparison).
- **MemGPT (LLM-as-OS).** The explicit virtual-memory framing: context window = "main memory," vector/archival DB = "disk," and the LLM calls functions to **page data in/out**, self-edit memory, and handle interrupts across hierarchical tiers. This is the MMU as an *agent-driven* controller rather than a fixed policy.

### Position management — the working set is a non-uniform cache

Even resident slots are not equal: accuracy is **U-shaped** in position (strong at head and tail, weak in the middle — *Lost in the Middle*, TACL 2024). So **context packing/ordering** is a free MMU step: rank by retriever score, then **interleave so the top items sit at the two extrema** and the least-relevant fall in the slow middle (LangChain's `LongContextReorder` implements exactly this). In cache terms, this is **cache-aware data placement** — put hot data in the fast lines. It is nearly free (a sort/interleave) and applies to any frozen model. Limit: it *papers over* the attention bias rather than fixing it; calibration methods (*Found in the Middle*, 2024) attack the bias more directly.

## Cost / quality & when to use

| Mechanism | When | KV / speed win | Recovers evicted content? |
|---|---|---|---|
| StreamingLLM sinks | streaming / very long chat, bounded memory | const KV, up to 22.2× vs recompute | **No** (needs paired retriever) |
| H2O heavy-hitters | decode-time memory pressure, long generation | ~20% KV, ~29× throughput | No (importance-scored only) |
| SnapKV / PyramidKV | long-prompt / short-answer (RAG QA, summarization) | 8.2× memory, 3.6× speed @16K | Prompt-time snapshot; drifts on multi-turn |
| Doc reordering | any multi-chunk RAG (>~10 passages) | ~free | n/a (placement, not eviction) |
| MemGPT paging | multi-session agents exceeding the window | unbounded apparent memory | Yes (archival page-in) |
| Self-Route gate | per-query cheap-vs-expensive decision | saves big-model tokens on easy queries | n/a (routing) |

**The binding constraint on local hardware** is the control loop's reliability. **Self-Route** (RAG-or-Long-Context study, EMNLP 2024) routes each query to cheap-retrieve-and-compress vs. expensive-full-page-in via the model's *own self-reflection*, recovering most long-context quality at a fraction of cost — but small local models often **lack a usable long context *and* have weak self-reflection**, so the router itself is unreliable; validate the gate before trusting it. The same caveat hits **MemGPT**: function-calling reliability on small models is the weak point, and a bad eviction decision loses information *irrecoverably*. The honest meta-lesson: eviction policies are near-lossless *in their tuned regime* and silently destructive *outside it* — heavy-hitter and snapshot scoring are greedy estimates that mis-evict late-relevant tokens, and hard eviction (vs. a recursive-summary tier) trades recoverability for memory.

## How it augments a FROZEN local LLM

This is squarely the **L2 context-assembly** band, reaching into **L0/L1** (KV-cache memory is below the decoding controller) and up to **L7** (the Self-Route scheduler is routing). The extra layer is the **context MMU**: it reads the query + retrieval store + prior turns and writes the *resident KV / prompt* the frozen model sees, owning a fixed token budget the way an OS owns physical RAM. It needs no weight change — sinks, heavy-hitter scoring, SnapKV snapshots, and reordering are all *runtime KV/prompt manipulations* on a frozen model. Its inputs are importance signals: self-information (from [prompt-compression](prompt-compression.md)), attention mass (H2O/SnapKV), retriever score (RAG), and recency. Its key composition risk is **double-counting with text compression** — both prune attention signal, so an aggressive text compressor *plus* an aggressive heavy-hitter evictor can remove the same load-bearing token twice (a flagged open question). The clean stack: page-in (retrieve) → compress (text/KV) → pack (position) → resident working set → evict (sinks/heavy-hitter + summary tier) → page-fault retrieval, with a Self-Route gate on top deciding cheap vs. expensive per query.

## Connections

- [operating-systems](../14_systems_software_lessons/operating-systems.md) — **§16 metaphor (canonical home):** paging↔RAG, working set, prefetch, eviction, OOM↔context-eviction are defined there; this doc specializes them to context slots.
- [compilers](../14_systems_software_lessons/compilers.md) — **register allocation ↔ context budgeting** (spill/reload = evict/re-retrieve); the §14 doc owns the regalloc mapping.
- [prompt-compression](prompt-compression.md) — text compression is the "zswap" compressed tier; self-information is the importance prior for eviction. **Double-counting caveat lives at this seam.**
- [context-reducer-lab-lessons](context-reducer-lab-lessons.md) — the Keep/Compact/Digest/Artifact/Omit ladder *is* an eviction-tier policy; the Artifact rung = page-out-to-handle.
- [rag-as-virtual-memory](../04_retrieval_augmentation/rag-as-virtual-memory.md) and [semantic-and-response-caching](../04_retrieval_augmentation/semantic-and-response-caching.md) — page-in = retrieval; the summary/archival tier is the "disk."
- [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — StreamingLLM/H2O/SnapKV are the KV-layer mechanisms this MMU *schedules*.
- [long-context-retrieval-and-recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md) and [training-free-extension](../06b_long_context_without_retraining/training-free-extension.md) — lost-in-the-middle, attention sinks, and chunk-and-route vs. native long-context.
- [long-term-memory-architectures](../05_memory_and_continual/long-term-memory-architectures.md) — MemGPT is the hierarchical-memory substrate this MMU manages.
- [model-routing](../11_routing_cascades_ensembles/model-routing.md) and [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) — Self-Route is the OS scheduler choosing cheap (compressed/retrieved) vs. expensive (full page-in) per request.
- [quantization and formats](../06_decoding_and_speed/quantization-and-formats.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [context reducer lab](../15_prior_art_local_repos/context-reducer-lab.md)
## How to measure it

The decisive benchmark is **needle-in-a-haystack + LongBench under a fixed token budget**, varying only the eviction/packing policy. Prove the eviction claim by measuring **task accuracy vs. resident-KV fraction**: H2O/SnapKV should hold accuracy near-flat down to ~20% KV *in the long-prompt/short-answer regime* and visibly degrade outside it (run a **multi-turn / long-generation** slice to expose the working-set *drift* failure SnapKV's authors flag). Prove the position claim with a paired A/B over multi-chunk RAG: same chunks, reordered vs. retriever-order, measured by answer EM as a function of the gold chunk's position (the U-curve). Prove the *recoverability* of eviction with a question whose answer lives in the **evicted middle**: StreamingLLM alone must fail it, StreamingLLM + retriever must recover it — that pair is the cleanest demonstration that eviction is a streaming fix, not a comprehension extender. For the control loop, measure **router accuracy** (Self-Route's cheap-vs-expensive decision) and **function-call success rate** (MemGPT paging) *on the actual small local model*, since that — not the policy — is usually the binding constraint. See [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md) for the tokens/$/latency accounting and Pareto-front methodology.

## Sources

- *Efficient Streaming Language Models with Attention Sinks* (StreamingLLM), Xiao et al., ICLR 2024 — arXiv:2309.17453; repo `mit-han-lab/streaming-llm`. **Honest limit:** evicted middle is unrecoverable; perplexity/streaming fix, not comprehension extension.
- *H2O: Heavy-Hitter Oracle for Efficient Generative Inference of LLMs*, Zhang et al., NeurIPS 2023 — arXiv:2306.14048. **Caveat:** greedy attention-mass importance can mis-evict late-relevant tokens.
- *SnapKV: LLM Knows What You Are Looking For Before Generation*, Li et al., NeurIPS 2024 — arXiv:2404.14469. **Caveat:** tuned for long-prompt/short-output; multi-turn drift.
- *PyramidKV: Dynamic KV Cache Compression based on Pyramidal Information Funneling*, 2024 — arXiv:2406.02069. (Layer-wise budget; ~62.6 vs Full 65.0 in one comparison.)
- *MemGPT: Towards LLMs as Operating Systems*, Packer et al., 2023 — arXiv:2310.08560. **Caveat:** function-calling reliability on small local models is the weak point; bad eviction loses info irrecoverably.
- *Lost in the Middle: How Language Models Use Long Contexts*, Liu et al., TACL 2024 — arXiv:2307.03172; LangChain `LongContextReorder`. *Found in the Middle* (calibration), 2024 — arXiv:2406.16008.
- *Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach* (Self-Route), Li et al., EMNLP 2024 — arXiv:2407.16833. **Caveat on local hardware:** small models lack usable long context *and* weak self-reflection → router itself unreliable.
- Register allocation / demand paging: standard compiler & OS theory (graph-coloring spill cost; working-set model, LRU/LFU) — see [compilers](../14_systems_software_lessons/compilers.md) and [operating-systems](../14_systems_software_lessons/operating-systems.md).
