# Taxonomy Map: The Whole Field on One Page

This is the **flat map of every technique family** in the corpus — one table per group, each row a
technique with a one-line intent and a pointer to its full treatment. It is deliberately a *catalogue*,
not a flow: where the [README](../README.md) gives the dependency graph (what must come before what)
and the [cost-quality cheat-sheet](cost-quality-cheatsheet.md) ranks by ROI, this map answers a single
question — *"what is the universe of moves available, and which band does each occupy?"* Scan it to
locate a technique; follow the link for the mechanism, numbers, and caveats.

The **band** column uses the L0–L7 stack (L0 weights/runtime · L1 decoding · L2 context · L3 reasoning
· L4 verification · L5 belief/abstain · L6 memory · L7 routing/orchestration; boundary cases sit
beside the stack because they touch weights). Groups are ordered as in the manifest.

## §01 Inference-time reasoning — *run the engine more, and in better shapes* (L3)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Chain / Tree / Graph of Thought | Make latent reasoning explicit; search over thought structures for puzzles | [chain-tree-graph-of-thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md) |
| Test-time compute scaling | Spend more inference on hard items; compute-optimal allocation, latency-aware | [test-time-compute-scaling](../01_inference_time_reasoning/test-time-compute-scaling.md) |
| Self-improvement loops | ReAct / Reflexion / Self-Refine — iterate *with grounding* (+ the Huang caveat) | [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) |
| Self-consistency & ensembles | Sample many traces, aggregate; adaptive stop; debate, Mixture-of-Agents | [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| Decomposition / prompt-as-program | Least-to-Most, PAL, Self-Ask, Plan-and-Solve — break the problem down | [decomposition-and-prompt-as-program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) |

## §02 Parameter-efficient overlays — *the boundary cases that touch weights* (beside the stack)

| Technique | Intent (one line) | Doc |
|---|---|---|
| PEFT overview | The "no full retrain" boundary; economics of tiny swappable deltas | [peft-overview](../02_parameter_efficient_overlays/peft-overview.md) |
| LoRA / QLoRA | Low-rank weight-deltas as detachable skill cartridges; finetune 65B on one GPU | [lora-qlora](../02_parameter_efficient_overlays/lora-qlora.md) |
| Adapters / Prefix / LLaMA-Adapter | Additive PEFT branch; bottleneck modules, soft prefixes | [adapters-prefix-llama-adapter](../02_parameter_efficient_overlays/adapters-prefix-llama-adapter.md) |
| When overlays vs pure inference | The decision rule: when a tiny trained overlay beats staying inference-only | [when-overlays-vs-pure-inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md) |
| Model knowledge editing | ROME / MEMIT / MEND / SERAC — surgical fact edits and their forgetting risk | [model-knowledge-editing](../02_parameter_efficient_overlays/model-knowledge-editing.md) |

## §03 Activation / representation engineering — *the residual stream as a control panel* (beside the stack)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Steering vectors | CAA / ITI / RepE / ActAdd — add a direction at one layer to shift behaviour | [steering-vectors](../03_activation_representation_engineering/steering-vectors.md) |
| Task & function vectors | Add / negate / compose skills by activation arithmetic | [task-and-function-vectors](../03_activation_representation_engineering/task-and-function-vectors.md) |
| SAE & feature steering | Sparse-autoencoder dictionary features for interpretable, named control | [sae-and-feature-steering](../03_activation_representation_engineering/sae-and-feature-steering.md) |
| Representation-engineering survey | The unifying view + the reliability ceiling (anti-steerability, OOD) | [representation-engineering-survey](../03_activation_representation_engineering/representation-engineering-survey.md) |

## §04 Retrieval augmentation — *control what the model sees* (L2)

| Technique | Intent (one line) | Doc |
|---|---|---|
| RAG foundations | Retrieve-then-read, chunking, embeddings, rerankers — the baseline | [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) |
| Advanced RAG | HyDE, query rewrite, Self-RAG, CRAG, RAPTOR, GraphRAG — gated upgrades | [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) |
| RAG as virtual memory | The OS-paging analogy: working set, prefetch, eviction | [rag-as-virtual-memory](../04_retrieval_augmentation/rag-as-virtual-memory.md) |
| Semantic & response caching | Embedding-keyed whole-answer cache — the page-cache for answers | [semantic-and-response-caching](../04_retrieval_augmentation/semantic-and-response-caching.md) |

## §05 Memory & continual — *how a frozen model "learns" across sessions* (L6)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Long-term memory architectures | MemGPT/Letta, Generative Agents, EM-LLM — paged episodic memory | [long-term-memory-architectures](../05_memory_and_continual/long-term-memory-architectures.md) |
| Memory as a knowledge graph | Structured, linked, *defeasible* memory + spreading activation | [memory-as-knowledge-graph](../05_memory_and_continual/memory-as-knowledge-graph.md) |
| Consolidation, decay & replay | Experience replay, Ebbinghaus decay, Hebbian edges — keep memory fast | [consolidation-and-decay](../05_memory_and_continual/consolidation-and-decay.md) |
| Continual learning without retrain | "Learning" via memory writes + procedure compilation (10–100× on repeats) | [continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md) |
| Case-based & analogical reasoning | Retrieve past solved cases / traces; Buffer-of-Thoughts; analogical transfer | [case-based-and-analogical-reasoning](../05_memory_and_continual/case-based-and-analogical-reasoning.md) |

## §06 Decoding & speed — *the engine and its decoding controller* (L0 / L1)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Quantization & formats | GGUF/AWQ/GPTQ/NF4/EXL2 — quality ↔ VRAM ↔ speed; the 4-bit sweet spot | [quantization-and-formats](../06_decoding_and_speed/quantization-and-formats.md) |
| Serving & throughput | vLLM/PagedAttention, SGLang, continuous batching, parallelism | [serving-and-throughput](../06_decoding_and_speed/serving-and-throughput.md) |
| Speculative & parallel decoding | Medusa, EAGLE, lookahead — lossless single-stream speedups | [speculative-and-parallel-decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md) |
| Guided & constrained decoding | Grammar/JSON-constrained output — 100% structural validity | [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) |
| Contrastive decoding | DoLa / CD — factuality and coherence for (almost) free | [contrastive-decoding](../06_decoding_and_speed/contrastive-decoding.md) |
| KV cache & prompt cache | The working memory of decoding; prefix caching, StreamingLLM | [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) |

## §06b Long context without retraining — *make the window bigger, frozen* (L2)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Position interpolation & YaRN | RoPE scaling / NTK-aware / YaRN — unlock 32k–128k (tiny adapt step, flagged) | [position-interpolation-and-yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md) |
| Training-free extension | Self-Extend, LM-Infinite, attention-sinks/StreamingLLM, dynamic-NTK | [training-free-extension](../06b_long_context_without_retraining/training-free-extension.md) |
| Long-context retrieval & recall | Lost-in-the-middle, needle-in-haystack, chunk-and-route vs native long-ctx | [long-context-retrieval-and-recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md) |

## §07 Neurosymbolic & verification — *is the output actually right?* (L4)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Program-aided & solvers | PAL, Logic-LM, Z3/SMT/CAS, ProbLog bridge — offload the formal part | [program-aided-and-solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) |
| Self-verification | CoVe, process-reward models, verifier-reranking — solver-free checking | [self-verification](../07_neurosymbolic_and_verification/self-verification.md) |
| Type-checking as verification | A "type system" / grammar for reasoning; the cheapest verification tier | [type-checking-as-verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md) |
| Argumentation & defeasible | Defeaters, grounded extensions, AGM belief revision — reconcile conflicts | [argumentation-and-defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md) |

## §08 Probabilistic / Bayesian layer — *a calibrated belief, and an abstain gate* (L5)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Jaynes foundations | Plausible reasoning, product/sum rules, MaxEnt, evidence in decibels | [jaynes-foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md) |
| Calibration & uncertainty | Calibration, semantic entropy, conformal prediction, selective prediction | [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) |
| Evidence fusion | Kalman/Bayesian fusion of many weak signals into one belief | [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md) |
| Confidence in decibels | The dB scale as the know-what-you-don't-know gate + abstention | [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) |

## §09 Prompt / program optimization — *compile the prompt against a metric* (L3 / L7)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Auto-prompting | APE, OPRO, EvoPrompt, ProTeGi — automatic prompt search | [auto-prompting](../09_prompt_program_optimization/auto-prompting.md) |
| DSPy & compile | Programs you *compile*; signatures, bootstrapped demos, MIPRO optimizers | [dspy-and-compile](../09_prompt_program_optimization/dspy-and-compile.md) |
| TextGrad | Textual backprop; prompts and artifacts as differentiable programs | [textgrad-and-gradient-of-text](../09_prompt_program_optimization/textgrad-and-gradient-of-text.md) |

## §10 Tool use & agents — *give the engine external organs* (L7, into L3/L4)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Function calling & tools | Tool/function calling, code interpreter, JSON-schema returns | [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md) |
| Agent loops | ReAct loops, planner-executor, the external-controller (cognitive_pulse) pattern | [agent-loops](../10_tool_use_and_agents/agent-loops.md) |
| Agentic RAG & environments | Agents acting over retrieval/environments; sandboxing | [agentic-rag-and-environments](../10_tool_use_and_agents/agentic-rag-and-environments.md) |
| Guardrails & safety filtering | Input/output validation, Llama-Guard/NeMo, jailbreak & injection defense | [guardrails-and-safety-filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) |

## §11 Routing, cascades & ensembles — *pick the right compute for the query* (L7)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Model routing | RouteLLM, metacognitive System-1/2 routing, difficulty-aware dispatch | [model-routing](../11_routing_cascades_ensembles/model-routing.md) |
| Cascades & frugality | FrugalGPT, cheap-first, escalate-on-low-confidence | [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) |
| Mixture-of-agents | Layered ensembles; when ensembling pays (and when it regresses) | [mixture-of-agents](../11_routing_cascades_ensembles/mixture-of-agents.md) |
| Skill & adapter routing | LoRA hot-swap, LoRAHub, S-LoRA — pick the *skill*, not the model | [skill-and-adapter-routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) |

## §12 Context management — *budget the scarcest resource: the window* (L2)

| Technique | Intent (one line) | Doc |
|---|---|---|
| Prompt compression | LLMLingua, Selective Context, gist/ICAE — fit more into fewer tokens | [prompt-compression](../12_context_management/prompt-compression.md) |
| context-reducer-lab lessons | Keep/Compact/Digest/Artifact/Omit, OperationIntent, prompt economics | [context-reducer-lab-lessons](../12_context_management/context-reducer-lab-lessons.md) |
| Working set & eviction | Register-allocation & paging for the prompt: slots, eviction, prefetch | [working-set-and-eviction](../12_context_management/working-set-and-eviction.md) |

## §13 Cognitive-science framings — *the control-layer vocabulary* (mostly L7)

| Framing | Intent (one line) | Doc |
|---|---|---|
| Dual-process (System 1/2) | Fast path vs deliberation — the gain is in the *switch* | [dual-process-system12](../13_cognitive_science_framings/dual-process-system12.md) |
| Global workspace & blackboard | GWT / Society of Mind → multi-agent orchestration on shared state | [global-workspace-and-blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md) |
| Predictive processing / free energy | Surprise-driven compute: high surprisal ⇒ rethink or retrieve | [predictive-processing-free-energy](../13_cognitive_science_framings/predictive-processing-free-energy.md) |
| Cognitive architectures | ACT-R / SOAR — procedure compilation, impasse-driven subgoaling | [cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md) |

## §14 Systems-software lessons — *a battle-tested pattern library for the loop* (maps to all bands)

| Lesson | Intent (one line) | Doc |
|---|---|---|
| Operating systems | Paging↔RAG, cgroups↔token budget, interrupts/syscalls↔tools, OOM↔eviction | [operating-systems](../14_systems_software_lessons/operating-systems.md) |
| Linux kernel | eBPF↔verified skill injection, LKMs↔hot-plug skills, namespaces↔isolation, VFS | [linux-kernel](../14_systems_software_lessons/linux-kernel.md) |
| Compilers | IR/SSA↔thought-IR, passes↔pruning, JIT+PGO↔memoized reasoning, regalloc, types | [compilers](../14_systems_software_lessons/compilers.md) |

## §15 Prior-art local repos — *working proof, not greenfield* (the whole stack, realized)

| Repo | Intent (one line) | Doc |
|---|---|---|
| Cognos | Dual-role orchestration, FusionVerdict, dB belief engine, ProbLog, blackboard | [cognos](../15_prior_art_local_repos/cognos.md) |
| Wizard_Erasmus | The full cognitive-tool inventory with file paths — a reference implementation | [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) |
| context-reducer-lab | Context-pack, prompt-reduce strategies, prototype-first, workflow-batch | [context-reducer-lab](../15_prior_art_local_repos/context-reducer-lab.md) |
| What's built vs missing | Gap analysis: what these repos prove vs what is left to build | [what-is-already-built-vs-missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md) |

## §16 Metaphors & analogies — *intuition pumps, each bound to a mechanism* (generators, not evidence)

| Bank | Intent (one line) | Doc |
|---|---|---|
| Jaynes' robot | The reasoning robot; consistency desiderata as design constraints | [jaynes-robot-inference-engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) |
| Physics & games | Feynman path-integral ↔ marginalize over paths; verification-as-game | [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) |
| Time & mind | Bergson *durée* ↔ latency-aware; Camus/Sisyphus ↔ bounded rationality & abstention | [time-and-mind](../16_metaphors_and_analogies/time-and-mind.md) |
| Myth, literature & magic | Oz, Castaneda, Lem, Alice — framings for memory, agents, transformation | [myth-literature-and-magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) |
| Inspiration bank | The running index: every metaphor ⇒ mechanism ⇒ band ⇒ caveat | [inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md) |

## §17 Synthesis architecture — *commit to one design* (the whole stack)

| Doc | Intent (one line) | Doc |
|---|---|---|
| Proposed architecture | THE layered design: frozen core + L0–L7 augmentation stack | [proposed-architecture](../17_synthesis_architecture/proposed-architecture.md) |
| Cheap wins first | ROI-ordered roadmap: Zero-shot-CoT → SC@N=4 → CoVe → memory → routing → steering | [cheap-wins-first](../17_synthesis_architecture/cheap-wins-first.md) |
| Composition & control loop | admit→route→assemble→reason→verify→fuse→decide→write-memory→emit | [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md) |
| Open problems | 6 unresolved issues (self-correction limits, steering, eval-under-stacking, cost…) | [open-problems](../17_synthesis_architecture/open-problems.md) |

## §18 Evaluation & measurement — *you cannot claim a gain you cannot measure* (underpins all)

| Doc | Intent (one line) | Doc |
|---|---|---|
| Benchmarks & tasks | MMLU/GSM8K/BBH/GPQA/HumanEval/IFEval/LongBench; contamination & saturation | [benchmarks-and-tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md) |
| A/B testing & ablations | Per-layer ablations, paired A/B, seed variance, "gains aren't additive" | [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) |
| Calibration & selective eval | Brier/ECE, reliability diagrams, risk-coverage curves | [calibration-and-selective-eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md) |
| Cost-quality & latency eval | tokens/$/latency accounting, the Pareto front, the cheat-sheet made reproducible | [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md) |
| Regression harness | Golden-set + snapshot so an augmentation can't silently regress; LLM-judge caveats | [regression-harness](../18_evaluation_and_measurement/regression-harness.md) |

## How to use this map

- **Locating a technique?** Find its group heading, scan the intent column, follow the link.
- **Designing a stack?** This map lists levers *independently*; the bands tell you the order of
  assembly (bottom-up) and the [README graph](../README.md) tells you the hard dependencies. The map
  does **not** imply the techniques are additive — they are not (see the non-additivity caveat in
  [§11 mixture-of-agents](../11_routing_cascades_ensembles/mixture-of-agents.md) and
  [§18 ab-testing](../18_evaluation_and_measurement/ab-testing-and-ablations.md)).
- **Choosing *what to spend on*?** Cross-reference the [cost-quality cheat-sheet](cost-quality-cheatsheet.md),
  which re-sorts these same techniques by quality-delta-per-token.

## Connections

- The argument for the map's shape: [the-thesis.md](the-thesis.md).
- The reader's entry point: [executive-summary.md](executive-summary.md).
- ROI re-ranking of the same techniques: [cost-quality-cheatsheet.md](cost-quality-cheatsheet.md).
- The metaphor index that parallels this catalogue:
  [§16 inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md).
- The dependency graph (distinct from this flat map): [README](../README.md).

## Sources

This map is an index over the manifest (`research/_brief/DOC_MANIFEST.json`); every row's authority
is its linked doc, where the mechanism, numbers, and citations live.
