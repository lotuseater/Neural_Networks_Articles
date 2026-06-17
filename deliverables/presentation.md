---
marp: true
theme: default
paginate: true
---

<!--
SPEAKER NOTES (deck-level): This deck is a research synthesis, not a product pitch.
Every load-bearing number is a CEILING from a source paper on ITS benchmark — say so out
loud. The one rule that governs the whole talk: you cannot sum the deltas (gains are NOT
additive). Source corpus: 88 deep docs under Research/. Cross-references on each slide let
a reader drill in. No implementation exists yet — this is design + evidence only.
-->

# Make a Frozen LLM Smarter — *Without Retraining*

### Intelligence as an **outer loop**, not a weight change

A fixed, quantized, local model + a stack of cheap, reversible layers wrapped around it.

**Context · Sampling/Search · Verification · Memory · Routing/Budgeting**

<!--
Opening line: "You have a 7-8B model on your own GPU. You can't afford to retrain it, and
you don't need to. Almost all the intelligence a deployed system shows comes from the
machinery AROUND the engine, not the weights." Corpus thesis, one sentence. Grounded in
Research/00_overview/executive-summary.md.
-->

---

## The problem

- You have a **frozen, quantized local model** (7–8B on your own hardware).
- Retraining is off the table: **no GPU cluster, no labels, catastrophic-forgetting risk, not reversible.**
- Yet you want it **substantially smarter and faster** — better reasoning, fewer hallucinations, lower cost.
- A 7–8B model at ~55% on a reasoning suite **will not become a 70% model by retraining on your box.**

> So the question is: **what can you change if you can't change the weights?**

<!--
Research/17_synthesis_architecture/proposed-architecture.md frames the ~55%→ target.
The four levers you CAN change come on the next slide.
-->

---

## The thesis — don't retrain, **wrap it**

A frozen model is a **fixed inference engine.** The gains come from five things you *can* change:

| Lever | The question it answers |
|---|---|
| **Context / retrieval** | *What* do we feed it? |
| **Sampling / search** | *How many times* do we run it? |
| **Verification** | *Is the output right?* |
| **Memory** | *What state* does it carry across runs? |
| **Routing / budgeting** | *How much compute* does this query deserve? |

**Intelligence can be added as an outer loop.** Cheap, fast, reversible, improvable without a GPU.

<!--
Research/00_overview/executive-summary.md + WORK_KEYNOTES.md thesis line. Emphasize
"reversible" — unlike a fine-tune, you can rip any layer out.
-->

---

## The honest ceiling (say this up front)

- The outer loop **elicits and routes latent competence** — it does **not install** capability the weights lack.
- Metaphor: **Oz the Humbug** — the scaffold gives the Scarecrow a *diploma*, not a *brain*.
- When you hit the ceiling: **escalate** in the cascade or add a *tiny* overlay — measured, never assumed.
- **You cannot claim a gain you cannot measure.** Every technique names its dataset, metric, and ablation.

<!--
This caveat governs everything; raising it on slide 4 sets expectations honestly.
Research/16_metaphors_and_analogies (Oz the Humbug = the thesis ceiling). The measurement
rule points at Research/18_evaluation_and_measurement.
-->

---

## The map — a taxonomy of levers

Every technique sits in **exactly one band** and declares how it talks to its neighbours.

```
            ┌─────────────────────────────────────────────┐
  OUTER     │ L7  Routing / budgeting / escalation         │
  LOOP      │ L6  Memory (episodic + procedural)           │
  (added    │ L5  Probabilistic belief + abstain  (dB)     │
  intellig- │ L4  Verification (external checks)           │
  ence)     │ L3  Reasoning (CoT / decompose / search)     │
            │ L2  Context assembly (retrieve/compress/cache)│
            ├─────────────────────────────────────────────┤
  FROZEN    │ L1  Decoding controller                       │
  ENGINE    │ L0  Quantized weights + serving runtime       │
            └─────────────────────────────────────────────┘
   boundary cases (touch weights): PEFT/LoRA · steering · edits · workflow-distillation
```

