# Inspiration Bank — Cross-Domain Metaphors, Each Mapped to a Mechanism

> *Metaphor / catalogue doc.* This is the **running index** for the whole metaphor layer: a set
> of tables that take every vivid cross-domain image used anywhere in the corpus and reduce it to
> **image ⇒ concrete augmentation mechanism ⇒ which group/band it feeds ⇒ the honest limit**. It
> aggregates the four narrative §16 docs ([jaynes-robot-inference-engine.md](jaynes-robot-inference-engine.md),
> [physics-and-games.md](physics-and-games.md), [time-and-mind.md](time-and-mind.md),
> [myth-literature-and-magic.md](myth-literature-and-magic.md)), the cognitive-science framings of
> [§13](../13_cognitive_science_framings/), and the systems-software mappings of
> [§14](../14_systems_software_lessons/). **Rule of the bank:** an entry earns its place only if
> the metaphor's column 2 names a *real, implementable mechanism* that already has a home in the
> stack. A metaphor with no mechanism is deleted, not parked.

## How to read this bank

Every row is `metaphor ⇒ mechanism ⇒ band/group ⇒ caveat`. The **band** column uses the L0–L7
stack from the brief (L0 weights/runtime · L1 decoding · L2 context · L3 reasoning · L4
verification · L5 belief/abstain · L6 memory · L7 routing/orchestration). A metaphor is an
**intuition pump and a generator of design moves** — never evidence. The caveat column is not
optional; it is where the analogy stops being safe. The empirical claims behind any mechanism
live in its technique doc and are proven only by the [§18 measurement](../18_evaluation_and_measurement/)
protocol, never by the story.

---

## Table A — Myth, literature & magic ([myth-literature-and-magic.md](myth-literature-and-magic.md))

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **Oz the Humbug** — "good man, bad Wizard" grants gifts by handing out a diploma / heart / medal (Baum) | The thesis itself: scaffold **licenses & routes latent capability**, never installs it | L7 → [§00 thesis](../00_overview/the-thesis.md), [§17](../17_synthesis_architecture/proposed-architecture.md) | Elicitation only — if the weights never encoded the skill, no prop conjures it (Huang ceiling) |
| **Tonal vs Nagual** (Castaneda) | Build a governable **scaffold (tonal)** around the ungovernable **weights (nagual)**; grow the island, never the ocean | whole stack → [§17](../17_synthesis_architecture/proposed-architecture.md) | The shoreline is porous: steering *does* reach the weights, unreliably (anti-steerability) |
| **Mímir's well** — Odin's eye pledged, mead drunk *each morning* (Edda) | **RAG is a recurring subscription**: a standing per-query token/latency cost + a staked context budget | L2 → [§04 RAG](../04_retrieval_augmentation/rag-foundations.md), [§04 RAG-as-VM](../04_retrieval_augmentation/rag-as-virtual-memory.md) | Stale wells poison: retrieved ≠ current; freshness must be policed |
| **Huginn (Thought) & Muninn (Memory)** fly out and return; Odin fears "lest he come not home" (Edda) | **Dispatch retrieval/sub-agents to gather → return to a workspace**; spreading activation; "not coming home" = recall failure | L6/L7 → [§05 KG](../05_memory_and_continual/memory-as-knowledge-graph.md), [§10 agent loops](../10_tool_use_and_agents/agent-loops.md) | Sub-agents can return noise or amplify one error to all (groupthink) |
| **Mnemosyne, mother of the Muses** (Graves) | **Memory precedes generation**: write/condition on episodic+procedural memory *before* you generate | L6 → [§05](../05_memory_and_continual/long-term-memory-architectures.md) | More memory ≠ better — interference & staleness force decay |
| **Ariadne's clew** through the Labyrinth (Graves) | The recoverable **reasoning trace** kept for backtrack/replay/audit; case reuse | L3/L6 → [§01 search](../01_inference_time_reasoning/chain-tree-graph-of-thought.md), [§05 cases](../05_memory_and_continual/case-based-and-analogical-reasoning.md) | A thread to a wrong exit still leads out wrong; traces need verification |
| **Proteus**, held fast through every shape, yields truth (Graves) | **Verification as adversarial grappling**: pin the model across samples/shape-shifts until a stable checkable answer | L4 → [§07 self-verification](../07_neurosymbolic_and_verification/self-verification.md), [§01 SC](../01_inference_time_reasoning/self-consistency-and-ensembles.md) | Stability ≠ truth — a confidently-wrong model stops shifting on a lie |
| **Daedalus builds wings** to escape (Graves) | **Tool use**: bolt on an external organ (interpreter/solver/retriever) instead of touching weights | L7/L3 → [§10 tools](../10_tool_use_and_agents/function-calling-and-tools.md), [§07 PAL](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) | Wings melt: tools fail/err; outputs need their own validation |
| **Trurl & Klapaucius** build machines that build machines (Lem) | The outer loop as a **constructor of scaffolds** — prompt-programs, compiled procedures, swappable overlays | L7 → [§09 compile](../09_prompt_program_optimization/dspy-and-compile.md), [§02 overlays](../02_parameter_efficient_overlays/peft-overview.md) | Constructors recurse into complexity; keep the scaffold auditable |
| **"Machine that makes anything starting with N"** (Lem) | **Constrained / grammar-guided decoding** — a fixed engine forced to a permitted output set | L1 → [§06 guided decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) | Over-constraining starves valid answers; grammar must match the task |
| **Cheshire Cat** — "depends where you want to get to" (Carroll) | **Routing requires an explicit objective**; objectiveless dispatch drifts | L7 → [§11 routing](../11_routing_cascades_ensembles/model-routing.md) | A wrong objective routes confidently to the wrong tier |
| **Caucus-race** — "all must have prizes," no finish line (Carroll) | The **ungrounded self-eval** failure → the *decide* step must be an **external** controller | L4/L5 → [§07](../07_neurosymbolic_and_verification/self-verification.md), [§17 loop](../17_synthesis_architecture/composition-and-control-loop.md) | External judges have their own bias/cost; they are not free truth |

