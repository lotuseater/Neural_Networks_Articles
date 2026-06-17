# Making a Frozen Local LLM Smarter — Fast, Without Retraining

*A consolidated research document. It synthesizes a corpus of 88 deep technical notes
(under [`Research/`](../Research/README.md)) into one narrative you can read top to
bottom. Every claim is grounded in that corpus and cross-linked to it; the numbers are
ceilings from source papers, not promises, and the caveats travel with the claims.*

---

## 1. Abstract

You have a fixed, quantized language model running on your own hardware. You cannot — or
do not want to — retrain its weights. The central finding of this corpus is that **you do
not need to.** A trained model is a frozen function from tokens to a probability
distribution; almost all of the intelligence a *deployed system* exhibits comes not from
the weights but from the machinery wrapped around them: what you feed the model, how many
times you run it, how you check its output, what state you attach, and how you route and
budget compute. That machinery is an **outer loop** — cheap, fast to stand up, fully
reversible, and improvable without a GPU cluster.

This document makes that thesis concrete. It explains why retraining is the wrong *first*
move; lays out the eight technique families (A–H) that populate the loop, with their
load-bearing numbers *and* their honest limits; assembles them into a single **L0–L7
architecture** driven by an explicit external **control loop**; gives a cheap-wins-first
adoption order; and states the six problems the architecture does *not* solve. It closes
with two boundary cases that legitimately touch weights — parameter-efficient overlays and
the inverse "compile-the-scaffold-into-weights" path — and where each fits. The full
on-ramp is [`Research/00_overview/executive-summary.md`](../Research/00_overview/executive-summary.md);
this is its synthesis.

## 2. The problem, and why retraining is the wrong first move

The dominant intuition is that to make a model smarter you must change its function:
fine-tune, distil, retrain. For a local practitioner who wants gains *quickly* on a model
already in production, that intuition is backwards. Retraining is not wrong — it is the
wrong *first* tool — and the corpus argues this on the axes a practitioner actually feels
([`the-thesis.md`](../Research/00_overview/the-thesis.md)):

- **Latency to first gain.** Zero-shot Chain-of-Thought is a one-line prompt edit shipped
  in a minute that buys +5–15% on multi-step reasoning. A fine-tune is a
  data-collection / training / evaluation cycle measured in days even when
  parameter-efficient.
- **Reversibility and risk.** An outer-loop change is a config edit — swap the index,
  raise the abstain threshold, disable a verifier. The base never changed, so nothing
  about it can break. A weight update risks **catastrophic forgetting** and silent
  capability bleed: editing one fact can leave the model holding the new fact but the
  *old* logical consequences (Cohen et al., 2023), forcing a full re-evaluation of
  unrelated abilities.
- **Freshness.** Knowledge baked into weights is stale the moment training ends. Knowledge
  in a retrieval index is current the moment you re-index. *Knowledge wants to be
  retrieved, not memorized.*
- **Auditability.** A retrieval step shows its sources, a verifier shows its check, an
  abstention shows its confidence. A weight delta is an opaque, monolithic change you
  cannot point at.

The decision rule that falls out: **knowledge → retrieve; behaviour, occasional → prompt
or steer; behaviour, stable and high-volume → bake into a tiny overlay.** Retraining the
*base* is almost never on this list.

## 3. The thesis: intelligence as an outer loop

Freeze the weights and you have *not* frozen the system. Five degrees of freedom remain,
and each becomes a band in the stack ([`the-thesis.md`](../Research/00_overview/the-thesis.md)):

1. **What you feed it** — context assembly: retrieval, compression, long-context, caching.
2. **How many times you run it, and in what shape** — reasoning: CoT, decomposition,
   sampling many traces, tree/graph search.
3. **How you check its outputs** — verification: solvers, execution, Chain-of-Verification,
   process-reward reranking. *Verifying a candidate is easier than generating one*, so you
   can spend inference compute on checking and convert it into accuracy.
4. **What state you attach** — memory: episodic traces, a knowledge graph, compiled
   procedures. This is how a frozen model accumulates competence across sessions with
   **zero** weight updates.
5. **How you route and budget compute** — routing and cascades: difficulty- and skill-aware
   dispatch, escalate-on-low-confidence.

