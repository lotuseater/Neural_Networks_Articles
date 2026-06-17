# Development Plan — A Frozen Local LLM Made Smarter & Faster via an Outer Loop

> **Design-only.** This is a phased *development plan* with architecture, project-structure
> details, and diagrams. It specifies *what to build and in what order*; it contains **no
> runnable system code** — only pseudocode, architecture sketches, and a proposed repository
> layout. The grounding corpus lives under `Research/` (88 deep docs); every component below
> links to the corpus doc that justifies it so a reader can drill in. Caveats are first-class:
> each phase and component carries its honest limit.
>
> Companion reading: `WORK_KEYNOTES.md` (the distilled thesis, findings A–H, the L0–L7 stack,
> the control loop, the ROI roadmap, the six open problems).

---

## 1. Goal and scope

**Goal.** Take an existing, *frozen* local LLM — a 7–8B model, quantized and served, whose
weights are **never** retrained — and make it **substantially smarter and faster** by wrapping
it in an *outer loop* of inference-time augmentation: better context, more sampling/search,
external verification, persistent memory, and compute routing. The thesis
(`Research/17_synthesis_architecture/proposed-architecture.md`): a fixed model is an immutable
inference engine; the gains come from **what we feed it** (context/retrieval), **how many times
we run it** (sampling/search), **how we check its outputs** (verification), **what state we
attach** (memory), and **how we route and budget compute** (routing/cascades) — not from weight
changes.

**Why "smarter AND faster" are not in tension.** The design's economic claim is *conditional
engagement* (`Research/17_synthesis_architecture/composition-and-control-loop.md`): the cheap
path (cache-hit, route-to-local, single pass) absorbs the easy majority at ≈1× baseline cost,
while only the contested minority pays the 5–40× multiplier of N-sample reasoning, solver
verification, or escalation. The *average* latency stays near 1×; the *worst-case* quality
rises. "Faster" is also delivered directly: speculative/parallel decoding, prefix/KV caching,
semantic answer caching toward 0×, and procedure compilation (10–100× on repeat tasks).

**In scope:** the eight bands L0–L7, the external control loop, a memory store, retrieval,
verifiers, routers, an evaluation/regression harness, and configs. **Out of scope (boundary
cases, flagged):** anything that touches base weights — PEFT/LoRA overlays and surgical
knowledge editing (`Research/02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md`),
and the inverse train-time-compile path (see §6, the new boundary-case article). These are
admitted only as last-resort, gated exceptions, never the foundation.

**Honest ceiling (the Oz/Humbug limit, finding F).** The scaffold *elicits latent capability;
it cannot install capability the frozen model does not have.* A 55% model is not turned into a
90% model by this loop — it is turned into a model that is more accurate *on what it can do*,
calibrated to **abstain** on what it cannot, and cheaper on repeats. We build to that honest
bound, not past it.

---

## 2. Architecture — the L0–L7 stack as concrete components

The system is a **frozen core (L0) wrapped in seven bands (L1–L7)**, each a thin, swappable
*module/service* that reads from the bands below and writes signals up, all driven by an
external **Controller** (§3). Below, each band is a named module with its responsibilities,
inputs/outputs, and the corpus technique + prior-art code that realizes it. The reference
implementations on disk — **Cognos** (C++) and **Wizard_Erasmus** (Python MCP) — already realize
a large fraction (`Research/15_prior_art_local_repos/what-is-already-built-vs-missing.md`); the
"Realized by" column names the symbol to *port*, not reinvent.

