# Wizard_Erasmus — The Full Cognitive-Tool Inventory as a Reference Implementation

## 1. What it is

**Wizard_Erasmus** (`C:/Users/Oleh/Documents/GitHub/Wizard_Erasmus`) is the most complete on-disk realization of this corpus's thesis: it makes a *frozen* coding assistant (Claude / Codex, used purely at inference time) measurably smarter by wrapping it in an MCP "cognitive toolbox" plus a hook layer that injects the right tool at the right moment. Nearly every L3–L7 technique in the synthesis spine has a concrete Python implementation here, backed by a SQLite belief/memory store (`.wizard_erasmus.sqlite`, `.wizard_project_graph.db`). Where [cognos.md](cognos.md) proves the architecture is *buildable in C++*, Wizard_Erasmus proves it is *operational as a daily augmentation layer* over a model whose weights are never touched. It is also where Cognos's `BeliefEngine`/`EvidenceFusionEngine` were ported to Python (provenance recorded in-code, e.g. `evidence_fusion` is "ported from Cognos EvidenceFusionEngine"; `assess_action` "ported from Cognos `probability.cpp:138-190`").

The cognitive tools are registered in `src/mcp/wizard_mcp_server.py` (9,100+ lines) via a `@tool(name, description, schema, required)` decorator, with the heavy logic factored into `wizard_mcp_reasoning_tools.py`, `wizard_mcp_memory_tools.py`, `wizard_mcp_cognitive_tools.py`, `wizard_db_reasoning.py`, `wizard_db_graph.py`, and `wizard_db_working_memory.py`. Hooks under `src/mcp/*_hook.py` fire on `UserPromptSubmit`/`PreToolUse`/`PostToolUse`/`Stop` to *force* the model to consult these tools.

## 2. Capability inventory (the full toolbox, with file paths)