None of these touches a weight; all of them change what the system *does*. Two principles
govern the whole enterprise. First, **the model proposes; the loop disposes** — a language
model is a superb proposer but a poor judge of itself, so the *decide* step must be an
**external** controller, never an in-prompt "are you sure?". Second, **the honest ceiling**
(the "Wizard-of-Oz" limit): the loop *elicits and routes* latent capability; it does not
*install* capability the weights never encoded. When you hit that ceiling, a tiny overlay
or a bigger model in the cascade is the honest move — until then, the loop is cheaper,
faster, and safer.

## 4. The technique landscape (families A–H)

Eight technique families populate the loop. The taxonomy below maps each to its band and
its corpus group (the flat catalogue is
[`taxonomy-map.md`](../Research/00_overview/taxonomy-map.md); the ROI re-sort is
[`cost-quality-cheatsheet.md`](../Research/00_overview/cost-quality-cheatsheet.md)).

```mermaid
graph TD
    ROOT["Make a FROZEN local LLM smarter<br/>(no base-weight retraining)"]
    ROOT --> ENG["The engine (L0–L1)"]
    ROOT --> LOOP["The outer loop (L2–L7)"]
    ROOT --> BND["Boundary cases<br/>(touch weights — flagged)"]

    ENG --> H["H · Decoding &amp; speed<br/>§06 / §06b — quantize, serve,<br/>speculate, constrain"]

    LOOP --> CTX["Context assembly (L2)<br/>§04 RAG · §12 compression · §06b long-ctx"]
    LOOP --> A["A · Reasoning (L3)<br/>§01 CoT / decompose / search"]
    LOOP --> VER["Verification (L4)<br/>§07 solvers / CoVe / PRM"]
    LOOP --> B["B · Belief + abstain (L5)<br/>§08 Jaynes dB"]
    LOOP --> C["C · Memory (L6)<br/>§05 episodic / procedural"]
    LOOP --> RT["Routing (L7)<br/>§11 cascades · §10 tools · §09 prompt-opt"]

    A -.borrows.-> D["D · Systems-software patterns<br/>§14 OS / kernel / compilers"]
    RT -.borrows.-> D
    RT -.framed by.-> FR["§13 cog-sci · §16 metaphors<br/>(design moves, never evidence)"]
    RT --> E["E · Proven in local repos<br/>§15 Cognos / Wizard_Erasmus / CRL"]

    BND --> PEFT["§02 PEFT overlays + editing"]
    BND --> G["G · Activation steering<br/>§03 residual-stream control"]
    BND --> DIST["Workflow→weights distillation<br/>(compile a stable scaffold, ~100× cheaper)"]
```

**A — Inference-time reasoning is the cheapest, highest-ROI lever (L3,
[§01](../Research/01_inference_time_reasoning/chain-tree-graph-of-thought.md)).** Zero-shot
CoT ("Let's think step by step") is free and helps at every size (+5–15%).
**Self-Consistency** — sample N traces, take the majority — adds +12–20% but **plateaus by
N≈8**, so adaptive stopping (ReASC) buys the same quality at roughly −70% samples
([self-consistency](../Research/01_inference_time_reasoning/self-consistency-and-ensembles.md)).
**Decomposition** (Least-to-Most, +40–70% compositional generalization) and **program-aided
reasoning** (PAL, +8% GSM8K, and it *eliminates* arithmetic error by offloading to an
interpreter) handle problems harder than your exemplars
([decomposition](../Research/01_inference_time_reasoning/decomposition-and-prompt-as-program.md)).
**Search** (Tree/Graph-of-Thought, MCTS) wins on *structured* puzzles — Game-of-24 went
4%→74% — but cost explodes, so use shallow trees only. **The load-bearing caveat (Huang,
arXiv:2310.01798): *unaided* self-correction *worsens* reasoning** — the verifier must be
external, which is why this family stops at producing candidates and hands grading to L4.