| Module | Band | Responsibility | In → Out | Realized by (corpus + repo) |
|---|---|---|---|---|
| **`serving`** | L0 | Host the frozen quantized model; throughput | prompt → logits/tokens | `Research/06_decoding_and_speed/quantization-and-formats.md`, `serving-and-throughput.md` (GGUF/AWQ; vLLM/PagedAttention). *Gap:* not in either repo (hosted). |
| **`decoder`** | L1 | Shape a *single* forward pass: temp/top-p, JSON/grammar constraint, contrastive (DoLa), speculative decode; physical site of steering vector-add | logits + policy → tokens | `Research/06_decoding_and_speed/guided-and-constrained-decoding.md`, `contrastive-decoding.md`, `speculative-and-parallel-decoding.md`. *Gap:* needs logit access (absent in repos). |
| **`context`** | L2 | Decide *what tokens enter the prompt*: retrieve, rerank, compress, long-ctx extend, KV/prefix-cache, working-set evict | query + budget → assembled prompt | `Research/04_retrieval_augmentation/advanced-rag.md`, `Research/12_context_management/prompt-compression.md`, `working-set-and-eviction.md`, `Research/06_decoding_and_speed/kv-cache-and-prompt-cache.md`. Port: Wizard `prepare_context`, `wm_*`; CRL `OperationIntent`. |
| **`reason`** | L3 | Run the engine in the *shape* the budget set: greedy / Self-Consistency@N / decompose (L2M, PAL) / shallow ToT | prompt + shape → candidate(s) | `Research/01_inference_time_reasoning/self-consistency-and-ensembles.md`, `decomposition-and-prompt-as-program.md`, `chain-tree-graph-of-thought.md`. Port: Cognos `IntuitiveRole`; Wizard `multi_hypothesis`. |
| **`verify`** | L4 | **Independent** checks: solver/PAL execution, CoVe in fresh context, PRM rerank, type/grammar check, defeaters | candidate(s) → revised answer + score(s) | `Research/07_neurosymbolic_and_verification/self-verification.md`, `program-aided-and-solvers.md`, `argumentation-and-defeasible.md`. Port: Cognos `AnalyticRole`, `ProbLogBridge`, `solver_bridge`; Wizard `self_verify_hook`, `add_defeater`. |
| **`belief`** | L5 | Fuse heterogeneous signals into one **decibel ledger** + credible interval; calibrate; gate inputs to *decide* | logprob, entropy, vote-share, verifier score → dB ledger | `Research/08_probabilistic_bayesian_layer/confidence-in-decibels.md`, `evidence-fusion.md`, `calibration-and-uncertainty.md`. Port (verbatim): Cognos `JaynesianConfidence`/`EvidenceFusionEngine`; Wizard `wizard_db_reasoning.py`, `evidence_fusion`. |
| **`memory`** | L6 | Persistent state: episodic + KG (spreading activation), consolidation/decay/Hebbian, **procedure compilation**, analogical reuse | episode + verdict → stored memory; query → recalled procedure/cases | `Research/05_memory_and_continual/long-term-memory-architectures.md`, `memory-as-knowledge-graph.md`, `continual-learning-without-retrain.md`. Port: Wizard `save_memory`/`spreading_activation`/`record_pattern_step`; Cognos `knowledge_base`. |
| **`router`** | L7 | The compute *policy*: difficulty classify → budget (tier, N, retrieve?, skill); cascade escalate-on-low-confidence; skill/adapter hot-swap | query (+ ledger) → budget; decide-feedback → richer budget | `Research/11_routing_cascades_ensembles/model-routing.md`, `cascades-and-frugality.md`, `skill-and-adapter-routing.md`. Port: Wizard `metacognitive_route`, `smart_tool_gate_hook`. |
| **`controller`** | spans | The outer loop: admit→route→assemble→reason→verify→fuse→**decide**→write-memory→emit/log | request → answer\|escalate\|abstain + trace | `Research/17_synthesis_architecture/composition-and-control-loop.md`. Port: Cognos `TeamOrchestrator.run_mission` (`CognitiveBlackboard`, `FusionVerdict`); Wizard `run_cognitive_pulse` + hooks. |
| **`steering`** (boundary plug-in) | L7→L1 | Gated residual-stream read/write (CAA/ITI/RepE); read feeds `belief`, write shapes `decoder`, fallback = decide | concept-level read; gated vector-add | `Research/03_activation_representation_engineering/representation-engineering-survey.md`. *Gap:* needs residual access (absent in repos). |
| **`overlays`** (boundary plug-in) | L7 | Hot-swap LoRA/adapters over the frozen base; flagged weight-touching exception | adapter id → loaded delta | `Research/02_parameter_efficient_overlays/peft-overview.md`, `skill-and-adapter-routing.md`. |

The cognitive-science framings (§13) and metaphor bank (§16) are **not** modules — they are the
design *rationale*: dual-process motivates `router`
(`Research/13_cognitive_science_framings/dual-process-system12.md`), global-workspace/blackboard
motivates the shared state `belief`/`memory` read/write
(`Research/13_cognitive_science_framings/global-workspace-and-blackboard.md`), and cognitive
architectures motivate procedure-compilation and the controller itself
(`Research/13_cognitive_science_framings/cognitive-architectures.md`). Systems software supplies
the wiring patterns (`Research/14_systems_software_lessons/operating-systems.md`: RAG ≈ virtual
memory; compilers: thought-IR; eBPF: verified skill injection).

### Component / architecture diagram

```mermaid
flowchart TB
    REQ([Request]) --> CTRL
    subgraph CTRL["controller — external outer loop (Cognos TeamOrchestrator / Wizard pulse)"]
        direction TB
        ADMIT["admit: guardrail + semantic cache + dedup"]
        DECIDE{"decide: threshold dB ledger<br/>answer | escalate | abstain"}
    end

    CTRL -->|budget| L7
    subgraph L7["router (L7) — compute policy"]
        RT["difficulty classify → budget<br/>cascade · skill/adapter hot-swap"]
    end

    L7 -->|budget| L2
    subgraph L2["context (L2) — virtual memory"]
        CX["retrieve · rerank · compress · long-ctx · KV/prefix cache · evict"]
    end

    L2 -->|assembled prompt| L3
    subgraph L3["reason (L3)"]
        RS["greedy | self-consistency@N | decompose | shallow ToT"]
    end

    subgraph L1L0["decoder (L1) + serving (L0) — FROZEN core"]
        DEC["constrained · contrastive · speculative decode"]
        ENG[("frozen quantized LLM<br/>GGUF/AWQ · vLLM")]
        DEC --- ENG
    end
    L3 <-->|forward passes| L1L0

    L3 -->|candidates| L4
    subgraph L4["verify (L4) — INDEPENDENT"]
        VF["solver/PAL exec · CoVe fresh-ctx · PRM · type-check · defeaters"]
    end

    L4 -->|revised answer + scores| L5
    subgraph L5["belief (L5) — Jaynes dB"]
        BF["Kalman evidence fusion → dB ledger + credible interval"]
    end
    L5 -->|ledger| DECIDE

    DECIDE -->|escalate: richer budget| L7
    DECIDE -->|answer/abstain| L6
    subgraph L6["memory (L6) — learn w/o weights"]
        MM["episodic + KG · spreading activation · Hebbian<br/>consolidation/decay · procedure compile"]
    end
    L6 --> EMIT["emit + log → eval harness (§18)"]

    %% boundary-case plug-ins, gated at L7
    STEER["steering (boundary): gated residual read/write"]:::boundary
    OVL["overlays (boundary): LoRA/adapter hot-swap"]:::boundary
    L7 -.gates.-> STEER
    L7 -.gates.-> OVL
    STEER -.read→belief.-> L5
    STEER -.write→decoder.-> L1L0

    classDef boundary stroke-dasharray: 5 5,stroke:#b00;
```

