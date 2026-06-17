# Cognos — A C++ Reference Implementation of the Frozen-Core + Reasoning-Loop Architecture

## 1. What it is

**Cognos** (`C:/Users/Oleh/Documents/GitHub/Cognos`) is a native C++ cognitive system built *around* a frozen local language model. It treats the LLM as a fixed inference engine (`src/runtime/local_model_runtime.h`, with a `NativeTrainer` responder) and wraps it in exactly the "outer loop" this corpus argues for: a dual-role orchestrator that **drafts, critiques, executes, fuses evidence, and decides {answer | replan | abstain}** — all without touching base weights. Its most important property for us is that it is *not a paper*: the Bayesian belief engine, the Kalman-style evidence fusion, the dual System-1/System-2 roles, the symbolic ProbLog/solver bridges, and the ontology-to-analytics projection are real, compiled, tested C++. Cognos is therefore the single strongest piece of evidence that the §17 proposed architecture is *buildable*, and it is the upstream source from which Wizard_Erasmus ([wizard-erasmus.md](wizard-erasmus.md)) ported its dB-confidence and evidence-fusion tools (the port provenance is recorded in-code, e.g. "ported from Cognos `probability.cpp:138-190`").

## 2. Capability inventory

| Capability | Exact file path | Research idea / group it realizes |
|---|---|---|
| **Dual-role orchestration** — `IntuitiveRole` (System 1: plan/draft/synthesize), `AnalyticRole` (System 2: review/critique/belief snapshot), `ActionExecutor` | `src/orchestration/team_orchestrator.h` (classes at L162/L183/L209), `team_orchestrator.cpp` | §13 dual-process; §01 self-improvement (generate→critique loop); §07 external verification |
| **Cognitive blackboard** — shared `CognitiveBlackboard` with `evidence_cards`, `belief_state`, `plan_history`, `review_history`, `execution_history`, `fusion_trace` | `src/orchestration/team_orchestrator.h:89-128` | §13 global-workspace / blackboard; §10 agent loops |
| **Evidence fusion → verdict** — `EvidenceFusionEngine::fuse()` produces `FusionVerdict {DeliverGroundedAnswer, ReplanBeforeAnswer, StopOrAbstain}` via Kalman-style sensor fusion | `src/orchestration/evidence_fusion.h`, `evidence_fusion.cpp` | §08 evidence fusion; §11 escalate/abstain; the §4 **decide** step |
| **Jaynesian dB belief engine** — `JaynesianConfidence` (`prob_to_db`, `db_to_prob`, `update_belief`, `get_evidence_weight`); `BeliefEngine` over `Belief{probability, confidence_db, alpha, beta, source_reliability}` | `src/core/probability.h`, `src/core/probability.cpp` | §08 Jaynes foundations, confidence-in-decibels, calibration |
| **Action risk assessment** — `BeliefEngine::assess_action()` → `ActionRiskAssessment{success_probability, harm_probability, expected_utility, should_execute}` | `src/core/probability.cpp:138-190` | §08 decision theory; §10 guardrails / tool gating |
| **ProbLog probabilistic-logic bridge** — `ProbLogBridge::evaluate_model()`, `assess_action()`, `assess_visual_scene()` calling a Python ProbLog helper | `src/logic/problog_bridge.h/.cpp`, `tools/problog_bridge.py` | §07 program-aided / neurosymbolic (ProbLog) |
| **Symbolic solver bridge** — `LogicSolverBridge` for SAT/constraint offload | `src/logic/solver_bridge.h/.cpp` | §07 SAT/SMT offload |
| **Ontology-driven projection (Φ:O→M)** — `induce_hierarchy` (Floyd-Warshall closure + 3-colour acyclicity), `fact_forming_nodes`, `derive_schemas_from_edges` | `src/memory/ontology_projection.h/.cpp` | §05 memory-as-knowledge-graph; §07 type/schema checking |
| **Structured, dB-weighted memory** — `KnowledgeBase` with typed edges, `confidence_db`, `truth_status`, `supersedes_id`, episodic commit | `src/memory/knowledge_base.h/.cpp` | §05 long-term memory, KG memory, consolidation |
| **Prefix cache per role** — `PromptPrefixCache::get_or_create(role)` | `src/orchestration/team_orchestrator.h:153` | §06 KV/prefix caching; §12 context management |
| **Memory consolidation / decay** | `src/training/memory_consolidator.h/.cpp` | §05 consolidation-and-decay |
| **Eval runner & corpus audit** | `src/training/eval_runner.h`, `src/training/corpus_audit.h` | §18 evaluation-and-measurement |

