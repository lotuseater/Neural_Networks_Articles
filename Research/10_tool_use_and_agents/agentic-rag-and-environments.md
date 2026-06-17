# Agentic RAG, Tool Retrieval, and Acting Over Environments

## What it is

This doc covers the case where the agent loop acts not over a *fixed* set of tools and a *single* retrieval, but over a **large tool library** and **stateful environments** — and how to keep a frozen, small local model on-rails when the action space explodes. Two ideas dominate. First, **tool retrieval (RAG-over-tools)**: rather than stuffing every tool schema into the prompt, retrieve the top-k relevant tools per query by embedding similarity and expose only those. Second, **agentic RAG**: the model doesn't passively receive retrieved documents — it *decides* when to retrieve, *issues* the query as a tool call, *judges* the results, and re-retrieves if they're insufficient (the act-observe loop of [agent-loops](agent-loops.md) applied to a retriever and to live environments — browsers, file systems, databases, code sandboxes). The unifying frame is the syscall metaphor extended: **tool retrieval is the syscall-table lookup**, the environment is the **kernel's mutable state**, and each environment action is a **guarded syscall with a post-condition check**.

Why this matters specifically for a frozen local model: a small model has a *small context window* and *weak selection ability*. Both break exactly when the tool library is large (dozens to thousands of APIs) or the document corpus is big. Tool retrieval turns an intractable "choose among 1000 tools listed in a 50k-token prompt" into a tractable "choose among the 5 retrieved ones" — and *saves* tokens while doing it. This is often **net-cheaper** than the naive approach, not merely more accurate.

## How it works

**Tool retrieval / RAG-over-tools.** Build a local vector index over tool *descriptions* (the same embedding machinery as document RAG — see [rag-foundations](../04_retrieval_augmentation/rag-foundations.md)). Per query: embed the query, retrieve the top-k tool schemas, inject only those into the prompt.

```
index ← embed([tool.description for tool in registry])   # built once, offline
on query q:
    cand   ← index.search(embed(q), k=5)     # ms, local; the "syscall-table lookup"
    prompt ← base ⊕ schemas(cand)             # only k schemas, not the whole registry
    call   ← grammar_constrained(model, schemas(cand))
```

ToolLLM (Qin et al., arXiv:2307.16789) demonstrates this at the extreme — a neural API retriever lets a model "use" 16,000+ real-world APIs by never showing it more than a handful at a time. The honest ceiling: **retriever misses cap end-to-end accuracy** — a tool that isn't retrieved can never be called, so recall@k of the tool retriever is a hard upper bound on the agent. Tune k as a recall/context trade-off; a too-small k drops the needed tool, a too-large k re-floods the small model's context and its selection degrades again.

**Toolformer-in-spirit gating (when to call at all).** Before *which* tool, decide *whether* a tool is worth calling. Toolformer (Schick et al., arXiv:2302.04761) learned this by checking which API calls reduce next-token loss — but that *fine-tunes weights*, which is out of scope for a frozen model. The transferable benefit, achieved **without retraining**, is a cheap external **should-I-call-a-tool gate**: an embedding-similarity check between the query and tool descriptions (high max-similarity ⇒ a tool is relevant), or a tiny trained classifier, deciding per-prompt whether to invoke a tool at all. This is a Toolformer-in-spirit router as an extra layer — base weights frozen. (Cheapest-effective-gate is an open question: embedding similarity vs tiny classifier vs "let the model pick from the retrieved top-k.")

**Agentic RAG (active, self-judging retrieval).** Passive RAG retrieves once and hopes the chunks are relevant. Agentic RAG closes the loop: the model (or, better, a deterministic controller) *evaluates* retrieved evidence and decides to answer, re-query, or abstain. This is the same logic as Self-RAG (reflection tokens deciding *whether* and *how well* retrieval helped) and CRAG (a lightweight retrieval evaluator that triggers corrective web search when the local corpus is insufficient) — both detailed in [advanced-rag](../04_retrieval_augmentation/advanced-rag.md). Cast as an environment: retrieval is just one tool; the agent can equally issue a SQL query, read a file, or run code, judge the observation, and iterate.

**Environments and sandboxing.** When the "tool" mutates state — a shell, a browser, a database — two things change. (1) **Safety becomes structural, not optional**: an action can delete data, spend money, or exfiltrate secrets, so each environment action must be a *guarded* syscall — argument-validated, permission-checked, and with a **post-condition check** that the action did what was intended. (2) **Sandboxing is mandatory**: code runs in a subprocess/WASM/container jail with no network, a CPU/memory/time budget, and a read-only or scratch filesystem (the kernel-isolation discipline of [linux-kernel](../14_systems_software_lessons/linux-kernel.md) namespaces). Browser/computer use (WebArena, Zhou et al., arXiv:2307.13854) is the cautionary extreme: a high capability *ceiling* but **low present reliability** — open-web success rates are low and brittle, and small local models are weak at the visual/grounding steps. The local recommendation is unambiguous: prefer **constrained, templated automations** (act over the DOM / accessibility tree, not raw pixels; a fixed allow-list of actions; a verifier on every step) over open-ended autonomy. Do **not** hand a weak local model an open browser loop.

## Cost / quality & when to use

