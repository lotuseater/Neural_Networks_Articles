# Making an Existing Local LLM Smarter — *Fast*, Without Retraining

> A research corpus. **Thesis: intelligence can be added as an outer loop.** A frozen model is a
> fixed inference engine; the gains come not from changing its weights but from **what we feed it**
> (context/retrieval), **how many times we run it** (sampling/search), **how we check its outputs**
> (verification), **what state we attach** (memory), and **how we route and budget compute**
> (routing/cascades). No base-weight retraining; design sketches + prose, not a runnable system.

*This index is the map of the whole corpus: the synthesis spine (which band each group fills), the
flat group map, the **doc dependency graph** (what to read before what), and the **§16 metaphor →
technique index**. New readers start at `00_overview/`; the [executive summary](00_overview/executive-summary.md),
[thesis](00_overview/the-thesis.md), [taxonomy map](00_overview/taxonomy-map.md), and
[cost-quality cheat-sheet](00_overview/cost-quality-cheatsheet.md) are the four-doc on-ramp.*

## Final deliverables (the distilled synthesis — start here for the short version)

Three user-facing artifacts in [`../deliverables/`](../deliverables/) synthesize this 88-doc corpus
for different audiences. Read these for the distilled version, or dive into the groups below for depth:

- **[Research document](../deliverables/research-document.md)** — a ~3,900-word top-to-bottom narrative
  of the whole thesis: why-not-retrain, the eight technique families A–H with load-bearing numbers and
  caveats, the L0–L7 architecture + external control loop, the cheap-wins ROI roadmap, and the six open
  problems *(3 Mermaid diagrams: taxonomy, stack, control loop)*.
- **[Presentation](../deliverables/presentation.md)** — a 24-slide Marp deck of the same arc for a
  talk/readout *(2 Mermaid + 2 ASCII diagrams)*.
- **[Development plan](../deliverables/development-plan.md)** — a **design-only**, ROI-ordered 7-phase
  build plan: the L0–L7 stack as concrete named modules, a proposed repo layout, per-phase exit
  criteria and §18 metrics, prior-art symbols to port from Cognos / Wizard_Erasmus, and the
  boundary-case compile-to-weights amortization path *(5 Mermaid diagrams: component architecture,
  control-loop sequence, data-flow, have-vs-build map, roadmap gantt)*.

*(Design and prose only — no runnable system, per the corpus constraints below.)*

## How to read this

1. **Start at** `00_overview/` — executive summary, the thesis, the taxonomy map, and the
   cost/quality ROI cheat-sheet (which techniques to reach for first).
2. **Technique families** are `01`–`12` (the levers) and `14` (systems-software patterns for the
   outer loop).
3. **Foundations & framings:** `13` cognitive science, `16` metaphors, `08` the probabilistic core.
4. **Proof it works:** `15` documents three local repos that already implement much of the stack.
5. **Commit & measure:** `17` synthesizes one architecture + control loop; `18` is how you evaluate
   any of it without fooling yourself.

## The synthesis spine (every technique places itself in this stack)

| Band | Layer | Group |
|------|-------|-------|
| L0 | Quantized weights + serving runtime | `06_decoding_and_speed` |
| L1 | Decoding controller | `06_decoding_and_speed` |
| L2 | Context assembly (retrieve / compress / long-context / cache) | `04`, `06b`, `12` |
| L3 | Reasoning (CoT / decompose / search) | `01_inference_time_reasoning` |
| L4 | Verification (neurosymbolic / CoVe / PRM) | `07_neurosymbolic_and_verification` |
| L5 | Probabilistic belief + abstain (Jaynes dB) | `08_probabilistic_bayesian_layer` |
| L6 | Memory read/write (episodic / procedural) | `05_memory_and_continual` |
| L7 | Routing / escalation (spans all bands) | `11_routing_cascades_ensembles` |

**Control loop:** admit → route → assemble context → reason → verify → fuse evidence (dB, calibrate)
→ **decide {answer | escalate | abstain}** → write memory → emit + log. The *decide* step is an
explicit external controller, never an in-prompt self-judge.

