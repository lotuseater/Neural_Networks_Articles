# RAG as Virtual Memory: Working Set, Prefetch, Eviction

## What it is

This doc is a **lens, not a new mechanism**: it reads the entire [RAG](rag-foundations.md) stack through the operating-system's **virtual-memory / demand-paging** model, because that 50-year-old systems pattern is an unusually exact match and it *donates concrete design moves* RAG practitioners otherwise reinvent ad hoc. The mapping is stated here applied to retrieval; the OS machinery itself (page tables, the page-fault handler, replacement policies, the working-set model, OOM) is **defined once** in [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md) — this doc links back rather than re-deriving it. The thesis it serves: a frozen LLM has a tiny, fast, fixed "physical memory" (its weights + its bounded context window) and an effectively unbounded "backing store" (the corpus on disk). Just as virtual memory lets a program *address* far more memory than physically exists by paging blocks in on demand, RAG lets a frozen model *reason over* far more knowledge than fits in weights or context by paging the right passages in on demand. Once you accept the analogy, the OS's hard-won policies — prefetching, replacement, thrashing avoidance, locality — become a ready-made design checklist for retrieval.

## How it works — the mapping

| OS / virtual-memory concept | RAG mechanism (the concrete LLM-augmentation move) |
|---|---|
| **Physical RAM** (scarce, fast) | The **context window** — bounded tokens the model can attend to *now* |
| **CPU registers / L1 cache** (smallest, fastest, fixed) | The **parametric weights** — instant recall, can't grow, goes stale |
| **Disk / backing store** (vast, slow) | The **external vector + graph + lexical store** of documents |
| **Virtual address space** (huge, mostly not resident) | The **whole corpus** the model can *refer to* but not hold at once |
| **A page** (fixed transfer unit) | A **chunk** (the retrieval/transfer unit; chunk size = page size tuning) |
| **Page-fault handler** (fetches a missing page) | The **retriever** — on a query "miss," it fetches the needed chunk into context |
| **Page-replacement policy** (LRU/clock — what to evict) | The **reranker + token budget** — which chunks stay resident in the prompt |
| **Prefetching / readahead** (fetch before the fault) | **HyDE, query rewriting, speculative retrieval** — fetch likely-needed context early |
| **Locality of reference** (spatial/temporal) | **Late chunking / parent-doc expansion** (spatial) + **session/[memory](../05_memory_and_continual/long-term-memory-architectures.md) reuse** (temporal) |
| **Working set** (pages actively needed) | The **minimal top-k set** that actually answers the query |
| **Thrashing** (constant faulting, no progress) | **Retrieval thrashing** — re-retrieving every step (IRCoT), churning context, paying calls without progress |
| **OOM killer** (reclaim under pressure) | **Context eviction** — drop/compress the least-relevant chunks when the window fills ([§12](../12_context_management/working-set-and-eviction.md)) |
| **TLB** (fast-but-approximate address cache) | **Cheap ANN lookup** — fast, imprecise; the **cross-encoder** is the precise slow walk that confirms before commit |
| **mmap / dynamic linking** | **Retrieval = dynamic linking of knowledge symbols** at run time vs. recompiling (retraining) to add a fact |

## What it donates — the reusable design moves

The analogy is worth its tokens only because it *changes what you build*. Four concrete donations:

1. **Working-set sizing over "stuff the window."** The working-set model says: keep resident exactly the pages in active use, no more. Translated: retrieve and inject the *minimal* relevant top-k, not the maximal context. This is not just a cost argument — it is an *accuracy* argument, because **lost-in-the-middle** (Liu et al. 2023) means a bloated context actively *hides* the answer the way an over-committed RAM thrashes. Curated top-k beats brute-force 100k-token stuffing on small local models on *both* axes — a rare win-win for consumer hardware.

2. **A replacement policy for context.** When the window fills (long conversations, multi-hop accumulation), you need an explicit *eviction* policy, exactly like LRU/clock. RAG's reranker is the admission half; the eviction half (drop the stalest/least-relevant resident chunk, or *compress* it via summarization) is the [§12 working-set-and-eviction](../12_context_management/working-set-and-eviction.md) layer. Without it, you OOM the context and the model silently drops the *beginning* of the prompt.

3. **Prefetch heuristics from uncertainty.** Demand paging is reactive (fault, then fetch); good OSes add *readahead*. RAG's prefetch is **HyDE** (draft the answer-shaped doc to fetch better) and **query rewriting/decomposition** (fetch sub-question pages before you need them). The discipline the OS teaches: prefetch is only a win if your *prediction* is good — a wrong readahead wastes bandwidth, exactly as a hallucinated HyDE draft wastes a retrieval. Hence gate prefetch on a cheap signal (low first-pass scores), never always-on.

4. **Thrash detection as a stop condition.** The single most useful donation for *agentic* RAG: the OS treats constant faulting with no forward progress as a pathology to *detect and stop*, not a normal mode. IRCoT/FLARE loops that keep re-retrieving without the answer converging are **thrashing** — the control loop should cap hops, detect score/answer non-convergence, and *abstain or escalate* rather than burn calls. This is the page-fault analogue of the project's `{answer | escalate | abstain}` decision.

The donation feeds the **L2 context-assembly layer** of the [§17 architecture](../17_synthesis_architecture/proposed-architecture.md), and its eviction/thrash halves feed the **L7 control loop**.