**B — A probabilistic / Bayesian layer turns the model into a calibrated reasoner (L5,
[§08](../Research/08_probabilistic_bayesian_layer/confidence-in-decibels.md)).** Jaynes
supplies the backbone — plausible reasoning, product/sum rules, MaxEnt priors, and
**evidence in decibels** (−3 dB ≈ even odds; +10 dB = 10× belief), a linear, reason-able
confidence scale ([jaynes](../Research/08_probabilistic_bayesian_layer/jaynes-foundations.md)).
Modern additions — calibrated logprobs, semantic entropy, conformal prediction, **selective
prediction / abstention** — make it honest
([calibration](../Research/08_probabilistic_bayesian_layer/calibration-and-uncertainty.md)).
This is the single most *distinctive* extra layer: declining the riskiest fraction of
queries can lift accuracy-on-answered from ~70% to ~90%+ — the main lever for cutting
hallucination harm.

**C — Memory is how a frozen model "learns" without weight updates (L6,
[§05](../Research/05_memory_and_continual/long-term-memory-architectures.md)).** Structured,
linked, *editable* memory (not just embeddings); retrieval by spreading activation;
consolidation + decay + Hebbian edge-strengthening to keep it fast as it grows
([consolidation](../Research/05_memory_and_continual/consolidation-and-decay.md)). The
headline mechanism is **ACT-R procedure compilation**: cache a task's solution after ~3
successes, then a System-1 path follows the cached procedure instead of re-reasoning —
**10–100× inference savings** on familiar work
([continual](../Research/05_memory_and_continual/continual-learning-without-retrain.md)).
Mem0-style reconciled memory reports ~90% token / ~91% p95-latency savings versus stuffing
full history into context.

**D — Systems software is a battle-tested pattern library for the loop (
[§14](../Research/14_systems_software_lessons/operating-systems.md)).** The outer loop is a
*known* engineering pattern wearing new terminology. Top mappings: **eBPF → runtime
*verified* skill injection** (the #1 leverage); compiler IR/SSA → a normalized, checkable
"thought-IR"; **virtual memory / demand paging → RAG** (context = RAM, corpus = disk,
prefetch / evict / OOM↔context-eviction — defined once in
[operating-systems](../Research/14_systems_software_lessons/operating-systems.md)); register
allocation → context-window budgeting; copy-on-write → cheap hypothesis forking; loadable
kernel modules → hot-plug skills / LoRA hot-swap; JIT + profile-guided optimization →
memoized reasoning paths ([compilers](../Research/14_systems_software_lessons/compilers.md)).
The standing caveat: the source domain's *hard* guarantees (eBPF soundness, SSA's clean
grammar) degrade to the LLM's *statistical* ones.

**E — The local repos are a reference implementation, not just inspiration (
[§15](../Research/15_prior_art_local_repos/cognos.md)).** Cognos and Wizard_Erasmus already
realize much of the stack — dual-role generate/critique, dB confidence, Kalman-style
evidence fusion into a `{deliver | replan | abstain}` verdict, a ProbLog bridge, defeasible
argumentation, spreading-activation memory, ACT-R procedures, System-1/2 routing — and
context-reducer-lab supplies *measured* prompt-economy strategies. §15 treats them as
**existing proof plus gap analysis**, so the architecture in §17 is an integration of
working parts, not a greenfield design
([what-is-built-vs-missing](../Research/15_prior_art_local_repos/what-is-already-built-vs-missing.md)).

**F — Cognitive-science framings and metaphors donate design *moves* (
[§13](../Research/13_cognitive_science_framings/cognitive-architectures.md),
[§16](../Research/16_metaphors_and_analogies/inspiration-bank.md)).** Kahneman's System 1/2
motivates routing (*the gain is in the switch*); the global workspace / blackboard motivates
shared state; predictive processing motivates surprise-gated compute; Jaynes' inference
robot motivates the belief layer; the Feynman path-integral frames self-consistency as
marginalizing over sampled traces; Oz-the-Humbug names the elicitation-only ceiling.
**A metaphor is a generator of design moves, never evidence** — the warrant is always §18
measurement.

**G — Activation steering is powerful but unreliable per-sample (boundary plug-in,
[§03](../Research/03_activation_representation_engineering/steering-vectors.md)).** Reading
and writing the residual stream of a frozen model (CAA, ITI, RepE, task/function vectors,
SAE features) is nearly free — one vector-add per token — and yields a control panel for
honesty/persona/style (ITI took TruthfulQA 32.5%→65.1%). **But it is a linear
approximation: 29–43% of samples can move the *wrong* way ("anti-steerability"), it
generalizes poorly out-of-distribution, and high strength trades off capability** — so it
needs conditional gating, a read-monitor, strength calibration, and a fallback. It is a
*control* layer, never a *correctness* one.

