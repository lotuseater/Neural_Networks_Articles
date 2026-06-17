# Global Workspace Theory, the Blackboard, and Society of Mind as Multi-Agent Orchestration

## 1. The source idea

Three lineages converge on one architectural insight: **intelligence as coordinated specialists sharing a common workspace**, not a single monolithic reasoner.

**Global Workspace Theory (GWT)** — Bernard Baars (1988), elaborated by Stanislas Dehaene's neuronal-global-workspace account — models the mind as a large set of fast, parallel, *unconscious* specialist processors competing to place their content on a shared **global workspace**. Only the winning content crosses a narrow **broadcast bottleneck** and is made globally available to all other specialists; that broadcast *is* the functional signature of conscious access. The architecture's purpose is **serialization and integration**: parallel specialists generate locally, but a single coherent state is selected and shared so the whole system acts on one thing at a time.

**The Blackboard architecture** — born in the Hearsay-II speech-understanding system (Erman, Hayes-Roth, Lesser, Reddy, 1980) and formalized by Nii (1986) — is GWT as engineering. Independent **knowledge sources** (specialists) watch a shared, structured **blackboard** data structure; when one sees a state it can advance, it posts a partial hypothesis; a **control/scheduler** decides which knowledge source acts next. Solutions are built **incrementally and opportunistically** by many narrow experts contributing to common state — no expert sees the whole problem, no expert talks directly to another; *all coordination is through the blackboard.*

**Society of Mind** — Marvin Minsky (1986) — pushes the thesis to its limit: a mind is a **society of agents**, each individually mindless, whose *interaction* produces intelligence. There is no central self; competence is emergent and distributed. "Intelligence as a society, not a soul."

The repo has no Minsky/Baars text in `Books/`; this doc draws on these as canonical cognitive science and on the inbox's direct LLM mappings (*Theater of Mind* arXiv:2604.08206, *Blackboard multi-agent* arXiv:2507.01701 and arXiv:2510.01285, *Revisiting Multi-Agent Debate* arXiv:2505.22960).

The metaphor's force: **a frozen LLM is one fast specialist** — and the cheapest way to get more competence without touching weights is to instantiate the *same* frozen model many times under different roles and let them collaborate over a **shared blackboard with a broadcast bottleneck**, exactly the GWT/Hearsay-II pattern. Multi-agent orchestration is not a new idea; it is a 40-year-old cognitive architecture.

## 2. The mapping

| Cognitive-science concept | Concrete LLM-augmentation mechanism |
|---|---|
| Global workspace / blackboard (shared conscious state) | An explicit in-memory **working-memory data structure** (a dict/log/scratchpad) all model calls read and write (L6→L2) |
| Specialist / knowledge source / agent | The frozen model invoked under a distinct system prompt (proposer, skeptic, retriever, math-solver, verifier) — *interchangeable instances*, one engine |
| Broadcast bottleneck (only the winner becomes global) | A **controller** that selects which posted contribution to broadcast into the next cycle's shared context |
| Opportunistic, incremental hypothesis building (Hearsay-II) | Iterative cycles: each round, the most-applicable specialist advances the partial solution on the blackboard |
| Control/scheduler deciding who acts next | A tiny orchestration policy (§17 controller) picking the next specialist by state — not another big LLM call if avoidable |
| Society of Mind: competence from interaction of simple agents | **Multi-agent debate**: roles propose/critique/revise; an arbiter converges them |
| No direct agent-to-agent messaging (all via blackboard) | Avoids O(N²) message-passing; N specialists share **one** state → linear coordination |
| Attention/access as a scarce serial resource | The bottleneck is also a **budget**: only one broadcast per cycle bounds token blow-up |

## 3. What it donates

The reusable design move is the **shared-blackboard-with-broadcast-bottleneck** as the *working-memory substrate of the whole loop*. Concretely: represent working memory as an explicit, inspectable data structure (not buried in an ever-growing prompt), let frozen-model specialist calls read/write it, and put a **single controller** at the bottleneck that decides what becomes globally visible next. This is the **assemble** stage of the §17 outer loop and the L6↔L2 coupling — it is where retrieval, partial reasoning, critiques, and tool results are integrated into one coherent state before the next reasoning step.

Two properties make it valuable beyond "run several agents." First, **linear coordination cost**: routing all communication through one blackboard avoids the quadratic explosion of every-agent-talks-to-every-agent, and the bottleneck doubles as a *token budget* (one broadcast/cycle). Second, **modularity without weight changes**: new competence is added by writing a new system prompt (a new knowledge source), never by retraining — the model stays frozen and the "society" grows by configuration. This is the cognitive-science motivation for the entire multi-agent / orchestration family (the same pattern as a workflow orchestrator with a shared scratchpad).

## 4. Where it cashes out