The **expensive bands are conditional**: most requests resolve at L0–L2 near 1×; only the
escalate path pays the multiplier. The two boundary plug-ins (dashed, red) touch weights and are
gated — never load-bearing.

---

## 3. The control loop as a runtime

The bands are inert until the **Controller** drives them. The single most important design
commitment (`Research/17_synthesis_architecture/composition-and-control-loop.md`): the **decide
step is an explicit *external* controller, never an in-prompt self-judgment.** A frozen model has
no native "I don't know" or "think harder" reflex; the loop supplies both by reading a
*calibrated number* (the dB ledger) out of `belief` and *thresholding it from outside the model*.
This closes the cognitive-science **knowing–doing gap**
(`Research/13_cognitive_science_framings/cognitive-architectures.md`) — "knowing" (a ledger)
becomes "doing" (answer / escalate / abstain). It is the realization of Cognos'
`FusionVerdict::{DeliverGroundedAnswer | ReplanBeforeAnswer | StopOrAbstain}`.

The canonical cycle:

> **admit → route → assemble-context → reason → verify → fuse-evidence (dB, calibrate) → decide
> {answer | escalate & loop-back-to-route | abstain} → write-memory → emit + log**

### Sequence diagram — one request through the runtime

```mermaid
sequenceDiagram
    autonumber
    actor U as Client
    participant C as controller
    participant AD as admit (cache/guard)
    participant R as router (L7)
    participant CX as context (L2)
    participant RZ as reason (L3) + core (L1/L0)
    participant V as verify (L4)
    participant B as belief (L5)
    participant M as memory (L6)

    U->>C: query
    C->>AD: admit(query)
    alt guardrail reject
        AD-->>U: refuse (injection / PII)
    else semantic-cache hit
        AD-->>U: cached answer (~0x model cost)
    else admit-pass
        AD-->>C: ok (miss)
        C->>R: route(query) → budget {tier, N, retrieve?, skill}
        R->>CX: assemble(query, budget)
        CX->>CX: retrieve · rerank · compress · warm KV-cache · evict
        CX-->>RZ: assembled prompt (the only world L0 sees)
        RZ->>RZ: run shape: greedy | N self-consistency | decompose | shallow ToT
        RZ-->>V: candidate(s) + logprobs + vote-share
        V->>V: INDEPENDENT check (solver exec / CoVe fresh-ctx / PRM / type-check)
        V-->>B: revised answer + verifier score(s) + defeaters
        B->>B: Kalman-fuse → dB ledger + credible interval (calibrated)
        B-->>C: ledger
        alt ledger >= theta_answer (and interval clears bar)
            C->>M: write-memory(episode, dB); compile procedure if solved >=3x
            M-->>C: ok
            C-->>U: answer + dB confidence
            C->>C: emit + log trace (budget, scores, latency, cost)
        else ledger <= theta_abstain
            C-->>U: abstain / defer to human or stronger model
            C->>C: log abstention
        else uncertain band OR interval straddles bar OR thin top-2 separation
            C->>R: ESCALATE — richer budget (more N, bigger tier, fresh retrieval)
            Note over C,R: the back-edge — the only place extra compute is spent
        end
    end
```

The **escalate** arrow is what makes this a *loop*, not a pipeline: it returns to `route` with a
richer budget so the system spends more only on the contested minority. The extra guard —
escalate (not emit) when the credible interval *straddles* `θ_answer` or top-two separation is
thin — means we abstain/escalate on *uncertain confidence*, not only low confidence.

### Data-flow diagram — descend (control) then ascend (evidence), one back-edge

```mermaid
flowchart LR
    subgraph DOWN["DOWNWARD — control (each lower band parameterized by the one above)"]
        direction TB
        d7["router sets BUDGET"] --> d2["context assembles within budget"]
        d2 --> d10["decoder/core execute"] --> d3["reason chooses run-shape"]
    end
    subgraph UP["UPWARD — evidence (each higher band consumes the lower as evidence)"]
        direction BT
        u1["logprobs"] --> u3["sample agreement / vote-share"]
        u3 --> u4["verifier scores + defeaters"] --> u5["dB ledger (fused)"]
    end
    DOWN ==>|frozen forward passes| UP
    u5 --> DEC{{"decide (external threshold)"}}
    DEC -->|escalate: BACK-EDGE| d7
    DEC -->|answer / abstain| SIDE

    subgraph SIDE["cross-cutting writes (outlive the request)"]
        direction TB
        w1["belief verdict → stored answer's epistemic status"]
        w2["successful trace → cached procedure (next request cheaper)"]
        w3["trusted answer → semantic cache (next near-dup ≈ 0x)"]
    end
    SIDE -.amortizes future requests.-> d7

    DATASTORES[("memory store · KG · semantic cache · calibration log")]
    UP -.reads priors.-> DATASTORES
    SIDE -.writes.-> DATASTORES
```