**H — Decoding and speed are the infrastructure wins that come before any "intelligence"
(L0/L1, [§06](../Research/06_decoding_and_speed/quantization-and-formats.md)).** A 4–5-bit
quantization (Q4_K_M / AWQ / GPTQ / NF4) cuts memory ~3.5–4× vs fp16 for −1–2 points of
accuracy and often *speeds up* single-stream decode 1.5–3× (decode is bandwidth-bound).
**Constrained / guided decoding** gives 100% structural validity for free; **speculative
decoding** gives ~2–6.5× lossless single-stream speedups; **contrastive decoding** (DoLa)
buys factuality with no retrain; PagedAttention serving (vLLM) reaches up to ~24×
throughput under concurrency ([serving](../Research/06_decoding_and_speed/serving-and-throughput.md)).
The cost-flips-with-batch caveat is essential: speculative/4-bit *speedups* live at low
batch and shrink toward 1× at large batch, whereas PagedAttention's 24× is the *opposite*
regime — match the technique to your serving profile.

## 5. The synthesized architecture: a frozen core in an eight-band stack

The corpus commits to one design ([`proposed-architecture.md`](../Research/17_synthesis_architecture/proposed-architecture.md)):
treat the frozen, quantized, served model as the immutable inference engine at **L0**, then
wrap it in seven bands (L1–L7) that change what it is fed, how often it is run, how its
outputs are checked, what state it carries, and how compute is routed. No band edits base
weights; each is a thin, swappable component reading from the bands below and writing
signals up.

```mermaid
flowchart TB
    subgraph LOOPCTRL["L7 · Routing / escalation — the compute policy (spans all bands)"]
      direction TB
      R["Difficulty/skill routing · cascades · tools/agents · prompt-program compile<br/>(§11 · §10 · §09) — PEFT overlays §02 &amp; steering §03 gated in here"]
    end
    subgraph STACK["The outer loop"]
      direction TB
      L6["L6 · Memory read/write — episodic + procedural; procedure compilation (§05)"]
      L5["L5 · Belief + abstain — Jaynes dB ledger, calibrate, fuse (§08)"]
      L4["L4 · Verification — solvers / CoVe / PRM, EXTERNAL signal (§07)"]
      L3["L3 · Reasoning — CoT / decompose / sample / search (§01)"]
      L2["L2 · Context assembly — RAG / compress / long-ctx / cache (§04 §12 §06b)"]
    end
    subgraph ENGINE["The frozen engine (immutable)"]
      direction TB
      L1["L1 · Decoding controller — constrain / speculate / contrastive / steer-acts-here (§06)"]
      L0["L0 · Frozen quantized weights + serving runtime — sets ceiling &amp; 1× unit cost (§06)"]
    end
    LOOPCTRL --> STACK --> ENGINE
    L6 -. writes back .-> R
    L5 -. confidence .-> R
```

The bands, bottom to top: **L0** frozen weights + serving runtime (sets the capability
ceiling and the 1× unit cost); **L1** decoding controller (sampler, constrained decoding,
contrastive methods, where steering physically acts); **L2** context assembly (the model's
*virtual memory* — window is RAM, corpus is disk, retrieval is paging); **L3** reasoning
(turns spare compute into accuracy); **L4** verification (external checks, because
self-critique fails); **L5** belief + abstain (the distinctive band that lets the model know
what it does not know); **L6** memory (closes the loop in time via procedure compilation);
**L7** routing (the compute policy that ties the bands together, and where the two
weight-touching boundary families plug in).

**The control loop.** The stack is driven by an explicit external controller
([`composition-and-control-loop.md`](../Research/17_synthesis_architecture/composition-and-control-loop.md)).
A request descends only through the bands the controller chooses to engage; signals flow
back up as confidence and memory.