- **[[mixture-of-agents]]** (§11) — MoA's layered ensembles where each layer's agents read the previous layer's aggregated outputs *is* a blackboard with a broadcast bottleneck between layers.
- **[[agent-loops]]** (§10) — the planner/executor + shared scratchpad pattern, and the `cognitive_pulse` controller, are Hearsay-II's control/scheduler instantiated.
- **[[self-consistency-and-ensembles]]** (§01) — multi-agent debate and Mixture-of-Agents live here; the GWT lens explains the coordination substrate they need.
- **[[long-term-memory-architectures]]** and **[[memory-as-knowledge-graph]]** (§05) — the blackboard is short-term working memory; it pages to/from episodic/semantic long-term memory (the cache-hierarchy cross-link to OS paging).
- **[[cognitive-architectures]]** (sibling) — SOAR's working memory *is* a blackboard; CoALA names this layer explicitly ("working memory" mediating all modules).
- **[[cognos]]** and **[[wizard-erasmus]]** (§15) — both local repos already implement a **blackboard** + dual-role generate/critique orchestration; this is existing proof, not greenfield.

## 5. Honest limits

- **The headline negative result: debate often does *not* beat equal-budget self-consistency.** *Revisiting Multi-Agent Debate as Test-Time Scaling* (arXiv:2505.22960) and the systematic MAD study (the inbox's `mad-159` survey) find multi-agent debate is frequently **no better** than spending the same token budget on plain self-consistency — and can be *worse* when generation diversity is low. For a *small local model*, agents tend to **echo each other** (low diversity), so the N×R cost buys little. Effectiveness is **conditional** on (a) genuine role/sampling diversity and (b) a real arbitration rule — absent those, do not pay for debate.
- **Shared memory amplifies errors (groupthink).** The blackboard's strength — one broadcast reaches everyone — is also its danger: a single specialist's mistake, once broadcast, **poisons all** subsequent specialists. Naive shared state can converge the whole society onto one agent's hallucination. Mitigation: a *skeptic* role and a verification gate before a hypothesis is broadcast, not after.
- **The broadcast bottleneck adds serialization latency.** GWT's bottleneck is deliberately serial; for short tasks the coordination overhead (specialists waiting their turn, multiple cycles) can exceed any quality gain. The open question (inbox) is real: does the bottleneck cost more serialization than it saves in coordination quality for short inputs? Often, for easy queries, a single forward pass wins — which is why this layer must be **gated behind the dual-process router** and fired only on hard, low-confidence inputs.
- **GWT is a theory of *access/consciousness*, not of *correctness*.** Broadcasting a contribution makes it globally available; it does not make it *true*. The analogy gives you integration and serialization, not verification — you still need an explicit L4 check.
- **"Emergent intelligence from mindless agents" oversells small ensembles.** Minsky's emergence is an aspiration; with a handful of identical frozen instances you get *diversity-limited* aggregation, not genuine societal emergence. Treat it as variance reduction + role specialization, not magic.

## 6. Source

- B. Baars, *A Cognitive Theory of Consciousness* (1988); S. Dehaene, *Consciousness and the Brain* (2014) — Global Workspace Theory & the neuronal global workspace. *Not in `Books/`*; foundational cognitive science.
- L. Erman, F. Hayes-Roth, V. Lesser, D. Reddy, "The Hearsay-II Speech-Understanding System," *ACM Computing Surveys* 12(2), 1980; H. P. Nii, "Blackboard Systems," *AI Magazine*, 1986 — the blackboard architecture.
- M. Minsky, *The Society of Mind* (1986) — society-of-agents thesis. (See also the inbox's popular treatment, "Society of Mind: The 50-Year-Old Blueprint for AI Agents.")
- *Theater of Mind: A Cognitive Architecture Based on Global Workspace Theory* — arXiv:2604.08206 (direct GWT→LLM: central broadcast hub + specialist agents, event-driven loop).
- *Exploring Advanced LLM Multi-Agent Systems Based on Blackboard Architecture* — arXiv:2507.01701; *LLM-Based Multi-Agent Blackboard System* — arXiv:2510.01285.
- *Revisiting Multi-Agent Debate as Test-Time Scaling* — arXiv:2505.22960 (**caveat**: debate often ≈ equal-budget self-consistency; worse at low diversity). Plus the MAD systematic study (`mad-159`).

## Connections

- Sibling cog-sci docs: [cognitive-architectures](cognitive-architectures.md) (working memory = blackboard; CoALA), [dual-process-system12](dual-process-system12.md) (gate debate behind the difficulty router), [predictive-processing-free-energy](predictive-processing-free-energy.md) (surprise decides *when* to convene the society).
- Technique docs this informs: [mixture-of-agents](../11_routing_cascades_ensembles/mixture-of-agents.md), [agent-loops](../10_tool_use_and_agents/agent-loops.md), [agentic-rag-and-environments](../10_tool_use_and_agents/agentic-rag-and-environments.md), [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md).
- Memory substrate: [long-term-memory-architectures](../05_memory_and_continual/long-term-memory-architectures.md), [memory-as-knowledge-graph](../05_memory_and_continual/memory-as-knowledge-graph.md), [working-set-and-eviction](../12_context_management/working-set-and-eviction.md).
- Prior art (already implements a blackboard): [cognos](../15_prior_art_local_repos/cognos.md), [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).
- §16 metaphor: [myth-literature-and-magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) (framings for many-agent societies); §14 systems: [operating-systems](../14_systems_software_lessons/operating-systems.md) (the blackboard pages to long-term memory like a cache hierarchy).
- Realized in §17: the **assemble** stage and the controller of [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md); L6↔L2 in [proposed-architecture](../17_synthesis_architecture/proposed-architecture.md).
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)