<!--
Full map: Research/00_overview/taxonomy-map.md. The bottom two bands ARE the engine; the
top six are the outer loop. Boundary cases are flagged, not load-bearing. Detailed stack
diagram comes later (slide ~18).
-->

---

## Eight themed findings (A–H)

- **A** — Inference-time reasoning is the cheapest, highest-ROI lever
- **B** — A probabilistic / Bayesian layer → a calibrated reasoner (evidence in **decibels**)
- **C** — Memory = how a frozen model "learns" (+ procedure compilation)
- **D** — Systems software is a battle-tested pattern library for the loop
- **E** — Local repos already realize most of the stack (proof, not theory)
- **F** — Metaphor → mechanism (a generator of design moves, never evidence)
- **G** — Activation steering: powerful, **but per-sample unreliable**
- **H** — Boundary cases — incl. **compiling a workflow into weights**

<!--
Agenda slide. Each letter gets its own slide next. These are the distilled signal from
WORK_KEYNOTES.md "Key findings."
-->

---

## A — Inference-time reasoning (cheapest, highest ROI)

| Technique | Quality delta | Cost | Note |
|---|---|---|---|
| **Zero-shot CoT** ("think step by step") | **+5–15%** | ~1× | Free. Always on. |
| **Self-Consistency @ N=4–8** | **+12–20%** | 4–8× (parallel) | **Plateaus by N≈8** |
| **Adaptive stop (ReASC)** | same quality | **−70% samples** | Always prefer to fixed-N |
| **Decomposition** (Least-to-Most) | **+40–70%** compositional | ~k× | Harder than your exemplars |
| **PAL** (program-aided) | **+8% GSM8K** | 1 gen + exec | *Eliminates* arithmetic error |
| **Tree-of-Thought** | **4% → 74%** Game-of-24 | explodes | *Search* puzzles only |

**⚠ Load-bearing caveat:** *unaided* self-correction **worsens** reasoning (Huang 2310.01798) → the verifier must be **external**.