Three composition principles the loop enforces
(`Research/17_synthesis_architecture/composition-and-control-loop.md`): **conditional
engagement** (expensive bands run only in the escalate path), **independence of checks**
(reason *proposes*, verify *disposes*, controller *decides* — never one model grading itself),
and **state that compounds** (memory + cache make the loop cheaper on a stationary workload).
**Honest limit:** the loop is a *policy for spending compute well, not a correctness guarantee* —
a consistent-falsehood blind spot defeats both verify and the gate when every signal agrees on
the same wrong fact (`Research/17_synthesis_architecture/open-problems.md`, problem 3).

---

## 4. Project structure — proposed repository layout

**Proposed only — do NOT create code now.** The layout maps one module per band (§2), plus the
controller, stores, harness, and configs. One line per directory states its responsibility and
the corpus doc / repo symbol it ports.

```text
augloop/                                  # the augmentation system (frozen LLM + outer loop)
├── README.md                             # thesis, the L0–L7 map, the ROI roadmap pointer
├── pyproject.toml                        # deps; pins serving + embedding + solver runtimes
├── configs/                              # ALL tunables live here (no magic constants in code)
│   ├── model.yaml                        #   L0: which GGUF/AWQ quant, ctx len, vLLM serving opts
│   ├── budgets.yaml                      #   L7: per-difficulty budgets {tier, N, retrieve?, caps}
│   ├── thresholds.yaml                   #   L5: theta_answer / theta_abstain (dB), separation min
│   ├── retrieval.yaml                    #   L2: index, reranker, compression ratio, freshness TTL
│   ├── verifiers.yaml                    #   L4: which checks per task-type; solver paths; CoVe depth
│   ├── steering.yaml                     #   boundary: vectors, gate conditions, strength, monitor
│   └── eval.yaml                         #   §18: golden sets, seeds, ablation matrix, judge config
├── core/                                 # L0+L1 — the frozen engine + decoding control
│   ├── serving.py                        #   wrap vLLM/llama.cpp; expose logprobs  (§06 serving)
│   └── decoder.py                        #   constrained/contrastive/speculative  (§06 decoding)
├── context/                              # L2 — "virtual memory": what tokens enter the prompt
│   ├── retrieve.py                       #   classic + advanced RAG (Self-RAG/CRAG)  (§04)
│   ├── rerank.py                         #   cross-encoder rerank; prune  (§04 advanced-rag)
│   ├── compress.py                       #   LLMLingua/gist compression  (§12 prompt-compression)
│   ├── longctx.py                        #   YaRN/Self-Extend training-free extension  (§06b)
│   ├── kv_cache.py                       #   prefix/KV cache warm + reuse  (§06 kv-cache)
│   └── working_set.py                    #   evict/relevance — port Wizard wm_*  (§12)
├── reason/                               # L3 — how many times / what shape the engine runs
│   ├── cot.py                            #   zero-shot + few-shot CoT  (§01)  [Phase 0]
│   ├── self_consistency.py               #   sample@N + adaptive stop (ReASC)  (§01)  [Phase 0]
│   ├── decompose.py                      #   Least-to-Most, PAL, Plan-and-Solve  (§01)
│   └── search.py                         #   shallow ToT/GoT/MCTS (gated)  (§01)  [Phase 5]
├── verify/                               # L4 — INDEPENDENT checks (never self-grade)
│   ├── cove.py                           #   Chain-of-Verification, fresh context  (§07)  [Phase 2]
│   ├── solvers.py                        #   PAL exec + SAT/SMT/CAS — port Cognos solver_bridge (§07)
│   ├── prm.py                            #   process-reward-model rerank over drafts  (§07)
│   ├── typecheck.py                      #   grammar/type as cheapest verifier tier  (§07)
│   └── defeaters.py                      #   defeasible argumentation — port Wizard add_defeater (§07)
├── belief/                               # L5 — the Jaynes dB band (the differentiator)
│   ├── decibels.py                       #   dB<->p<->Beta core — port Wizard wizard_db_reasoning (§08)
│   ├── fusion.py                         #   Kalman evidence fusion → FusionVerdict — port Cognos (§08)
│   ├── calibration.py                    #   ECE, reliability diagram, conformal, semantic-entropy (§08/§18)
│   └── abstain.py                        #   risk-coverage gate; selective prediction  (§08)
├── memory/                               # L6 — how the frozen model "learns" w/o weights
│   ├── store.py                          #   structured editable memory — port Wizard save_memory (§05)
│   ├── graph.py                          #   KG + spreading activation + Hebbian — port wizard_db_graph (§05)
│   ├── consolidate.py                    #   experience replay, Ebbinghaus decay  (§05 consolidation)
│   ├── procedures.py                     #   ACT-R compile (3x→COMPILED, prune) — port record_pattern_step (§05)
│   └── analogy.py                        #   case-based / Gentner structure-mapping  (§05)
├── router/                               # L7 — the compute policy
│   ├── classify.py                       #   learned difficulty classifier (RouteLLM-style)  (§11)
│   ├── budget.py                         #   difficulty → budget; metacognitive S1/S2 — port metacognitive_route (§11/§13)
│   ├── cascade.py                        #   escalate-on-low-confidence to stronger tier (FrugalGPT) (§11)
│   └── skills.py                         #   skill/adapter (LoRA) hot-swap routing  (§11 skill-routing)
├── controller/                          # the outer loop itself (spans all bands)
│   ├── loop.py                           #   admit→route→…→decide→write-memory — port TeamOrchestrator (§17)
│   ├── blackboard.py                     #   shared typed state — port Cognos CognitiveBlackboard (§13)
│   ├── admit.py                          #   guardrail + semantic/response cache + dedup  (§10/§04)
│   └── decide.py                         #   external threshold on dB ledger (NOT in-prompt)  (§17)
├── boundary/                            # WEIGHT-TOUCHING exceptions — flagged, gated, optional
│   ├── steering.py                       #   gated CAA/ITI residual read/write + monitor  (§03)
│   ├── overlays.py                       #   LoRA/adapter manage + hot-swap  (§02 PEFT)
│   ├── editing.py                        #   ROME/MEMIT surgical edit (last resort)  (§02 editing)
│   └── compile_scaffold.py               #   train-time-compile a HOT scaffold into weights (§6, new article)
├── eval/                                 # §18 — you may not claim a gain you cannot measure
│   ├── harness.py                        #   golden-set + snapshot regression  (§18 regression-harness)
│   ├── ab_test.py                        #   paired A/B over fixed query set, fixed seeds  (§18 ab-testing)
│   ├── ablate.py                         #   per-band add/remove → marginal attribution  (§18)
│   ├── metrics.py                        #   accuracy, ECE, risk-coverage, cost, p50/p95 latency  (§18)
│   └── datasets/                         #   GSM8K/HumanEval/BBH + held-out, contamination-resistant set
├── observability/
│   ├── trace.py                          #   per-request trace: budget, scores, ledger, decision
│   └── cost_meter.py                     #   tokens, wall-clock, $ per request; budget enforcement
└── tests/                                # unit/integration per module; loop end-to-end
```

