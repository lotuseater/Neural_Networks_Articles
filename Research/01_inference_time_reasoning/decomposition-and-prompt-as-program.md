# Decomposition and Prompt-as-Program

## What it is

Decomposition techniques get a frozen model to **break a hard problem into an explicit
sequence of easier sub-problems**, solve them in order, and compose the results — turning a
single overwhelming inference into a *program* of small, reliable steps. The canonical
members are **Least-to-Most prompting** (Zhou et al., 2022, arXiv:2205.10625: first reduce a
problem to an ordered list of sub-questions, then solve them sequentially, feeding each
answer into the next), **Self-Ask** (Press et al., 2022, arXiv:2210.03350: the model
explicitly asks and answers its own follow-up questions, exposing the decomposition as
literal Q/A), **Plan-and-Solve** (Wang et al., 2023, arXiv:2305.04091: "let's first devise a
plan, then carry it out step by step" — a zero-shot prompt that adds an explicit planning
phase before execution), and **PAL / Program-of-Thoughts** (Gao et al., 2022,
arXiv:2211.10435; Chen et al., 2022, arXiv:2211.12588: the model writes the reasoning as
*code*, and an external interpreter — not the model — does the actual computation).

For a frozen model this is high-leverage because it attacks the *compositional
generalization* weakness directly: models that fail a 5-step problem in one shot often solve
each of its 5 steps reliably. Least-to-Most reported **+40–70% on compositional
generalization** (e.g. SCAN-style and last-letter-concatenation tasks where harder instances
than the exemplars must be handled). PAL/PoT, by **offloading arithmetic to an interpreter**,
removes the model's notorious calculation errors entirely — the model is freed to do the part
it is good at (setting up the problem) while a deterministic tool does the part it is bad at
(executing the math).

## How it works

**Least-to-Most** is two staged prompts:

```
# Stage 1 — decompose
subqs = model.decompose(x)          # "To solve X, I first need to answer: q1, q2, ..., qk"
# Stage 2 — solve sequentially, threading answers forward
context = ""
for q in subqs:
    a = model.solve(q, given=context)   # each step sees prior sub-answers
    context += f"{q} -> {a}\n"
return final_answer_from(context)
```

The forward-threading is the point: sub-question *k* is answered *with sub-answers 1…k-1 in
context*, so the model never has to hold the whole compositional structure in one step.

**Self-Ask** makes the decomposition a literal dialogue the model conducts with itself —
"Follow-up: …? Intermediate answer: …" — repeated until "So the final answer is …". It pairs
naturally with a tool: each follow-up can be routed to a search engine
(`../10_tool_use_and_agents/function-calling-and-tools.md`) instead of answered from
parametric memory, which is how Self-Ask shines on multi-hop factual questions.