| Cognitive capability | Exact file path (+ key symbol) | Research idea / group it realizes |
|---|---|---|
| **dB ↔ probability core** — `_db_to_probability`, `_probability_to_db` (`db = 10·log10(p/(1−p))`), Beta(α,β) variance & 95% credible interval | `src/mcp/wizard_db_reasoning.py:13-58` | §08 confidence-in-decibels, Jaynes foundations |
| **Bayesian confidence / hypotheses** — `create_hypothesis_set`, `update_hypothesis_evidence` (additive dB + Beta update), `get_calibration_stats` | `src/mcp/wizard_db_reasoning.py:70-271`; tool `bayesian_confidence` in `wizard_mcp_reasoning_tools.py:12` | §08 calibration-and-uncertainty, confidence-in-decibels |
| **Multi-hypothesis tracking with memory priors** — `multi_hypothesis` (scores competing hypotheses, adds a memory-derived `_memory_bonus`) | `src/mcp/wizard_mcp_reasoning_tools.py:125-291` | §01 self-consistency/ensembles; §08 belief |
| **Evidence fusion (Kalman) → verdict** — `tool_evidence_fusion` fuses `{grounded_answer, needs_replan, stop_or_abstain}`, emits `deliver/replan/abstain` | `src/mcp/wizard_mcp_server.py:2827-2890` (`_kalman_update`) | §08 evidence-fusion; the §4 **decide** step |
| **Action risk assessment** — `assess_action` → success/harm/expected-utility, destructive-verb penalty (+0.55 harm) | `src/mcp/wizard_mcp_server.py:2897` | §08 decision theory; §10 guardrails |
| **Defeasible argumentation** — `add_defeater`/`get_defeaters` (rebutting/undercutting/undermining), `memory_revise` (AGM-style revision), `validate_memory` | `src/mcp/wizard_mcp_reasoning_tools.py:664-791` | §07 argumentation-and-defeasible |
| **Abductive explanation (IBE)** — `abductive_explain`: ranks hypotheses by `0.30·explanatory + 0.15·simplicity + 0.30·plausibility + 0.10·testability + 0.15·cost`, converts score→dB; domain templates + memory/schema boosts | `src/mcp/wizard_mcp_reasoning_tools.py:458-600` | §07 verification; §01 reasoning; §08 belief |
| **Counterfactual reasoning** — `tool_counterfactual_reason` ("what-if" for root-cause) | `src/mcp/wizard_mcp_server.py:6214-6388` | §01 reasoning; §07 verification |
| **ACT-R compiled procedures** — `record_pattern_step` (3× successes → **COMPILED**), `get_compiled_patterns` (gated by `fail_count·2 < success_count`), `recall_procedure`, `find_matching_pattern` | `src/mcp/wizard_db_reasoning.py:274-400`; tools `record_procedure`/`recall_procedure` at `wizard_mcp_reasoning_tools.py:293/322` | §05 continual-learning; §13 cognitive-architectures (ACT-R) |
| **System-1/2 metacognitive routing** — `tool_metacognitive_route`: fast (compiled procedure) vs slow (deliberative), uses "3 dB per experience" domain confidence | `src/mcp/wizard_mcp_server.py:6068-6193`; `log_metacognitive_decision` | §11 model-routing; §13 dual-process |
| **SOAR-style impasses** — `create_impasse`, `set_impasse_subgoal`, `resolve_impasse` (compiles resolution → procedural memory), `find_similar_impasse` (embedding similarity) | `src/mcp/wizard_db_reasoning.py:403-519`; tool `detect_impasse` at `reasoning_tools.py:379` | §13 cognitive-architectures (SOAR); §05 memory |
| **Spreading-activation retrieval** — `spreading_activation` (decay 0.7, min-activation 0.05, max 20 nodes over `memory_edges`) | `src/mcp/wizard_db_graph.py:133-196` | §05 memory-as-knowledge-graph |
| **Hebbian edge learning** — `hebbian_strengthen` ("fire together → wire together", `co_activation_count`, weight cap 5.0) | `src/mcp/wizard_db_graph.py:199-232` | §05 consolidation-and-decay |
| **Knowledge-graph traversal & centrality** — `traverse_knowledge_graph`, `memory_centrality`, `add_bidirectional_edge` | `src/mcp/wizard_db_graph.py:13-265` | §05 memory-as-knowledge-graph |
| **Experience replay (sleep-like consolidation)** — `tool_experience_replay`: mines recurring patterns from recent episodes (min-freq 2), writes semantic summaries, discovers + auto-links implicit associations | `src/mcp/wizard_mcp_server.py:6390-6470` | §05 consolidation-and-decay, continual-learning |
| **Analogical transfer (Gentner structure-mapping)** — `tool_analogical_transfer`: matches *relations* not surface features, cross-project search, schema/relation-pattern recall | `src/mcp/wizard_mcp_server.py:7062-7250` | §05 case-based-and-analogical-reasoning |
| **Structured editable memory** — `save_memory` (type/title/content/category/keywords/confidence/source), `recall_memories`, `link_memories`, `decay_memories` (Ebbinghaus), `delete_memory` | `src/mcp/wizard_mcp_memory_tools.py:11-265` | §05 long-term-memory, consolidation-and-decay |
| **Working memory (capacity-limited)** — `wm_load`, `wm_set`, `wm_get`, `wm_update_relevance`, `wm_clear` | `src/mcp/wizard_db_working_memory.py:11-120` | §12 working-set-and-eviction |
| **Context preparation / dedup** — `prepare_context` (relevance-ranked memory pack with compaction, schema examples, capping) | `src/mcp/wizard_mcp_cognitive_tools.py:10-220` | §12 context-management; §04 retrieval |
| **Cognitive control loop (the pulse)** — `run_cognitive_pulse`: intent-normalize → infer action/domain → memory scan → compiled-pattern match → required-tool emit | `src/mcp/pulse_core.py:244` + `cognitive_pulse_hook.py` | §10 agent-loops; §17 control loop |
| **Self-verification gate** — `self_verify_hook.py`, `confidence_check`, `reflect`, `check_antipatterns` | `src/mcp/self_verify_hook.py`, `wizard_mcp_cognitive_tools.py:223-560` | §07 self-verification; §01 self-improvement |
| **Caveat/hedge enforcement** — `caveat_hedge_hook.py` (forces honesty about low-confidence claims) | `src/mcp/caveat_hedge_hook.py` | §08 selective prediction; §18 calibration |
| **Error recall / diagnosis memory** — `error_recall_hook.py`, `error_memory_hook.py`, `error_triage_hook.py` | `src/mcp/error_*_hook.py` | §05 memory; §10 agent error handling |
| **Spaced review / calibration logging** — `schedule_review`, `spaced_review`, `log_calibration`/`resolve_calibration`, Brier-style accuracy by level | `src/mcp/wizard_db_reasoning.py:202-271` | §18 calibration; §08 confidence |
| **Guardrail / cost gates** — `smart_tool_gate_hook.py`, `large_read_to_ben_hook.py`, `premature_stop_hook.py`, `not_green_stop_hook.py` | `src/mcp/*_hook.py` | §10 guardrails-and-safety; §12 context economy |
| **Cross-instance memory & broadcast** — `broadcast_memory`, `receive_broadcasts`, `cross_project_search` | `src/mcp/wizard_db_instances.py`, server tools | §05 memory; §10 multi-agent |

## 3. What it PROVES

