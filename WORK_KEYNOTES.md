# Work Keynotes — Making a Frozen Local LLM Smarter, *Fast*, Without Retraining

> **Coordinator's running log** of key findings, ideas, and proposals. Updated at each milestone.
> The full corpus lives in [`research/`](research/) (88 docs); its map is
> [`research/README.md`](research/README.md); the build/resume state is
> [`research/_brief/WAVE_STATE.md`](research/_brief/WAVE_STATE.md); the approved plan is
> `~/.claude/plans/please-study-the-articles-temporal-treehouse.md`.

---

## Status — 2026-06-17

**The research corpus is COMPLETE.** `scripts/verify_research.py` → **VERDICT: PASS**.

| Metric | Value |
|---|---|
| Docs (manifest = on disk) | **88 / 88** — 0 missing, 0 empty, 0 thin (<250w) |
| Total words | **162,133** (avg 1,842/doc) |
| Citations / cross-links | every doc has a Sources marker **and** a Connections block |
| Cross-link backlinks added | 385 (377 cross-group) → links are bidirectional |
| Free/legal books mined | 22 `.txt` (OS 8 · kernel 6 · compilers 8) |
| Groups | 21 (`00`–`18` + `_sources`, `_brief`) |

**Waves:** W0 scaffold + 22 books + brief + manifest + 12 findings slices · W1+W2 authored 75
content docs (21 disjoint Opus/max workers) · W3 authored §17 synthesis (4) + §00 overview (5) +
`_sources` (2) + finalized README + reconciled 385 backlinks (4 disjoint Opus/max workers). **0
workers failed across all waves.**

### Final deliverables — the 3 user-facing syntheses (in [`deliverables/`](deliverables/))

Authored by a 3-worker Opus/`max` fan-out synthesizing the committed 88-doc corpus (design/prose
only — no runnable system):

| Deliverable | What it is | Diagrams |
|---|---|---|
| [`research-document.md`](deliverables/research-document.md) | ~3,900-word top-to-bottom narrative: why-not-retrain → families A–H (numbers + caveats) → L0–L7 stack + control loop → cheap-wins roadmap → 6 open problems | 3 Mermaid (taxonomy, stack, control loop) |
| [`presentation.md`](deliverables/presentation.md) | 24-slide Marp deck of the same arc for a talk/readout | 2 Mermaid + 2 ASCII |
| [`development-plan.md`](deliverables/development-plan.md) | design-only 7-phase ROI-ordered build plan: L0–L7 as named modules, proposed repo layout, per-phase exit criteria + §18 metrics, prior-art symbols to port (Cognos/Wizard), boundary-case amortization path | 5 Mermaid (component, control-loop sequence, data-flow, have-vs-build, roadmap gantt) |

---

## The thesis (one line)

**Intelligence can be added as an *outer loop*.** A frozen model is a fixed inference engine; the
gains the user wants come not from changing weights but from **what we feed it** (context/retrieval),
**how many times we run it** (sampling/search), **how we check its outputs** (verification), **what
state we attach** (memory), and **how we route and budget compute** (routing/cascades).

---

## Key findings (the distilled signal)