## 3. What it PROVES

Cognos demonstrates, in running code, several of this corpus's central claims:

- **The "decide" step can be an explicit external controller, not an in-prompt self-judge.** `EvidenceFusionEngine::fuse()` takes structured `SensorReading`s (channel, hypothesis, value, uncertainty) and runs a Kalman update per hypothesis, then ranks `{grounded_answer, needs_replan, stop_or_abstain}` and emits a `FusionVerdict`. The decision lives outside the model, closing the "knowing–doing gap" the brief warns about. The default `FusionState` (grounded 0.45±0.45, replan 0.25±0.50, abstain 0.15±0.55) shows priors that *favour caution until evidence accumulates*.
- **Jaynes' decibel scale is a practical confidence currency.** `JaynesianConfidence` implements `db = 10·log10(p/(1−p))` and additive evidence updates exactly as §08 prescribes; beliefs additionally carry a Beta(α,β) so uncertainty is first-class. This is the concrete artifact behind "confidence in decibels as the know-what-you-don't-know signal."
- **System 1 and System 2 can be two roles over the *same* frozen model.** `IntuitiveRole` and `AnalyticRole` share a `LocalModelRuntime` but use different prompt prefixes and different post-processing (the analytic role additionally invokes `BeliefEngine`, `ProbLogBridge`, `LogicSolverBridge`). A `ReviewDecision{Approve, Modify, ReplanStep, Stop}` gates progression. This is dual-process routing without a second model.
- **Neurosymbolic offload is real and bounded.** The `ProbLogBridge` shells out to Python ProbLog with sanitized atoms and returns calibrated `execute_probability`/`harm_probability`; `assess_action` in pure C++ provides a fast keyword-heuristic fallback (destructive verbs → +0.55 harm) when ProbLog is unavailable. This is the §07 "offload the parts a solver does better, keep a cheap fallback" pattern.
- **Memory can be derived, not just stored.** `ontology_projection` computes analytic structures (hierarchies, indicators, relation schemas) *from* the KB graph as pure read-only views, per Stryzhak/Yaremenko/Gorborukov 2025 — evidence that a frozen model's "world model" can be a queryable graph plus derived projections rather than weights.

## 4. Gap vs this research

- **Single-model, single-process.** Cognos's dual roles share one runtime; it does not implement §11 *model* routing/cascades (a cheap model that escalates to a stronger one) — both roles are the same local model. The escalation it has is *effort* escalation (replan iterations), not *capability* escalation.
- **No semantic cross-request cache or RAG paging.** `PromptPrefixCache` is intra-session prefix reuse; there is no GPTCache-style answer cache ([../04_retrieval_augmentation/semantic-and-response-caching.md](../04_retrieval_augmentation/semantic-and-response-caching.md)) and no working-set/eviction RAG model ([../04_retrieval_augmentation/rag-as-virtual-memory.md](../04_retrieval_augmentation/rag-as-virtual-memory.md)).
- **Calibration is structural, not yet empirically tuned.** The fusion priors and `assess_action` weights are hand-set constants. There is an `eval_runner` and a `calibration`-style log, but the docs don't show a closed Brier/ECE loop that re-fits those constants from outcomes (the §18 / §08 calibration discipline is implied but not demonstrated end-to-end).
- **Verification breadth is shallow.** The analytic critique + ProbLog gate is one verification pass; it does not implement Process-Reward-Model reranking or Chain-of-Verification ([../07_neurosymbolic_and_verification/self-verification.md](../07_neurosymbolic_and_verification/self-verification.md)) over multiple sampled drafts.
- **Activation/representation layer absent.** No steering vectors or SAE features ([../03_activation_representation_engineering/steering-vectors.md](../03_activation_representation_engineering/steering-vectors.md)); control is entirely at the prompt/orchestration band, never the residual stream.

## 5. Lessons to port