- **A frozen model "learns" by writing memory + compiling procedures — no weight update.** `record_pattern_step` increments a success counter and, at **3 successes**, flips `compiled=True`; `metacognitive_route` then takes the *fast path* and hands the model the cached steps instead of re-deriving them. Failed procedures self-prune via `fail_count·2 < success_count`. This is the §05/§C "ACT-R compiled procedures → 10–100× savings" claim, working, gated, and self-correcting.
- **Jaynes' decibel calculus is practical and unifying.** Confidence is dB everywhere (`update_hypothesis_evidence` adds likelihood-dB and updates a Beta posterior; `metacognitive_route` uses "3 dB per past experience"; `abductive_explain` converts an IBE score to dB). One linear, additive currency threads §07, §08, §11, and §13 together — exactly the brief's "single most distinctive extra layer."
- **Defeasible, revisable belief is implementable over a frozen model.** `add_defeater` attaches rebutting/undercutting/undermining defeaters to any memory or hypothesis; `get_defeaters` then *lowers* effective confidence ("this belief has N active defeaters"); `memory_revise` performs AGM-style revision. The model's "knowledge" is non-monotonic and editable without retraining — the §07 argumentation thesis in code.
- **Spreading activation + Hebbian edges make retrieval associative, not just vector-similar.** `spreading_activation` propagates activation across `memory_edges` with geometric decay; `hebbian_strengthen` thickens edges between co-recalled memories. Retrieval improves with use — a continual-learning effect from memory structure alone (§05).
- **"Sleep" consolidation abstracts episodes into semantics.** `experience_replay` mines recurring keyword patterns across recent episodes, writes `semantic` summaries, links them back to source episodes, and discovers implicit associations — the episodic→semantic transfer §05 describes, automated.
- **The controller forces the loop; it doesn't ask the model to be disciplined.** Hooks (`cognitive_pulse_hook`, `smart_tool_gate_hook`, `self_verify_hook`, `caveat_hedge_hook`, `not_green_stop_hook`) inject `additionalContext` on `UserPromptSubmit`/`PreToolUse` and *block* premature stops — closing the knowing–doing gap structurally (§10, §17).

## 4. Gap vs this research

- **Heuristics where the corpus wants learned models.** `metacognitive_route`'s complexity classifier is keyword-based ("rewrite/redesign" → high); `abductive_explain`'s plausibility starts from hand-written domain templates; `assess_action`'s coefficients are constants. These are reasonable priors, but §11/§18 call for *learned* routers (RouteLLM-style) and *empirically calibrated* weights — the data is being logged (`calibration_log`, `metacognitive_decisions`) but a closed re-fitting loop isn't demonstrated end-to-end.
- **Lexical fallbacks dominate when embeddings are absent.** `find_similar_impasse`, `recall_procedure`, and `abductive_explain` degrade to word-overlap scoring when the embedding model isn't loaded. Robust semantic retrieval (rerankers, §04 advanced-RAG) is partial.
- **Calibration is logged but not reported as ECE/risk-coverage.** `get_calibration_stats` gives accuracy-by-level (HIGH/MEDIUM/LOW); it does not yet produce reliability diagrams or accuracy-on-answered curves (§18 calibration-and-selective-eval).
- **No activation/representation layer and no decoding control.** Like Cognos, control is at the orchestration/prompt band; there are no steering vectors (§03) and no constrained/contrastive decoding (§06) — those require logit/residual access the MCP layer doesn't have over a hosted frozen model.
- **Ensembling is single-pass.** `multi_hypothesis` ranks hypotheses but the loop doesn't run Self-Consistency@N with adaptive stopping or Mixture-of-Agents (§01, §11) over multiple sampled drafts.

## 5. Lessons to port

1. **One confidence currency: decibels.** Adopt `wizard_db_reasoning.py`'s dB↔p↔Beta core verbatim as the §08 substrate so every layer (route, fuse, abstain, calibrate) speaks the same additive scale.
2. **Compile procedures with a success threshold and a prune rule.** The "3× → COMPILED, `fail·2<success` → keep" rule is a tiny, robust continual-learning primitive (§05) that any agent loop can bolt on.
3. **Attach defeaters to beliefs, and let them lower effective confidence at read time.** This makes memory non-monotonic cheaply (§07) — far simpler than re-deriving belief sets.
4. **Make retrieval associative via a memory graph + Hebbian co-activation.** Spreading activation over learned edges (§05) beats pure vector recall for "what's related to what I just used."
5. **Enforce the loop with hooks, not etiquette.** `UserPromptSubmit`/`PreToolUse` injection + `Stop`-blocking is how Wizard makes the frozen model *actually* verify and abstain (§10, §17). The cross-pollination doc in Cognos shows these hooks (graphify scout, dedup, ben-thread reuse) are portable.

## Connections

