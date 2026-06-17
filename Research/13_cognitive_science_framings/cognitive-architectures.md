# Cognitive Architectures (SOAR, ACT-R, CoALA) as the Control Layer

## 1. The source idea

A **cognitive architecture** is a *fixed* computational structure — proposed as a unified theory of cognition — into which task-specific knowledge is loaded. The two canonical symbolic architectures are **SOAR** (Laird, Newell, Rosenbloom) and **ACT-R** (John Anderson). Both share a deep commitment: cognition is the operation of a small set of fixed mechanisms over **long-term memory** and a transient **working memory**, and *learning* happens by changing the *contents* of memory, not the architecture.

**SOAR.** All long-term knowledge is **production rules** (if-conditions → then-actions). Behavior is a continual **decision cycle**: elaborate the current state, propose and evaluate **operators**, select one, apply it. The signature mechanism is the **impasse**: when SOAR *cannot decide* — no operator applies, or candidates tie, or an operator can't complete — it does not fail; it automatically creates a **subgoal** to resolve the impasse, recursively bringing more knowledge to bear. When the subgoal is resolved, **chunking** compiles the result into a *new production rule* that fires directly next time the same situation recurs, so the impasse never happens again. Impasses generate recursion; chunking turns deliberate problem-solving into automatic skill.

**ACT-R.** Splits long-term memory into **declarative** (facts, chunks, with sub-symbolic *activation* governing retrieval speed and success) and **procedural** (production rules). Its signature is **production compilation / proceduralization**: a sequence of deliberate retrieval-and-rule steps, once practiced, collapses into a *single* specialized production — the empirical basis of the **power law of practice** (the move from slow, declarative, step-by-step performance to fast, automatic, compiled performance). This is **System 2 → System 1** made mechanistic.

**CoALA** — *Cognitive Architectures for Language Agents* (Sumers, Yao, Narasimhan, Griffiths; arXiv:2309.02427) — is the modern synthesis that ports this vocabulary directly onto LLM agents. It specifies: **working memory** mediating all modules; long-term memory split into **episodic / semantic / procedural**; **internal actions** (reason, retrieve, learn) vs **external actions** (ground — act in the world/tools); and a **decision cycle**: *propose → evaluate → select → execute*. CoALA is the backbone that lets us speak about "extra layers around a frozen model" precisely.

(No SOAR/ACT-R/Anderson/Newell text sits in this repo's `Books/`; this draws on them as canonical cognitive science and on the inbox's mappings: CoALA arXiv:2309.02427; *Introduction to Soar* arXiv:2205.03854; *CogRec: Fusing LLMs and Soar* arXiv:2512.24113.)

The metaphor's force: the frozen LLM supplies the *associative, knowledge-laden* step — the thing SOAR/ACT-R were historically *bad* at (hand-coded knowledge). The architecture supplies what the LLM lacks: **an explicit decision cycle, an impasse signal, a procedural cache, and a control layer that learns without touching weights.** The architecture is the prefrontal-cortex-shaped scaffold; the LLM is the fast semantic engine plugged into it.

## 2. The mapping

