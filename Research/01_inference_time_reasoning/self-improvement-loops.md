# Self-Improvement Loops

## What it is

Self-improvement loops are inference-time techniques in which the model **refines its own
output across iterations** — generate a draft, produce feedback on it, revise, repeat — with
no weight update. The three canonical members are **Self-Refine** (Madaan et al., 2023,
arXiv:2303.17651: the *same* model generates, critiques, and rewrites in a loop),
**Reflexion** (Shinn et al., 2023, arXiv:2303.11366: the model writes a verbal "lesson" from
a failed trajectory and stores it in episodic memory to condition the next attempt), and
**ReAct** (Yao et al., 2022, arXiv:2210.03629: interleave *reasoning* traces with *acting*
on an external environment/tool, so feedback comes from the world, not only from
introspection). For a frozen model these are attractive because "getting better at a task"
is reframed as an *outer loop* rather than a training run: the weights are fixed, but the
trajectory through draft→feedback→revision can land on a better answer.

This is the **§01 boundary**: here, improvement comes from the model refining *its own*
output. When the corrective signal comes from an **external, sound checker** (a unit test, a
solver, a retrieval-grounded verifier, a reward model), that belongs to §07 external
verification ([[#connections]] → `../07_neurosymbolic_and_verification/self-verification.md`)
— and, as we will see, that distinction is the whole ballgame.

## How it works

**Self-Refine** is the minimal loop:

```
y = model.generate(task x)
for t in 1..T:
    fb = model.feedback(x, y)          # same frozen model critiques its own answer
    if fb says "good enough": break
    y  = model.refine(x, y, fb)        # same model rewrites using its own feedback
return y
```

**Reflexion** adds *memory across episodes*: on a failed attempt the model writes a short
natural-language reflection ("I assumed the list was sorted; it wasn't") into an episodic
buffer; the next attempt prepends those reflections. This couples self-improvement to the
memory layer ([[#connections]] → §05) and works because the *signal that the attempt failed
comes from the environment* (a failing test, a wrong final answer), not from the model
grading itself.

**ReAct** interleaves `Thought → Action → Observation`: the model reasons a step, calls a
tool or environment, **reads a real observation**, and reasons again. The improvement is
grounded in external feedback (a search result, a code execution, an API response), which is
why ReAct is robust where pure introspective loops are not — the loop is closed by reality,
not by opinion. (Full agent-loop treatment lives in
`../10_tool_use_and_agents/agent-loops.md`.)

**SCoRe** (Kumar et al., 2024, arXiv:2409.12917) is the pointed counter-move to the central
caveat below: it shows that to make a model *reliably* self-correct on reasoning you must
**train** it to (multi-turn RL that explicitly rewards fixing the first answer). SCoRe is
therefore a **boundary note**, not a frozen-model recipe: it is evidence that robust
self-correction is a *trained* competence, included here precisely to mark the limit of what
prompting alone can do.

## The mandatory caveat — unaided self-correction can make reasoning worse

This is the single most important honesty point in §01, and the Brief flags it as mandatory.
**Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet" (2023,
arXiv:2310.01798, ICLR 2024)** show that when a model is asked to self-correct a *reasoning*
answer **without access to an external signal about correctness** (no oracle label, no test,
no solver — only the model's own re-examination), accuracy **frequently goes DOWN, not up**.
On GSM8K, CommonsenseQA, and HotpotQA, intrinsic self-correction degraded performance: the
model often "corrects" right answers into wrong ones. Earlier positive self-correction
results, they show, leaked oracle information — e.g. they stopped correcting once the answer
was right, which silently uses the gold label.

The mechanism is intuitive: the same frozen model that produced the error has no *independent*
view from which to detect it; its critique is drawn from the same distribution as its mistake.
Self-evaluation is correlated with self-generation, so the loop can amplify rather than
cancel error. This bounds the naive "just loop more and let it fix itself" intuition and it
propagates across the corpus: it caps the trust you can put in the model scoring its own
ToT/GoT nodes ([[chain-tree-graph-of-thought]]), and it is why test-time *sequential*
revision must be used carefully ([[test-time-compute-scaling]]).

**The actionable rule** (Brief §3A): *Self-Refine-style loops are for **open-ended
generation** — writing, summarization, code style, tone, format-fixing — where "better" is
soft and the model genuinely can improve its own draft. They are NOT a reliability tool for
hard logic.* For logic, close the loop with an **external, sound** check (§07): a unit test, a
SAT/SMT/CAS solver, a calculator (PAL —
`../07_neurosymbolic_and_verification/program-aided-and-solvers.md`), retrieval-grounded
verification, or a process-reward model. ReAct and Reflexion *work* on reasoning largely
because their feedback is external (tool/world), not introspective — that is the tell.

## Cost / quality & when to use

| Method | Extra cost | Quality effect | Regime |
|---|---|---|---|
| Self-Refine | ~T× (each round = critique + rewrite) | **+ on open-ended** (gen quality, format, code style); often **− on pure logic** (Huang) | Writing, summarization, style/format fixes, code polish |
| Reflexion | iterations + a memory store | + on tasks with a *real* pass/fail signal (env reward) | Coding/agent tasks with executable feedback |
| ReAct | tool calls + reasoning tokens | + and *grounded* (feedback from world) | Tool-using / search / interactive tasks |
| SCoRe | **training** (boundary) | + reliable self-correction — but needs RL | Quote as the ceiling; not frozen-legal |

**When to use:** open-ended generation, or any task where you can attach a *trustworthy
external* feedback source to drive the revisions. **When not to:** closed-form reasoning with
**only introspective** feedback — there, extra rounds risk net-negative accuracy (Huang), and
the compute is better spent on self-consistency voting ([[self-consistency-and-ensembles]])
or external verification (§07). A second caveat: every round multiplies latency and tokens;
cap T small (often T≤2 captures most of the open-ended gain) and stop as soon as the feedback
says "good enough" rather than looping to a fixed count.

## How it augments a FROZEN local LLM

These loops live primarily at **L3 (reasoning)** but are defined by their *coupling*: they
only become reliable when wired to **L4 verification** (external check) and/or **L6 memory**
(Reflexion's lesson store).

- **What they read:** the current draft, plus feedback — *from the model itself*
  (Self-Refine, the risky case) or *from an external source* (ReAct's observations,
  Reflexion's env reward, a §07 checker — the safe case).
- **What they write:** a revised answer; for Reflexion, a persisted natural-language lesson
  into episodic memory (`../05_memory_and_continual/long-term-memory-architectures.md`).
- **The extra layer:** an **iterate-until-good controller** whose stop condition is, ideally,
  an *external* signal — not the model's own "looks good to me." This is the corpus-wide
  principle that the **decide step is external** (§17,
  `../17_synthesis_architecture/composition-and-control-loop.md`): closing the loop with an
  outside checker is exactly what bridges the "knowing–doing gap" and dodges the Huang trap.
- **Adjacent bands.** Down-wire to L4 (`../07_neurosymbolic_and_verification/self-verification.md`,
  `../07_neurosymbolic_and_verification/program-aided-and-solvers.md`) for sound feedback;
  to L6 (`../05_memory_and_continual/consolidation-and-decay.md`) so lessons accumulate; to
  L7 (`../11_routing_cascades_ensembles/cascades-and-frugality.md`) so a failed self-fix
  escalates rather than loops forever. The systems analogy: a revision loop with an external
  acceptance test is a *compiler pass guarded by a verifier* — keep the transform only if the
  check still passes (`../14_systems_software_lessons/compilers.md`).

## Connections

- Sibling docs:
  - [chain-tree-graph-of-thought.md](chain-tree-graph-of-thought.md) — the Huang caveat here
    also bounds the model evaluating its own search nodes there.
  - [test-time-compute-scaling.md](test-time-compute-scaling.md) — sequential revision is one
    axis of the test-time budget, and the one most exposed to the self-correction hazard.
  - [self-consistency-and-ensembles.md](self-consistency-and-ensembles.md) — when introspective
    self-fix is unsafe, *parallel* sampling + voting is the safer way to spend the same compute.
  - [decomposition-and-prompt-as-program.md](decomposition-and-prompt-as-program.md) — refining
    *per sub-step* with a checker per step is safer than refining a whole monolithic answer.
- Cross-group (the safe way to close the loop):
  - External/sound verification → [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md),
    [program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md),
    [argumentation-and-defeasible.md](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md).
  - Reflexion's lesson store → [long-term-memory-architectures.md](../05_memory_and_continual/long-term-memory-architectures.md),
    [consolidation-and-decay.md](../05_memory_and_continual/consolidation-and-decay.md).
  - ReAct as an agent loop → [agent-loops.md](../10_tool_use_and_agents/agent-loops.md).
  - Escalate-on-failed-fix → [cascades-and-frugality.md](../11_routing_cascades_ensembles/cascades-and-frugality.md).
- **§16 metaphor:** Camus/Sisyphus — bounded rationality and *graceful abstention*: when the
  loop cannot improve the answer, stop and abstain rather than churn →
  [time-and-mind.md](../16_metaphors_and_analogies/time-and-mind.md).
- **§15 prior art:** Wizard_Erasmus' `reflect` / `record_procedure` / error-diagnosis loop and
  Cognos' generate-then-critique dual role realize the *externally-checked* version of this
  loop → [wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md),
  [cognos.md](../15_prior_art_local_repos/cognos.md).
- [dual process system12](../13_cognitive_science_framings/dual-process-system12.md)
- [operating systems](../14_systems_software_lessons/operating-systems.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [physics and games](../16_metaphors_and_analogies/physics-and-games.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [ab testing and ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md)
## How to measure it

Central claim to prove: *introspective self-refinement helps open-ended generation but does
NOT reliably help closed-form reasoning — and an external checker is what flips revision from
net-negative to net-positive on logic.* The §18 evaluation:

- **Datasets:** GSM8K / CommonsenseQA / HotpotQA for the *reasoning* (Huang) condition;
  a generation/summarization or code-style set for the *open-ended* condition — see
  [benchmarks-and-tasks.md](../18_evaluation_and_measurement/benchmarks-and-tasks.md).
- **Metric:** accuracy (reasoning) and a generation-quality score (open-ended), each as a
  function of revision rounds T.
- **Comparison / ablation — the decisive one:** three arms at matched compute — (1) no
  revision, (2) **intrinsic** self-correction (model critiques itself), (3) **external-signal**
  correction (a solver/test/verifier drives the revision). The expected and important result:
  arm (2) is **flat-to-negative on reasoning** (reproducing Huang) but positive on open-ended;
  arm (3) is positive on reasoning. Carefully avoid the oracle leak Huang exposed — the stop
  condition must not peek at the gold label. Pair with seed variance
  ([ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)).

## Sources

- Madaan et al., "Self-Refine: Iterative Refinement with Self-Feedback," 2023,
  arXiv:2303.17651 (NeurIPS 2023).
- Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning," 2023,
  arXiv:2303.11366 (NeurIPS 2023).
- Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," 2022,
  arXiv:2210.03629 (ICLR 2023).
- **MANDATORY CAVEAT — Huang et al., "Large Language Models Cannot Self-Correct Reasoning
  Yet," 2023, arXiv:2310.01798 (ICLR 2024):** *unaided* (intrinsic) self-correction frequently
  **degrades** reasoning accuracy on GSM8K/CommonsenseQA/HotpotQA; prior gains leaked oracle
  labels. This caveat governs the whole doc.
- Kumar et al., "Training Language Models to Self-Correct via Reinforcement Learning" (SCoRe),
  2024, arXiv:2409.12917 — **boundary note:** reliable self-correction is achieved by
  *training*, not prompting.
- On-repo: externally-checked reflect/critique loops in
  [wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md) and
  [cognos.md](../15_prior_art_local_repos/cognos.md).