- **Sibling prior-art:** [cognos.md](cognos.md) (the C++ upstream of the belief/fusion engines), [context-reducer-lab.md](context-reducer-lab.md), [what-is-already-built-vs-missing.md](what-is-already-built-vs-missing.md).
- **Realizes / informs technique docs:** [../08_probabilistic_bayesian_layer/confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md), [../08_probabilistic_bayesian_layer/evidence-fusion.md](../08_probabilistic_bayesian_layer/evidence-fusion.md), [../07_neurosymbolic_and_verification/argumentation-and-defeasible.md](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md), [../05_memory_and_continual/memory-as-knowledge-graph.md](../05_memory_and_continual/memory-as-knowledge-graph.md), [../05_memory_and_continual/consolidation-and-decay.md](../05_memory_and_continual/consolidation-and-decay.md), [../05_memory_and_continual/continual-learning-without-retrain.md](../05_memory_and_continual/continual-learning-without-retrain.md), [../05_memory_and_continual/case-based-and-analogical-reasoning.md](../05_memory_and_continual/case-based-and-analogical-reasoning.md), [../11_routing_cascades_ensembles/model-routing.md](../11_routing_cascades_ensembles/model-routing.md), [../10_tool_use_and_agents/agent-loops.md](../10_tool_use_and_agents/agent-loops.md), [../13_cognitive_science_framings/cognitive-architectures.md](../13_cognitive_science_framings/cognitive-architectures.md), [../13_cognitive_science_framings/dual-process-system12.md](../13_cognitive_science_framings/dual-process-system12.md).
- **§16 metaphor:** [../16_metaphors_and_analogies/jaynes-robot-inference-engine.md](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md).
- [test time compute scaling](../01_inference_time_reasoning/test-time-compute-scaling.md)
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [steering vectors](../03_activation_representation_engineering/steering-vectors.md)
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [sae and feature steering](../03_activation_representation_engineering/sae-and-feature-steering.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [semantic and response caching](../04_retrieval_augmentation/semantic-and-response-caching.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
- [function calling and tools](../10_tool_use_and_agents/function-calling-and-tools.md)
- [agentic rag and environments](../10_tool_use_and_agents/agentic-rag-and-environments.md)
- [guardrails and safety filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md)
- [skill and adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [operating systems](../14_systems_software_lessons/operating-systems.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [physics and games](../16_metaphors_and_analogies/physics-and-games.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [benchmarks and tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md)
- [ab testing and ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
- [regression harness](../18_evaluation_and_measurement/regression-harness.md)
## Sources

- Repo: `C:/Users/Oleh/Documents/GitHub/Wizard_Erasmus` (Python MCP server + hooks over a SQLite store; C++ `team_app` is a separate UI). All paths/symbols verified on disk.
- `src/mcp/wizard_db_reasoning.py` — dB↔p↔Beta core (L13-58); hypotheses & calibration (L70-271); ACT-R procedures (L274-400, `compiled` at L311, prune at L353); SOAR impasses (L403-519).
- `src/mcp/wizard_db_graph.py` — `spreading_activation` (L133, decay 0.7), `hebbian_strengthen` (L199, cap 5.0), `traverse_knowledge_graph`, `memory_centrality`.
- `src/mcp/wizard_mcp_reasoning_tools.py` — `bayesian_confidence`, `multi_hypothesis`, `abductive_explain` (L458, IBE weights L572-578), `add_defeater`/`get_defeaters` (L748-791), `memory_revise`, `detect_impasse`, calibration tools.
- `src/mcp/wizard_mcp_server.py` — `evidence_fusion` (L2827, "ported from Cognos EvidenceFusionEngine"), `assess_action` (L2897, "ported from Cognos `probability.cpp:138-190`"), `metacognitive_route` (L6068), `counterfactual_reason` (L6214), `experience_replay` (L6390), `analogical_transfer` (L7062, cites Gentner structure-mapping).
- `src/mcp/wizard_mcp_memory_tools.py`, `wizard_db_working_memory.py`, `wizard_mcp_cognitive_tools.py`, `pulse_core.py`, and `src/mcp/*_hook.py` — memory, working-memory, context-prep, and the hook control layer.
- Provenance & portability of the hook layer: `Cognos/docs/wizard_erasmus_to_cognos_cross_pollination_2026_05_13.md`.
- Theory anchors the code names: E. T. Jaynes, *Probability Theory* (2003); J. Anderson, *ACT-R*; A. Newell, *SOAR / Unified Theories of Cognition* (1990); D. Gentner, "Structure-Mapping" (Cognitive Science, 1983); AGM belief revision (Alchourrón, Gärdenfors, Makinson, 1985). **Caveat:** several scores (complexity class, plausibility templates, fusion priors) are heuristic constants and the embedding path is optional — Wizard proves the *mechanisms* run and compose, not that each constant is empirically optimal; the calibration logs exist to close that loop but the repo does not yet ship the fitted result.
