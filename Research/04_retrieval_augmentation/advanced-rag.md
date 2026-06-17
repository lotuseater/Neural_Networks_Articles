# Advanced RAG: HyDE, Query Rewriting, Self-RAG, CRAG, RAPTOR, GraphRAG, Interleaved Reasoning

## What it is

Classic [retrieve-then-read](rag-foundations.md) is a single, blind, one-shot lookup. **Advanced RAG** is the family of techniques that make retrieval *smarter, recursive, self-correcting, and reasoning-aware* — and, crucially for this project, almost all of them run on a **completely frozen base model**, because they manipulate queries, indexes, and control flow rather than weights. They split into four layers stacked on the foundations: (1) **query-side transforms** that fix the query before retrieval (HyDE, rewriting, decomposition); (2) **indexing-side structures** that give retrieval more than flat chunks (late chunking, RAPTOR trees, GraphRAG knowledge graphs); (3) **adaptive self-correcting loops** that judge their own retrieval and fix it (Self-RAG, CRAG); and (4) **retrieval-interleaved reasoning** that retrieves *while* it thinks (IRCoT, FLARE). The honest through-line: each layer trades **more LLM calls and/or more offline indexing for accuracy**, and on small local models the gains are real but the diminishing-returns knee arrives fast — these are the *expensive tier*, to be added only where plain hybrid+rerank provably falls short.

## How it works

### Query-side transforms (pre-retrieval, frozen model emits the transform)

- **HyDE — Hypothetical Document Embeddings** (Gao et al. 2022). The query and the documents live in *different* embedding regions: a short question ("capital of Burkina Faso?") is lexically and structurally unlike the passage that answers it. HyDE asks the frozen model to *draft a fake answer* — a 2–3 sentence hypothetical document — then embeds **that** and retrieves with it, bridging the query→doc gap. It beats unsupervised dense retrievers in zero-shot and rivals fine-tuned ones. **Caveats:** it adds a *full generation before retrieval* (latency), and a confidently-wrong hallucinated draft can steer retrieval off-topic; its benefit shrinks once you already have a good hybrid/fine-tuned retriever. Gate it: only fire HyDE when first-pass retrieval scores are low.
- **Query rewriting / decomposition** (Ma et al. 2023, "Rewrite-Retrieve-Read"). The model rewrites a messy/conversational query into clean search terms (resolving "what about *its* price?" → "iPhone 15 price"), or splits a multi-hop question into independently-retrieved sub-questions. Solid recall gains on conversational and compositional QA. **Caveats:** N sub-queries → N retrievals (linear blow-up); a *bad* decomposition fragments the question and hurts; small local models rewrite less reliably than frontier ones.

### Indexing-side structures (offline build, query stays cheap)

- **Late chunking** (Günther et al., Jina 2024). Naive chunking embeds each chunk in isolation, stranding cross-chunk context. Late chunking runs the long-context embedder over the **full document first**, *then* pools token embeddings into per-chunk vectors — so each chunk vector carries its surrounding context (resolved pronouns, shared subjects). It is **near-free**: same vector count, one long encode per doc at index time, no query-time cost. The cheapest single retrieval-quality upgrade to adopt.
- **RAPTOR — Recursive Abstractive Processing for Tree-Organized Retrieval** (Sarthi et al. 2024). Recursively **embed → cluster → summarize** chunks bottom-up into a tree: leaves are raw chunks, each higher level is an LLM summary of a cluster below. At query time you retrieve across *all* levels, so the model gets both local detail and document-level gist. RAPTOR reported **~+20% on QuALITY** and SOTA on multi-step QA over long docs at the time, at *cheaper global-reasoning cost than GraphRAG*. **Cost shape:** all the expense is one-time **offline LLM summarization** to build the tree (many summary generations); query-time is just normal retrieval — ideal for local hardware (build once, query cheap forever). **Caveat:** summaries can lose the specifics a detailed question needs.
- **GraphRAG** (Edge et al., Microsoft 2024). The LLM extracts an **entity-relation knowledge graph** from the corpus, clusters it into communities (Leiden), and pre-summarizes each community; **global** questions ("what are the main themes?") are answered by **map-reduce over community summaries**. This is the technique that answers the aggregative questions vector RAG *structurally cannot*, with strong comprehensiveness and diversity gains over ~1M-token corpora. **Cost is the headline caveat:** building the index is *thousands* of LLM calls (one per chunk for extraction + one per community for summaries), and a global query fans out across many summaries (many calls). It is overkill for simple lookups — *route* only global/sensemaking queries to it and send ordinary lookups to plain hybrid RAG.

### Adaptive, self-correcting loops

