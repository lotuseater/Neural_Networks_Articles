# What Is Already Built vs What Is Missing — A Gap Analysis Across the Local Repos

## 1. What it is

This doc consolidates the three local prior-art repos — [Cognos](cognos.md) (C++ frozen-core orchestrator), [Wizard_Erasmus](wizard-erasmus.md) (Python MCP cognitive toolbox), and [context-reducer-lab](context-reducer-lab.md) (Rust context-economy bench) — into a single **coverage map against the synthesis spine (L0–L7) and the central thesis claims**. The purpose is to tell a builder, precisely, *which parts of the §17 architecture already exist as working code* (so they should be ported, not reinvented) and *which parts are missing, partial, or brittle* (so they are the real work left to do). Together the three repos already realize a large fraction of the architecture *without ever retraining base weights* — which is itself the strongest possible evidence for the thesis "intelligence can be added as an outer loop."

## 2. Coverage map: thesis claim → proven-by → status & gap

| Synthesis band / claim | Proven by (file) | Status | Gap to close |
|---|---|---|---|
| **L0** quantized weights + serving | (none in-repo; assumed external) | **Missing** | No repo manages quantization/serving; relies on a hosted frozen model. Cover via §06 (GGUF/vLLM). |
| **L1** decoding controller (constrained/contrastive/speculative) | — | **Missing** | No logit-level access over the hosted model → no §06 guided/DoLa/speculative decoding. |
| **L2** context assembly — retrieve / compress / cache | CRL `lib.rs` OperationIntent, `context_pack.rs`; Wizard `prepare_context`, `wm_*` | **Strong** | Have intent-typed reduction + scout pack + working memory. Missing: learned text compression (LLMLingua, §12) and cross-request semantic answer cache (§04). |
| **L3** reasoning — CoT / decompose / search | Cognos `IntuitiveRole.create_plan`; Wizard `multi_hypothesis`, `abductive_explain`, `counterfactual_reason` | **Partial** | Have planning + abductive/counterfactual single passes. Missing: Self-Consistency@N with adaptive stop, ToT/MCTS structured search (§01). |
| **L4** verification — neurosymbolic / CoVe / PRM | Cognos `AnalyticRole`, `ProbLogBridge`, `solver_bridge`; Wizard `self_verify_hook`, `add_defeater`/`get_defeaters` | **Strong** | Have external critique + ProbLog/solver + defeasible argumentation. Missing: process-reward-model reranking over multiple drafts (§07). |
| **L5** probabilistic belief + abstain — Jaynes dB | Cognos `JaynesianConfidence`/`BeliefEngine`/`EvidenceFusionEngine`→`FusionVerdict`; Wizard `wizard_db_reasoning.py` dB+Beta, `evidence_fusion`, `assess_action` | **Very strong** | The most complete band. Have dB calculus, Beta posteriors, Kalman fusion, abstain verdicts, calibration *logging*. Missing: the closed empirical re-fit (ECE/risk-coverage, conformal prediction, semantic entropy) — §08/§18. |
| **L6** memory read/write — episodic / procedural | Wizard `save_memory`/`recall_memories`, `spreading_activation`, `hebbian_strengthen`, `experience_replay`, `record_pattern_step` (ACT-R), impasses (SOAR); Cognos `knowledge_base`, `memory_consolidator`, `ontology_projection` | **Very strong** | Have structured editable memory, associative retrieval, Hebbian edges, sleep-like replay, compiled procedures, derived schemas. Missing: principled forgetting/interference control at scale, MemGPT-style paging tiers (§05). |
| **L7** routing / escalation | Wizard `metacognitive_route` (System-1/2), `smart_tool_gate_hook`; CRL `prototype_first`, `prompt_economics` | **Partial** | Have heuristic System-1/2 routing + cost gates + canary policy. Missing: *learned* router (RouteLLM), capability **cascade** to a stronger model, LoRA/skill hot-swap routing (§11). |
| **Control loop** admit→route→assemble→reason→verify→fuse→decide→write-memory→emit | Cognos `TeamOrchestrator.run_mission` (blackboard + fusion verdict); Wizard `run_cognitive_pulse` + hooks | **Strong** | The loop exists end-to-end in both repos with the decide-step external (not in-prompt). Missing: a single unified loop that composes *all* bands (the repos each cover a subset). |
| **Activation / representation engineering** | — | **Missing** | No steering vectors / SAE / task vectors (§03) — needs residual-stream access. |
| **Parameter-efficient overlays / editing** | Cognos `training/adapter_manager`, `trainer` (boundary) | **Boundary/partial** | Cognos has an adapter/trainer path (touches weights → flagged boundary per §02); pure-inference stack does not need it. |
| **Evaluation harness** | CRL `run_suite`/`op_compare`/reports; Cognos `eval_runner`; Wizard `calibration_log` | **Partial** | Have token/economy benchmarking + accuracy-by-level logging. Missing: standardized accuracy benches (GSM8K/BBH/GPQA), reliability diagrams, and per-layer ablation under stacking (§18). |