Design notes baked into the layout: **(1)** every tunable is in `configs/`, never a magic
constant — the repos' honest caveat is that hand-set fusion priors/route coefficients are
*defaults, not measured optima*
(`Research/15_prior_art_local_repos/cognos.md`,
`wizard-erasmus.md`), so calibration must be able to *re-fit* them; **(2)** `boundary/` is a
walled-off directory so weight-touching code is visibly an exception; **(3)** `belief/` and
`memory/` are the two directories to **port first** (they exist and are battle-tested), not build.

---

## 5. Phased roadmap (cheap-wins ROI order)

You do **not** build the whole stack at once. Add capability in **ROI order** — biggest
quality-per-token-per-engineering-hour first — measuring at every step so a later band cannot
silently regress an earlier one
(`Research/17_synthesis_architecture/cheap-wins-first.md`). The order climbs the dependency
graph: **measure → reason → verify → believe → know → route → remember → steer.** Doing it out
of order is the classic mistake (routing before you can score correctness just dispatches
confidently-wrong answers faster).

**Phase 0 — Eval harness + Zero-shot CoT + Self-Consistency (the free/cheap lunch).**
- *Scope:* Stand up `eval/` first (golden set, paired A/B, fixed seeds) — the precondition for
  trusting every later number. Then turn on zero-shot CoT ("Let's think step by step") and
  Self-Consistency@N=4–8 with **adaptive stopping** (ReASC). The vote-agreement is the *first
  confidence signal*, which seeds L5.
- *Dependencies:* none (CoT is a prompt edit; the harness is engineering-only).
- *Exit criteria:* harness runs paired A/B with seed-variance; CoT shows a real net gain on the
  reasoning subset; Self-Consistency curve plateaus by N≈8 as expected and adaptive stop recovers
  ~−70% cost at equal quality.
- *§18 metric that proves it:* accuracy on the deterministic GSM8K/HumanEval core (paired,
  seed-variance reported) — `Research/18_evaluation_and_measurement/ab-testing-and-ablations.md`.
- *Caveat:* CoT helps *reasoning*, near-zero or slightly negative on lookup/classification;
  Self-Consistency is a pure cost multiplier with diminishing returns.

**Phase 1 — Verification (the first independent check).**
- *Scope:* Chain-of-Verification (re-answer verification questions in a *fresh context* that
  never sees the draft) + the cheapest tiers (type/grammar checks, PAL/solver execution where the
  task formalizes). Port Cognos `solver_bridge`/`ProbLogBridge` and Wizard `self_verify_hook`.
- *Dependencies:* CoT (Phase 0) so there are reasoned drafts to check.
- *Exit criteria:* CoVe reduces factual hallucinations on the list/QA subset *without* degrading
  the logic subset; every external verifier ships a heuristic fallback (Cognos pattern).
- *§18 metric:* hallucination/error rate on the factual subset, before/after, paired —
  `Research/18_evaluation_and_measurement/regression-harness.md`.
- *Caveat — load-bearing:* CoVe fixes *self-consistency* errors, not *knowledge gaps*, and
  **unaided self-correction WORSENS reasoning** (Huang 2310.01798) — so checks must carry an
  *independent* signal; never deploy bare "review your answer" on logic.

