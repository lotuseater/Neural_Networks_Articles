# The Proposed Architecture: A Frozen Core Wrapped in an Eight-Band Augmentation Stack

## The one-sentence design

Take an existing, *frozen* local LLM — quantized, served, never retrained — and treat it as the immutable **inference engine at the bottom of a layered cognitive architecture (L0)**, then wrap it in seven bands of augmentation (L1–L7) that change *what it is fed, how many times it is run, how its outputs are checked, what state it carries, and how compute is routed and budgeted*. No band edits base weights. Each band is a thin, swappable component that reads from the bands below and writes signals up, and the whole stack is driven by an external control loop (`../17_synthesis_architecture/composition-and-control-loop.md`) that decides, per request, how much of the stack to actually engage. This document specifies the eight bands, the data that flows between them, which technique families populate each band, and the two boundary cases (PEFT overlays and surgical edits) that *do* touch weights and are therefore flagged as exceptions rather than load-bearing parts of the design.

The thesis the architecture commits to is the corpus thesis: **intelligence can be added as an outer loop.** A 7-8B model that scores, say, ~55% on a reasoning suite is not made into a 70% model by retraining it on your hardware — you cannot afford that and you would risk catastrophic forgetting. Instead you stack the cheap, composable levers from the §01-§14 groups around it. The local repos prove the shape is buildable: Cognos (`../15_prior_art_local_repos/cognos.md`) realizes the belief, fusion, and decide bands; Wizard_Erasmus (`../15_prior_art_local_repos/wizard-erasmus.md`) realizes the memory, routing, and verification tools; context-reducer-lab (`../15_prior_art_local_repos/context-reducer-lab.md`) realizes the context-assembly band — and three bodies of systems software (`../14_systems_software_lessons/operating-systems.md`, `linux-kernel.md`, `compilers.md`) supply a battle-tested pattern library for the wiring.

## The eight bands (bottom → top)