## Map of the corpus

| Group | Theme |
|-------|-------|
| `00_overview` | Executive summary, thesis, taxonomy, ROI cheat-sheet, glossary |
| `01_inference_time_reasoning` | CoT / ToT / search, test-time compute, self-improvement (+ Huang caveat), self-consistency, decomposition |
| `02_parameter_efficient_overlays` | LoRA/QLoRA, adapters, prefix/LLaMA-Adapter, knowledge editing, workflow-distillation-into-weights — the "boundary cases" that touch weights |
| `03_activation_representation_engineering` | Steering / task / function vectors, SAE features — the residual stream as a control panel |
| `04_retrieval_augmentation` | RAG foundations + advanced; RAG-as-virtual-memory; semantic caching |
| `05_memory_and_continual` | Long-term memory, memory-as-graph, consolidation/decay, continual-without-retrain, case-based |
| `06_decoding_and_speed` | Quantization, serving/throughput, speculative/parallel decoding, constrained decoding, contrastive decoding, KV/prompt cache |
| `06b_long_context_without_retraining` | Position interpolation/YaRN, training-free extension, long-context recall |
| `07_neurosymbolic_and_verification` | PAL/solvers, self-verification, type-checking-as-verification, defeasible argumentation |
| `08_probabilistic_bayesian_layer` | Jaynes foundations, calibration/uncertainty, evidence fusion, confidence in decibels |
| `09_prompt_program_optimization` | APE/OPRO, DSPy, TextGrad |
| `10_tool_use_and_agents` | Function calling, agent loops, agentic RAG, guardrails/safety |
| `11_routing_cascades_ensembles` | Model routing, cascades/frugality, mixture-of-agents, skill/adapter routing |
| `12_context_management` | Prompt compression, context-reducer-lab lessons, working-set/eviction |
| `13_cognitive_science_framings` | Dual-process, global workspace/blackboard, predictive processing, cognitive architectures |
| `14_systems_software_lessons` | Operating systems, Linux kernel, compilers → outer-loop patterns |
| `15_prior_art_local_repos` | Cognos, Wizard_Erasmus, context-reducer-lab — working proof + gap analysis |
| `16_metaphors_and_analogies` | Jaynes' robot, physics/games, time/mind, myth/literature, inspiration bank |
| `17_synthesis_architecture` | The proposed architecture, cheap-wins-first roadmap, the control loop, open problems |
| `18_evaluation_and_measurement` | Benchmarks, A/B & ablations, calibration/selective eval, cost-quality-latency, regression harness |
| `_sources` | Reading list, book-acquisition provenance, full bibliography |

## The doc dependency graph (what to read before what)

The flat map above lists *where* every group sits; this graph lists *how they depend on each other* —
the edges a reader or implementer should traverse. Read it as `A → B` = "A underpins / should be read
before B." It is distinct from the [taxonomy map](00_overview/taxonomy-map.md) (a flat catalogue) and
from the [control loop](#the-synthesis-spine-every-technique-places-itself-in-this-stack) (a runtime
order); this is the *reading/dependency* order.

**Foundational roots (read first; everything leans on them):**

- `00_overview/the-thesis.md` **→ all** — the intelligence-as-outer-loop frame every doc is a facet of.
- `18_evaluation_and_measurement` **→ all** — *you cannot claim a gain you cannot measure.* §18
  underpins every technique's numbers; the non-additivity rule
  (`18/ab-testing-and-ablations.md`) governs the whole stack and is cited by
  `00/cost-quality-cheatsheet.md`, `11/mixture-of-agents.md`, and `17/*`.
- `14/operating-systems.md` **→ `04` (rag-as-virtual-memory), `12` (working-set-and-eviction), `05`** —
  defines the **paging↔RAG** metaphor *once*; §04/§05/§12 cite it rather than re-derive it.
