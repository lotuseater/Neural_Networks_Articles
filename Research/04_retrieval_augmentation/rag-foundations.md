# RAG Foundations: Retrieve-Then-Read, Chunking, Embeddings, Rerankers

## What it is

Retrieval-Augmented Generation (RAG) is the single highest-leverage "extra layer" for making a *frozen* local LLM smarter without touching its weights. The model ships with a fixed, lossy, increasingly-stale snapshot of the world baked into its parameters; RAG bolts on a **non-parametric external memory** — a searchable store of the user's documents — and at inference time pulls the few relevant passages into the prompt so the model reads them instead of recalling them. Lewis et al.'s original 2020 formulation jointly fine-tuned the query encoder and generator, but the entire *modern* RAG stack — chunking, dense + sparse retrieval, and cross-encoder reranking — manipulates **only the prompt and the index**. The generator never changes, never learns it is augmented, and can be any off-the-shelf GGUF/llama.cpp model. This is the cleanest possible expression of the project thesis: intelligence added as an outer loop, by changing *what we feed the model*, not what the model is. It directly attacks the two failure modes a frozen model cannot fix on its own — **hallucination** (it invents facts it never stored) and **staleness** (its knowledge ends at the training cutoff) — by grounding every answer in retrievable, citable, swappable evidence.

## How it works

The classic **retrieve-then-read** pipeline has an offline indexing phase and an online query phase.

**Indexing (offline, once per corpus):**
1. **Chunk** each document into passages — typically 200–500 tokens with ~10–20% overlap so a fact spanning a boundary survives in at least one chunk. Chunk *granularity is the most underrated knob*: too-large chunks dilute the embedding and bury the answer; too-small chunks strand context (a pronoun whose antecedent fell into the previous chunk). Structure-aware splitting (by Markdown heading, sentence, or function) beats fixed-width splitting on most corpora.
2. **Embed** each chunk with a bi-encoder (e.g. `bge-small-en-v1.5`, `e5-base`, `gte`), producing one dense vector per chunk. A bi-encoder encodes query and document *independently*, so all document vectors are precomputed once.
3. **Store** the vectors in an approximate-nearest-neighbour (ANN) index (FAISS HNSW/IVF, `sqlite-vec`, LanceDB) and, ideally, the raw text in a parallel lexical index (SQLite FTS5, Tantivy) for keyword search.

**Querying (online, per request):**
```
def answer(q):
    q_dense  = embed(q)                       # one bi-encoder forward
    dense    = ann_index.search(q_dense, k=50)# semantic recall
    sparse   = bm25_index.search(q, k=50)     # lexical recall
    shortlist= rrf_merge(dense, sparse)       # reciprocal rank fusion
    topk     = rerank(q, shortlist)[:5]       # cross-encoder precision
    prompt   = CONTEXT_TEMPLATE(topk, q)      # inject passages
    return frozen_llm(prompt)                 # generate, grounded
```

Three components carry most of the quality:

- **Embeddings / bi-encoder retrieval** capture *semantic* similarity — "how do I reset my password" matches "credential recovery procedure" even with zero shared words. The weakness: pooled single vectors *blur fine-grained term matches*, so exact identifiers (error codes, version numbers, proper nouns) are often missed.
- **Sparse / BM25 retrieval** is the complement: it matches exact tokens, rare terms, and IDs that embeddings smear together. **Reciprocal Rank Fusion (RRF)** merges the two ranked lists with the parameter-free rule `score(d) = Σ 1/(k + rank_i(d))` (k≈60), which is robust precisely because it ignores incomparable raw scores and uses only ranks. Hybrid BM25+dense is the highest quality-per-dollar upgrade over naive dense RAG.
- **Cross-encoder reranking** is the precision stage. A cross-encoder (e.g. `bge-reranker-base`, `ms-marco-MiniLM-L-6-v2`) takes the *concatenated* `(query, passage)` pair through a full transformer forward and emits one relevance score. Because query and passage attend to each other jointly, it is far more accurate than the bi-encoder's independent vectors — but it costs **one forward pass per candidate**, so you only ever rerank a 20–100-item shortlist, never the whole corpus. Reranking typically adds the **largest single precision gain** of any component: it shoves the genuinely relevant chunk into the top 1–3 slots, which is what a small model actually reads and trusts. **ColBERT / late interaction** (Khattab & Zaharia 2020; ColBERTv2 2021) is a middle ground — it stores *per-token* vectors and scores via summed max-similarity, getting near-cross-encoder quality at near-ANN query speed, at the cost of a much larger index (one vector per token), which is the real consumer-hardware tax.

