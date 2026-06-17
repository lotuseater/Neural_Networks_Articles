# Long-Term Memory Architectures for a Frozen LLM

## What it is

A frozen large language model is, by construction, **stateless across calls**. Everything it "knows" mid-session lives in the context window — a fixed, length-bounded, lossy buffer that is wiped clean between sessions and degrades *within* a session as it fills (lost-in-the-middle, attention dilution). The model's weights never change, so it cannot accumulate experience the way a learning system does. Long-term memory architectures are the dominant **no-retraining** answer: wrap the model in an external subsystem that **writes, organizes, decays, consolidates, and retrieves** natural-language (or embedding-indexed) records, then injects the relevant few back into the prompt at inference time. The frozen model gains an *evolving* long-term memory entirely through inference-time orchestration — read/write traffic against a vector or graph store — instead of weight updates. This is the L6 band of the stack (memory read/write), and it is what lets a 7B–14B model behave as if it "remembers" a user across weeks while its parameters stay byte-for-byte identical.

The design space splits into three lineages that this document surveys together because they compose: an **OS-paging lineage** (MemGPT/Letta — tiered core/recall/archival memory with self-paging), a **cognitive-architecture lineage** (Park's memory stream, EM-LLM's episodic segmentation), and a **production-personalization lineage** (Mem0, LaMP). All are local-friendly: the heavy lifting is embedding search plus small summarization calls, never GPU training.

## How it works

**The four-tier memory stack.** The cleanest mental model — and the one this corpus adopts — bolts a human-memory hierarchy onto the frozen brain:

- **Working memory** — the current turn's scratch space (the live context window).
- **Episodic memory** — time-stamped events ("on turn 40 the user said X").
- **Semantic memory** — consolidated, de-duplicated facts and beliefs ("the user prefers metric units").
- **Procedural memory** — learned how-to: recorded successful action sequences (see [[continual-learning-without-retrain]]).

A memory *manager* mediates between these tiers and the frozen model. The canonical realization is **MemGPT** (Packer et al., *LLMs as Operating Systems*, arXiv:2310.08560), which makes the OS analogy literal: the context window is RAM, an external store is disk, and the LLM itself issues **function calls** to page facts between three tiers — **core** memory (a small, always-in-context block holding persona + key user facts), **recall** memory (recent conversation history), and **archival** memory (an unbounded vector DB). When the working set approaches a token budget, a **memory-pressure** event fires a flush-to-summary, exactly like an OS evicting cold pages on memory pressure. The model can also **self-edit its own core memory** ("the user just told me their name is Ana → rewrite core block"), so the persistent persona evolves across sessions. The mechanism, in pseudocode:

```
on each turn:
    ctx = core_memory + recall_buffer + retrieve(archival, query=user_msg, k)
    response, fn_calls = frozen_LLM(ctx, user_msg)
    for call in fn_calls:           # model emits these as tool calls
        if call == memory_search:   page_in(archival -> recall_buffer)
        if call == core_edit:       rewrite(core_memory block)
        if call == archival_insert: write(archival, fact)
    if tokens(recall_buffer) > budget:        # "memory pressure"
        summary = frozen_LLM("summarize", recall_buffer)
        flush(recall_buffer -> archival); recall_buffer = summary
```

**The cognitive lineage** refines *what* enters the prompt. Park et al.'s **Generative Agents** (arXiv:2304.03442) keep a time-stamped natural-language **memory stream** and retrieve by a weighted salience score — `score = α_rec·decay(Δt) + α_imp·importance + α_rel·cos_sim` — combining exponential-decay **recency**, an LLM-rated **importance** (1–10), and embedding **relevance**; a periodic **reflection** pass synthesizes higher-level memories from clusters of low-level ones (covered in depth in [[consolidation-and-decay]]). **EM-LLM** (arXiv:2407.09450) supplies an explicit *episodic* tier: it segments the token stream into events at **Bayesian-surprise** spikes (jumps in next-token negative log-likelihood), then retrieves whole events by two-stage similarity plus **temporal contiguity** — giving effectively unbounded context with no fine-tuning.

**The production lineage** makes the write path stable. **Mem0** (arXiv:2504.19413) runs an **extract-then-reconcile** writer: each turn a cheap LLM pass extracts candidate facts and decides **add / update / delete** against existing memories (dedup + conflict resolution), so the prompt only ever carries a handful of *authoritative, current* facts rather than raw history. **LaMP** (arXiv:2304.11406) retrieves time-aware top-k items from a per-user profile and prepends them for zero-shot personalization on a frozen model.

## Cost / quality & when to use

These architectures trade **extra LLM round-trips and prompt tokens** for **persistence and consistency**. MemGPT-style paging adds **1–3 extra LLM calls per turn** (memory search, optional core edit, function-call parsing) on top of vector lookups; the token cost scales with how much paged content is injected. Generative-Agents retrieval is arithmetically cheap, but **importance rating is one LLM call per memory** and reflection is a periodic batch cost. The headline *positive* numbers come from Mem0: on long-conversation benchmarks it reports **~90% token savings and ~91% lower p95 latency** versus stuffing the full history into context, at competitive accuracy — because a small, reconciled memory set replaces a giant transcript. That is the concrete picture of "cheap and fast on local hardware."

**When it wins:** unbounded or multi-session interactions (companions, long-running research assistants, document QA over inputs that exceed the window), where consistency across time and bounded prompt size matter more than the per-turn write overhead. **When it doesn't:** single-shot, stateless queries pay all the write cost for no recall benefit — there, plain [[../04_retrieval_augmentation/rag-foundations.md]] over a static corpus is the right tool. **Honest failure modes:** (1) the whole MemGPT/Mem0 paradigm depends on the model **reliably emitting clean function-calls / fact extractions** — small local models (7B–14B) are measurably flakier here, which can force a more rule-based write path; (2) self-edited core memory can **drift or bloat**; (3) EM-LLM needs **logit/KV access**, so it is deeper than a black-box wrapper and only feasible when you own the inference loop on a locally-served open model; (4) aggressive consolidation **loses nuance**.