## 3. What the repos collectively PROVE

1. **The outer loop works without weight updates.** Cognos and Wizard both run admit→reason→verify→fuse→decide→write-memory with the **decision externalized** (`FusionVerdict` / `evidence_fusion` verdict), over a model whose weights are frozen. The "knowing–doing gap" is closed by a typed controller and by hooks that *force* tool use, not by asking the model to behave.
2. **The Bayesian/dB layer is real and is the differentiator.** Decibels-of-evidence, Beta posteriors, Kalman fusion, and abstain-by-separation exist in *both* a C++ and a Python implementation, with the Python one explicitly ported from the C++ one. This is the single most distinctive "extra layer" and it is already battle-tested code.
3. **Memory substitutes for retraining.** Compiled procedures (3×→COMPILED, self-pruning), spreading activation, Hebbian edges, sleep-like experience replay, defeasible revision, and analogical transfer give a frozen model genuine *continual learning* behavior (§05/§C) — all by writing/structuring memory, never by gradient steps.
4. **Context economy is a measurable, safety-typed discipline.** context-reducer-lab shows lossy reduction can be controlled with an intent policy and audited on real sessions, and that a scout context-pack is a measured win — the L2/L7 slice the cognitive repos don't focus on.
5. **The two cognitive repos are one coherent reference implementation, cross-pollinated by design.** `Cognos/docs/wizard_erasmus_to_cognos_cross_pollination_2026_05_13.md` records bidirectional borrowing (Wizard's hook plumbing → Cognos; Cognos's belief/fusion engines + fail-closed guard + SQLite cache → Wizard), so the architecture is validated twice and the ports are known to transfer.

## 4. What is missing / partial / brittle (the work left to do)

- **No capability cascade or learned routing (§11).** Everything routes *effort* within one frozen model; nothing escalates to a *stronger* model on low confidence (FrugalGPT/RouteLLM). The confidence signal to drive it (dB, fusion separation) already exists — the cascade just isn't wired.
- **No activation/representation layer (§03) and no decoding control (§06 L1).** Both require logit/residual access the MCP/orchestration layers lack over a hosted model. These are the cheapest-per-token levers (one vector-add/token) and are entirely absent — a clear high-ROI gap (with the §G anti-steerability caveat: 29–43% of samples can move the wrong way, so it needs gating + a read-monitor).
- **Calibration is logged but not closed.** Wizard's `calibration_log`/`get_calibration_stats` and Cognos's `eval_runner` collect the data, but neither ships a fitted reliability diagram, ECE, risk-coverage curve, conformal-prediction interval, or semantic-entropy estimator (§08/§18). The hand-set fusion priors and `assess_action` coefficients are therefore *defaults, not measured optima* — the honest, repeated caveat across both repos.
- **Heuristics where learned models belong.** `metacognitive_route` complexity = keyword match; `abductive_explain` plausibility = domain templates; embedding retrieval is optional and degrades to word-overlap. Robust semantic retrieval (rerankers, §04 advanced-RAG) and a learned difficulty classifier (§11) are the upgrade path.
- **Reasoning search is shallow.** Single-pass abduction/counterfactual + plan-critique; no Self-Consistency@N with adaptive stopping, no ToT/MCTS. The brief's own bound applies (Self-Consistency plateaus by N≈8; *unaided* self-correction can worsen logic — Huang et al. 2310.01798), so the missing piece is specifically *external-verifier-gated* sampling, not naive looping.
- **No unified loop spanning all bands.** Cognos covers L3–L6 + decide; Wizard covers L4–L7 + memory; CRL covers L2/L7. The §17 architecture's contribution is to compose *one* loop over *all* of them; today they are three partial loops.
- **Evaluation under stacking is unproven.** No repo demonstrates per-layer ablations on a standard accuracy benchmark, so "gains aren't additive" (§18) is acknowledged but not yet measured for this specific stack.