| Cognitive-architecture concept | Concrete LLM-augmentation mechanism |
|---|---|
| Production rule (condition → action) | A cached **(situation → solution/plan)** entry: a verified prompt-template, tool-script, or reasoning skeleton keyed by retrieval |
| Decision cycle (propose→evaluate→select→apply) | The §17 **outer control loop** (CoALA's propose→evaluate→select→execute) wrapping each frozen-model call |
| **Impasse** (cannot decide) | A **low-decision-confidence** signal (metacognitive gate / high surprisal / verifier disagreement) → trigger to decompose |
| Subgoaling (impasse → recursive subgoal) | **Decompose** the stuck step into a sub-problem solved by a fresh frozen-model call (Least-to-Most / planner) |
| **Chunking / production compilation** | **Write a verified procedure to memory**: cache the solved (situation→solution) pair so future matches *skip* re-reasoning (10–100× saving) |
| Power law of practice (declarative → procedural) | **System-2 result becomes a System-1 reflex**: first solve via CoT; on the 3rd recurrence, retrieve the compiled procedure |
| Declarative memory + activation-based retrieval | A vector store with **spreading-activation** retrieval ([[memory-as-knowledge-graph]]) |
| Episodic / semantic / procedural LTM (CoALA) | Three memory stores: traces, facts, compiled procedures ([[long-term-memory-architectures]], [[continual-learning-without-retrain]]) |
| Internal vs external actions (CoALA) | reason/retrieve/learn (in-loop) vs **ground** = tool/RAG calls ([[function-calling-and-tools]]) |

## 3. What it donates

The reusable design move is the **impasse → subgoal → chunk** cycle as the *learning-and-control spine of the whole system* — and it is the single cleanest answer to the project's thesis ("learning without retraining"). Concretely: (1) detect an **impasse** (the controller sees low decision-confidence / surprise / verifier conflict); (2) **subgoal** — decompose and solve the stuck step with the frozen model; (3) **verify**; (4) **chunk** — write the verified (situation → solution) pair into a **procedural memory** that future matching inputs retrieve *instead of re-deriving*. The weights never change; the **procedural cache IS the learning**, and it grows monotonically. This is ACT-R proceduralization realized entirely outside the network — the JIT/PGO analogy of §14 (compile the hot reasoning path once, reuse it).

This donates two layers of the §4 stack at once: it **is** the L7 **control layer** (the decision cycle + escalation) and it writes the L6 **memory** (procedural store). CoALA's vocabulary is what makes the *whole corpus* speak coherently: every other technique doc can be placed as an *internal action* (reason/retrieve/learn) or an *external action* (ground) inside CoALA's decision cycle. It is the synthesis target the §17 architecture commits to.

## 4. Where it cashes out

- **[[continual-learning-without-retrain]]** (§05) — "learning via memory writes & procedure compilation vs weight updates" *is* chunking; this doc is its cognitive-science charter.
- **[[long-term-memory-architectures]]** / **[[memory-as-knowledge-graph]]** / **[[consolidation-and-decay]]** (§05) — the episodic/semantic/procedural stores and activation-based retrieval the cycle reads/writes.
- **[[case-based-and-analogical-reasoning]]** (§05) — retrieving a past solved case to reuse its trace is chunk retrieval; Buffer-of-Thoughts is a procedural cache by another name.
- **[[decomposition-and-prompt-as-program]]** (§01) — Least-to-Most / Plan-and-Solve are the *subgoaling* mechanism an impasse triggers.
- **[[agent-loops]]** (§10) — the planner/executor loop and the `cognitive_pulse` controller are the decision cycle; **[[model-routing]]** (§11) is operator selection / escalation.
- **[[dual-process-system12]]** (sibling) — chunking is the concrete bridge that converts a System-2 solution into a System-1 procedure; **[[predictive-processing-free-energy]]** (sibling) supplies one impasse signal (surprise); **[[global-workspace-and-blackboard]]** (sibling) — SOAR's working memory *is* a blackboard.
- **[[cognos]]** / **[[wizard-erasmus]]** (§15) — both repos already implement procedure compilation / `record_procedure` + `recall_procedure` and a decision controller: existing proof of impasse→chunk.

## 5. Honest limits

- **The headline negative result: cache pollution.** Chunking is learning, but it learns *whatever you commit* — store a **wrong** solution as a "rule" and it propagates the error to every future match, *confidently and fast*, with no surprise signal to catch it (the compiled path bypasses re-reasoning). A bad chunk is worse than no chunk. So every commit **must** pass a strong **verification gate** before it enters procedural memory, and entries need provenance, confidence, and decay/eviction (Ebbinghaus) so stale or low-value chunks fade. The open question is real: what verification is strong enough to commit without slowly degrading the store?
- **The impasse signal is only as good as the confidence estimate.** SOAR's impasse is a *crisp* symbolic condition (no operator applies); an LLM's "impasse" is a *fuzzy* low-confidence threshold subject to the **knowing–doing gap** — the model may *be* at an impasse without its self-report saying so, or may report false impasses. The trigger must be an **external** controller reading multiple signals (verifier disagreement, surprise, retrieval failure), not the model's own "I'm stuck."
- **Symbolic crispness vs neural fuzziness.** SOAR/ACT-R productions match on *exact* symbolic conditions; LLM chunk retrieval matches on *fuzzy* embedding similarity, so a chunk can fire on a *superficially* similar but semantically wrong situation. Procedural caches need tight match thresholds + an applicability check, or they mis-fire.
- **Historical context: the architectures were knowledge-acquisition-bottlenecked.** SOAR/ACT-R's classic weakness was that *someone had to hand-author the productions*. The LLM dissolves *that* bottleneck (it generates candidate procedures) — but trades it for the **verification** bottleneck above. We have moved the hard problem, not removed it.
- **Not every gain compiles.** Chunking helps **recurring** task structures; for genuinely novel one-off queries there is nothing to compile and the cache adds pure overhead (retrieval + miss). The payoff is workload-dependent (high recurrence → high savings).

## 6. Source

- J. Laird, A. Newell, P. Rosenbloom, "SOAR: An Architecture for General Intelligence," *Artificial Intelligence* 33 (1987); J. Laird, *The Soar Cognitive Architecture* (MIT Press, 2012); *An Introduction to the Soar Cognitive Architecture* — arXiv:2205.03854.
- J. R. Anderson et al., "An Integrated Theory of the Mind" (ACT-R), *Psychological Review* 111 (2004); Anderson, *How Can the Human Mind Occur in the Physical Universe?* (2007) — declarative/procedural memory, production compilation, power law of practice. A. Newell, *Unified Theories of Cognition* (1990). *Not in `Books/`*; foundational cognitive science.
- T. Sumers, S. Yao, K. Narasimhan, T. Griffiths, *Cognitive Architectures for Language Agents (CoALA)* — arXiv:2309.02427 (working memory; episodic/semantic/procedural LTM; internal vs external actions; propose→evaluate→select→execute). **The canonical synthesis.**
- *CogRec: Fusing LLMs and Soar* — arXiv:2512.24113 (impasse-as-LLM-trigger + chunking-as-learning worked example; **caveat**: chunked entries must be verified before commit).
- Repo prior art: `Cognos` / `Wizard_Erasmus` `record_procedure` + `recall_procedure` (procedure compilation already implemented) — see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).