## How it augments a FROZEN local LLM

The concrete extra layer is a **memory OS** sitting at **L6**, between context assembly (L2) and the frozen forward pass. It **reads** the user query plus the current working set and **writes** three persistent stores: a fixed-size **core** block (persona + key facts, always prepended), a **recall** buffer (recent turns), and an **archival** vector/graph store (episodic + semantic). It exposes `page_in` / `page_out` / `edit_core` as tool calls (L7 routing dispatches them), and a token-budget watchdog triggers flush-to-summary at memory pressure. Adjacent layers: it draws retrieval from the same machinery as L2/RAG ([[../04_retrieval_augmentation/rag-as-virtual-memory.md]]); its write decisions (add/update/delete, importance) feed and are fed by the probabilistic layer (confidence on a stored fact — [[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]]); and on success it promotes durable items into the structured graph ([[memory-as-knowledge-graph.md]]) and compiles repeated procedures ([[continual-learning-without-retrain.md]]). This maps 1:1 onto the Cognos working/episodic/semantic split and the Wizard `save_memory` / `recall_memories` operations (see [[../15_prior_art_local_repos/wizard-erasmus.md]]).

## How to measure it

The central claim — *memory makes a frozen model smarter across time, not just longer-context* — is proven on **multi-session** benchmarks, not single-pass retrieval. Use **LoCoMo** (very-long multi-session dialogue QA) as the primary measure: report answer accuracy across sessions **vs a fixed-window baseline** and **vs full-history stuffing**, while logging **injected tokens** and **p95 latency** per turn (to reproduce Mem0's token/latency claim). Add **∞-Bench** and **LongBench** for long single-input recall (EM-LLM's regime), reporting accuracy vs the InfLLM retrieval baseline. The decisive ablation is **memory-on vs memory-off on the *same* query set with the *same* frozen model**, plus a tier ablation (core-only / +recall / +archival) to show each tier earns its cost. See [[../18_evaluation_and_measurement/ab-testing-and-ablations.md]].

## Connections

- Sibling docs: [[memory-as-knowledge-graph.md]] (structured/linked/defeasible store + spreading activation), [[consolidation-and-decay.md]] (the salience/decay/reflection mechanics referenced above), [[continual-learning-without-retrain.md]] (procedural tier = learning without weights), [[case-based-and-analogical-reasoning.md]] (retrieving past reasoning traces).
- Cross-group: [[../04_retrieval_augmentation/rag-as-virtual-memory.md]] (the read path is RAG; OS-paging analogy), [[../04_retrieval_augmentation/semantic-and-response-caching.md]], [[../12_context_management/working-set-and-eviction.md]] (eviction policy), [[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]].
- §16 metaphor: **Context window = RAM, vector/graph store = disk, the memory manager = the OS pager issuing page-faults** — defined once in [[../14_systems_software_lessons/operating-systems.md]] (this doc links back rather than re-deriving the paging metaphor per the brief's boundary ruling).
- §15 prior-art that realizes it: [[../15_prior_art_local_repos/cognos.md]] (memory subsystem: `src/memory/knowledge_base.{h,cpp}`, `memory_consolidator.{h,cpp}`), [[../15_prior_art_local_repos/wizard-erasmus.md]] (`save_memory`/`recall_memories` in `src/mcp/wizard_mcp_memory_tools.py`).
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [rag foundations](../04_retrieval_augmentation/rag-foundations.md)
- [rag as virtual memory](../04_retrieval_augmentation/rag-as-virtual-memory.md)
- [semantic and response caching](../04_retrieval_augmentation/semantic-and-response-caching.md)
- [working set and eviction](../12_context_management/working-set-and-eviction.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
## Sources

- C. Packer et al., **"MemGPT: Towards LLMs as Operating Systems,"** arXiv:2310.08560 — core/recall/archival tiers, self-paging tool calls, memory-pressure flush. *Caveat: self-paging reliability depends on strong function-calling; small local models are flakier.*
- J. S. Park et al., **"Generative Agents: Interactive Simulacra of Human Behavior,"** arXiv:2304.03442 — memory stream, recency×importance×relevance retrieval, reflection. *Caveat: importance ratings cost one LLM call/memory and are noisy; α-weights need per-domain tuning.*
- Z. Fountas et al., **"Human-inspired Episodic Memory for Infinite Context LLMs (EM-LLM),"** arXiv:2407.09450 — surprise-based event segmentation + temporal-contiguity retrieval; beats InfLLM on LongBench/∞-Bench. *Caveat: needs logit/KV access — not a pure prompt wrapper.*
- P. Chhikara et al., **"Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory,"** arXiv:2504.19413 — extract/reconcile (add/update/delete); reports ~90% token savings, ~91% lower p95 latency vs full-context. *Caveat: extraction is itself an LLM call; small models may mis-extract or wrongly overwrite.*
- A. Salemi et al., **"LaMP: When Large Language Models Meet Personalization,"** arXiv:2304.11406 — retrieval-based personalization from a user profile; ~12.2% avg zero-shot gain on a frozen model. *Caveat: cold-start weakness; depends on retriever quality.*
- Repo paths: `Cognos/src/memory/knowledge_base.{h,cpp}`, `Cognos/src/memory/memory_consolidator.{h,cpp}`; `Wizard_Erasmus/src/mcp/wizard_mcp_memory_tools.py` (`save_memory` L11, `recall_memories` L127).