**L0 — Frozen weights + serving runtime.** The model and the inference server. This is the only band that contains the trained network, and it is immutable. The design choices here are *deployment* choices, not learning choices: which quantization (GGUF K-quants, AWQ, GPTQ, EXL2 — `../06_decoding_and_speed/quantization-and-formats.md`) trades quality for VRAM and tokens/sec, and which serving stack (vLLM/PagedAttention, SGLang, TGI — `../06_decoding_and_speed/serving-and-throughput.md`) delivers throughput via continuous batching. L0 sets the *capability ceiling and the unit cost* (≈1× latency, the baseline against which every upper band's multiplier is measured) that every band above optimizes within.

**L1 — Decoding controller.** The sampler and the logit-level interventions that shape a *single* forward pass: temperature/top-p, grammar- and JSON-constrained decoding (`../06_decoding_and_speed/guided-and-constrained-decoding.md`), logit biasing, factuality-boosting contrastive methods like DoLa (`../06_decoding_and_speed/contrastive-decoding.md`), and the latency wins from speculative/parallel decoding (`../06_decoding_and_speed/speculative-and-parallel-decoding.md`) that make every higher band cheaper. L1 is also where activation-space steering *physically acts* (one vector-add per token), though it is *controlled* from L7.

**L2 — Context assembly.** Everything that decides *what tokens enter the prompt*: retrieval (classic and advanced RAG — `../04_retrieval_augmentation/rag-foundations.md`, `advanced-rag.md`), prompt compression (LLMLingua, gist/ICAE — `../12_context_management/prompt-compression.md`), long-context-without-retraining (RoPE scaling/YaRN, Self-Extend, attention sinks — `../06b_long_context_without_retraining/position-interpolation-and-yarn.md`, `training-free-extension.md`), KV/prefix caching (`../06_decoding_and_speed/kv-cache-and-prompt-cache.md`), and the working-set/eviction discipline (`../12_context_management/working-set-and-eviction.md`). L2 is the model's **virtual memory**: the context window is RAM, the corpus is disk, retrieval is paging, and the cache hierarchy is its TLB — the analogy defined once in `../14_systems_software_lessons/operating-systems.md`.

**L3 — Reasoning.** How many times and in what shape the engine is run on the *assembled* context: Zero-shot/few-shot CoT, Tree/Graph-of-Thought and MCTS/RAP search (`../01_inference_time_reasoning/chain-tree-graph-of-thought.md`), self-consistency sampling (`../01_inference_time_reasoning/self-consistency-and-ensembles.md`), decomposition (Least-to-Most, PAL, Plan-and-Solve — `../01_inference_time_reasoning/decomposition-and-prompt-as-program.md`), and test-time-compute scaling (`../01_inference_time_reasoning/test-time-compute-scaling.md`). L3 turns spare inference compute into accuracy and is the cheapest, highest-ROI band.

**L4 — Verification.** External, independent checks over L3's output(s): program-aided solving and SAT/SMT/CAS offload (`../07_neurosymbolic_and_verification/program-aided-and-solvers.md`), solver-free self-verification — CoVe, process-reward-model reranking, execution-feedback loops (`../07_neurosymbolic_and_verification/self-verification.md`), type/grammar checks as the cheapest verification tier (`../07_neurosymbolic_and_verification/type-checking-as-verification.md`), and defeasible argumentation that turns contradictions into defeaters (`../07_neurosymbolic_and_verification/argumentation-and-defeasible.md`). The band exists because **verifying is easier than generating**, and because *unaided* self-critique fails (Huang 2310.01798) — so L4's checks must carry an *independent* signal (execution, retrieval, a reward model, premise isolation), never just "look again."

**L5 — Probabilistic belief + abstention.** The Jaynesian layer that converts L1-L4 signals into one calibrated, linear confidence axis — **evidence in decibels** (`../08_probabilistic_bayesian_layer/jaynes-foundations.md`, `confidence-in-decibels.md`) — made honest by calibration, semantic entropy, and conformal prediction (`../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md`) and fused Kalman-style into a single ledger and verdict (`../08_probabilistic_bayesian_layer/evidence-fusion.md`). L5 is the single most distinctive band: it is what lets a frozen model *know what it does not know* and thereby gate the decide step.

**L6 — Memory read/write.** Persistent state that lets the frozen model "learn" without weight updates: episodic and long-term memory (MemGPT/Letta, EM-LLM — `../05_memory_and_continual/long-term-memory-architectures.md`), structured/defeasible knowledge graphs with spreading-activation retrieval (`../05_memory_and_continual/memory-as-knowledge-graph.md`), consolidation/decay/Hebbian edges (`../05_memory_and_continual/consolidation-and-decay.md`), continual learning via memory writes and ACT-R-style procedure compilation (`../05_memory_and_continual/continual-learning-without-retrain.md`), and case-based/analogical reuse of past traces (`../05_memory_and_continual/case-based-and-analogical-reasoning.md`). L6 closes the loop in time: a solved task becomes a cached procedure that future requests follow instead of re-reasoning (10-100× savings).

**L7 — Routing / escalation (spans all bands).** The compute *policy*: difficulty-aware model routing (RouteLLM, metacognitive System-1/2 dispatch — `../11_routing_cascades_ensembles/model-routing.md`), cheap-first cascades that escalate on low confidence (FrugalGPT — `../11_routing_cascades_ensembles/cascades-and-frugality.md`), layered ensembles (Mixture-of-Agents — `../11_routing_cascades_ensembles/mixture-of-agents.md`), and skill/adapter hot-swap routing (`../11_routing_cascades_ensembles/skill-and-adapter-routing.md`). L7 is where the two boundary-case families plug in: PEFT overlays (`../02_parameter_efficient_overlays/peft-overview.md`) and activation steering (`../03_activation_representation_engineering/representation-engineering-survey.md`) are *selected and gated* here even though they act lower down. Tool use and agent loops (`../10_tool_use_and_agents/agent-loops.md`, `function-calling-and-tools.md`) and prompt-program optimization/compilation (`../09_prompt_program_optimization/dspy-and-compile.md`) are the orchestration substrate L7 runs on.

## The data-flow diagram, in prose

A request enters at the **top** and descends through the bands that the controller chooses to engage; signals flow back **up** as confidence and memory. Concretely, for one request:

1. **L7 admits and routes.** A guardrail/dedup/cache check (admit) screens the query; a cheap classifier reads the query embedding and predicts a difficulty/competence label, setting a *compute budget* — which tier, how many samples, whether to retrieve, which skill/adapter to load. Easy queries are dispatched to a near-1× path; hard ones are granted a larger budget.

2. **L2 assembles context.** Under that budget, retrieval pulls a working set into the window (paging in from the corpus/memory), compresses it to fit, and warms the KV cache. The assembled prompt is the *only* thing L0 ever sees.

3. **L1+L0 reason; L3 orchestrates the shape.** The decoding controller runs the frozen engine — once for an easy query, or N times (self-consistency), or as a shallow ToT/decomposition for a hard one — over the assembled context, with constrained decoding enforcing output structure.

4. **L4 verifies.** The candidate(s) are checked by an *independent* signal: a solver runs the generated program, a CoVe pass re-answers verification questions in a fresh context, a PRM scores each step, or a type-check rejects malformed chains. Verification produces a *revised answer* and/or a *score*.

5. **L5 fuses and gates.** Logprob, semantic-entropy, self-consistency vote share, and verifier score are fused into one **decibel ledger** with a credible interval. The ledger feeds the **decide** step.

6. **The controller decides** `{answer | escalate-and-loop-back-to-route | abstain}` — an *external* threshold on the dB ledger, not an in-prompt self-judgment. High confidence → emit. Middle band → escalate (more samples, a bigger tier, retrieval) and loop back to step 1 with a richer budget. Confidently uncertain → abstain or defer.

7. **L6 writes memory.** On success, the episode is stored and — if this task type has now been solved enough times — *compiled into a procedure* so the next occurrence skips straight to the cached steps. The verdict and its dB confidence are stored as the answer's epistemic status.

8. **Emit + log** for evaluation (`../18_evaluation_and_measurement/ab-testing-and-ablations.md`).

The defining property is that the **expensive bands are conditional**. Most requests resolve at L0-L2 near 1× cost; only the contested minority pays the 5-40× multiplier of N-sample reasoning, solver verification, or remote escalation — which is exactly how the stack keeps *average* latency near baseline while raising *worst-case* quality (`../11_routing_cascades_ensembles/cascades-and-frugality.md`).

## Which groups populate which band (the map)

| Band | Populated by groups |
|---|---|
| L0 | §06 quantization, serving (`quantization-and-formats`, `serving-and-throughput`) |
| L1 | §06 decoding (`guided-and-constrained-decoding`, `contrastive-decoding`, `speculative-and-parallel-decoding`) |
| L2 | §04 retrieval, §06b long-context, §06 KV-cache, §12 context management |
| L3 | §01 inference-time reasoning (all five docs) |
| L4 | §07 neurosymbolic + verification (all four docs) |
| L5 | §08 probabilistic/Bayesian layer (all four docs) |
| L6 | §05 memory + continual (all five docs) |
| L7 | §11 routing/cascades/ensembles; §10 tools/agents; §09 prompt-program optimization |
| L7 plug-ins (boundary) | §02 PEFT overlays + editing; §03 activation steering |

The cognitive-science framings (§13) and metaphor bank (§16) are not bands — they are the *design rationale* for the bands: dual-process (`../13_cognitive_science_framings/dual-process-system12.md`) motivates L7 routing, global-workspace/blackboard (`../13_cognitive_science_framings/global-workspace-and-blackboard.md`) motivates the shared state that L5/L6 read and write, cognitive architectures (`../13_cognitive_science_framings/cognitive-architectures.md`) motivate the procedure-compilation in L6 and the control layer itself, and predictive-processing (`../13_cognitive_science_framings/predictive-processing-free-energy.md`) motivates surprise-driven compute allocation. Evaluation (§18) underpins all bands: you may not claim a band's gain you cannot measure.

## The boundary cases (the two bands that touch weights)

The architecture is *defined* to be inference-time, but two families cross the line and are admitted only as flagged exceptions, plugged into L7:

- **PEFT overlays (§02: LoRA/QLoRA, adapters, prefix-tuning).** These train a *tiny, swappable weight-delta* around the frozen base, not the base itself. They are justified when a durable, narrow capability (a domain dialect, a format, a persona) is needed *persistently* and is cheaper to bake into a 1-2% adapter than to re-prompt every request — and when you can hot-swap many adapters over one frozen base (S-LoRA, LoRAHub — `../11_routing_cascades_ensembles/skill-and-adapter-routing.md`). The decision rule lives in `../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md`. The YaRN-style long-context adapt step (`../06b_long_context_without_retraining/position-interpolation-and-yarn.md`) is flagged the same way: a *tiny* fine-tune, not a retrain.

- **Surgical knowledge editing (§02: ROME, MEMIT, MEND/SERAC).** These directly *rewrite* specific facts in the weights. They are the persistent-memory counterpart to transient activation edits, and they are admitted only for narrow, high-value fact corrections where retrieval is too slow or stale — with the explicit caveat (`../02_parameter_efficient_overlays/model-knowledge-editing.md`) that edits collide, ripple, and degrade related knowledge, which is why the architecture *prefers* L6 retrieval/memory writes over editing whenever a retrieve-vs-edit choice exists.

Both are kept at arm's length precisely because the whole point of the stack is to avoid the cost, risk, and forgetting of touching weights. They are tools of last resort, not the foundation.

## Connections

- The loop that drives the stack: `../17_synthesis_architecture/composition-and-control-loop.md`; the adoption order: `../17_synthesis_architecture/cheap-wins-first.md`; the unresolved risks: `../17_synthesis_architecture/open-problems.md`.
- L0/L1: `../06_decoding_and_speed/quantization-and-formats.md`, `../06_decoding_and_speed/serving-and-throughput.md`, `../06_decoding_and_speed/guided-and-constrained-decoding.md`, `../06_decoding_and_speed/contrastive-decoding.md`, `../06_decoding_and_speed/speculative-and-parallel-decoding.md`.
- L2: `../04_retrieval_augmentation/rag-foundations.md`, `../04_retrieval_augmentation/advanced-rag.md`, `../04_retrieval_augmentation/rag-as-virtual-memory.md`, `../06b_long_context_without_retraining/training-free-extension.md`, `../06_decoding_and_speed/kv-cache-and-prompt-cache.md`, `../12_context_management/working-set-and-eviction.md`, `../12_context_management/prompt-compression.md`.
- L3: `../01_inference_time_reasoning/chain-tree-graph-of-thought.md`, `../01_inference_time_reasoning/self-consistency-and-ensembles.md`, `../01_inference_time_reasoning/decomposition-and-prompt-as-program.md`, `../01_inference_time_reasoning/test-time-compute-scaling.md`.
- L4: `../07_neurosymbolic_and_verification/self-verification.md`, `../07_neurosymbolic_and_verification/program-aided-and-solvers.md`, `../07_neurosymbolic_and_verification/argumentation-and-defeasible.md`.
- L5: `../08_probabilistic_bayesian_layer/confidence-in-decibels.md`, `../08_probabilistic_bayesian_layer/evidence-fusion.md`, `../08_probabilistic_bayesian_layer/jaynes-foundations.md`, `../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md`.
- L6: `../05_memory_and_continual/long-term-memory-architectures.md`, `../05_memory_and_continual/memory-as-knowledge-graph.md`, `../05_memory_and_continual/continual-learning-without-retrain.md`.
- L7: `../11_routing_cascades_ensembles/model-routing.md`, `../11_routing_cascades_ensembles/cascades-and-frugality.md`, `../11_routing_cascades_ensembles/skill-and-adapter-routing.md`, `../10_tool_use_and_agents/agent-loops.md`, `../09_prompt_program_optimization/dspy-and-compile.md`.
- Boundary cases: `../02_parameter_efficient_overlays/peft-overview.md`, `../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md`, `../02_parameter_efficient_overlays/model-knowledge-editing.md`, `../03_activation_representation_engineering/representation-engineering-survey.md`.
- Systems-software pattern library: `../14_systems_software_lessons/operating-systems.md`, `../14_systems_software_lessons/linux-kernel.md`, `../14_systems_software_lessons/compilers.md`.
- Cog-sci rationale: `../13_cognitive_science_framings/dual-process-system12.md`, `../13_cognitive_science_framings/global-workspace-and-blackboard.md`, `../13_cognitive_science_framings/cognitive-architectures.md`.
- Prior art realizing the stack: `../15_prior_art_local_repos/cognos.md`, `../15_prior_art_local_repos/wizard-erasmus.md`, `../15_prior_art_local_repos/context-reducer-lab.md`, `../15_prior_art_local_repos/what-is-already-built-vs-missing.md`.
- Measurement: `../18_evaluation_and_measurement/ab-testing-and-ablations.md`, `../18_evaluation_and_measurement/cost-quality-and-latency-eval.md`.

## Sources

- **E. T. Jaynes, *Probability Theory: The Logic of Science*, CUP 2003** — the decibel evidence axis that defines band L5.
- **Wang et al., "Self-Consistency Improves CoT Reasoning," ICLR 2023, arXiv:2203.11171** — the L3 sampling lever; plateaus by N≈8.
- **Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet," ICLR 2024, arXiv:2310.01798** — why L4 verification must be *external*, not self-critique.
- **Dhuliawala et al., "Chain-of-Verification…," ACL Findings 2024, arXiv:2309.11495**; **Lightman et al., "Let's Verify Step by Step," ICLR 2024, arXiv:2305.20050** — the L4 verification methods.
- **Ong et al., "RouteLLM…," arXiv:2406.18665** (2×-3.5× cost reduction at equal quality); **Chen, Zaharia & Zou, "FrugalGPT," arXiv:2305.05176** (up to 98% cost reduction on favorable data) — the L7 routing/cascade economics.
- **Snell et al., "Scaling LLM Test-Time Compute Optimally…," arXiv:2408.03314** — test-time compute can beat a 14× larger model (the L3 ceiling); the o1/R1 "long thinking" variant needs *training* (boundary note).
- **Tan, Marks et al., "Analyzing the Generalization and Reliability of Steering Vectors," arXiv:2407.12404** — the anti-steerability caveat that keeps §03 a *gated* L7 plug-in, not a core band.
- **Hu et al., "LoRA," arXiv:2106.09685**; **Meng et al., "ROME," NeurIPS 2022, arXiv:2202.05262** — the two weight-touching boundary cases (`First_Articles/*.pdf` for the §02 PEFT corpus).
- **Repos:** `Cognos` (belief/fusion/decide bands), `Wizard_Erasmus` (memory/routing/verification tools), `context-reducer-lab` (context-assembly band) — the on-disk reference implementation of L5/L6/L7/L2.