**Phase 2 — Belief + dB confidence gate (know what you don't know — the hinge).**
- *Scope:* Port the dB↔p↔Beta core (Wizard `wizard_db_reasoning.py`) and Kalman fusion (Cognos
  `EvidenceFusionEngine`) **verbatim**; add the *missing* calibration close-out (ECE, reliability
  diagram, conformal interval, semantic entropy). Fuse logprob + entropy + vote-share + verifier
  score into one ledger; gate **answer | escalate | abstain**.
- *Dependencies:* a confidence signal (vote-share from Phase 0, verifier score from Phase 1) +
  calibration so the threshold means what it says.
- *Exit criteria:* a fitted reliability diagram exists (not just logged); declining the riskiest
  fraction raises accuracy-on-answered sharply (e.g. ~70%→~90%+ on the 80% answered) at modest
  coverage cost; conformal coverage holds on held-out.
- *§18 metric:* **risk-coverage curve** + ECE —
  `Research/18_evaluation_and_measurement/calibration-and-selective-eval.md`.
- *Caveat:* the gate is only as good as the calibrated input; conformal coverage is *marginal*
  and *shift-fragile*; it inherits the consistent-falsehood blind spot.

**Phase 3 — Retrieval + semantic cache (fix knowledge; amortize repeats).**
- *Scope:* Classic→advanced RAG (Self-RAG/CRAG, reranking) — the *only* lever that manufactures
  missing facts; then semantic/response caching toward 0× on the repeat tail. Upgrade to
  **abstain-or-retrieve** (low parametric confidence *triggers* a lookup, using the Phase-2 gate).
- *Dependencies:* the confidence gate (Phase 2) so you cache only *trusted* answers and trigger
  retrieval on low confidence.
- *Exit criteria:* large gain on knowledge-bound questions; cache hit-rate on the repeat tail with
  no stale-answer regressions (keyed on freshness/version).
- *§18 metric:* accuracy on knowledge-bound subset + cost/latency on the repeat workload —
  `Research/18_evaluation_and_measurement/cost-quality-and-latency-eval.md`.
- *Caveat:* RAG **staleness/retrieval errors** — a wrong chunk poisons the answer; cache
  invalidation is the hard part (a stale cached answer is a silent regression).

**Phase 4 — Difficulty routing + capability cascade (spend effort only where it pays).**
- *Scope:* A learned difficulty classifier (RouteLLM-style) replacing the keyword heuristic;
  per-difficulty budgets; and the **capability cascade** the repos lack — escalate to a *stronger*
  model/tier on low confidence (FrugalGPT). The driving signal (dB, fusion separation) already
  exists from Phase 2; the cascade just gets wired.
- *Dependencies:* a correctness/confidence label (Phases 0–2), since routing trains on the
  competence boundary of *your* frozen model.
- *Exit criteria:* equal quality at materially lower average cost (literature: RouteLLM 2×–3.5×;
  Hybrid LLM up to 40% fewer strong calls) — *re-measured on your workload*; no quality leak from
  miscalibrated gating.
- *§18 metric:* **cost-at-equal-quality** (Pareto curve) + average-latency-near-1× —
  `Research/11_routing_cascades_ensembles/cascades-and-frugality.md`.
- *Caveat:* routers/cascades break under **distribution shift**; FrugalGPT's headline 98% is
  *dataset-specific and not portable*; a miscalibrated gate either leaks hard queries or
  over-escalates.

**Phase 5 — Memory + procedure compilation (learn between requests).**
- *Scope:* Port the memory stack (structured store, spreading activation, Hebbian, experience
  replay, **ACT-R procedure compilation**: 3×→COMPILED, prune on `fail·2<success`). A recognized
  task type is dispatched at route to its cached procedure instead of re-reasoning.
- *Dependencies:* verify+belief (Phases 1–2) so only *correct* episodes are consolidated; route
  (Phase 4) so a recognized task hits its procedure.
- *Exit criteria:* **10–100× savings** on repeat task types once procedures are cached; rising
  accuracy from case-based reuse; decay keeps the store bounded.
- *§18 metric:* cost-per-task on a *repetitive* workload over time (should fall) + accuracy on
  repeat tasks — `Research/05_memory_and_continual/continual-learning-without-retrain.md`.
- *Caveat:* **memory staleness/drift** — a consolidated-but-now-wrong memory is *worse than none*
  (retrieved with the authority of a past success); a compiled procedure encoding a now-wrong
  assumption produces wrong answers *fast*.

**Phase 6 — Activation steering (a near-free control panel — but last, and gated).**
- *Scope:* Behind the Phase-2 monitor+gate only: gated CAA/ITI residual read/write for
  honesty/persona/style; read feeds `belief`, write shapes `decoder`, fallback = the decide step.
- *Dependencies:* the read-monitor + confidence gate (Phase 2) so a misfire is *catchable*.
- *Exit criteria:* targeted mean-effect win (e.g. ITI raised TruthfulQA 32.5%→65.1%) *with* the
  per-sample wrong-way rate measured and the fallback demonstrably catching misfires.
- *§18 metric:* steered-vs-unsteered on the target behavior *plus* the wrong-way sample fraction —
  `Research/03_activation_representation_engineering/representation-engineering-survey.md`.
- *Caveat — why it is last despite being nearly free:* steering is a *linear approximation* —
  **29–43% of samples can move the WRONG way** (anti-steerability), it generalizes poorly OOD,
  high strength trades off capability, and it is an *open question* whether directions survive
  4-bit GGUF quantization without recalibration. Conditional (CAST-gated), monitored, calibrated
  on the *served quant*, and fall-backable, or not shipped.

### What the local repos already provide vs what is left to build

```mermaid
flowchart LR
    subgraph HAVE["ALREADY BUILT (port, don't reinvent) — §15 gap analysis"]
        H5["L5 belief: dB/Beta/fusion/abstain — Cognos + Wizard (VERY STRONG)"]
        H6["L6 memory: store/spreading-act/Hebbian/procedures — Wizard (VERY STRONG)"]
        H4["L4 verify: critique/ProbLog/solver/defeaters — Cognos + Wizard (STRONG)"]
        HL["controller: external decide-step end-to-end — both (STRONG)"]
        H2["L2 context: intent-typed reduction + working memory — CRL + Wizard (STRONG)"]
    end
    subgraph BUILD["LEFT TO BUILD / partial"]
        B7["L7: LEARNED router + capability CASCADE (heuristic only today)"]
        B5C["L5: calibration CLOSE-OUT — ECE/risk-coverage/conformal (logged, not fitted)"]
        B1["L3: external-verifier-gated Self-Consistency@N (single-pass today)"]
        B01["L0/L1: serving + decoding control (absent — needs logit access)"]
        B03["steering (§03): absent — needs residual access; gated"]
        BEV["§18: per-band ablation under stacking (unproven for this stack)"]
    end
    HAVE -.composition gap.-> BUILD
```

### Timeline (Gantt) — the ROI-ordered phases

```mermaid
gantt
    title Cheap-wins ROI roadmap (design-phase sequencing; measure after every phase)
    dateFormat  X
    axisFormat  P%s
    section Foundation
    P0 Harness + CoT + Self-Consistency      :p0, 0, 2
    section Quality bands
    P1 Verification (CoVe + solvers)          :p1, after p0, 2
    P2 Belief + dB gate (calibration close)   :p2, after p1, 2
    section Knowledge & cost
    P3 Retrieval + semantic cache             :p3, after p2, 2
    P4 Routing + capability cascade           :p4, after p2, 2
    section Compounding & gated levers
    P5 Memory + procedure compilation         :p5, after p4, 2
    P6 Activation steering (gated, last)      :p6, after p5, 1
    section Cross-cutting (continuous)
    Eval / regression / cost budget           :crit, ev, 0, 11
    Boundary: compile hot scaffold (on-demand):milestone, bc, after p5, 0
```

Note: P3 (retrieval/cache) and P4 (routing/cascade) both depend only on P2 and are largely
*parallelizable* in build order; P5 depends on P4. The "add one band, measure, keep only on a
real net gain, then add the next" discipline is non-negotiable — gains are not additive (§7).

---

## 6. Cross-cutting concerns

**Evaluation / regression harness (the spine, continuous).** Step 0 and every step after.
A golden-set + snapshot regression harness, **paired A/B** over a fixed query set with fixed
seeds, **per-band ablations** (add/remove one band → attribute the marginal gain),
**seed-variance** so a "gain" within noise is not banked, and a contamination-resistant,
freshly-authored/held-out subset as the trustworthy core
(`Research/18_evaluation_and_measurement/ab-testing-and-ablations.md`,
`regression-harness.md`). Pin a deterministic, checkable-answer core (GSM8K, HumanEval) because
an LLM-as-judge has its own biases, and benchmarks suffer **contamination** (leaked test items
inflate scores) and **saturation** (real differences vanish into noise). *You may not claim a
gain you cannot measure.*

**Cost / latency budgeting.** The economic claim — raise worst-case quality while keeping
*average* latency ≈1× — is a budgeting problem solved by **route + tiered gate + cache + cap**
(`Research/17_synthesis_architecture/open-problems.md`, problem 4): difficulty routing dispatches
the easy majority to a ≈1× path; the tiered confidence gate pays the K× signal only when the
cheap ledger lands in the uncertain band; semantic caching drives repeats toward 0×;
speculative decoding cuts serial latency. `observability/cost_meter.py` enforces a hard
per-request cap (the cgroup/time-slice analogy). *Open:* break-even points (the routing
threshold, the N for self-consistency, the escalate trigger) are **workload- and
hardware-specific** with no closed form — they are tuned empirically against the harness.

**Boundary-case escalation — compile a stable, hot scaffold into weights.** This is the
amortization path for open problem #4 (latency/cost) and the inverse of this corpus's thesis.
The corpus says: *add intelligence as an inference-time outer loop without touching weights.*
The companion boundary-case article — **"Compiling Agentic Workflows into LLM Weights:
Near-Frontier Quality at Two Orders of Magnitude Less Cost"** — says the *converse*: once an
inference-time scaffold (CoT / verification / routing / tools) is **proven valuable but too
expensive to run at scale**, you can **distill (compile) its behavior into a cheaper model's
weights** for roughly **100× (two orders of magnitude) lower cost at near-frontier quality**.
It **touches weights**, so within this corpus it is a flagged **boundary case** (group 02,
alongside PEFT and editing), realized by `boundary/compile_scaffold.py` and gated at L7 — *not*
a core inference-time technique. The decision rule: run the loop in inference-time mode while a
task type is *novel or shifting*; when a scaffold becomes **stable and hot** (high volume, stable
distribution, the loop repeatedly produces the same verified shape — exactly the signal the L6
procedure-compiler already detects at 3×), graduate it down the cost curve by *compiling it into
weights* — the train-time counterpart of the L6 procedure-compilation move
(`Research/02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md`). The same caveats
as all weight-touching apply: it forfeits the reversibility, hot-swappability, and
forgetting-safety that keep the rest of the stack at arm's length from weights, so it is a
last-mile *amortization* of a proven, hot path — never the first move.

**Safety / guardrails.** Admission-time guardrails reject prompt injection, jailbreak, and PII
leakage *before* any compute
(`Research/10_tool_use_and_agents/guardrails-and-safety-filtering.md`); tool/action use is gated
by an `assess_action`-style risk interlock (success/harm/expected-utility, destructive-verb
penalty — port from Cognos/Wizard); a **caveat/hedge** enforcement layer forces honesty about
low-confidence claims (Wizard `caveat_hedge_hook`); and the decide step's **abstain** arm is
itself a safety mechanism — the system declines rather than confabulates. Steering and editing
(the weight/residual-touching plug-ins) carry their own monitors and fallbacks.

---

## 7. Risks and open problems (tied to the six, with mitigations)

The stack is *a policy for spending inference compute well, not a correctness guarantee.* Six
problems remain genuinely open (`Research/17_synthesis_architecture/open-problems.md`); honesty
about them is mandatory — *a system that pretends these are solved is the failure mode.*

| # | Open problem | Evidence | Band it bounds | Mitigation we build (and its residual limit) |
|---|---|---|---|---|
| **1** | **Steering anti-steerability** — per-sample unreliable, OOD-brittle | 29–43% of samples move the *wrong* way (Tan et al. 2407.12404); ITI mean-win 32.5%→65.1% hides it | `steering` (L7→L1 plug-in) | Conditional (CAST gate) + monitored (RepReading) + calibrated on the *served quant* + fall-backable (post-steer-bad → abstain). *Residual:* the per-sample linearity ceiling is *contained, not removed*; survival under 4-bit GGUF is unverified → Phase 6, gated. |
| **2** | **Self-correction limits** — "just loop more" fails | Unaided self-correction *worsens* reasoning (Huang 2310.01798) | `verify` (L4), `reason` (L3) | L4 is defined as *external/independent* (CoVe fresh-context, execution, PRM, solver, premise-isolation); iterations *bounded* (≤3). *Residual:* no general way to know *in advance* whether a task has a cheap independent check — pure-NL reasoning may have none → fall back to sampling + abstain. |
| **3** | **Evaluation under stacking** — gains non-additive, benchmarks compromised | per-band deltas don't sum; bands interfere; MMLU/GSM8K contamination + saturation | the *claim of every band* | Paired A/B + per-band ablation + seed-variance + contamination-resistant held-out core; add-one-measure-keep discipline. *Residual:* **no principled theory** of when bands compose vs interfere — empirical, per-workload, per-model. |
| **4** | **Latency/cost budget** — levers cost 5–40×, average must stay ≈1× | SC 4–8×; ToT/MCTS 10–100×; remote escalation 5–40× | `router` (L7) | Route + tiered gate + cache + speculative decode + hard cap; **and the boundary-case compile-to-weights amortization (§6) for stable hot scaffolds**. *Residual:* break-even points are workload/hardware-specific, no closed form; FrugalGPT's 98% is *not portable*. |
| **5** | **Memory staleness & drift** — the way it "learns" can rot | a consolidated-but-wrong memory is *worse than none*; ROME/MEMIT edits collide & ripple | `memory` (L6), procedure-compile | Consolidate only *verified* episodes; decay (Ebbinghaus) + freshness/version keying; defeasible/AGM conflict resolution; **prefer retrieval over editing** (reversible vs not). *Residual:* **no general automatic staleness detector** — knowing a stored fact went wrong without re-verifying everything is unsolved. |
| **6** | **Compositional interference & ordering** | steering × constraint-decode × routing pull apart; L0–L7 order is a design choice unproven optimal | the *whole stack* | Keep interventions conditional + monitored so collisions are observable; ablate compositions pairwise; treat ordering as *tunable*, selected by the harness. *Residual:* **no principled compositional theory** exists — the deepest of the six; resolved only by measurement, one composition at a time. |

**Cross-cutting risk — the consistent-falsehood blind spot.** When every signal (sampling,
verification, the gate) agrees on the *same* wrong fact, the loop confidently emits it; this
defeats problems 2, 3, and the gate simultaneously
(`Research/17_synthesis_architecture/composition-and-control-loop.md`). The only backstops are an
*independent* ground-truth source (retrieval, a solver) and the abstain arm — neither is a
guarantee.

**The honest framing.** These six are not reasons to abandon the architecture — the local repos
*prove* the stack delivers real, measured gains without retraining
(`Research/15_prior_art_local_repos/what-is-already-built-vs-missing.md`). They are the boundary
of what inference-time augmentation of a frozen model can currently promise: **cheaper, more
accurate, and calibrated-to-abstain on a stationary, measurable workload — but not magically
correct, not free of per-sample failure, not self-improving by introspection alone, and not
composable without measurement.** The architecture's central honesty is that it makes its own
uncertainty *visible and actionable* (the external decide step, problem-by-problem fallbacks)
rather than hiding it — which is the most a frozen model wrapped in an outer loop can faithfully
offer.

---

### Sources & corpus cross-references

- Architecture & loop: `Research/17_synthesis_architecture/proposed-architecture.md`,
  `composition-and-control-loop.md`, `cheap-wins-first.md`, `open-problems.md`.
- Prior art (port targets + gaps): `Research/15_prior_art_local_repos/what-is-already-built-vs-missing.md`,
  `cognos.md`, `wizard-erasmus.md`.
- Per-band technique groups: §01 reasoning, §03 steering, §04 retrieval, §05 memory, §06/§06b
  decoding & long-context, §07 verification, §08 belief, §11 routing, §12 context, §18 evaluation
  (paths as cited inline above).
- Boundary cases (weight-touching, flagged): `Research/02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md`,
  `model-knowledge-editing.md`, plus the companion article *"Compiling Agentic Workflows into LLM
  Weights"* as the compile-to-weights amortization path (§6).
- Key cited caveats: Huang 2310.01798 (self-correction worsens reasoning), Tan et al. 2407.12404
  (anti-steerability 29–43%), Wang 2203.11171 (self-consistency plateaus N≈8), Ong 2406.18665 /
  Chen 2305.05176 (routing/cascade economics, not portable), Yadkori 2405.01563 (conformal
  abstention, coverage marginal/shift-fragile).