- **Self-RAG** (Asai et al. 2023). The model emits special **reflection tokens** to decide *when to retrieve*, judge passage **Rel**evance, whether output is **Sup**ported, and overall **Use**fulness — adaptive, self-critiquing, citation-grounded retrieval. It beats vanilla RAG on factuality and citation precision. **The frozen-model catch (important):** canonical Self-RAG **trains** the model to emit those tokens. To keep weights frozen you must *reimplement the critique as separate prompted classifier calls* — a `retrieve? / is-this-relevant? / is-this-supported?` mini-chain wrapped around the generator. That works, but costs **+1 LLM call per critique dimension per candidate** and is less reliable than the trained version. Use a *tiny* local model as the critic to keep it affordable.
- **CRAG — Corrective RAG** (Yan et al. 2024). A lightweight **retrieval evaluator** scores retrieved docs as *Correct / Incorrect / Ambiguous*; on low confidence it triggers query refinement + **web search** and a decompose-then-recompose knowledge-filtering step. It is the most directly "frozen-base, bolt-on safety net" design: the evaluator is a small *external* model, the generator stays frozen, and the system **degrades gracefully** instead of confidently answering from bad chunks. **Cost:** +1 small-model evaluation per query, plus web-search latency *only on the low-confidence branch* — so amortized cost is modest when retrieval is usually good. **Caveat:** evaluator errors propagate, and the web fallback adds a network dependency.

### Retrieval-interleaved reasoning (the L2↔L3 blur)

- **IRCoT** (Trivedi et al. 2022) interleaves chain-of-thought and retrieval: each reasoning sentence becomes the query for the next retrieval, whose results feed the next reasoning step — essential for multi-hop questions where you *can't know hop-2's query until hop-1 is reasoned out*. Big gains on HotpotQA-style compositional QA. **Cost:** one retrieval + one LLM call **per reasoning sentence** — the most token-hungry RAG pattern; cap hops (≤3) and reserve for detected multi-hop queries.
- **FLARE — Forward-Looking Active REtrieval** (Jiang et al. 2023) generates forward, and **when the next sentence contains low-confidence tokens**, uses that draft sentence as a query, retrieves, and regenerates the sentence. Retrieval fires *only when the model is uncertain*, so on average it is cheaper than IRCoT's every-step retrieval. **The frozen-local advantage:** FLARE needs **token-probability access** to gate on confidence — local models expose logprobs, a concrete edge over closed APIs. **Caveat:** a mis-tuned confidence threshold either over- or under-retrieves, and small-model logprobs may not be calibrated enough to set a reliable threshold (an open question, below).

```
# Adaptive advanced-RAG controller (all stages frozen-model or small critic)
def advanced_answer(q):
    if multi_hop(q): return ircot_loop(q, max_hops=3)   # interleaved
    docs = hybrid_retrieve(rewrite(q))                  # query-side fix
    if retrieval_scores_low(docs):                      # gate the expensive paths
        docs = hybrid_retrieve(hyde(q)) or web_search(q)# HyDE / CRAG fallback
    verdict = evaluator(q, docs)                        # CRAG: correct/incorrect/ambiguous
    if verdict == "Incorrect": docs = web_search(q)
    docs = [d for d in docs if critic_relevant(q, d)]   # Self-RAG-style relevance gate
    ans  = frozen_llm(CONTEXT(docs, q))
    return ans if critic_supported(ans, docs) else abstain_or_retry()
```

## Cost / quality & when to use