```mermaid
flowchart TD
    Q([Request]) --> ADMIT{"ADMIT<br/>guardrail · dedup · semantic cache"}
    ADMIT -- cache hit / blocked --> EMIT
    ADMIT -- miss --> ROUTE["ROUTE (L7)<br/>cheap classifier → difficulty/skill → compute budget"]
    ROUTE --> ASM["ASSEMBLE CONTEXT (L2)<br/>retrieve · compress · warm KV cache"]
    ASM --> REASON["REASON (L3)<br/>1× · or N-sample SC · or shallow ToT/decompose<br/>(produces candidates; does NOT self-grade)"]
    REASON --> VERIFY["VERIFY (L4)<br/>solver / CoVe / PRM — INDEPENDENT signal"]
    VERIFY --> FUSE["FUSE + CALIBRATE (L5)<br/>logprob + entropy + vote + verifier → dB ledger"]
    FUSE --> DECIDE{"DECIDE (external threshold on dB)<br/>answer | escalate | abstain"}
    DECIDE -- high confidence --> WRITE["WRITE MEMORY (L6)<br/>store verified episode; compile procedure after ~3×"]
    DECIDE -- middle band --> ESC["ESCALATE: bigger budget / tier / retrieval"]
    ESC -. bounded iterations .-> ROUTE
    DECIDE -- confidently uncertain --> ABSTAIN["ABSTAIN / defer"]
    WRITE --> EMIT([Emit + log for §18])
    ABSTAIN --> EMIT
```

The defining property is that **the expensive bands are conditional.** Most requests resolve
at L0–L2 near 1× cost; only the contested minority pays the 5–40× multiplier of N-sample
reasoning, solver verification, or remote escalation — which is exactly how the stack keeps
*average* latency near baseline while raising *worst-case* quality. The **decide** step is an
external threshold on the dB ledger, *never* an in-prompt self-judgment — the structural fix
for the Huang self-correction limit and the "knowing–doing gap." On success, the episode is
written to memory and, once a task type has been solved enough times, compiled into a
procedure the next occurrence follows directly.

## 6. Cheap-wins-first: the ROI-ordered adoption roadmap

Because the early layers are nearly free and the late layers are expensive and brittle,
adopt in ROI order ([`cheap-wins-first.md`](../Research/17_synthesis_architecture/cheap-wins-first.md);
the one-table ranking is [`cost-quality-cheatsheet.md`](../Research/00_overview/cost-quality-cheatsheet.md)):

1. **Step 0 — the harness (non-negotiable).** A golden-set + snapshot regression harness so
   no augmentation can silently regress. *You cannot claim a gain you cannot measure*
   ([§18](../Research/18_evaluation_and_measurement/regression-harness.md)).
2. **Day one (free, always on):** a quantized 4-bit model, constrained decoding for
   structured output, and Zero-shot-CoT. These cost essentially nothing and never regress.
3. **Week one (cheap, high-ROI):** Self-Consistency *with adaptive stopping* on aggregatable
   answers; decomposition / PAL for anything with a computational core; a semantic answer
   cache (every hit removes a whole generation).
4. **When facts are volatile or proprietary:** RAG — and *only* the cheap parts (late
   chunking, a reranker) by default; gate HyDE / decomposition / GraphRAG behind a
   per-query trigger, because advanced RAG multiplies calls 3–10× for often single-digit
   gains ([§04](../Research/04_retrieval_augmentation/advanced-rag.md)).
5. **When wrong answers are costly:** external verification (L4) feeding a **calibrated dB
   belief + abstain gate** (L5). This pair converts a fluent guesser into a system that
   knows when it does not know.
6. **When work repeats across sessions:** structured memory + procedure compilation (L6).
7. **When cost or latency bites:** difficulty/skill routing and cascades (L7) — RouteLLM
   reports 2×–3.5× cost reduction at equal quality; FrugalGPT up to 98% on favourable
   workloads ([§11](../Research/11_routing_cascades_ensembles/cascades-and-frugality.md)).
8. **Only as flagged boundary cases, last:** a tiny LoRA/QLoRA cartridge for a *stable,
   high-volume* behaviour or format, or activation steering for a cheap behavioural nudge —
   never for knowledge, never as a correctness layer.

The meta-rule across all of it: **gains are not additive.** You cannot sum the published
deltas — Self-Consistency on an already-well-prompted model recovers far less than its
standalone +17.9%; Mixture-of-Agents over strong agents saturates or regresses. Spend the
cheap tiers fully before buying the expensive ones, and measure the *stack*, not the parts.

## 7. The honest open problems