- `08/jaynes-foundations.md` **→ `08/*` → `07`, `11`, `17`** — the dB/MaxEnt belief scale that the
  abstain gate, evidence fusion, and the control loop's *decide* step all consume.

**Spine edges (bottom-up assembly order, L0→L7):**

- `06/quantization-and-formats.md` **→ `06/serving-and-throughput.md`, `06/speculative-and-parallel-decoding.md`** —
  the L0/L1 base before any decoding optimization; all three share the *batch-size-reversal* caveat.
- `04/rag-foundations.md` **→ `04/advanced-rag.md` → `04/rag-as-virtual-memory.md`** (L2 retrieval),
  and `06b/position-interpolation-and-yarn.md` **→ `06b/training-free-extension.md` →
  `06b/long-context-retrieval-and-recall.md`** (L2 long-context) — both feed
  `12/working-set-and-eviction.md` (budget the window).
- `01/chain-tree-graph-of-thought.md` **→ `01/self-consistency-and-ensembles.md` →
  `01/test-time-compute-scaling.md`** (L3) — CoT before sampling before compute-optimal allocation;
  `01/self-improvement-loops.md` carries the **Huang (2310.01798)** caveat that mandates an *external*
  verifier.
- `07/self-verification.md` + `07/program-aided-and-solvers.md` (L4) **→ `08/evidence-fusion.md` →
  `08/confidence-in-decibels.md`** (L5) — verify, then fuse signals, then gate answer/abstain.
- `05/long-term-memory-architectures.md` **→ `05/continual-learning-without-retrain.md`** (L6) —
  procedure compilation builds on paged memory.
- `11/model-routing.md` **→ `11/cascades-and-frugality.md`, `11/skill-and-adapter-routing.md`** (L7) —
  routing is the spine that ties the bands together.

**Cross-cutting / behaviour edges:**

- `02/peft-overview.md` **→ `02/when-overlays-vs-pure-inference.md`** — and `02` is reached *only* from
  the [thesis](00_overview/the-thesis.md)'s boundary rule (retraining-adjacent, flagged).
- `02/workflow-distillation-into-weights.md` (the **most extreme** §02 boundary case — *full*
  fine-tuning, not a low-rank overlay) is the **train-time dual** of three inference-time docs: it
  amortizes `01/test-time-compute-scaling.md`'s "trained-in long thinking" boundary, is the
  weight-based alternative to `05/continual-learning-without-retrain.md` (compile the procedure vs
  cache it), and is the train-time counterpart of `11/cascades-and-frugality.md`'s per-request
  frugality. It instantiates the `14/compilers.md` interpreter-vs-AOT-binary frame and the
  `13/cognitive-architectures.md` proceduralization analogue, and is the explicit escape-valve for
  `17/open-problems.md` #4 (compile a stable, hot scaffold *out* of the request path) — the
  last-resort escalation past `17/cheap-wins-first.md`'s weight-free steps 7–8.
- `02/when-overlays-vs-pure-inference.md` **↔ `04` ↔ `03/steering-vectors.md`** — the
  *knowledge→retrieve / behaviour-occasional→steer / behaviour-stable→overlay* decision triangle.
- `01/self-improvement-loops.md` (the model's own refinement + Huang) **vs** `07/*` (external
  verification) — the boundary ruling: §01 is *self*-correction's limit, §07 is why an *independent*
  check escapes it.
- `06/kv-cache-and-prompt-cache.md` (intra-request) **vs** `04/semantic-and-response-caching.md`
  (cross-request) — two different "caches," kept distinct by the brief's boundary ruling.
- `13/*` and `16/*` **→ `17/proposed-architecture.md`** — cognitive-science framings and metaphors
  *donate design moves* to the synthesis but are never evidence (proof is §18).
- `15/*` **→ `17/proposed-architecture.md`** — the three local repos are existing proof that the
  synthesis integrates, not greenfields.
- **Everything → `17_synthesis_architecture`** — `17` is the convergence point (architecture +
  cheap-wins roadmap + control loop + open problems); **`17` → `18`** to validate.

