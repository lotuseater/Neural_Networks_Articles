# Memory as a Knowledge Graph

## What it is

Flat top-k retrieval treats memory as an unordered bag of records: embed the query, return the k nearest, inject them. That throws away the single most useful property of accumulated knowledge — its **structure**. Facts relate to other facts; a correction *defeats* an earlier belief; a project note *elaborates* a goal. **Memory-as-knowledge-graph** stores each memory as a typed node with **typed, weighted edges** to other memories, plus per-node metadata (confidence, epistemic status, decay strength, use-count, defeaters), and retrieves not by similarity alone but by **spreading activation** across the graph. For a frozen LLM this is decisive: the model cannot itself form associations between things it learned at different times (its weights are fixed), so an *external* associative graph is the only way to give it multi-hop, context-sensitive recall. It is the L6 memory layer in its richest form, and it is exactly what the local repos Cognos and Wizard_Erasmus already implement.

## How it works

**Nodes and typed edges.** Every salient event becomes an atomic **note**: a compact summary plus LLM-generated keywords/tags and a contextual description. Edges carry a **relationship type** (`elaborates`, `contradicts`, `caused_by`, `example_of`, `supersedes`) and a **strength** in [0,1]. This is the **Zettelkasten** model that **A-MEM** (Xu et al., arXiv:2502.12110) automates for LLM agents: on each write it generates the note's attributes, finds its *k* nearest existing notes, links to them, and crucially can **update those older notes' context** ("memory evolution") so the graph re-contextualizes itself as it grows — rather than appending to a write-once flat log. A-MEM reports gains over flat-RAG and fixed-operation memory baselines across six foundation models, *largest on multi-hop reasoning*, precisely where edges beat similarity.

**Spreading activation = neural priming.** Retrieval starts from the query's matched nodes and **propagates energy** along edges: activating memory A sends `activation × decay_factor` to A's neighbors, which pass weaker energy onward, until activation drops below a floor. Memories are then ranked by accumulated activation, surfacing items that are *associatively* relevant even when not lexically similar to the query. The Wizard implementation is concrete and verifiable — `spreading_activation(start_ids, initial_activation=1.0, decay_factor=0.7, min_activation=0.05, max_nodes=20)` in `Wizard_Erasmus/src/mcp/wizard_db.py:2186`, documented in-code as *"Like neural priming: activating memory A spreads energy to connected memories, which then spread weaker energy to their neighbors."* The pseudocode:

```
activation = {id: 1.0 for id in start_ids}
frontier = deque(start_ids)
while frontier:
    node = frontier.popleft()
    for (neighbor, edge_w) in adjacency[node]:
        spread = activation[node] * decay_factor * edge_w
        if spread > min_activation and improves(neighbor, spread):
            activation[neighbor] += spread
            frontier.append(neighbor)
return top_k_by_activation(activation, max_nodes)
```

**Edges that learn (Hebbian).** Edge weights are not static. When several memories are recalled *together*, the graph **strengthens the edges between them** — "neurons that fire together wire together." Wizard's `hebbian_strengthen(memory_ids, strengthen_amount=0.1)` (`wizard_db.py:2206`) upserts co-activation edges via `INSERT … ON CONFLICT`, so frequently co-used memories become more tightly linked and spreading activation increasingly favors them. This is unsupervised structure learning **without any weight update to the LLM** — the learning lives entirely in the edge table (see [[consolidation-and-decay.md]]).

**Defeasible, editable beliefs.** A knowledge-graph memory is also where **non-monotonic** reasoning lives. Memories carry **confidence** and **defeaters** (conditions/evidence that would override them), so a later, higher-confidence record can **supersede** an earlier one without deletion — the contradiction is represented as a typed edge, not silently overwritten. Cognos and Wizard both implement structured, defeasible memory with epistemic status; the argumentation machinery that consumes it (grounded extensions, AGM belief revision) is detailed under [[../07_neurosymbolic_and_verification/argumentation-and-defeasible.md]]. The graph is the *substrate*; argumentation is the *reasoner over it*.

**Hierarchical / community structure.** Beyond pairwise edges, graphs admit summarization over **clusters**: GraphRAG (Edge et al., Microsoft, 2024) extracts an entity-relation graph from a corpus, detects communities, and pre-summarizes each — so a query can be answered from community summaries rather than scattered chunks. RAPTOR (Sarthi et al., ICLR 2024) builds a recursive summary *tree* by clustering and abstracting bottom-up. Both give the frozen model a **multi-resolution** view: drill from a high-level summary node to specific leaves. These belong to the retrieval family ([[../04_retrieval_augmentation/advanced-rag.md]]) but the *graph-of-memories* idea is identical when the corpus is the agent's own accreted notes.

## Cost / quality & when to use

Knowledge-graph memory **front-loads cost at write time**. A-MEM-style writes cost several LLM calls each: attribute generation, nearest-neighbor link selection, and optional back-updates to neighbors. Retrieval, by contrast, is **cheap** — graph traversal + embedding lookup, no LLM call. This asymmetry is the key design rule: *use a graph when reads are far more frequent than writes*, so the per-write overhead amortizes. The quality payoff is concentrated in **multi-hop** questions ("what did the user decide about X, and why, given Y?") where flat top-k retrieves the pieces but never connects them; A-MEM's reported edge over flat baselines is exactly there.