**A — Inference-time reasoning is the cheapest, highest-ROI lever.** Zero-shot CoT ("Let's think
step by step") is free and helps at every size (+5–15%). Self-Consistency @ N=4–8 adds +12–20% but
**plateaus by N≈8** — use adaptive stopping (ReASC: same quality, −70% cost). Decompose
(Least-to-Most) and offload exact work to code (PAL). Search (ToT/GoT/MCTS) wins on *structured*
problems (Game-of-24 4%→74%) but cost explodes — shallow trees only. **⚠ Load-bearing caveat
(Huang 2310.01798): *unaided* self-correction *worsens* reasoning** → the verifier must be external.

**B — A probabilistic / Bayesian layer turns the model into a calibrated reasoner.** Jaynes gives
the backbone: plausible reasoning, product/sum rules, MaxEnt priors, and **evidence in decibels**
(−3 dB ≈ 50% odds; +10 dB = 10× belief) — a linear, reason-able confidence scale. Modern additions:
semantic entropy, conformal prediction, **selective prediction / abstention**. This is the single
most *distinctive* extra layer — "know what you don't know," then answer / escalate / **abstain**.

**C — Memory is how a frozen model "learns" without weight updates.** Structured, linked, *editable*
memory (not just embeddings); retrieval by spreading activation; consolidation + decay + Hebbian edge
strengthening. **ACT-R procedure compilation**: cache the steps after solving a task ~3×, then a
System-1/2 router follows the cached procedure instead of re-reasoning — **10–100× inference savings**
on familiar work. (MemGPT/Letta, Generative Agents, EM-LLM as anchors.)

**D — Systems software is a battle-tested pattern library for the outer loop.** Top mappings:
**eBPF → runtime *verified* skill injection (#1 leverage)**; compiler IR/SSA → a normalized
"thought-IR" you can cache & check; **virtual memory / demand paging → RAG** (working set, prefetch,
evict, OOM↔context-eviction); register allocation → context-window budgeting; copy-on-write → cheap
hypothesis forking; LKMs → hot-plug skills / LoRA hot-swap; JIT+PGO → memoized reasoning paths.

**E — The local repos are a reference implementation, not just inspiration.** Cognos +
Wizard_Erasmus already realize much of the stack (dual-role generate/critique, dB confidence,
Kalman-style evidence fusion → FusionVerdict {deliver/replan/abstain}, ProbLog bridge, defeasible
argumentation, spreading-activation memory, ACT-R procedures, System-1/2 routing). §15 treats them as
**existing proof + gap analysis**, not greenfield.

**F — Metaphor bank → concrete mechanisms** (full table in `16/inspiration-bank.md`, indexed in
README): Jaynes' inference robot → the belief layer; Feynman path-integral → self-consistency
(marginalize over sampled traces); Proteus → verification as adversarial grappling; Oz the Humbug →
*the scaffold elicits latent capability, it cannot install new capability* (the thesis ceiling);
Sisyphus → bounded rationality + graceful abstention. **A metaphor is a generator of design moves,
never evidence** — the warrant is always §18 measurement.

**G — Activation steering is powerful but unreliable per-sample.** Reading/writing the residual
stream of a frozen model (CAA, ITI, RepE, task/function vectors, SAE features) is nearly free — one
vector-add per token — and yields a control panel for honesty/persona/style (ITI took TruthfulQA
32.5%→65.1%). **⚠ But it is a linear approximation: 29–43% of samples can move the *wrong* way
("anti-steerability"), it generalizes poorly OOD, and high strength trades off capability** → needs
conditional gating, a read-monitor, strength calibration, and fallback.

**H — Boundary case: compile a proven scaffold INTO the weights (the train-time *inverse* of the
thesis).** *"Compiling Agentic Workflows into LLM Weights"* (Dennis et al., arXiv:2605.22502, 2026)
does the **opposite** of this corpus: it full-fine-tunes an expensive inference-time agentic scaffold
(the very CoT / verify / route / tool layers we build) *into* a small model's weights, so the
orchestrator **vanishes at runtime** (a "subterranean agent"). Empirically potent: a 3B compiled model
beats the **same** 3B base+orchestrator on 4/5 quality metrics (p<0.001 → the win is *architecture, not
capacity*); an 8B reaches **87–98% of frontier in-context quality**, matching a ~70× larger orchestrator
(Sonnet 4.5), at **128–462× lower cost** (~65× per-token self-hosting × 2–7× fewer tokens) with *lower*
failure rates (5.5% vs 24% on travel) and lower latency. It sits in §02 as a **flagged boundary case**
because it **trains** — and further over the line than LoRA, since *procedural knowledge is provably not
low-rank* (LoRA ranks 16–128 fail), forcing full-parameter FT. The framing is **temporal**: the
inference-time scaffold is the *interpreter* (flexible, reversible, fresh, costly per run); the compiled
model is the *AOT binary* (cheap, rigid, opaque, stale). → Cross the line only for a **stable,
high-volume, latency/cost-bound** workload — the explicit escape-valve for open-problem #4 — and never
while the workflow is still changing or you need editability / auditability. Full doc:
[`02/workflow-distillation-into-weights.md`](research/02_parameter_efficient_overlays/workflow-distillation-into-weights.md).

---

## The proposed architecture (the L0–L7 stack)

| Band | Layer | Realized by |
|---|---|---|
| **L0** | Quantized weights + serving runtime | §06 (GGUF/AWQ/GPTQ; vLLM/PagedAttention) |
| **L1** | Decoding controller | §06 (speculative, constrained, contrastive) |
| **L2** | Context assembly (retrieve / compress / long-ctx / cache) | §04, §06b, §12 |
| **L3** | Reasoning (CoT / decompose / search) | §01 |
| **L4** | Verification (neurosymbolic / CoVe / PRM) | §07 |
| **L5** | Probabilistic belief + abstain (Jaynes dB) | §08 |
| **L6** | Memory read/write (episodic / procedural) | §05 |
| **L7** | Routing / escalation (spans all bands) | §11 |

**Control loop:** admit (cache/guardrail/dedup) → route (difficulty/skill/tier) → assemble context →
reason (effort by budget) → verify → fuse evidence (dB, calibrate) → **decide {answer | escalate &
loop | abstain}** → write memory (episode + compiled procedure on success) → emit + log (for §18).
The **decide step is an explicit *external* controller, never an in-prompt self-judge** — this closes
the cognitive-science "knowing–doing gap" and respects finding A's Huang caveat.

---

## Cheap wins first (ROI-ordered adoption roadmap)

Zero-shot CoT (free) → Self-Consistency @ N=4–8 with adaptive stop → Chain-of-Verification → attach
memory (episodic + procedure compilation) → difficulty/skill routing + escalate-on-low-confidence →
*then* the expensive/brittle levers (steering, deep search) behind gates. Each step's cost/quality
delta and dependency is in `17/cheap-wins-first.md`; the one-table ROI ranking is
`00/cost-quality-cheatsheet.md`.

---

## The honest 6 open problems (`17/open-problems.md`)

1. **Steering anti-steerability** (29–43% wrong-way, OOD-brittle) → gate + monitor + fallback.
2. **Self-correction limits** (Huang 2310.01798) bound "just loop more" → external verifier required.
3. **Evaluation under stacking** — gains are **non-additive** and can interfere; contamination/saturation.
4. **Latency/cost budget** — quality levers cost 5–40×; keep the *average* ≈1× via routing.
5. **Memory staleness & drift** — consolidation/decay; edit-vs-retrieve conflicts.
6. **Compositional interference** — steering × constraints × routing; L0–L7 ordering effects.

---

## Notable coordinator decisions & proposals

- **Combined Wave 1+2** once all 22 books landed early → one 21-worker fan-out (lower wall-clock, no
  quality cost). Split the heaviest groups (§14, §16) *deeper* across workers with disjoint file lists.
- **Script-first Wave-3 prep** (never route bulk data through the orchestrator): `extract_citations.py`
  aggregated every Sources section into one file for the bibliography worker; `crosslink_audit.py`
  computed the 428 asymmetric link gaps for the reconciliation worker — instead of reading 75 docs.
- **Boundary rulings that kept docs disjoint:** OS-paging metaphor defined *once* in
  §14/operating-systems.md; §01 self-correction (the model's own, + Huang limit) vs §07 external
  verification; §06 KV/prefix cache (intra-request) vs §04 semantic cache (cross-request); PEFT/editing
  (§02) reachable only via the thesis's flagged retraining-boundary rule.

---

## For future agents (process — please follow)

- **Git is initialized — COMMIT your subtask's results.** Make a small, well-described commit per
  slice/subtask (don't leave work uncommitted for the coordinator to find). The coordinator will
  also commit at wave boundaries.
- **Before authoring:** read [`research/_brief/AUTHORING_BRIEF.md`](research/_brief/AUTHORING_BRIEF.md)
  (the shared blackboard) + your slice's `research/_inbox/<group>.json`; honor the 3 doc templates and
  the cross-link convention.
- **Every authoring/synthesis worker = Opus at `effort:'max'`** (not `'high'`); cheap mechanical
  slices may use a lighter model.
- **Constraints (non-negotiable):** no base-weight retraining (PEFT/editing only as flagged boundary
  cases); research/writing only — no runnable system code; free/legal book editions only; caveats are
  first-class.
- **Append key findings to *this* file at milestones** — it is the coordinator's running keynotes.