1. **Make the controller a typed state machine, not a prompt.** The `FusionVerdict`/`ReviewStatus` enums and the `CognitiveBlackboard` struct are the reusable shape for §17's outer loop: every stage reads/writes named fields, and the terminal decision is an enum the harness branches on — never "the model says it's confident."
2. **Carry uncertainty, not just a point estimate, everywhere.** Every `Belief`, `SensorReading`, and `EvidenceCard` pairs a value with an uncertainty/`confidence_db`. This is what lets fusion compute a *separation* between hypotheses and abstain when it's small.
3. **Ship a heuristic fallback beside every symbolic call.** `assess_action`'s pure-C++ keyword model backs the ProbLog bridge so the loop degrades gracefully when Python/ProbLog is missing — a pattern §07 and §10 should adopt for every external tool.
4. **Derive analytic structure from the memory graph (Φ:O→M).** `ontology_projection` shows memory hierarchies/schemas can be *computed* monotonically from edges rather than hand-maintained — a cheap way to give a frozen model structured "understanding" that updates as memory grows.
5. **Default priors should favour abstention.** Cognos seeds "deliver" below 0.5 and lets evidence raise it; this bakes the §08 selective-prediction stance into the initial state.

## Connections

- **Sibling prior-art:** [wizard-erasmus.md](wizard-erasmus.md) (the Python port of Cognos's belief/fusion engines, with the full tool inventory), [context-reducer-lab.md](context-reducer-lab.md), [what-is-already-built-vs-missing.md](what-is-already-built-vs-missing.md).
- **Realizes / informs technique docs:** [../08_probabilistic_bayesian_layer/evidence-fusion.md](../08_probabilistic_bayesian_layer/evidence-fusion.md), [../08_probabilistic_bayesian_layer/jaynes-foundations.md](../08_probabilistic_bayesian_layer/jaynes-foundations.md), [../08_probabilistic_bayesian_layer/confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [../07_neurosymbolic_and_verification/program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md), [../13_cognitive_science_framings/dual-process-system12.md](../13_cognitive_science_framings/dual-process-system12.md), [../13_cognitive_science_framings/global-workspace-and-blackboard.md](../13_cognitive_science_framings/global-workspace-and-blackboard.md), [../17_synthesis_architecture/composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md).
- **§16 metaphor:** [../16_metaphors_and_analogies/jaynes-robot-inference-engine.md](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) — Cognos's `BeliefEngine` *is* Jaynes' reasoning robot rendered in C++.
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [self consistency and ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md)
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [rag foundations](../04_retrieval_augmentation/rag-foundations.md)
- [rag as virtual memory](../04_retrieval_augmentation/rag-as-virtual-memory.md)
- [guided and constrained decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [self verification](../07_neurosymbolic_and_verification/self-verification.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [agent loops](../10_tool_use_and_agents/agent-loops.md)
- [cascades and frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [operating systems](../14_systems_software_lessons/operating-systems.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [physics and games](../16_metaphors_and_analogies/physics-and-games.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
## Sources

- Repo: `C:/Users/Oleh/Documents/GitHub/Cognos` (C++17, CMake). Key paths cited above, all verified on disk.
- `src/orchestration/team_orchestrator.h` — `IntuitiveRole`/`AnalyticRole`/`ActionExecutor`, `CognitiveBlackboard`, `ReviewStatus`, `MissionReport`, `PromptPrefixCache`.
- `src/orchestration/evidence_fusion.h` — `FusionVerdict`, `FusionState` defaults, `EvidenceFusionEngine::fuse`.
- `src/core/probability.h` + `probability.cpp:138-190` — `JaynesianConfidence`, `BeliefEngine`, `assess_action`.
- `src/logic/problog_bridge.h` — `ProbLogBridge` (model eval, action & visual-scene assessment); `tools/problog_bridge.py`.
- `src/memory/ontology_projection.h` — Φ:O→M operator; header cites Stryzhak, Yaremenko, Gorborukov (2025) on ontology-driven projection; `induce_hierarchy` uses Floyd-Warshall transitive closure + three-colour DFS acyclicity.
- `docs/wizard_erasmus_to_cognos_cross_pollination_2026_05_13.md` — records the two-way borrowing between Cognos and Wizard_Erasmus.
- E. T. Jaynes, *Probability Theory: The Logic of Science* (CUP, 2003) — the dB-evidence and plausible-reasoning foundation Cognos implements. **Caveat:** the fusion priors and `assess_action` coefficients are hand-tuned constants; Cognos provides the *mechanism* for calibration (eval runner, dB updates) but the repo does not demonstrate a closed empirical re-fitting loop, so treat the specific numbers as defaults, not measured optima.