## Where it cashes out — and where the analogy breaks

It cashes out in [rag-foundations.md](rag-foundations.md) (working-set top-k, TLB↔rerank), [advanced-rag.md](advanced-rag.md) (HyDE/rewrite as prefetch; RAPTOR/GraphRAG as higher cache tiers), [semantic-and-response-caching.md](semantic-and-response-caching.md) (the *page cache for answers*), and [§12 context management](../12_context_management/working-set-and-eviction.md) (eviction/compression). On the generation side, **KV-cache eviction** (StreamingLLM, [§06](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)) is the *dual* paging problem inside the model.

**Honest limits (mandatory).** The analogy is structural, not literal, and over-trusting it misleads:
- **Pages are addressable; chunks are *guessed*.** A page fault fetches the *exactly correct* page by address; retrieval fetches the *probably* relevant chunk by similarity. There is no ground-truth address — retrieval can fetch the wrong "page" and the model has no fault to signal it. This is the garbage-in failure RAG owns and paging does not.
- **No write-back / dirty pages.** Classic VM is read-write with coherent write-back; RAG retrieval is read-mostly. Writing *new* knowledge back to the store is a separate [memory](../05_memory_and_continual/consolidation-and-decay.md) concern, not page-out.
- **Cost asymmetry differs.** A page fault is ~µs–ms and uniform; a "fault" that triggers HyDE or GraphRAG is a *whole LLM generation* (100s of ms, dollars) and wildly non-uniform. So RAG's prefetch/eviction economics are far more sensitive than the OS's — you cannot prefetch as freely.
- **Locality is weaker.** Programs have strong spatial/temporal locality VM exploits; queries over a knowledge base have *much* weaker locality, so LRU-style policies and readahead pay off less reliably than in an OS.

## Connections

- [rag-foundations.md](rag-foundations.md) — the pipeline this lens reframes (working-set top-k, TLB↔rerank).
- [advanced-rag.md](advanced-rag.md) — HyDE/rewrite = prefetch; RAPTOR/GraphRAG = higher cache tiers; IRCoT thrashing.
- [semantic-and-response-caching.md](semantic-and-response-caching.md) — the answer-level page cache, completing the hierarchy.
- [../12_context_management/working-set-and-eviction.md](../12_context_management/working-set-and-eviction.md) — the eviction/replacement half of the analogy.
- [../06_decoding_and_speed/kv-cache-and-prompt-cache.md](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — the dual paging problem *inside* generation.
- [../05_memory_and_continual/long-term-memory-architectures.md](../05_memory_and_continual/long-term-memory-architectures.md) — temporal locality / write-back is the memory layer's job.
- **§16 metaphor / §14 definition:** the OS-paging metaphor is **defined** in [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md) (paging↔RAG, OOM↔eviction, scheduler↔token budget) — this doc applies it; see also [../16_metaphors_and_analogies/inspiration-bank.md](../16_metaphors_and_analogies/inspiration-bank.md).
- **§15 prior-art:** [../15_prior_art_local_repos/cognos.md](../15_prior_art_local_repos/cognos.md) — spreading-activation recall over a memory graph is a locality-aware paging-in of knowledge.
- [position interpolation and yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md)
- [long context retrieval and recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md)
- [agentic rag and environments](../10_tool_use_and_agents/agentic-rag-and-environments.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## How to measure it

**Central claim:** treating retrieval as working-set management (minimal top-k, ordered, evicted) beats context-stuffing on *both* accuracy and cost for small local models. **Datasets/metrics:** a needle-in-a-haystack / lost-in-the-middle probe (placement-vs-recall curve) plus a real long-doc QA set (NarrativeQA, QuALITY) measuring accuracy as a function of **injected-token count** and **chunk ordering**. **Decisive ablation:** sweep top-k = {1,3,5,10,…,stuff-the-window} and chunk-ordering = {relevance-first, relevance-last, shuffled} on a fixed query set, plotting accuracy **and** latency vs. context size — the predicted result is an accuracy *peak* at a small working set with a *decline* as the window fills (the thrash analogue), proving the working-set donation. For thrash-detection, instrument an IRCoT loop and measure answer-convergence vs. hop count to show where re-retrieval stops adding value. See [../06b_long_context_without_retraining/long-context-retrieval-and-recall.md](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md) and [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md).

## Sources

- The OS virtual-memory machinery (page tables, fault handler, replacement, working set, OOM) is defined from on-disk texts in [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md) (Books/operating_systems/*.txt) — not re-cited here per the boundary ruling.
- Denning, *The Working Set Model for Program Behavior*, CACM 1968 — the working-set principle this doc maps onto top-k retrieval.
- Liu et al., *Lost in the Middle: How Language Models Use Long Contexts*, TACL 2024 — arXiv:2307.03172. The empirical basis for "bloated context thrashes."
- Xiao et al., *Efficient Streaming Language Models with Attention Sinks* (StreamingLLM), ICLR 2024 — arXiv:2309.17453. The KV-cache-eviction dual.
- Lewis et al., *Retrieval-Augmented Generation*, NeurIPS 2020 — arXiv:2005.11401. The retrieval mechanism the lens reframes. (Caveat: original fine-tunes; only the inference-time paging pattern is borrowed.)