Six problems remain genuinely open; each is a place where a recommended technique has a
hard, cited limit the architecture *mitigates but does not eliminate*
([`open-problems.md`](../Research/17_synthesis_architecture/open-problems.md)).

1. **Activation steering is per-sample unreliable and OOD-brittle.** 29–43% wrong-way
   movement; unknown whether directions survive 4-bit GGUF quantization and KV-cache reuse.
   *Mitigation:* gate (CAST) + monitor (re-read the concept) + calibrate + fallback — but the
   per-sample linearity ceiling is only contained, not removed.
2. **Self-correction limits bound "just loop more"** (Huang, 2310.01798). Unaided
   self-critique degrades reasoning. *Mitigation:* the check must carry an *independent*
   signal (execution, retrieval, a separate reward model, a solver); iterations are bounded.
   What's open: no general way to know *in advance* whether a task has a cheap independent
   check.
3. **Evaluation under stacking — gains are non-additive and can interfere.** Bands overlap
   or collide; benchmarks suffer contamination and saturation. *Mitigation:* paired A/B,
   per-band ablations, seed-variance reporting, a contamination-resistant held-out core.
   What's open: no *theory* of when two bands compose additively vs interfere — it is
   empirical, per-workload.
4. **Latency / cost budget — the levers cost 5–40×, but the average must stay ~1×.** The
   budget must be set *before* you know how hard the query is. *Mitigation:* difficulty
   routing + tiered confidence gate + caching + a hard cap; and, when a scaffold is *stable
   and hot*, the train-time amortization path of §8. What's open: break-even points are
   workload- and hardware-specific (FrugalGPT's 98% is explicitly *not portable*).
5. **Memory staleness and drift — the way a frozen model "learns" can rot.** A
   consolidated-but-now-false memory is *worse than none*. *Mitigation:* consolidate only
   *verified* episodes, decay stale ones, key caches on freshness/version, and resolve
   conflicts with defeasible logic / AGM belief revision (prefer reversible retrieval over
   irreversible editing). What's open: no general automatic staleness detector.
6. **Compositional interference and the ordering problem.** Stacking interventions (persona
   + honesty + format + safety) is not guaranteed additive; steering × constrained-decoding
   × routing can pull in different directions; the L0–L7 ordering itself is a consequential
   design choice. *Mitigation:* keep interventions conditional and monitored; ablate
   compositions pairwise; treat ordering as tunable. What's open — and deepest — a
   *principled* compositional theory does not exist.

These are not reasons to abandon the architecture; the local repos prove the stack delivers
real, measured gains. They are the boundary of what inference-time augmentation can promise:
cheaper, more accurate, and *calibrated-to-abstain* on a stationary, measurable workload —
but not magically correct, not free of per-sample failure, not self-improving by
introspection alone, and not composable without measurement.

## 8. Boundary cases: when touching weights is the honest move

The architecture is *defined* to be inference-time, but three families legitimately cross
the line and are admitted only as flagged exceptions.

**PEFT overlays (§02: LoRA/QLoRA, adapters, prefix-tuning).** These train a *tiny,
swappable weight-delta* around the frozen base, not the base itself — on par with full
fine-tuning on narrow tasks (WikiSQL 73.8→74.0), with ~0 merged cost at inference. Justified
when a durable, narrow capability (a domain dialect, a format, a persona) is needed
*persistently* and is cheaper to bake into a 1–2% adapter than to re-prompt every request,
especially when you hot-swap many adapters over one frozen base (S-LoRA, LoRAHub). The
decision rule lives in
[`when-overlays-vs-pure-inference.md`](../Research/02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md).

**Surgical knowledge editing (§02: ROME, MEMIT, MEND/SERAC).** Direct rewrites of specific
facts in the weights — admitted only for narrow, high-value corrections where retrieval is
too slow or stale, with the explicit caveat that edits *collide, ripple, and degrade*
related knowledge ([model-knowledge-editing](../Research/02_parameter_efficient_overlays/model-knowledge-editing.md)).
The architecture therefore *prefers* L6 retrieval/memory writes whenever a retrieve-vs-edit
choice exists, because retrieval is reversible and editing is not.

**Compiling agentic workflows into weights — the inverse path.** A companion article,
*"Compiling Agentic Workflows into LLM Weights: Near-Frontier Quality at Two Orders of
Magnitude Less Cost,"* sits in group 02 as a flagged boundary case because it, too, touches
weights. It is the **train-time-compile counterpart** of this corpus's thesis. This corpus
argues you should *first* prove a capability cheaply at inference time, as a scaffold —
chain-of-thought, verification, routing, tools. That inverse article observes what to do
*next*, once such a scaffold is proven valuable but **too expensive to run on every
request**: you **distil (compile) the scaffold's behaviour into a cheaper model's weights**,
buying roughly **100× (two orders of magnitude) lower cost at near-frontier quality**. The
two are complementary, not contradictory, and the sequencing is the point:

- The outer loop is the **fast, reversible way to discover and validate** which augmentation
  actually helps — cheap to stand up, cheap to throw away if §18 says it does not pay.
- Once a scaffold is **stable and hot** — the same structured reasoning path runs at high
  volume and the §18 harness confirms its gain — its recurring per-request cost (the 5–40×
  multiplier of N-sampling, CoVe passes, solver calls) becomes the dominant expense.
- At that point, **compiling the scaffold into weights amortizes it**: the trained model
  reproduces the scaffold's behaviour in a single cheap forward pass. This is exactly the
  amortization answer to **open problem #4 (latency/cost)** — when conditional engagement
  and caching have been pushed as far as they go and a heavy path is still hot, baking it in
  is the remaining lever.

The discipline is unchanged from the rest of the boundary cases: it is a *last* move, taken
only after the cheap inference-time wins are banked and measured, and it inherits all the
weight-touching risks (forgetting, staleness, opacity) the thesis spends its effort avoiding.
The corpus's order stands — **elicit and measure first; compile only what is proven, stable,
and hot.**

## 9. Conclusion and top recommendations

A frozen local model is a fixed inference engine, but the *system* you build around it is
not fixed at all. The corpus's evidence is consistent and one-directional: the cheapest
levers have the highest ROI, returns diminish sharply, the gains do not add, and the honest
move is to make the system's *own uncertainty visible and actionable* rather than to pretend
it is absent. Concretely:

- **Start with the free infrastructure and the harness.** Quantize to 4-bit, constrain
  decoding, turn on Zero-shot-CoT, and stand up the regression harness *before* anything
  else — so every later change is measured, not assumed.
- **Buy accuracy where verification is cheap.** Self-Consistency with adaptive stopping,
  PAL/decomposition for computational cores, and external verification (L4) are the
  high-ROI middle of the stack.
- **Add the distinctive layer: calibrated belief + abstain (L5).** Knowing when *not* to
  answer is the single largest lever on hallucination harm and the one most systems omit.
- **Let memory and routing carry the long run.** Procedure compilation (10–100× on repeats)
  and difficulty routing / cascades (2×–3.5× at equal quality) keep average cost near 1× as
  volume grows.
- **Keep weight-touching at arm's length.** Use PEFT overlays and steering only as gated,
  measured boundary cases — and reach for the inverse *workflow-into-weights* compile only
  once a scaffold is proven, stable, and hot, as the amortization endgame for cost.

The promise is bounded and honest: not "any model can be made to do anything," but "a frozen
model's latent competence can be elicited, checked, remembered, and routed into a system far
smarter than the bare engine — fast, cheaply, and reversibly." That is intelligence as an
outer loop. Drill into any claim above through its linked group, and validate every one of
them on your own workload via [§18](../Research/18_evaluation_and_measurement/ab-testing-and-ablations.md) —
because the meta-rule that makes all of it trustworthy is that you cannot claim a gain you
cannot measure.

---

*Further reading: the on-ramp four-doc set —
[executive-summary](../Research/00_overview/executive-summary.md),
[the-thesis](../Research/00_overview/the-thesis.md),
[taxonomy-map](../Research/00_overview/taxonomy-map.md),
[cost-quality-cheatsheet](../Research/00_overview/cost-quality-cheatsheet.md); the committed
design — [proposed-architecture](../Research/17_synthesis_architecture/proposed-architecture.md),
[composition-and-control-loop](../Research/17_synthesis_architecture/composition-and-control-loop.md),
[cheap-wins-first](../Research/17_synthesis_architecture/cheap-wins-first.md),
[open-problems](../Research/17_synthesis_architecture/open-problems.md); and the corpus index,
[Research/README.md](../Research/README.md).*