**When it doesn't pay:** write-heavy, read-light workloads (every write is several LLM calls for memories rarely retrieved); or tasks where a single similar chunk fully answers the query (no hops needed) — plain dense retrieval is cheaper. **Honest failure modes:** (1) **link noise** — automatically generated edges accumulate spurious connections that pollute spreading activation **unless pruned** (decay + low-strength edge removal are mandatory hygiene, [[consolidation-and-decay.md]]); (2) **graph drift** — back-updates (A-MEM "memory evolution") can corrupt older notes if the editing model hallucinates; (3) on small local models, **edge-type and attribute extraction are unreliable**, the same function-call flakiness that hurts MemGPT — a constrained-decoding schema ([[../06_decoding_and_speed/guided-and-constrained-decoding.md]]) helps but does not eliminate it.

## How it augments a FROZEN local LLM

The extra layer is a **typed, weighted memory graph at L6** with three operations the frozen model invokes via the controller: **write** (`note = summarize+tag(event); link(note, k_nearest); maybe update(neighbors)`), **read** (`seeds = embed_match(query); activated = spreading_activation(seeds); inject(top_by_activation under token budget)`), and **maintain** (Hebbian strengthen co-recalled edges; decay + prune weak nodes/edges). It **reads** events and queries; it **writes** nodes, edges, confidences, and defeaters. Adjacent layers: it is the durable backing store the memory OS ([[long-term-memory-architectures.md]]) promotes into; its confidences and defeaters are produced/consumed by the probabilistic and argumentation layers ([[../08_probabilistic_bayesian_layer/evidence-fusion.md]], [[../07_neurosymbolic_and_verification/argumentation-and-defeasible.md]]); and its multi-agent variant is a **blackboard** — one graph read/written by several frozen models (`broadcast_memory` / `share_memory`), tying to [[../13_cognitive_science_framings/global-workspace-and-blackboard.md]]. This is not a proposal: it is realized in `Wizard_Erasmus/src/mcp/wizard_db_graph.py` (`traverse_knowledge_graph` L13, `spreading_activation` L133) and `Cognos/src/memory/knowledge_base.{h,cpp}` + `ontology_projection.{h,cpp}`.

## How to measure it

The claim is *graph structure + spreading activation beats flat top-k on multi-hop recall, at equal injected-token budget*. Measure on a **multi-hop** memory benchmark (LoCoMo's multi-hop subset; or HotpotQA-style chains over self-generated notes): report accuracy of **graph+spreading-activation vs flat-kNN vs flat-kNN+rerank**, holding the number of injected tokens fixed so the comparison is about *retrieval quality*, not context size. Ablate the edges (delete all links → degrades to flat) and ablate Hebbian strengthening (static vs learned edge weights) to show each mechanism contributes. Track **graph hygiene** over time (edge count, mean edge strength, fraction pruned) to demonstrate link-noise is controlled. See [[../18_evaluation_and_measurement/ab-testing-and-ablations.md]].

## Connections

- Sibling docs: [[long-term-memory-architectures.md]] (the tiered store this graph backs), [[consolidation-and-decay.md]] (Hebbian edges, decay, pruning that keep the graph clean), [[continual-learning-without-retrain.md]] (procedures as a special node type), [[case-based-and-analogical-reasoning.md]] (analogical edges between solved cases).
- Cross-group: [[../04_retrieval_augmentation/advanced-rag.md]] (RAPTOR/GraphRAG hierarchical graphs), [[../07_neurosymbolic_and_verification/argumentation-and-defeasible.md]] (defeaters, grounded extensions, AGM revision over this substrate), [[../08_probabilistic_bayesian_layer/evidence-fusion.md]] (confidence on nodes), [[../13_cognitive_science_framings/global-workspace-and-blackboard.md]] (shared-graph blackboard).
- §16 metaphor: **Zettelkasten brain** — memory as a growing, self-re-contextualizing linked note-graph rather than a write-once log (see [[../16_metaphors_and_analogies/inspiration-bank.md]]).
- §15 prior-art that realizes it: [[../15_prior_art_local_repos/wizard-erasmus.md]] (`wizard_db_graph.py`: `traverse_knowledge_graph`, `spreading_activation`, `hebbian_strengthen`), [[../15_prior_art_local_repos/cognos.md]] (`src/memory/knowledge_base.*`, `ontology_projection.*`).
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [wizard erasmus](../15_prior_art_local_repos/wizard-erasmus.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## Sources

- W. Xu et al., **"A-MEM: Agentic Memory for LLM Agents,"** arXiv:2502.12110 — Zettelkasten note generation, dynamic linking, memory evolution; gains over flat-RAG across six models, largest on multi-hop. *Caveat: write-heavy (several LLM calls/write); links can grow noisy without pruning.*
- D. Edge et al., **"From Local to Global: A GraphRAG Approach to Query-Focused Summarization,"** Microsoft Research, 2024 — entity-relation graph + community summaries for multi-hop, global queries.
- P. Sarthi et al., **"RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval,"** ICLR 2024 — recursive summary tree for multi-resolution retrieval.
- Repo paths: `Wizard_Erasmus/src/mcp/wizard_db_graph.py` (`traverse_knowledge_graph` L13, `spreading_activation` L133); `Wizard_Erasmus/src/mcp/wizard_db.py` (`spreading_activation` L2186 — `decay_factor=0.7, min_activation=0.05`; `hebbian_strengthen` L2206 — "fire together wire together"; `link_memories` L1973; `traverse_knowledge_graph` L2018); `Cognos/src/memory/knowledge_base.{h,cpp}`, `Cognos/src/memory/ontology_projection.{h,cpp}`. *These prove the mechanism runs locally on a frozen model; they are not external benchmarks.*