## Cost / quality & when to use

**Cost.** The minimal shim is *cheap*: one bi-encoder forward (sub-millisecond to a few ms on GPU, tens of ms on CPU for a small embedder) + one ANN lookup (sub-ms) + the generation. BM25 is effectively free (`sqlite` FTS5). The dominant added cost is the **longer prompt** — injecting 5 chunks of ~300 tokens adds ~1,500 prompt tokens, which on local hardware means more prefill compute and KV-cache. The cross-encoder reranker is the next cost: tens of ms per candidate on GPU (more on CPU), *bounded by shortlist size* — rerank 50 candidates, not 50,000.

**Quality.** On knowledge-intensive QA, grounding a frozen model in retrieved passages produces the **single biggest accuracy/factuality win** available without retraining — large hallucination reduction and an instant recency fix, because the answer now lives in the prompt rather than being recalled from lossy weights. Concrete component deltas reported across the IR literature: hybrid retrieval reliably beats either dense or sparse alone, and cross-encoder reranking is consistently the largest precision lift of any single stage (it is what moves recall@50 into precision@3).

**When it wins.** Any fact/knowledge-intensive query whose answer lives in a known corpus the model wasn't trained on, or has gone stale on: documentation Q&A, support over a private knowledge base, "what does *our* contract say," personal-notes search.

**When it doesn't — the honest negatives.** (1) RAG is *only as good as retrieval*: irrelevant top-k actively **misleads** a small model, which has weaker ability to ignore distractor context than a frontier model — "garbage-in" is amplified, not filtered. (2) It structurally **cannot answer global/aggregative questions** ("what are the themes across the whole corpus?") — flat chunk retrieval returns local fragments, not a synthesis; that requires [advanced RAG](advanced-rag.md) (RAPTOR, GraphRAG). (3) **Lost-in-the-middle** (Liu et al. 2023): models under-use information buried in the *middle* of a long context, so *how* you order injected chunks matters — best chunk first or last, not buried.

## How it augments a FROZEN local LLM

RAG is the canonical **L2 (context assembly)** layer in the project's stack. The concrete extra layer is a retrieve-then-read *shim* wrapped around the frozen generator:

- **Reads:** the user query; the offline-built ANN + BM25 indexes over the user's documents.
- **Writes:** an augmented prompt (system template + top-k passages + query). It writes *nothing* to the model.
- **Band:** L2. It sits *below* L3 reasoning (it prepares the context that CoT/decomposition then reason over) and *above* L0/L1 (the serving runtime and decoder consume the prompt it produces). It is the first and cheapest thing to add to a frozen model after a good decoding setup.
- **Adjacent-layer interactions.** RAG feeds **L3 reasoning**: retrieval-interleaved methods (IRCoT, FLARE — see [advanced-rag](advanced-rag.md)) blur the L2/L3 boundary by retrieving *between* reasoning steps. It hands evidence to **L4 verification** (retrieved passages are the ground truth a CoVe/PRM check scores answers against) and to **L5 belief**: the retriever's own scores are an uncertainty signal — diffuse/low retrieval scores should *lower* the answer's confidence and can trigger abstention. It competes with **L6 memory** (a long-term memory store *is* a retrieval corpus over the agent's own episodes) and with **L2 long-context** (retrieve-and-trim vs. stuff-the-window — usually retrieval wins on cost *and* accuracy for small local models).

## Connections

- [advanced-rag.md](advanced-rag.md) — HyDE, Self-RAG, CRAG, RAPTOR, GraphRAG, fusion/rerank build directly on these foundations.
- [rag-as-virtual-memory.md](rag-as-virtual-memory.md) — the OS-paging framing of this whole pipeline (the metaphor is *defined* in §14 and linked below).
- [semantic-and-response-caching.md](semantic-and-response-caching.md) — caches *answers* keyed by query embedding, a sibling use of the same embedding machinery (cross-request, distinct from retrieval).
- [../05_memory_and_continual/long-term-memory-architectures.md](../05_memory_and_continual/long-term-memory-architectures.md) — episodic memory is retrieval over the agent's own history.
- [../06b_long_context_without_retraining/long-context-retrieval-and-recall.md](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md) — lost-in-the-middle and RAG-vs-long-context trade-off.
- [../06_decoding_and_speed/kv-cache-and-prompt-cache.md](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — the *intra-request* KV/prefix cache, distinct from RAG's external store.
- [../01_inference_time_reasoning/decomposition-and-prompt-as-program.md](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) — query decomposition mirrors building a sub-query DAG.
- **§16 metaphor:** the **open-book exam** — RAG hands the frozen "student" the right page at question time instead of forcing memorization (retraining). Defined under [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md) (paging) and [../16_metaphors_and_analogies/inspiration-bank.md](../16_metaphors_and_analogies/inspiration-bank.md).
- **§15 prior-art:** [../15_prior_art_local_repos/cognos.md](../15_prior_art_local_repos/cognos.md) — Cognos/Wizard use embedding retrieval (spreading activation over a memory graph) as their recall layer.
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [peft overview](../02_parameter_efficient_overlays/peft-overview.md)
- [lora qlora](../02_parameter_efficient_overlays/lora-qlora.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [model knowledge editing](../02_parameter_efficient_overlays/model-knowledge-editing.md)
- [steering vectors](../03_activation_representation_engineering/steering-vectors.md)
- [serving and throughput](../06_decoding_and_speed/serving-and-throughput.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [training free extension](../06b_long_context_without_retraining/training-free-extension.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [evidence fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md)
- [confidence in decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)
- [agentic rag and environments](../10_tool_use_and_agents/agentic-rag-and-environments.md)
- [prompt compression](../12_context_management/prompt-compression.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [context reducer lab](../15_prior_art_local_repos/context-reducer-lab.md)
- [jaynes robot inference engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## How to measure it

**Central claim to prove:** retrieve-then-read substantially raises factual accuracy on a frozen model vs. closed-book. **Datasets/metrics:** Natural Questions and TriviaQA (Exact-Match / F1) for open-domain QA; HotpotQA for multi-hop; a held-out slice of the *user's own corpus* with gold answers for the realistic case. **Retrieval-only metrics:** Recall@k and nDCG@10 on a labelled query→passage set isolate the retriever from the generator. **The decisive ablation:** a paired A/B over one fixed query set — (a) closed-book, (b) dense-only, (c) +BM25 hybrid (RRF), (d) +cross-encoder rerank — reporting EM/F1 *and* added latency/token cost per stage, so each component's marginal lift is attributable. Add a **distractor-robustness** probe (inject deliberately irrelevant chunks) to quantify the small-model garbage-in penalty. See [../18_evaluation_and_measurement/benchmarks-and-tasks.md](../18_evaluation_and_measurement/benchmarks-and-tasks.md) and [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md).

## Sources

- Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020 — arXiv:2005.11401. The canonical RAG paper; defines parametric + non-parametric memory. (Caveat: the original *fine-tunes* the model; the frozen-model framing keeps only the retrieve-then-read inference pattern.)
- Khattab & Zaharia, *ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT*, SIGIR 2020 — arXiv:2004.12832.
- Santhanam et al., *ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction*, NAACL 2022 — arXiv:2112.01488. (Caveat: per-token index is many× larger; needs PLAID/quantization to be practical on consumer disks.)
- Cormack et al., *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods*, SIGIR 2009 — the RRF rule used to merge sparse+dense lists.
- Liu et al., *Lost in the Middle: How Language Models Use Long Contexts*, TACL 2024 — arXiv:2307.03172. Motivates chunk ordering and retrieve-and-trim over context-stuffing.
- Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond*, FnTIR 2009 — the sparse-retrieval baseline.