**Plan-and-Solve** inserts an explicit *plan* between the question and the work, with a
zero-shot trigger ("devise a plan, then solve step by step; pay attention to calculation and
intermediate results"). It recovers much of few-shot CoT's benefit with **no exemplars**,
and its calculation-attention variant (PS+) reduces arithmetic slips.

**PAL / Program-of-Thoughts** changes the *substrate* of reasoning from prose to code:

```
program = model.generate_python(x)   # reasoning expressed as a runnable program
answer  = python_interpreter.run(program)   # DETERMINISTIC external execution
```

Because a Python interpreter computes the numbers, PAL eliminates arithmetic error and gives
a *sound* result for the computational part — the model only has to translate the word
problem into correct code. This is the bridge into §07 (neurosymbolic), where the interpreter
is one of a family of sound external engines
(`../07_neurosymbolic_and_verification/program-aided-and-solvers.md`).

## Cost / quality & when to use

| Method | Extra cost | Quality delta | Regime |
|---|---|---|---|
| Least-to-Most | ~k× (one call per sub-step) | **+40–70% compositional generalization** | Multi-step problems harder than the exemplars; structured tasks |
| Self-Ask | follow-ups (+ optional search calls) | + on multi-hop factual QA | Questions needing sequential look-ups |
| Plan-and-Solve | ~1× (one richer prompt) | recovers much of few-shot CoT, **zero exemplars** | Cheap default when you have no good exemplars |
| PAL / PoT | 1 generation + interpreter run | **eliminates arithmetic error**; big gains on math/GSM-Hard | Any task with a computational core (math, dates, units, counting) |

**When it wins:** problems with genuine *compositional* or *computational* structure — the
gains are largest exactly where one-shot CoT degrades as the problem grows. PAL is close to a
free win on anything with arithmetic. **When it does not:** (a) decomposition adds calls
(latency × number of sub-steps), so on simple problems it is overkill — a single CoT is
cheaper and just as accurate; (b) a *bad* decomposition propagates: if Stage-1 produces wrong
or mis-ordered sub-questions, the sequential solve faithfully executes the wrong plan, so
errors can compound across steps (mitigate by voting over decompositions per
[[self-consistency-and-ensembles]], or verifying each sub-answer per §07); (c) PAL shifts the
risk from *arithmetic* to *code correctness* — the interpreter is sound, but only for the
program the model actually wrote, so the translation step still needs a sanity check. Note the
clean synergy: decomposition makes the **other** §01 techniques cheaper and safer — voting
*per sub-answer* and verifying *per step* are far more reliable than doing either over a
monolithic answer, because the unit being checked is small and well-defined.

## How it augments a FROZEN local LLM

Decomposition is an **L3 (reasoning)** structure that doubles as a *control-flow generator*
and, in PAL's case, reaches *down into L4 verification* by handing computation to a sound
engine.

- **What it reads:** the query; for sequential solving, the accumulating list of sub-answers
  (held by the controller, not the model); for PAL, nothing extra — it emits code.
- **What it writes:** a structured plan / sub-question list / program, the intermediate
  sub-answers, and the composed final answer. The plan is an artifact the outer loop can
  inspect, cache, and reuse.
- **The extra layer:** a **decompose-then-orchestrate controller** that runs the model once
  to get a plan, then drives the model (or tools) step-by-step through it. For PAL, the layer
  additionally owns a sandboxed interpreter
  (`../10_tool_use_and_agents/agentic-rag-and-environments.md` for sandboxing). The model
  stays frozen and stateless; the *program structure* lives in the layer.
- **Adjacent bands.** PAL/Self-Ask wire L3 directly to L4 (sound execution / search) — the
  interpreter and the search engine are external, sound feedback sources, which is also why
  PAL sidesteps the introspective-self-correction hazard of [[self-improvement-loops]]. The
  generated plan can be voted on (L3, [[self-consistency-and-ensembles]]) and each sub-answer
  fused into a calibrated belief (L5,
  `../08_probabilistic_bayesian_layer/evidence-fusion.md`). A *good* decomposition that worked
  is exactly the kind of reusable trace that should be **compiled into a procedure** and cached
  in memory (L6, `../05_memory_and_continual/continual-learning-without-retrain.md`), so the
  next similar problem skips re-deriving the plan. The compiler analogy is the natural frame:
  decomposition is *lowering* a high-level problem to an intermediate representation of small
  ops, then executing the passes (`../14_systems_software_lessons/compilers.md`).

The discipline: treat the **plan as a first-class, inspectable object**. Because the
decomposition is explicit, the outer loop can verify it, cache it, vote over it, and reuse it
— none of which is possible when the reasoning is an opaque monolithic chain. That
inspectability is what makes decomposition compose so well with verification, memory, and
caching.

## Connections

- Sibling docs:
  - [chain-tree-graph-of-thought.md](chain-tree-graph-of-thought.md) — a structured chain is
    a *linear* plan; a tree pre-shapes search the way Least-to-Most pre-shapes the sub-steps.
  - [self-consistency-and-ensembles.md](self-consistency-and-ensembles.md) — vote over
    decompositions, or vote *per sub-answer*, for finer-grained robustness.
  - [self-improvement-loops.md](self-improvement-loops.md) — PAL's interpreter is an
    *external sound* check, the safe way to close a loop that introspective self-fix cannot.
  - [test-time-compute-scaling.md](test-time-compute-scaling.md) — decomposition lets the
    compute budget be spent *per sub-problem*, a finer allocation grain.
- Cross-group:
  - PAL/PoT as neurosymbolic offload → [program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md);
    per-step verification → [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md).
  - Self-Ask follow-ups as tool/search calls → [function-calling-and-tools.md](../10_tool_use_and_agents/function-calling-and-tools.md),
    [agentic-rag-and-environments.md](../10_tool_use_and_agents/agentic-rag-and-environments.md).
  - Caching a successful plan as a compiled procedure → [continual-learning-without-retrain.md](../05_memory_and_continual/continual-learning-without-retrain.md),
    [case-based-and-analogical-reasoning.md](../05_memory_and_continual/case-based-and-analogical-reasoning.md).
  - Lowering-to-IR analogy → [compilers.md](../14_systems_software_lessons/compilers.md).
- **§16 metaphor:** the compiler's parse→lower→optimize→emit pipeline (a problem *lowered* to
  small ops) → [physics-and-games.md](../16_metaphors_and_analogies/physics-and-games.md) for
  the game-tree framing of staged subgoals; the IR mapping itself lives in §14.