- **Latency / tokens.** Tool retrieval: one embedding lookup per query (milliseconds, local) and a *smaller* prompt — frequently net token-negative. Agentic RAG: each retrieve-judge cycle is a forward pass plus a retriever round-trip (cheap, local). Environment actions: highly variable — a SQL query is milliseconds; a browser page-load with a screenshot is seconds and compounds badly over long action chains.
- **Quality delta.** Tool retrieval keeps selection accurate *at scale* (the only way a small-context model touches thousands of APIs) but is bounded by retriever recall@k. Agentic RAG's corrective loop (CRAG-style) measurably lifts robustness when the first retrieval is poor, at the price of extra cycles. Browser/computer use: large capability gains *in principle*, low reliability *in practice* locally.
- **When it wins.** Large tool libraries (retrieval is essentially required); knowledge-grounded multi-hop tasks where first-shot retrieval is unreliable (agentic re-query); tasks only reachable through a live UI/DB.
- **When it doesn't.** A handful of tools fit in-context — skip the retriever's complexity. A single authoritative retrieval suffices — skip the agentic loop (the extra cycles only add latency). Open-web autonomy on a weak local model — currently a net loss; constrain or avoid.

## How it augments a FROZEN local LLM

The extra layer spans **L2 (context assembly)** — the tool/evidence retriever that decides *what schemas and documents enter the prompt* — and **L7 (routing/orchestration)** — the controller that runs the retrieve-judge-act cycle and enforces the sandbox/permission guards. It **reads**: the query, the tool index, the document corpus, and environment observations. It **writes**: the selected top-k schemas and evidence into L2 context, validated environment actions out to the sandbox, and judged results back into the loop state. Adjacent layers: it *reuses the embedding index* of [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) (tool retrieval *is* RAG over schemas); it *is driven by* [agent-loops](agent-loops.md) (the act-observe controller); it *delegates correctness checks* to L4 [self-verification](../07_neurosymbolic_and_verification/self-verification.md) (post-condition checks); and it *hands its hard safety boundary* to [guardrails-and-safety-filtering](guardrails-and-safety-filtering.md) (permission gating, sandbox policy). All frozen-model: the model only ever *chooses and judges*; retrieval, execution, and isolation are external.

## Connections

- Sibling: [agent-loops](agent-loops.md) (the controller that drives active retrieval/environment cycles), [function-calling-and-tools](function-calling-and-tools.md) (each retrieved schema is invoked as a structured call), [guardrails-and-safety-filtering](guardrails-and-safety-filtering.md) (sandboxing, tool-permission gating, the guarded-syscall post-condition).
- Cross-group: [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) and [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) (Self-RAG/CRAG — the active-retrieval pattern reused here over tools and environments), [rag-as-virtual-memory](../04_retrieval_augmentation/rag-as-virtual-memory.md) (retrieval-as-paging), [linux-kernel](../14_systems_software_lessons/linux-kernel.md) (namespaces ↔ sandbox isolation), [model-routing](../11_routing_cascades_ensembles/model-routing.md) (the should-I-call gate as a router).
- §16 metaphor: tool-retrieval-as-syscall-table-lookup; environment-as-kernel-mutable-state; each action a guarded syscall — see [operating-systems](../14_systems_software_lessons/operating-systems.md).
- §15 prior-art: the Wizard MCP server's large typed-tool surface retrieved/dispatched per task — `Wizard_Erasmus/src/mcp/wizard_mcp_server.py`; see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
## How to measure it

Central claim: **tool retrieval preserves selection accuracy as the library scales, and an active/corrective loop beats one-shot retrieval when first-shot recall is poor.** For tool retrieval: on a large-tool benchmark (ToolBench), plot **tool-selection accuracy and end-task success vs library size** for *retrieve-top-k* vs *list-all*, and report retriever **recall@k** as the accuracy ceiling; sweep `k` for the context/recall trade-off. For agentic RAG: on a multi-hop QA / open-domain set, compare passive RAG vs CRAG-style corrective retrieval on answer accuracy *and* added latency, especially on inputs where the first retrieval is deliberately weak. For environments: on WebArena (or a DOM-action subset), report task success *and* per-step failure rate for raw-pixel vs accessibility-tree grounding on a small local model — the inbox's open question on whether structured grounding closes enough of the reliability gap.

## Sources

- Qin et al., *ToolLLM: Facilitating LLMs to Master 16000+ Real-world APIs*, arXiv:2307.16789 — neural API retriever; **caveat:** end-to-end accuracy is capped by the retriever's recall@k.
- Schick et al., *Toolformer*, arXiv:2302.04761 — when/which-tool selection; transfer the *trigger signal* to a frozen-model gate, not the fine-tuning.
- Zhou et al., *WebArena: A Realistic Web Environment for Building Autonomous Agents*, arXiv:2307.13854 — **caveat:** open-web agent success rates are low/brittle, worse for small local models; constrain UI actions.
- Asai et al., *Self-RAG* (arXiv:2310.11511) and Yan et al., *Corrective RAG / CRAG* (arXiv:2401.15884) — active, self-judging retrieval (full treatment in [advanced-rag](../04_retrieval_augmentation/advanced-rag.md)).
- *ToolBench / ToolLLM code*, https://github.com/openbmb/toolbench.
- Repo: `Wizard_Erasmus/src/mcp/wizard_mcp_server.py` — a large typed tool surface dispatched per task (tool-table lookup in practice).
