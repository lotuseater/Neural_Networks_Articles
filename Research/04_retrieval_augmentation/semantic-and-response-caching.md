# Semantic & Response Caching: The Page-Cache for Answers

## What it is

Semantic (response) caching is an **embedding-keyed cache of whole answers**: when a query arrives, embed it, look for a *semantically* similar past query in a vector store, and if a close-enough match exists, **return its cached answer without calling the model at all**. It is the answer-level analogue of an OS page cache or an HTTP/CDN cache, but keyed by *meaning* rather than exact bytes — "how do I reset my password?" and "what's the procedure to recover my login?" hit the same cache entry despite sharing no literal tokens. The reference implementation is **GPTCache** (Zilliz, 2023), which popularized embedding-similarity cache lookup in front of an LLM. For a *frozen* local model this is a pure outer-loop win: it changes nothing about the model, adds zero capability risk, and turns a fraction of traffic from "an expensive generation" into "a sub-millisecond vector lookup" — cutting latency, GPU occupancy, and (on metered backends) cost. It is the cheapest possible speed layer.

**Critical boundary (do not conflate):** this is **cross-request, whole-answer** caching — it caches the *final output* across *different* user requests. It is categorically distinct from the **intra-request KV / prefix cache** ([§06 kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)), which caches *attention key/value tensors for a shared prompt prefix within or across requests to skip prefill compute*. The KV cache speeds up *generating* an answer (it still runs the model); the semantic cache *skips the model entirely* by reusing a prior answer. One operates on token activations inside a single forward pass; the other operates on `(query → answer)` pairs in an external store. They compose — semantic cache out front, KV/prefix cache behind it for the misses — but they are different layers solving different problems.

## How it works

```
def cached_answer(q, threshold=0.95):
    q_emb = embed(q)                          # same embedder as RAG can be reused
    hit, sim = cache_index.nearest(q_emb)     # ANN over past queries
    if sim >= threshold and policy_ok(hit):   # similarity gate + freshness/context check
        return hit.answer                      # CACHE HIT — no LLM call
    ans = expensive_pipeline(q)                # CACHE MISS — full RAG/reason/verify
    cache_index.insert(q_emb, q, ans, ttl=...) # write-back for next time
    return ans
```

The moving parts and their tuning:

- **The similarity key and threshold.** The entire design lives or dies on the threshold. *Too low* → **false hits**: a different question gets a wrong cached answer (the dangerous failure — silently confident and wrong). *Too high* → the cache rarely hits and saves nothing. The right threshold is corpus- and embedder-specific and must be *measured*, not guessed; a safe default starts conservative (≈0.95+ cosine) and is tuned against a labelled set of "should/shouldn't be the same answer" pairs.
- **A two-stage check (recommended).** Mirror the [retrieval](rag-foundations.md) precision pattern: cheap ANN proposes a candidate, then a **cross-encoder or a tiny LLM "are these the same question?" classifier** confirms before serving — the cache analogue of reranking, trading a small cost on candidate hits to kill false hits.
- **Eviction and freshness (the hard part).** Like any cache, it needs a replacement policy (LRU/LFU on hit count) and, more importantly, **invalidation**. A cached answer can go *stale* when the underlying corpus changes — this is the cache-coherence problem, and it is *worse* here than in a CPU cache because there is no hardware coherence protocol. Mitigations: TTLs per entry, versioning the cache against the document-index version (bump the corpus → invalidate dependent answers), and never caching answers flagged low-confidence or time-sensitive.
- **Context-sensitivity guard.** The same question can have *different correct answers* depending on user, session, retrieved documents, or system prompt. A naive global cache will serve user A's answer to user B. The key must therefore include (or the policy must gate on) the relevant context — partition the cache by user/tenant/persona, and *do not cache* answers whose correctness depends on volatile session state.

A practical refinement is **partial / semantic-template caching**: cache reusable *intermediate* artifacts rather than only final answers — e.g. cache HyDE drafts, sub-query decompositions, or retrieved-and-reranked passage sets keyed by query embedding. These amortize the multi-call cost of [advanced RAG](advanced-rag.md) even when the final answer differs, and have a far lower false-hit blast radius than caching the final answer.

## Cost / quality & when to use

**Cost.** Near-zero overhead per request on a miss (one embedding + one ANN lookup, ~ms) and a *negative* cost on a hit (you avoid the whole generation). Storage is one vector + the answer text per cached query — trivial. On a workload with meaningful query repetition, the **hit rate is the entire ROI**: at a 30% semantic-hit rate you remove ~30% of generations, directly cutting tail latency and freeing GPU for the misses.

**Quality.** This is the one layer in the RAG family that does **not** improve answer quality — at best it is *quality-neutral* (serve the same answer faster), and a mis-tuned threshold makes it *negative* (false hits return wrong answers). So it is governed differently from the rest of the stack: every other RAG layer is judged on accuracy lift; this one is judged on **latency/cost saved at a strict false-hit ceiling**. Treat the false-hit rate as a hard safety constraint, the hit rate as the thing you maximize under it.

**When it wins.** High-traffic, high-repetition workloads — FAQ/support bots, repeated tool/agent sub-prompts, popular questions over a stable corpus, evaluation runs that re-ask the same prompts. It pairs especially well with *agentic* loops that emit many near-duplicate internal prompts.

**When it doesn't.** Low-repetition / highly personalized / fast-changing-corpus workloads (low hit rate, high staleness risk), and anything where a false hit is unacceptable (medical, legal, financial specifics). In those regimes the safer move is partial caching of intermediates only, or no semantic cache at all.