<!--
Research/01_inference_time_reasoning/* and Research/00_overview/cost-quality-cheatsheet.md.
The Huang caveat is THE reason the decide step (later) is external, not an in-prompt
self-judge. ToT wins on structured search but cost explodes — shallow trees only.
-->

---

## B — Probabilistic / Bayesian layer (the distinctive one)

- **Jaynes' backbone:** plausible reasoning, product/sum rules, MaxEnt priors.
- **Evidence in decibels** — a *linear, reason-able* confidence scale:
  - −3 dB ≈ 50% odds · **+10 dB = 10× belief** · "+14 dB − 5 dB contradicting = +9 dB, above my +6 dB bar."
- Modern additions: **semantic entropy**, **conformal prediction**, **selective prediction / abstention**.
- The payoff — **risk-coverage trade**: declining the riskiest fraction lifts
  **accuracy-on-answered ~70% → ~90%+** (at ~80% coverage).

> **Know what you don't know — then answer / escalate / abstain.**

<!--
Research/08_probabilistic_bayesian_layer/{jaynes-foundations, confidence-in-decibels,
calibration-and-uncertainty, evidence-fusion}.md. The dB scale is what makes the decide
step auditable. This is the single most DISTINCTIVE extra layer. Caveat: conformal
coverage is marginal and shift-fragile; inherits the consistent-falsehood blind spot.
-->

---

## C — Memory: how a frozen model "learns"

- **Structured, linked, *editable* memory** — not just embeddings.
- Retrieval by **spreading activation**; **consolidation + decay (Ebbinghaus) + Hebbian** edge-strengthening.
- **ACT-R procedure compilation:** after solving a task type ~3×, **cache the procedure**; a System-1/2 router follows the cached steps instead of re-reasoning.

| Memory win | Saving |
|---|---|
| **Procedure compilation** (repeat tasks) | **10–100×** |
| **Reconciled memory** (Mem0-style) vs full-history stuffing | **~90% tokens / ~91% p95 latency** |

**⚠ Caveat:** memory **staleness & drift** — a consolidated-but-wrong memory is worse than none. Decay + conflict resolution required.

<!--
Research/05_memory_and_continual/*. Anchors: MemGPT/Letta, Generative Agents, EM-LLM,
ACT-R/SOAR. Memory is how you "learn without weight updates" — closes the loop in TIME.
-->

---

## D — Systems software is the pattern library

The outer loop is an **operating system for thought.** Top mappings:

| Systems concept | → Outer-loop mechanism |
|---|---|
| **eBPF** (verified in-kernel programs) | **runtime *verified* skill injection** — #1 leverage |
| Virtual memory / demand paging | **RAG** (working set, prefetch, evict, OOM↔context-eviction) |
| Compiler IR / SSA | a normalized **"thought-IR"** you can cache & check |
| Register allocation | **context-window budgeting** |
| Copy-on-write | **cheap hypothesis forking** |
| JIT + PGO | **memoized reasoning paths** |

<!--
Research/14_systems_software_lessons/{operating-systems, linux-kernel, compilers}.md.
The OS-paging metaphor is defined ONCE in operating-systems.md (boundary ruling to keep
docs disjoint). eBPF→verified skill injection is the single highest-leverage mapping.
-->

---

## E — The local repos are a reference implementation

Not greenfield — **three repos already run most of the stack:**

- **Cognos** — dual-role generate/critique, **dB belief engine**, Kalman-style evidence fusion → `FusionVerdict {Deliver | Replan | Abstain}`, ProbLog bridge, defeasible argumentation.
- **Wizard_Erasmus** — dB confidence, **procedure compilation**, System-1/2 routing, spreading-activation memory, Brier self-calibration, `metacognitive_route` / `evidence_fusion` / `cognitive_pulse`.
- **context-reducer-lab** — measured prompt-economy / context-assembly strategies.

> §15 treats them as **existing proof + gap analysis**, not inspiration.

<!--
Research/15_prior_art_local_repos/{cognos, wizard-erasmus, context-reducer-lab,
what-is-already-built-vs-missing}.md. The FusionVerdict IS the decide step; the §17
architecture is an INTEGRATION of working parts.
-->

---

## F — Metaphor → mechanism

A metaphor is a **generator of design moves**, never evidence. The warrant is always §18 measurement.

| Metaphor | → Mechanism |
|---|---|
| Jaynes' inference robot | the belief layer (L5) |
| Feynman path-integral | self-consistency (marginalize over sampled traces) |
| Proteus (must be held) | verification as adversarial grappling |
| **Oz the Humbug** | the scaffold *elicits* latent capability, can't *install* it (the ceiling) |
| Sisyphus | bounded rationality + graceful abstention |

<!--
Research/16_metaphors_and_analogies/*. Full bank in 16/inspiration-bank.md. Repeat the
discipline: metaphors propose, measurement disposes.
-->

---

## G — Activation steering: powerful, but unreliable per-sample

- Read/write the **residual stream** of a frozen model (CAA, ITI, RepE, task/function vectors, SAE features).
- Nearly **free** — one vector-add per token — a control panel for honesty / persona / style.
- **ITI raised TruthfulQA 32.5% → 65.1%.**

**⚠ Anti-steerability (Tan 2407.12404) — why it's the *last* lever, not the first:**
- **29–43% of individual samples move the *wrong* way** (a vector is a *mean* effect).
- Generalizes poorly **OOD**; high strength **trades off capability.**
- Usable only **conditionally gated · monitored · strength-calibrated · with fallback.**

> A control layer — **never** a correctness layer.

<!--
Research/03_activation_representation_engineering/* + steering-vectors.md. The headline
+33pp hides a third of cases getting WORSE. CAST-gated, RepReading-monitored, offline
strength sweep re-checked on the served quant, abstain/escalate on bad post-steer read.
-->

---

## H — Boundary cases (the bands that touch weights)

Admitted only as **flagged exceptions**, plugged into L7 — tools of last resort, not the foundation.

- **PEFT overlays** (LoRA/QLoRA): a tiny, swappable weight-delta — for a *stable, high-volume* behaviour/format, **never knowledge.** On par with full FT (WikiSQL 73.8→74.0).
- **Surgical edits** (ROME/MEMIT): rewrite specific facts — only when retrieval can't guarantee the trigger fires (edits collide & ripple).
- **Workflow-distillation** → next slide (the inverse of this corpus's thesis).

<!--
Research/02_parameter_efficient_overlays/{lora-qlora, model-knowledge-editing,
when-overlays-vs-pure-inference}.md. Boundary cases are kept at arm's length BECAUSE the
whole point of the stack is to avoid touching weights.
-->

---

## H (cont.) — Compiling a proven scaffold *into* weights

The **inverse / train-time-compile counterpart** of the whole thesis:

- Once an inference-time scaffold (CoT / verification / routing / tools) is **proven valuable but too expensive to run**…
- …**DISTILL (compile) its behaviour into a cheaper model's weights.**
- **~100× (two orders of magnitude) lower cost at near-frontier quality.**

```
inference-time scaffold (expensive, hot, STABLE)  ──distill──▶  cheap model weights
        |                                                            |
   prove value first                                      amortize: run cheap forever
```

> The amortization path for **open problem #4 (latency/cost)**: *when the scaffold is stable and hot, compile it into weights.*

<!--
This is the new boundary-case article: "Compiling Agentic Workflows into LLM Weights."
It TOUCHES WEIGHTS → flagged boundary case in group 02:
Research/02_parameter_efficient_overlays/workflow-distillation-into-weights.md.
Order matters: prove the scaffold's value at inference time FIRST, THEN compile it once
it's stable. Connect explicitly to open problem #4.
-->

---

## The L0–L7 stack — the proposed architecture

<!-- Mermaid #1 of 2: the eight-band stack, frozen core + outer loop + boundary plug-ins -->

```mermaid
flowchart TB
  subgraph OUTER["OUTER LOOP — added intelligence (no weight change)"]
    L7["L7 · Routing / budgeting / escalation — §11, §10, §09"]
    L6["L6 · Memory: episodic + procedural — §05"]
    L5["L5 · Probabilistic belief + abstain (dB) — §08"]
    L4["L4 · Verification (external checks) — §07"]
    L3["L3 · Reasoning: CoT / decompose / search — §01"]
    L2["L2 · Context assembly: retrieve / compress / cache — §04, §06b, §12"]
  end
  subgraph CORE["FROZEN ENGINE — immutable"]
    L1["L1 · Decoding controller — §06"]
    L0["L0 · Quantized weights + serving runtime — §06"]
  end
  BC["BOUNDARY CASES (touch weights, gated at L7):<br/>PEFT/LoRA · steering · edits · workflow-distillation — §02, §03"]
  L7 --> L6 --> L5 --> L4 --> L3 --> L2 --> L1 --> L0
  BC -.plug-in.-> L7
```

<!--
Research/17_synthesis_architecture/proposed-architecture.md. Each lower band is
PARAMETERIZED by the band above (control flows down); evidence flows up. Only L0/L1 hold
the trained network. Boundary cases are selected/gated at L7 even though they act lower.
-->

---

## The control loop — what makes the model *act*

<!-- Mermaid #2 of 2: the external control loop with the conditional escalate back-edge -->

```mermaid
flowchart LR
  A["admit<br/>cache / guardrail / dedup"] --> R["route<br/>difficulty → budget"]
  R --> C["assemble context<br/>retrieve / compress"]
  C --> RE["reason<br/>CoT / N-sample / decompose"]
  RE --> V["verify<br/>solver / CoVe / PRM"]
  V --> F["fuse evidence<br/>dB ledger, calibrate"]
  F --> D{"decide<br/>(external)"}
  D -- "≥ θ_answer" --> E["emit + log"]
  D -- "≤ θ_abstain" --> AB["abstain / defer"]
  D -- "middle / uncertain" --> R
  E --> M["write memory<br/>episode + compile procedure"]
```

**The `decide` step is an explicit *external* controller — never an in-prompt self-judge.** The **escalate** arrow (→ route) is the only place extra compute is spent.

<!--
Research/17_synthesis_architecture/composition-and-control-loop.md. This closes the
cognitive-science "knowing-doing gap": a model can REPRESENT "I'm unsure" yet still emit a
confident wrong answer — nothing structurally couples the signal to behaviour. The loop
reads a calibrated dB number and thresholds it FROM OUTSIDE. Respects finding A's Huang
caveat. Cognos' FusionVerdict is this decide step, running.
-->

---

## Why the loop, not the parts, is the contribution

Three composition principles the loop enforces:

1. **Conditional engagement** — expensive bands (N-sample 4–8×, solver, remote 5–40×) run **only in the escalate path.** Average latency stays ≈1×; worst-case quality rises.
2. **Independence of checks** — reasoning *proposes*, verification *disposes*, controller *decides* — three separated roles, **never one model grading itself.**
3. **State that compounds** — memory writes + semantic cache **amortize across requests**; a hard query solved once becomes a cache hit or compiled procedure.

<!--
Research/17_synthesis_architecture/composition-and-control-loop.md. The cascade economics
(Research/11_routing_cascades_ensembles/cascades-and-frugality.md) generalized over the
whole stack: most requests resolve at L0-L2 near 1×; only the contested minority pays.
-->

---

## Cheap wins first — the ROI-ordered roadmap

**measure → reason → verify → believe → know → route → remember → steer**

| # | Step | Band | Cost | Quality delta |
|---|---|---|---|---|
| 0 | **Eval harness** (golden set + A/B) | — | eng only | precondition for trusting every row |
| 1 | **Zero-shot CoT** | L3 | ~1× | **+5–15%** |
| 2 | **Self-Consistency @ N=4–8** (adaptive stop) | L3→L5 | 4–8× ∥ | **+12–20%**, plateau N≈8 |
| 3 | **Chain-of-Verification** | L4 | 3–4 passes | cuts factual hallucination |
| 4 | **Calibrated dB belief + abstain** | L5 | ~free | acc-on-answered **~70%→~90%+** |
| 5 | **RAG** (cheap parts first) | L2 | +1 retrieval | only honest fix for stale facts |
| 6 | **Semantic cache** | L2 | ~0× on hit | big *cost* win on repeat tail |
| 7 | **Routing / cascades** | L7 | cheap classifier | **2–3.5×** (RouteLLM); up to **98%** (FrugalGPT, *dataset-specific*) |
| 8 | **Memory + procedure compilation** | L6 | storage | **10–100×** on repeats |
| 9 | **Activation steering** (gated) | L7→L1 | ~free | ITI 32.5→65.1, but **29–43% wrong-way** |

<!--
Research/17_synthesis_architecture/cheap-wins-first.md +
Research/00_overview/cost-quality-cheatsheet.md. The ORDER follows the dependency graph:
you can't gate on confidence before you can MEASURE it; can't route before you can SCORE
correctness. Doing it out of order is the classic mistake — routing before scoring just
dispatches confidently-wrong answers faster.
-->

---

## Why this order (the dependency logic)

- **The belief gate (step 4) is the hinge** — nearly every band *above* it depends on a calibrated confidence number existing:
  - route (7), abstain-or-retrieve (5), cache-only-trusted (6), consolidate-only-correct (8), steer-with-fallback (9).
- **Front-load the cleanest, most independent gains; defer the brittle ones behind gates.**
- **Out-of-order traps:** routing before scoring → faster wrong answers · caching before verification → caches hallucinations · steering before gating → ships a 29–43%-wrong knob with no fallback.

<!--
Research/17_synthesis_architecture/cheap-wins-first.md "Why this order." Step 4 is the
hinge of the entire ladder. Re-state the trap list — it's the most actionable warning.
-->

---

## The three caveats that govern everything

1. **Unaided self-correction worsens reasoning** (Huang 2310.01798) → the decide step is **external**, never an in-prompt self-judge.
2. **Gains are NOT additive** — you cannot sum the published deltas. Self-Consistency on an already-well-prompted model recovers far less than its standalone +17.9%; MoA over strong agents saturates/regresses. **Measure the *stack*, not the parts.**
3. **Activation steering is unreliable per-sample** — 29–43% wrong-way; a control layer, never a correctness one.

> **Meta-rule:** *you cannot claim a gain you cannot measure.* §18 is the harness that keeps an augmentation from silently regressing.

<!--
Research/00_overview/executive-summary.md "Three caveats." These three + the meta-rule are
the intellectual honesty of the whole corpus. Repeat caveat #2 slowly — it's the most
common mistake teams make when stacking techniques.
-->

---

## The 6 honest open problems

1. **Steering anti-steerability** (29–43% wrong-way, OOD-brittle) → gate + monitor + fallback.
2. **Self-correction limits** (Huang 2310.01798) bound "just loop more" → external verifier required.
3. **Evaluation under stacking** — gains non-additive, can interfere; contamination / saturation.
4. **Latency / cost budget** — quality levers cost 5–40× → keep the *average* ≈1× via routing **(or compile a stable scaffold into weights — H).**
5. **Memory staleness & drift** — consolidation / decay; edit-vs-retrieve conflicts.
6. **Compositional interference** — steering × constraints × routing; L0–L7 ordering effects.

<!--
Research/17_synthesis_architecture/open-problems.md. These are unsolved — present them as
open, not hand-waved. #4 is where the workflow-distillation boundary case (slide H-cont)
provides an amortization path once the scaffold is stable and hot.
-->

---

## Recommendations — start here

- **Day one (free, always on):** 4-bit quantized model · constrained decoding · Zero-shot-CoT. Cost ≈0, never regress.
- **Week one (cheap, high-ROI):** Self-Consistency *with adaptive stopping* · decomposition / PAL · semantic cache.
- **When facts are volatile/proprietary:** RAG — cheap parts by default, gate HyDE/GraphRAG per query-class.
- **When wrong answers are costly:** external verification (L4) → **calibrated dB belief + abstain gate (L5).**
- **When work repeats:** structured memory + procedure compilation (L6).
- **When cost/latency bites:** difficulty/skill routing + cascades (L7).
- **Only as flagged boundary cases:** a tiny LoRA cartridge · gated steering · a distilled scaffold.

<!--
Research/00_overview/executive-summary.md "What to adopt first" +
Research/17_synthesis_architecture/cheap-wins-first.md. Build in ROI order, measure at
every step (step 0 harness), keep a band only if the A/B shows a real net gain on YOUR
workload, then add the next.
-->

---

## Closing — the one-line takeaway

> ## Don't change the weights. Change the **loop** around them.

- A frozen engine + **context · sampling · verification · memory · routing** = a calibrated, cheaper, smarter system.
- **Cheapest levers, highest ROI; diminishing returns are the rule.** Measure the stack, not the parts.
- **Honest ceiling:** the loop elicits latent competence — when you hit it, escalate or compile a stable scaffold into weights.

**Drill in:** `Research/00_overview/executive-summary.md` · `Research/17_synthesis_architecture/proposed-architecture.md` · `Research/17_synthesis_architecture/cheap-wins-first.md` · `Research/00_overview/cost-quality-cheatsheet.md` · `Research/17_synthesis_architecture/composition-and-control-loop.md`

<!--
End on the thesis restated. Corpus: 88 docs, ~158k words, every doc cited + cross-linked.
This deck is design/evidence only — no implementation yet.
-->