The unifying economics: **advanced RAG multiplies LLM calls 3–10× for often single-digit accuracy gains** (the inbox's honest warning). The decision is per query-*class*, not global:

| Layer | Added cost | When it pays |
|---|---|---|
| Late chunking | ~zero (offline) | Always — adopt by default |
| Query rewrite | +1 cheap call | Conversational / coreference-heavy |
| HyDE | +1 generation | Zero-shot, OOD, vague short queries — *gated* |
| Decomposition / IRCoT | +N calls + N retrievals | Genuinely multi-hop only, capped |
| FLARE | variable (uncertainty-gated) | Long-form generation, logprobs available |
| Self-RAG (frozen) | +1 call per critic dim | Mixed workloads needing grounding/citations |
| CRAG | +1 eval (+web on low-conf) | Incomplete corpus with web fallback |
| RAPTOR | offline build, cheap query | Long docs needing local+global synthesis |
| GraphRAG | very heavy build + global query | Whole-corpus sensemaking — *route only* |

**Where it doesn't win:** on small (3–8B) models, advanced loops frequently add latency for *noise* — they assume a generator that reasons and self-critiques coherently, which small models do less reliably. Plain hybrid+rerank is often within a point of the fancy loop at a fraction of the cost; pay for advanced RAG only where a measured gap justifies it.

## How it augments a FROZEN local LLM

These methods occupy **L2 (context assembly)** and increasingly reach into **L3 (reasoning)** and **L7 (routing)**:

- **Reads:** the query; flat ANN/BM25 indexes *plus* the new structures (RAPTOR tree, GraphRAG communities); for the loops, the model's own intermediate outputs and **logprobs** (FLARE).
- **Writes:** offline, the tree/graph indexes (a one-time write); online, only augmented prompts and control decisions. Nothing is written to weights.
- **Band & adjacency.** Query-side transforms and indexing sit at **L2**. The self-correcting critics (Self-RAG/CRAG) are an **L4 verification** behaviour applied to *retrieval* — they reuse the same external-verifier pattern as CoVe. The *retrieve-or-not / which-tier* decision is an **L7 routing** call, and a natural home for an **L5 belief** signal: retrieval scores and critic verdicts are uncertainty evidence to fuse before deciding `{answer | escalate | abstain}`. IRCoT/FLARE are **retrieval-flavored test-time compute** — the same "more calls for accuracy" lever as self-consistency, but grounded.

## Connections

- [rag-foundations.md](rag-foundations.md) — the hybrid+rerank base these layers extend.
- [rag-as-virtual-memory.md](rag-as-virtual-memory.md) — RAPTOR/GraphRAG are higher tiers of the paged-knowledge hierarchy; HyDE/rewrite are *prefetch heuristics*.
- [semantic-and-response-caching.md](semantic-and-response-caching.md) — cache HyDE drafts and sub-query results to amortize the multi-call cost.
- [../01_inference_time_reasoning/self-consistency-and-ensembles.md](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — IRCoT/FLARE as grounded test-time compute.
- [../01_inference_time_reasoning/decomposition-and-prompt-as-program.md](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) — query decomposition = sub-query DAG.
- [../07_neurosymbolic_and_verification/self-verification.md](../07_neurosymbolic_and_verification/self-verification.md) — Self-RAG/CRAG critics are the external-verification pattern applied to retrieval.
- [../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) — FLARE/CRAG gating is uncertainty-driven control; needs calibrated confidence.
- [../10_tool_use_and_agents/agentic-rag-and-environments.md](../10_tool_use_and_agents/agentic-rag-and-environments.md) — CRAG's web fallback / decomposition are tool-augmented agency; retrieval is the canonical first tool.
- [../11_routing_cascades_ensembles/model-routing.md](../11_routing_cascades_ensembles/model-routing.md) — routing simple-vs-global queries to hybrid-vs-GraphRAG.
- **§16 metaphor:** **knowledge as a CDN with cache tiers** — hot in weights, warm in the vector index, cold/global in a graph or web fallback (CRAG); retrieval routes to the cheapest tier that answers. See [../16_metaphors_and_analogies/inspiration-bank.md](../16_metaphors_and_analogies/inspiration-bank.md).
- **§15 prior-art:** [../15_prior_art_local_repos/wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md) — defeasible critic + evidence fusion is a Self-RAG/CRAG-shaped verification layer already built.
- [training free extension](../06b_long_context_without_retraining/training-free-extension.md)
- [long context retrieval and recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [prompt compression](../12_context_management/prompt-compression.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [benchmarks and tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md)
- [ab testing and ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md)
## How to measure it

**Central claim:** each advanced layer beats plain hybrid+rerank *on the query class it targets*, and the orchestrator must show **where the diminishing-returns knee is** for a small model. **Datasets/metrics:** HotpotQA / 2WikiMultiHopQA (EM/F1, supporting-fact recall) for IRCoT/decomposition; QuALITY and NarrativeQA for RAPTOR (long-doc multi-step accuracy); a global-sensemaking set with human comprehensiveness/diversity ratings (the GraphRAG protocol) for GraphRAG; FActScore / citation-precision for Self-RAG/CRAG factuality; BEIR zero-shot nDCG@10 for HyDE retrieval. **Decisive ablations:** (a) per-layer A/B on a fixed query set reporting accuracy **and** LLM-calls/latency/$ so the cost-multiplier is explicit; (b) a *model-size sweep* (3B→8B→larger) to locate the knee where advanced loops stop helping; (c) for FLARE, a **calibration check** on the local model's logprobs (ECE/Brier) to test whether confidence-gating is even reliable. See [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md) and [../18_evaluation_and_measurement/cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).

## Sources

- Gao et al., *Precise Zero-Shot Dense Retrieval without Relevance Labels* (HyDE), ACL 2023 — arXiv:2212.10496.
- Ma et al., *Query Rewriting for Retrieval-Augmented Large Language Models*, EMNLP 2023 — arXiv:2305.14283.
- Günther et al., *Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models*, Jina AI 2024 — arXiv:2409.04701.
- Sarthi et al., *RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval*, ICLR 2024 — arXiv:2401.18059. (Reported ~+20% on QuALITY; build-time summarization is the cost.)
- Edge et al., *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*, Microsoft 2024 — arXiv:2404.16130. (Caveat: indexing is thousands of LLM calls; global query fans out — heavy on local hardware.)
- Asai et al., *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection*, ICLR 2024 — arXiv:2310.11511. (Caveat: canonical method *trains* reflection tokens; frozen reimplementation as a prompted critic chain is less reliable and adds calls.)
- Yan et al., *Corrective Retrieval Augmented Generation* (CRAG), 2024 — arXiv:2401.15884.
- Trivedi et al., *Interleaving Retrieval with Chain-of-Thought Reasoning for Knowledge-Intensive Multi-Step Questions* (IRCoT), ACL 2023 — arXiv:2212.10509.
- Jiang et al., *Active Retrieval Augmented Generation* (FLARE), EMNLP 2023 — arXiv:2305.06983. (Caveat: needs token-probability access and a well-tuned threshold; small-model calibration is an open question.)