## How it augments a FROZEN local LLM

This is an **admission-stage** layer — the very first thing in the [§17 control loop](../17_synthesis_architecture/composition-and-control-loop.md)'s `admit` step (cache / guardrail / dedup), sitting in front of everything else:

- **Reads:** the incoming query (embedded); the external `(query_emb → answer)` cache store; the corpus/index version for freshness checks.
- **Writes:** new `(query, answer)` entries on misses; hit-count/TTL metadata. Nothing to weights.
- **Band:** spans **L2** (it uses the same embedding/ANN machinery as retrieval) and the **L7 control loop's admit gate** (it is a *routing* decision: serve-from-cache vs. run-the-pipeline). It short-circuits *all* downstream layers (L3 reason, L4 verify, L5 belief, L6 memory write) on a hit.
- **Adjacent-layer interactions.** It composes *in front of* the [KV/prefix cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md): semantic cache catches the *whole-answer* repeats, KV cache catches the *prefix* repeats among the survivors. It can *read from* the [memory](../05_memory_and_continual/long-term-memory-architectures.md) layer (cached answers are a form of episodic recall) and should *cooperate with* [§08 belief](../08_probabilistic_bayesian_layer/confidence-in-decibels.md): never cache (or serve) answers below a confidence floor, and let a CRAG-style evaluator veto a stale hit. Its eviction/coherence problem is the answer-level instance of the paging story in [rag-as-virtual-memory.md](rag-as-virtual-memory.md).

## Connections

- [rag-foundations.md](rag-foundations.md) — reuses the embedder/ANN; the two-stage hit check mirrors reranking.
- [advanced-rag.md](advanced-rag.md) — cache HyDE drafts / sub-queries / reranked passage sets to amortize multi-call cost.
- [rag-as-virtual-memory.md](rag-as-virtual-memory.md) — this is the *page cache for answers*, completing the memory hierarchy; same eviction/coherence problem at the answer level.
- [../06_decoding_and_speed/kv-cache-and-prompt-cache.md](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — **the intra-request KV/prefix cache; explicitly distinct** (skips prefill vs. skips the whole call) and composes behind this layer.
- [../05_memory_and_continual/long-term-memory-architectures.md](../05_memory_and_continual/long-term-memory-architectures.md) — cached answers are a form of episodic memory recall.
- [../08_probabilistic_bayesian_layer/confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) — gate caching/serving on a confidence floor; don't cache low-belief answers.
- [../11_routing_cascades_ensembles/cascades-and-frugality.md](../11_routing_cascades_ensembles/cascades-and-frugality.md) — serve-from-cache is the cheapest tier of a frugal cascade.
- [../17_synthesis_architecture/composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md) — the `admit` gate where this layer lives.
- **§16 metaphor:** **memoization / a page cache for answers** — the dynamic-programming move of never recomputing a result you've already produced; see [../16_metaphors_and_analogies/inspiration-bank.md](../16_metaphors_and_analogies/inspiration-bank.md). The OS page-cache definition lives in [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md).
- **§15 prior-art:** [../15_prior_art_local_repos/wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md) — the Wizard cache_* tooling (cache_stats / cache_warm / cache_hotspots / cache_miss_reasons) is a working hit-rate-instrumented cache layer.
- [working set and eviction](../12_context_management/working-set-and-eviction.md)
- [cost quality and latency eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)
## How to measure it

**Central claim:** a semantic cache removes a measurable fraction of generations at a controlled false-hit rate, cutting latency/cost without degrading served quality. **Datasets/metrics:** a *labelled query-paraphrase set* (clusters of questions with the same gold answer + hard negatives that look similar but differ) to compute, as a function of the similarity threshold, the **hit rate** (recall of true paraphrases) against the **false-hit rate** (precision — serving a wrong cached answer). The right artifact is a **precision-recall / risk-coverage curve over the threshold**, exactly the selective-prediction methodology in [../18_evaluation_and_measurement/calibration-and-selective-eval.md](../18_evaluation_and_measurement/calibration-and-selective-eval.md). Report **end-to-end p50/p95 latency and tokens/$ saved** at the chosen operating point on a realistic repetition-bearing trace, plus a **staleness audit**: after a corpus update, fraction of cached answers that became wrong (validates the invalidation policy). See [../18_evaluation_and_measurement/cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).

## Sources

- *GPTCache: An Open-Source Semantic Cache for LLM Applications* (Bang, Zilliz 2023) — NLP-OSS @ EMNLP 2023; repo `zilliztech/GPTCache`. The reference embedding-keyed response cache. (Caveat: false-hit risk is intrinsic; threshold must be tuned per embedder/corpus.)
- The KV/prefix-cache contrast (intra-request prefill reuse, StreamingLLM, prompt caching) is documented in [../06_decoding_and_speed/kv-cache-and-prompt-cache.md](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — distinct mechanism, cited there.
- Liu et al., *Lost in the Middle*, TACL 2024 — arXiv:2307.03172 — context relevant only insofar as cache decisions interact with context assembly.
- Wizard_Erasmus repo cache tooling (`cache_stats`, `cache_warm`, `cache_hotspots`, `cache_miss_reasons`, `cache_hints_refresh`) — on-disk prior art for an instrumented cache layer; see [../15_prior_art_local_repos/wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md).
- Cache-coherence / page-cache concepts drawn from the OS texts in [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md) (Books/operating_systems/*.txt).