## Connections

- Sibling cog-sci docs: [dual-process-system12](dual-process-system12.md) (chunking = System-2→System-1 bridge), [predictive-processing-free-energy](predictive-processing-free-energy.md) (surprise as an impasse signal), [global-workspace-and-blackboard](global-workspace-and-blackboard.md) (SOAR working memory = blackboard).
- Technique docs this informs: [continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md), [long-term-memory-architectures](../05_memory_and_continual/long-term-memory-architectures.md), [memory-as-knowledge-graph](../05_memory_and_continual/memory-as-knowledge-graph.md), [consolidation-and-decay](../05_memory_and_continual/consolidation-and-decay.md), [case-based-and-analogical-reasoning](../05_memory_and_continual/case-based-and-analogical-reasoning.md), [decomposition-and-prompt-as-program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md), [agent-loops](../10_tool_use_and_agents/agent-loops.md), [model-routing](../11_routing_cascades_ensembles/model-routing.md).
- Verification gate (guards chunk commits): [self-verification](../07_neurosymbolic_and_verification/self-verification.md), [argumentation-and-defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md).
- Prior art (procedure compilation already built): [cognos](../15_prior_art_local_repos/cognos.md), [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md), [what-is-already-built-vs-missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md).
- §16 metaphor: [time-and-mind](../16_metaphors_and_analogies/time-and-mind.md) (practice/durée ↔ compiled fast paths); §14 systems: [compilers](../14_systems_software_lessons/compilers.md) (chunking = JIT+PGO memoizing a hot reasoning path), [operating-systems](../14_systems_software_lessons/operating-systems.md) (procedural cache as a hot-path cache).
- §02 boundary case: [workflow-distillation-into-weights](../02_parameter_efficient_overlays/workflow-distillation-into-weights.md) — proceduralization (System-2→System-1) done *in the weights by gradient descent* rather than in an external procedural cache: same compile-the-deliberate-into-the-automatic move, opposite (weight-touching, non-reversible) substrate.
- Realized in §17: this *is* the control layer — [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md) (decide → write-memory) and [proposed-architecture](../17_synthesis_architecture/proposed-architecture.md) (L7 control + L6 procedural memory); CoALA vocabulary underpins [the-thesis](../00_overview/the-thesis.md).
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)