## Table B — The reasoning robot ([jaynes-robot-inference-engine.md](jaynes-robot-inference-engine.md))

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **Jaynes' inference robot** that *must* reason consistently | A **belief layer** with explicit, reproducible update rules wrapped around the model — the model proposes, the robot scores | L5 → [§08 Jaynes](../08_probabilistic_bayesian_layer/jaynes-foundations.md) | The LLM is *not* coherent by construction; the robot must be a separate module |
| **Evidence in decibels** (−3 dB ≈ 50% odds; +10 dB = 10×) | A **linear, reason-able confidence scale** for fusing signals and gating answer/abstain | L5 → [§08 dB](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [§08 fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md) | Raw LLM logits are mis-calibrated; dB is only as honest as its calibration (Brier/ECE) |
| **MaxEnt priors** — least-committal distribution given constraints | Principled **prior / default belief** before evidence; abstain when evidence is thin | L5 → [§08 Jaynes](../08_probabilistic_bayesian_layer/jaynes-foundations.md) | Choosing the constraint set is itself a judgement call |
| **Consistency desiderata** (same info ⇒ same plausibility) | Design constraint: identical context must yield the same verdict — determinism in the controller | L5/L4 → [§08](../08_probabilistic_bayesian_layer/jaynes-foundations.md), [§07](../07_neurosymbolic_and_verification/self-verification.md) | Sampling temperature breaks this at L3; the controller must re-impose it |

## Table C — Physics & games ([physics-and-games.md](physics-and-games.md))

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **Feynman path integral** — amplitude = sum over *all* paths (Feynman) | **Self-consistency / marginalize over reasoning paths**: sample many traces, aggregate the answer | L3 → [§01 self-consistency](../01_inference_time_reasoning/self-consistency-and-ensembles.md) | Paths are *not* independent or equally weighted; gains **plateau by N≈8** |
| **Principle of least action** / dominant path | **Compute-optimal allocation**: spend sampling where it changes the answer, skip the easy | L3/L7 → [§01 test-time compute](../01_inference_time_reasoning/test-time-compute-scaling.md), [§11 cascades](../11_routing_cascades_ensembles/cascades-and-frugality.md) | "Dominant path" presumes a smooth landscape; reasoning is discrete & spiky |
| **Verification as a two-player game** (von Neumann & Morgenstern) | **Adversarial debate / prover-verifier**: a critic agent plays against the generator | L4 → [§07 self-verification](../07_neurosymbolic_and_verification/self-verification.md), [§11 MoA](../11_routing_cascades_ensembles/mixture-of-agents.md) | Both players share the same blind spots; collusion on a wrong answer is possible |
| **Minimax / value of a game** | **Process-reward / value model** ranks partial reasoning states | L4 → [§07 self-verification](../07_neurosymbolic_and_verification/self-verification.md) | A learned value model can be gamed by out-of-distribution traces |
| **Monte-Carlo tree search** over game trees | **ToT/GoT/MCTS-RAP** structured search (Game-of-24 4%→74%) | L3 → [§01 ToT/GoT](../01_inference_time_reasoning/chain-tree-graph-of-thought.md) | Cost **explodes** with branching; shallow trees only |

## Table D — Time & mind ([time-and-mind.md](time-and-mind.md))

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **Bergson's *durée*** — lived time ≠ clock time | **Latency-aware compute**: budget *thinking* by wall-clock the user will tolerate, not token count alone | L7 → [§01 test-time compute](../01_inference_time_reasoning/test-time-compute-scaling.md), [§11 routing](../11_routing_cascades_ensembles/model-routing.md) | Latency and quality trade off; "more durée" past a point just annoys |
| **Camus' Sisyphus** — meaning in a bounded, repeated task | **Bounded rationality + graceful abstention**: stop at "good enough," return *I-don't-know* without shame | L5 → [§08 calibration/abstain](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) | Abstaining too eagerly = useless; the threshold must be tuned & measured |
| **Red Queen** — "run to stay in place" (Carroll, *Looking-Glass*) | **Standing maintenance cost**: memory/index must be continually refreshed just to avoid staleness | L6/L2 → [§05 consolidation](../05_memory_and_continual/consolidation-and-decay.md), [§04 RAG](../04_retrieval_augmentation/rag-foundations.md) | *Caveat on the source:* this line is *Through the Looking-Glass*, not *Wonderland* |

## Table E — Cognitive science ([§13](../13_cognitive_science_framings/))

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **Kahneman System 1 / System 2** | **Dual-process routing**: cheap forward pass for easy inputs; CoT/self-consistency only for hard ones — *the gain is in the SWITCH* | L7 → [§13 dual-process](../13_cognitive_science_framings/dual-process-system12.md), [§11 routing](../11_routing_cascades_ensembles/model-routing.md) | Forcing System-2 on easy inputs wastes 5–20× tokens and can **overthink into wrong answers** |
| **Global Workspace / "central executive"** (Baars); **Society of Mind** (Minsky) | **Blackboard multi-agent orchestration**: specialists post to shared state; a broadcast bottleneck selects the winner | L7 → [§13 GWT](../13_cognitive_science_framings/global-workspace-and-blackboard.md), [§11 MoA](../11_routing_cascades_ensembles/mixture-of-agents.md) | Broadcast adds serialization latency; shared memory can amplify one error to all |
| **Predictive processing / free energy** — surprise drives action (Friston) | **Surprisal-gated compute**: high token-level surprisal/entropy ⇒ rethink or **retrieve** (active inference = sample the world to cut surprise) | L5/L2 → [§13 predictive-processing](../13_cognitive_science_framings/predictive-processing-free-energy.md), [§04 RAG trigger](../04_retrieval_augmentation/advanced-rag.md) | Raw perplexity is a noisy proxy for "being wrong"; needs calibration |
| **ACT-R chunking / skill acquisition** | **Procedure compilation**: after solving a task ~3×, cache the steps; later route to the cached procedure (10–100× saving) | L6/L7 → [§13 cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md), [§05 continual](../05_memory_and_continual/continual-learning-without-retrain.md) | A stale/over-general chunk fires on the wrong case; chunks need guards & decay |
| **SOAR impasse → subgoaling** | **Impasse-as-trigger**: "can't decide" automatically spawns a subgoal or **tool call** | L7 → [§13 cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md), [§10 agent loops](../10_tool_use_and_agents/agent-loops.md) | Detecting a true impasse (vs over-confidence) is itself the hard part |
| **Simon's satisficing** — "good enough," not optimal | **Adaptive stopping**: halt sampling/search at a confidence threshold (ReASC: same quality, −70% cost) | L3/L7 → [§01 self-consistency](../01_inference_time_reasoning/self-consistency-and-ensembles.md) | Threshold too low truncates hard problems; must be measured per task class |

## Table F — Systems software ([§14](../14_systems_software_lessons/))

> The **canonical** definition of the OS-paging↔RAG analogy lives in
> [§14 operating-systems.md](../14_systems_software_lessons/operating-systems.md); this row is an
> index pointer, not a re-derivation (per the brief's boundary ruling — don't duplicate).

| Metaphor (source) | Mechanism | Band → group | Caveat |
|---|---|---|---|
| **eBPF — runtime-*verified* bytecode in the kernel** | **Runtime verified skill injection** (the #1 systems-leverage mapping): admit a new skill only if it passes a verifier | L7 → [§14 linux-kernel](../14_systems_software_lessons/linux-kernel.md), [§11 skill routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) | An LLM "verifier" is not a sound static checker; the guarantee is statistical |
| **Compiler IR / SSA** — normalized intermediate form | A **normalized "thought-IR"**: canonicalize reasoning into a checkable intermediate representation | L3/L4 → [§14 compilers](../14_systems_software_lessons/compilers.md), [§07 type-checking](../07_neurosymbolic_and_verification/type-checking-as-verification.md) | NL doesn't have a clean grammar; the IR is lossy/approximate |
| **Virtual memory / demand paging** — working set, prefetch, eviction, OOM | **RAG as paging**: context = RAM, store = disk; prefetch, evict, and treat context-overflow as OOM | L2 → [§14 OS](../14_systems_software_lessons/operating-systems.md), [§04 RAG-as-VM](../04_retrieval_augmentation/rag-as-virtual-memory.md), [§12 working-set](../12_context_management/working-set-and-eviction.md) | Mis-prefetch wastes the scarcest budget (context); eviction can drop the needed page (lost-in-the-middle) |
| **Register allocation** — finitely many registers | **Context budgeting**: allocate scarce context slots to the highest-value items; spill the rest to memory | L2 → [§14 compilers](../14_systems_software_lessons/compilers.md), [§12 working-set](../12_context_management/working-set-and-eviction.md) | Value of an item is uncertain *before* you use it; allocation is a guess |
| **Copy-on-write (CoW)** | **Cheap hypothesis forking**: branch the reasoning state without copying the whole context | L3 → [§14 OS](../14_systems_software_lessons/operating-systems.md), [§01 search](../01_inference_time_reasoning/chain-tree-graph-of-thought.md) | Forks still multiply token cost when they *diverge*; only the shared prefix is free |
| **CFS scheduler + cgroups** — fair-share CPU | **Token / compute budgeting** across competing agents and steps | L7 → [§14 OS](../14_systems_software_lessons/operating-systems.md), [§11 cascades](../11_routing_cascades_ensembles/cascades-and-frugality.md) | Starvation: a low-priority but necessary step may never run |
| **Interrupts / syscalls** — controlled boundary crossings | **Tool calls**: a structured trap from "user-mode" generation into an external service | L7 → [§14 OS](../14_systems_software_lessons/operating-systems.md), [§10 function-calling](../10_tool_use_and_agents/function-calling-and-tools.md) | Each crossing has overhead + a failure surface; minimize chatter |
| **Loadable kernel modules (LKMs)** | **Hot-plug skills / LoRA hot-swap** without restarting the core | L7 → [§14 linux-kernel](../14_systems_software_lessons/linux-kernel.md), [§11 skill routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) | A bad module can destabilize the whole; isolation needed |
| **Namespaces / cgroups isolation** | **Per-agent isolation** of memory & tools (no cross-talk) | L7 → [§14 linux-kernel](../14_systems_software_lessons/linux-kernel.md), [§10 agentic environments](../10_tool_use_and_agents/agentic-rag-and-environments.md) | Over-isolation blocks beneficial sharing on the blackboard |
| **VFS — one interface over many filesystems** | **Uniform retrieval interface** over heterogeneous stores (vector DB, KG, web, files) | L2 → [§14 linux-kernel](../14_systems_software_lessons/linux-kernel.md), [§04 RAG](../04_retrieval_augmentation/rag-foundations.md) | A lowest-common-denominator interface hides source-specific strengths |
| **JIT + profile-guided optimization (PGO)** | **Memoized / compiled reasoning paths**: cache hot reasoning, optimize by observed frequency | L6/L7 → [§14 compilers](../14_systems_software_lessons/compilers.md), [§04 semantic cache](../04_retrieval_augmentation/semantic-and-response-caching.md) | A cached path can be stale or wrong for a near-miss query (cache-key fuzziness) |

## What this bank donates — the one move

The bank's reusable move is **mechanism-first metaphor discipline**: *never adopt an image until
you can name the layer it changes and the failure it introduces.* The columns enforce it. This
feeds the **L7 orchestration design** ([§17 proposed-architecture](../17_synthesis_architecture/proposed-architecture.md))
by giving every band a vivid, *bounded* mental model — and it feeds [§00's on-ramp](../00_overview/taxonomy-map.md)
by being the single place a reader can scan "image → what it actually is."

## Where it cashes out

Every row's third column *is* the cash-out: the bank is a routing table from intuition to the
technique doc that proves the mechanism. Highest-leverage destinations, by frequency of citation
above: belief/abstain ([§08](../08_probabilistic_bayesian_layer/jaynes-foundations.md)), routing
([§11](../11_routing_cascades_ensembles/model-routing.md)), verification
([§07](../07_neurosymbolic_and_verification/self-verification.md)), memory
([§05](../05_memory_and_continual/long-term-memory-architectures.md)), and the systems-software
pattern library ([§14](../14_systems_software_lessons/operating-systems.md)). The synthesis that
*composes* them is [§17](../17_synthesis_architecture/composition-and-control-loop.md).

## Honest limits — the failure modes of a metaphor bank

1. **A catalogue invites cherry-picking.** With ~40 images on hand, one can always find a
   metaphor that "justifies" a decision already made. The bank is a *generator* of hypotheses to
   test, **not** a warrant for any of them. The only warrant is the
   [§18 measurement](../18_evaluation_and_measurement/ab-testing-and-ablations.md) of the
   mechanism in column 2.
2. **Metaphors smuggle in false guarantees.** "Verified skill injection" borrows the *soundness*
   of eBPF's in-kernel verifier — but an LLM judge is **not** a sound static analyzer; the
   guarantee degrades to a probability. Likewise "thought-IR" borrows SSA's clean grammar that
   natural-language reasoning does not have. Always discount the source domain's hard guarantees
   to the LLM's statistical ones.
3. **The map is not additive.** Stacking the mechanisms behind ten rows does **not** stack ten
   gains; interactions are sub-additive and sometimes negative (the recurring corpus caveat —
   Self-Consistency plateaus by N≈8; forced System-2 *overthinks*; steering moves 29–43% of
   samples the wrong way). The bank lists levers independently; reality couples them.
4. **Two source-attribution caveats already flagged above:** the Red Queen line is from *Through
   the Looking-Glass*, not *Wonderland*; and Castaneda / Lem are read from an OCR scan and a
   Ukrainian translation respectively — cited as **metaphor sources only**, never as fact.
5. **Vividness is not validity.** The most memorable image (the Humbug) carries the most
   dangerous over-promise (that any latent skill can be conjured). Memorability and correctness
   are uncorrelated; weight the caveat column at least as heavily as the metaphor column.

## Source

This bank aggregates and indexes — its primary sources are the docs it points to and the Books
they cite. Consolidated:

- **Books** (`Books/…`): Graves, *The Greek Myths*; *The Poetic Edda*; Castaneda, *Tales of
  Power* (OCR, treated as fiction); Lem, *The Cyberiad* (*Kiберiада*, Ukrainian ed.); Carroll,
  *Alice in Wonderland* (and *Through the Looking-Glass* for the Red Queen, by reference); Baum,
  *The Wizard of Oz*; Feynman, *Lectures on Physics* (path integral, least action); von Neumann &
  Morgenstern, *Theory of Games and Economic Behavior*; Bergson, *Time and Free Will* (durée);
  Camus, *The Myth of Sisyphus*; Jaynes, *Probability Theory: The Logic of Science* (dB, MaxEnt).
  Per-image line numbers are given in the narrative §16 docs that own each table.
- **Cognitive science** (Table E): seeded from
  [`research/_inbox/13_cognitive_science_framings.json`](../_inbox/13_cognitive_science_framings.json)
  — Kahneman (System 1/2); Baars (Global Workspace); Minsky (*Society of Mind*); Friston
  (free-energy / active inference); Anderson (ACT-R); Laird/Newell (SOAR); Simon (satisficing).
  Representative papers from that inbox: *Reasoning on a Spectrum: Aligning LLMs to System 1 and
  System 2* (arXiv 2502.12470); *Think More, Hallucinate Less* (arXiv 2501.01306).
- **Systems software** (Table F): the synthesis §3D mappings, defined canonically in
  [§14](../14_systems_software_lessons/operating-systems.md),
  [§14 linux-kernel](../14_systems_software_lessons/linux-kernel.md), and
  [§14 compilers](../14_systems_software_lessons/compilers.md), drawing on the
  `Books/{operating_systems,linux_kernel,compilers}/` texts.
- **Empirical numbers** quoted in caveat cells (N≈8 plateau, ReASC −70%, Game-of-24 4%→74%,
  29–43% anti-steerability, ITI/steering, 10–100× procedure saving) are sourced and proven in
  their respective technique docs — see [§01](../01_inference_time_reasoning/self-consistency-and-ensembles.md),
  [§03](../03_activation_representation_engineering/representation-engineering-survey.md), and the
  global synthesis A/C/G; this bank only *points* to them.

## Connections

- **Indexes the four narrative §16 docs:** [jaynes-robot-inference-engine.md](jaynes-robot-inference-engine.md),
  [physics-and-games.md](physics-and-games.md), [time-and-mind.md](time-and-mind.md),
  [myth-literature-and-magic.md](myth-literature-and-magic.md).
- **Cognitive-science framings (§13):** [../13_cognitive_science_framings/dual-process-system12.md](../13_cognitive_science_framings/dual-process-system12.md),
  [../13_cognitive_science_framings/global-workspace-and-blackboard.md](../13_cognitive_science_framings/global-workspace-and-blackboard.md),
  [../13_cognitive_science_framings/predictive-processing-free-energy.md](../13_cognitive_science_framings/predictive-processing-free-energy.md),
  [../13_cognitive_science_framings/cognitive-architectures.md](../13_cognitive_science_framings/cognitive-architectures.md).
- **Systems-software lessons (§14):** [../14_systems_software_lessons/operating-systems.md](../14_systems_software_lessons/operating-systems.md),
  [../14_systems_software_lessons/linux-kernel.md](../14_systems_software_lessons/linux-kernel.md),
  [../14_systems_software_lessons/compilers.md](../14_systems_software_lessons/compilers.md).
- **Most-cited destinations:** [../08_probabilistic_bayesian_layer/jaynes-foundations.md](../08_probabilistic_bayesian_layer/jaynes-foundations.md),
  [../11_routing_cascades_ensembles/model-routing.md](../11_routing_cascades_ensembles/model-routing.md),
  [../07_neurosymbolic_and_verification/self-verification.md](../07_neurosymbolic_and_verification/self-verification.md),
  [../05_memory_and_continual/long-term-memory-architectures.md](../05_memory_and_continual/long-term-memory-architectures.md),
  [../01_inference_time_reasoning/self-consistency-and-ensembles.md](../01_inference_time_reasoning/self-consistency-and-ensembles.md).
- **Synthesis & on-ramp:** [../17_synthesis_architecture/proposed-architecture.md](../17_synthesis_architecture/proposed-architecture.md),
  [../17_synthesis_architecture/composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md),
  [../00_overview/taxonomy-map.md](../00_overview/taxonomy-map.md),
  [../00_overview/the-thesis.md](../00_overview/the-thesis.md).
- **Measurement (every mechanism's only warrant):** [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md).
- [steering vectors](../03_activation_representation_engineering/steering-vectors.md)
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [sae and feature steering](../03_activation_representation_engineering/sae-and-feature-steering.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [rag foundations](../04_retrieval_augmentation/rag-foundations.md)
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [rag as virtual memory](../04_retrieval_augmentation/rag-as-virtual-memory.md)
- [semantic and response caching](../04_retrieval_augmentation/semantic-and-response-caching.md)
- [quantization and formats](../06_decoding_and_speed/quantization-and-formats.md)
- [serving and throughput](../06_decoding_and_speed/serving-and-throughput.md)
- [speculative and parallel decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md)
- [guided and constrained decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [kv cache and prompt cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)