## 5. Lessons to port (the priority order for a builder)

1. **Port the dB/Beta/fusion core verbatim** (Wizard `wizard_db_reasoning.py` + Cognos `evidence_fusion.h`) — it's the differentiator and it's done.
2. **Port the memory stack** (structured memory + spreading activation + Hebbian + experience replay + compiled procedures) — continual learning without retraining, already working.
3. **Port the typed external controller** (Cognos `CognitiveBlackboard`/`FusionVerdict`; Wizard hooks) — the loop shape that closes the knowing–doing gap.
4. **Port the intent-typed context policy** (CRL `OperationIntent` + scout pack) for the L2 band.
5. **Then build what's missing, cheapest-ROI first:** a confidence-driven *capability cascade* (§11), a *calibration close-out* (ECE/risk-coverage/conformal, §08/§18), and — where residual access is available — a *gated steering layer* (§03). Add §01 external-verifier-gated Self-Consistency last, respecting the Huang/Snell bounds.

## Connections

- **Sibling prior-art:** [cognos.md](cognos.md), [wizard-erasmus.md](wizard-erasmus.md), [context-reducer-lab.md](context-reducer-lab.md).
- **Feeds the synthesis directly:** [../17_synthesis_architecture/proposed-architecture.md](../17_synthesis_architecture/proposed-architecture.md), [../17_synthesis_architecture/cheap-wins-first.md](../17_synthesis_architecture/cheap-wins-first.md), [../17_synthesis_architecture/composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md), [../17_synthesis_architecture/open-problems.md](../17_synthesis_architecture/open-problems.md).
- **Per-gap technique docs:** [../11_routing_cascades_ensembles/cascades-and-frugality.md](../11_routing_cascades_ensembles/cascades-and-frugality.md), [../11_routing_cascades_ensembles/model-routing.md](../11_routing_cascades_ensembles/model-routing.md), [../03_activation_representation_engineering/representation-engineering-survey.md](../03_activation_representation_engineering/representation-engineering-survey.md), [../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md), [../01_inference_time_reasoning/self-consistency-and-ensembles.md](../01_inference_time_reasoning/self-consistency-and-ensembles.md), [../01_inference_time_reasoning/self-improvement-loops.md](../01_inference_time_reasoning/self-improvement-loops.md), [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md).
- **§16 metaphor:** [../16_metaphors_and_analogies/jaynes-robot-inference-engine.md](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md).
- [peft overview](../02_parameter_efficient_overlays/peft-overview.md)
- [lora qlora](../02_parameter_efficient_overlays/lora-qlora.md)
- [adapters prefix llama adapter](../02_parameter_efficient_overlays/adapters-prefix-llama-adapter.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [model knowledge editing](../02_parameter_efficient_overlays/model-knowledge-editing.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
## Sources

- The three repos as cited in [cognos.md](cognos.md), [wizard-erasmus.md](wizard-erasmus.md), [context-reducer-lab.md](context-reducer-lab.md) — all file paths verified on disk.
- `Cognos/docs/wizard_erasmus_to_cognos_cross_pollination_2026_05_13.md` — bidirectional port record establishing the two cognitive repos as one coherent, twice-validated reference implementation.
- Cross-cutting bounds the gap analysis respects: J. Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet" (arXiv:2310.01798) — *unaided* self-correction can worsen logic; C. Snell et al., "Scaling LLM Test-Time Compute Optimally…" (arXiv:2408.03314) — test-time compute can beat a 14× larger model but the long-thinking variant needs training (boundary). **Caveat:** "proven" here means *demonstrated running in these repos*, not *benchmarked against SOTA on a public accuracy suite*; the missing evaluation-under-stacking (§18) is itself one of the listed gaps, so the coverage map states capability presence, not measured win-size.