- **§15 prior art:** Cognos/Wizard `decompose_task` and procedure compilation realize
  plan-then-execute and plan-caching →
  [cognos.md](../15_prior_art_local_repos/cognos.md),
  [wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md).
- [adapters prefix llama adapter](../02_parameter_efficient_overlays/adapters-prefix-llama-adapter.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [rag foundations](../04_retrieval_augmentation/rag-foundations.md)
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
## How to measure it

Central claim to prove: *explicit decomposition lifts accuracy on compositional/computational
problems — most on instances harder than the exemplars — and PAL removes arithmetic error.*
The §18 evaluation:

- **Datasets:** GSM8K and GSM-Hard (arithmetic, where PAL's interpreter should dominate), SCAN
  / last-letter-concatenation (compositional generalization for Least-to-Most), and a multi-hop
  set (HotpotQA / 2WikiMultiHop) for Self-Ask — see
  [benchmarks-and-tasks.md](../18_evaluation_and_measurement/benchmarks-and-tasks.md).
- **Metric:** accuracy, broken out by **problem length / step-count**, so the
  compositional-generalization gap (harder-than-exemplar instances) is visible — not just an
  aggregate number.
- **Comparison / ablation:** direct CoT → Plan-and-Solve → Least-to-Most → PAL, same frozen
  model. The decisive figures: Least-to-Most's advantage *growing* with step-count (the +40–70%
  on long instances), and PAL driving arithmetic-error to ~0 on GSM-Hard. Add an ablation that
  *corrupts* the Stage-1 decomposition to quantify error propagation, and report seed variance
  ([ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)).

## Sources

- Zhou et al., "Least-to-Most Prompting Enables Complex Reasoning in Large Language Models,"
  2022, arXiv:2205.10625 (ICLR 2023) — **+40–70%** compositional generalization.
- Press et al., "Measuring and Narrowing the Compositionality Gap in Language Models"
  (Self-Ask), 2022, arXiv:2210.03350 — explicit follow-up Q/A, pairs with search.
- Wang et al., "Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by
  Large Language Models," 2023, arXiv:2305.04091 (ACL 2023) — zero-shot plan-then-solve (PS/PS+).
- Gao et al., "PAL: Program-aided Language Models," 2022, arXiv:2211.10435 (ICML 2023) —
  offload computation to an interpreter.
- Chen et al., "Program of Thoughts Prompting: Disentangling Computation from Reasoning,"
  2022, arXiv:2211.12588 (TMLR 2023) — code-as-reasoning, deterministic execution.
- **Caveats:** error-propagation from a bad decomposition and PAL's shift of risk from
  arithmetic to code correctness are standard limitations of staged prompting (Brief §3A "PAL:
  offload math to an interpreter"); mitigate via voting ([self-consistency-and-ensembles.md](self-consistency-and-ensembles.md))
  and per-step verification (§07).
- On-repo: `decompose_task` + procedure compilation in
  [cognos.md](../15_prior_art_local_repos/cognos.md) and
  [wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md).