## The §16 metaphor → technique index

Every vivid image in the corpus is bound to a *real mechanism* in some band. The full table
(`metaphor ⇒ mechanism ⇒ band ⇒ caveat`) lives in
[16/inspiration-bank.md](16_metaphors_and_analogies/inspiration-bank.md); this is the compact pointer
from image to the doc that proves it. A metaphor is a **generator of design moves, never evidence** —
the warrant is always the [§18 measurement](18_evaluation_and_measurement/ab-testing-and-ablations.md).

| Metaphor | → Technique / mechanism | Band → group |
|---|---|---|
| **Oz the Humbug** (grants gifts already latent) | Scaffold *elicits & routes* latent capability, never installs it (the thesis ceiling) | L7 → [thesis](00_overview/the-thesis.md), [§17](17_synthesis_architecture/proposed-architecture.md) |
| **Caucus-race** (all win, no finish line) | Ungrounded self-eval fails ⇒ *decide* must be an **external** controller | L4/L5 → [§07](07_neurosymbolic_and_verification/self-verification.md), [§17 loop](17_synthesis_architecture/composition-and-control-loop.md) |
| **Cheshire Cat** ("depends where you want to get to") | Routing requires an explicit objective | L7 → [§11 routing](11_routing_cascades_ensembles/model-routing.md) |
| **Mímir's well** (mead drunk each morning) | RAG is a recurring per-query subscription cost | L2 → [§04 RAG](04_retrieval_augmentation/rag-foundations.md) |
| **Huginn & Muninn** (Thought & Memory fly out, return) | Dispatch retrieval/sub-agents → return to a workspace; spreading activation | L6/L7 → [§05 KG](05_memory_and_continual/memory-as-knowledge-graph.md), [§10](10_tool_use_and_agents/agent-loops.md) |
| **Ariadne's clew** | The recoverable reasoning trace (backtrack / replay / case reuse) | L3/L6 → [§01](01_inference_time_reasoning/chain-tree-graph-of-thought.md), [§05 cases](05_memory_and_continual/case-based-and-analogical-reasoning.md) |
| **Proteus** (held fast through every shape) | Verification as adversarial grappling; pin across samples | L4 → [§07](07_neurosymbolic_and_verification/self-verification.md), [§01 SC](01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| **Daedalus' wings** | Tool use: bolt on an external organ instead of touching weights | L7/L3 → [§10 tools](10_tool_use_and_agents/function-calling-and-tools.md), [§07 PAL](07_neurosymbolic_and_verification/program-aided-and-solvers.md) |
| **Lem's "machine for things starting with N"** | Constrained / grammar-guided decoding | L1 → [§06](06_decoding_and_speed/guided-and-constrained-decoding.md) |
| **Jaynes' inference robot** | A separate belief layer with reproducible update rules | L5 → [§08 Jaynes](08_probabilistic_bayesian_layer/jaynes-foundations.md) |
| **Evidence in decibels** | A linear, reason-able confidence scale for fuse + gate | L5 → [§08 dB](08_probabilistic_bayesian_layer/confidence-in-decibels.md) |
| **Feynman path integral** (sum over paths) | Self-consistency: marginalize over sampled reasoning traces | L3 → [§01 SC](01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| **Least action / dominant path** | Compute-optimal test-time allocation | L3/L7 → [§01](01_inference_time_reasoning/test-time-compute-scaling.md), [§11 cascades](11_routing_cascades_ensembles/cascades-and-frugality.md) |
| **MCTS over game trees** | ToT/GoT structured search (Game-of-24 4%→74%) | L3 → [§01 ToT/GoT](01_inference_time_reasoning/chain-tree-graph-of-thought.md) |
| **Bergson's *durée*** | Latency-aware compute budgeting | L7 → [§01](01_inference_time_reasoning/test-time-compute-scaling.md), [§11](11_routing_cascades_ensembles/model-routing.md) |
| **Camus' Sisyphus** | Bounded rationality + graceful abstention | L5 → [§08 abstain](08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) |
| **Kahneman System 1 / 2** | Dual-process routing — *the gain is in the switch* | L7 → [§13](13_cognitive_science_framings/dual-process-system12.md), [§11](11_routing_cascades_ensembles/model-routing.md) |
| **Global Workspace / Society of Mind** | Blackboard multi-agent orchestration | L7 → [§13 GWT](13_cognitive_science_framings/global-workspace-and-blackboard.md), [§11 MoA](11_routing_cascades_ensembles/mixture-of-agents.md) |
| **Predictive processing / free energy** | Surprisal-gated compute: high surprise ⇒ rethink or retrieve | L5/L2 → [§13](13_cognitive_science_framings/predictive-processing-free-energy.md), [§04 trigger](04_retrieval_augmentation/advanced-rag.md) |
| **ACT-R chunking** | Procedure compilation (cache after ~3×, 10–100× saving) | L6/L7 → [§13](13_cognitive_science_framings/cognitive-architectures.md), [§05](05_memory_and_continual/continual-learning-without-retrain.md) |
| **SOAR impasse → subgoal** | Impasse-as-trigger spawns a subgoal / tool call | L7 → [§13](13_cognitive_science_framings/cognitive-architectures.md), [§10](10_tool_use_and_agents/agent-loops.md) |
| **Simon's satisficing** | Adaptive stopping (ReASC: same quality, −70% cost) | L3/L7 → [§01 SC](01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| **eBPF (verified bytecode in-kernel)** | Runtime-verified skill injection | L7 → [§14 kernel](14_systems_software_lessons/linux-kernel.md), [§11 skill](11_routing_cascades_ensembles/skill-and-adapter-routing.md) |
| **Compiler IR / SSA** | A normalized, checkable "thought-IR" | L3/L4 → [§14 compilers](14_systems_software_lessons/compilers.md), [§07 types](07_neurosymbolic_and_verification/type-checking-as-verification.md) |
| **Virtual memory / demand paging** | RAG as paging (working set, prefetch, evict, OOM) | L2 → [§14 OS](14_systems_software_lessons/operating-systems.md), [§04 RAG-as-VM](04_retrieval_augmentation/rag-as-virtual-memory.md), [§12](12_context_management/working-set-and-eviction.md) |
| **Register allocation** | Context budgeting — scarce slots to highest-value items | L2 → [§14 compilers](14_systems_software_lessons/compilers.md), [§12](12_context_management/working-set-and-eviction.md) |
| **Copy-on-write** | Cheap hypothesis forking (shared prefix free) | L3 → [§14 OS](14_systems_software_lessons/operating-systems.md), [§01 search](01_inference_time_reasoning/chain-tree-graph-of-thought.md) |
| **Loadable kernel modules** | Hot-plug skills / LoRA hot-swap | L7 → [§14 kernel](14_systems_software_lessons/linux-kernel.md), [§11 skill](11_routing_cascades_ensembles/skill-and-adapter-routing.md) |
| **JIT + profile-guided optimization** | Memoized / compiled reasoning paths; semantic cache | L6/L7 → [§14 compilers](14_systems_software_lessons/compilers.md), [§04 cache](04_retrieval_augmentation/semantic-and-response-caching.md) |

The standing caveat on the whole index: **the source domain's *hard* guarantees (eBPF soundness, SSA's
clean grammar) degrade to the LLM's *statistical* ones**, and the mechanisms are **not additive** — see
the [inspiration bank's honest-limits section](16_metaphors_and_analogies/inspiration-bank.md).

## Constraints (the frame for every document)

- **No retraining of base weights.** PEFT overlays and surgical edits appear only as flagged
  boundary cases with an explicit "when the tiny cost is justified vs. staying inference-time."
- **Research/writing only.** Mechanism pseudocode and design sketches — no runnable system.
- **Honesty about limits is required.** Caveats (anti-steerability, the Huang self-correction
  result, RAG staleness, ensemble non-additivity, cost blow-ups) are documented as first-class.
