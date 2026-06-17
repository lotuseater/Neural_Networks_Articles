# Chain, Tree, and Graph of Thought

## What it is

"Thought structuring" is the family of inference-time techniques that change *how the
generated text is organized* so that a frozen language model spends more of its forward
passes producing intermediate reasoning before it commits to an answer. The canonical
member is **Chain-of-Thought (CoT)** prompting (Wei et al., 2022, arXiv:2201.11903):
exhibiting a few worked examples that show step-by-step derivations causes the model to
emit its own derivation, and accuracy on multi-step arithmetic, symbolic, and
commonsense tasks rises sharply — GSM8K went from roughly 18% to ~57% for PaLM-540B with
nothing but a different prompt. **Zero-shot CoT** (Kojima et al., 2022,
arXiv:2205.11916) collapses this to a single magic phrase appended to the question — *"Let's
think step by step."* — and on MultiArith lifted InstructGPT from 17.7% to 78.7% with zero
exemplars. For a *frozen* model this matters enormously: no weights move, no data is
collected; you have purchased a large slice of the model's latent reasoning ability with a
handful of tokens. The deeper members of the family — **Tree-of-Thought (ToT)**,
**Graph-of-Thought (GoT)**, **Knowledge-Graph-of-Thought (KGoT)**, and search variants
**MCTS / RAP / AlphaMath** — keep the same insight (let the model externalize partial
work) but replace the single linear chain with an explicit *search space* of partial
solutions that an outer controller expands, evaluates, and prunes.

The reason this works at all is mechanistic. A transformer does a fixed amount of
computation per token; a hard question whose answer needs ten reasoning steps cannot be
solved in the single "step" of emitting the answer token. CoT converts *serial reasoning
depth* into *sequence length*, letting the model use its own previous tokens as a scratchpad
("adaptive computation through autoregression"). This is why CoT helps most on
compositional, multi-hop problems and barely helps — or slightly hurts — on tasks a single
look-up already solves.

## How it works

**Chain-of-Thought** is the degenerate (linear) case: prompt → model emits
`reasoning_1 … reasoning_k → answer`. **Self-Ask** and **Least-to-Most** (covered in
[[decomposition-and-prompt-as-program]]) are structured chains.

**Tree-of-Thought** (Yao et al., 2023, arXiv:2305.10601; Long, 2023) makes the branching
explicit. The controller maintains a tree of partial "thoughts"; at each node it (a) uses
the frozen model as a *generator* to propose k candidate next thoughts, (b) uses the same
model as an *evaluator* ("is this partial state promising / sure / impossible?"), and (c)
searches via BFS or DFS, keeping the best b states per level (beam). Pseudocode:

```
frontier = [root]
while frontier and depth < D:
    candidates = []
    for s in frontier:
        for t in model.propose(s, k):          # generator role
            candidates.append(s + t)
    scored = [(model.value(c), c) for c in candidates]   # evaluator role
    frontier = top_b(scored)                    # prune
return best_complete(frontier)
```

On the Game-of-24 puzzle, GPT-4 with CoT solved ~4%; ToT solved **74%** — the
canonical demonstration that *structure*, not a better model, closed the gap.

**Graph-of-Thought** (Besta et al., 2023, arXiv:2308.09687) generalizes the tree to a
DAG so thoughts can be *aggregated* and *refined*, not only branched: a node may have
several parents (merge two partial sorts; combine sub-summaries). GoT reported ~62% lower
quality-error on a sorting task and ~31% lower cost than ToT by letting the controller fuse
partial results instead of re-deriving them. **KGoT** variants additionally ground each
node against an external knowledge graph so the evaluator checks facts, not just plausibility.

**Search variants** treat reasoning as sequential decision-making. **RAP**
(Reasoning-via-Planning, Hao et al., 2023, arXiv:2305.14992) runs **Monte-Carlo Tree
Search** where the *same* LLM serves as both world-model (predict the next state) and
policy/reward (estimate value), giving UCT-guided look-ahead. **AlphaMath / MCTSr** push
this further with many simulations per problem and a learned or self-evaluated value signal.
These can lift hard-math accuracy several points over plain CoT, but the simulation count is
the cost knob and it explodes (below).

## Cost / quality & when to use

The family is a near-perfect illustration of the test-time-compute trade curve (see
[[test-time-compute-scaling]]). Rough numbers, holding the frozen model fixed:

| Method | Extra cost (calls / tokens) | Typical quality delta | Where it wins |
|---|---|---|---|
| Zero-shot CoT | ~1× (a few extra tokens) | +5–15% on multi-step | Almost always free to try |
| Few-shot CoT | ~1× + exemplar tokens | +10–40% on reasoning | When you can supply 2–8 good traces |
| ToT (beam b, depth D) | ~b·D·k model calls | +large on *search* tasks (4%→74% Game-of-24) | Puzzles, planning, constraint search |
| GoT | similar order to ToT, often cheaper | −31% cost & −62% error vs ToT on sorting | When partial results can be *merged* |
| MCTS / RAP / AlphaMath | 10s–100s of calls per problem | a few % over CoT on hard math | Only when accuracy dominates cost |

**The honest caveat is cost.** ToT/GoT/MCTS multiply inference by the branching factor times
the depth times the simulation count; a single Game-of-24 instance under ToT can cost dozens
of GPT-4 calls. The synthesis verdict (Brief §3A) is blunt: structured search "helps
*structured* search … but cost explodes → **shallow only**." Use depth-1 or depth-2 trees, a
small beam (b ≤ 5), and a tight node budget; escalate to deeper search only on instances a
difficulty router (see [[test-time-compute-scaling]] and
`../11_routing_cascades_ensembles/model-routing.md`) flags as hard. A second caveat: the
generator-as-evaluator loop is *self-evaluation*, and self-evaluation is unreliable — the
Huang result that bounds self-correction (see [[self-improvement-loops]]) also bounds the
trustworthiness of the model scoring its own ToT nodes. Where a *sound* external check exists
(a calculator, a SAT/SMT solver, a unit test), route node-evaluation to it
(`../07_neurosymbolic_and_verification/program-aided-and-solvers.md`) rather than to the
model's opinion of itself.

## How it augments a FROZEN local LLM

This family is the **L3 (reasoning)** band of the stack. It adds no weights and no decoding
changes; it is a *control structure wrapped around* the frozen `model.generate` call.

- **What it reads:** the user query plus (for ToT/GoT) the accumulated tree/graph of partial
  thoughts held in the outer controller's memory — not in the model.
- **What it writes:** for CoT, just a longer completion; for ToT/GoT, a data structure of
  scored partial states that the controller owns, plus the final selected leaf.
- **The extra layer:** a *search/expansion controller* that calls the frozen model in two
  roles (propose, evaluate) and prunes between calls. The model is a stateless oracle; all
  state, budgeting, and pruning live in the layer.
- **Adjacent bands.** Below, L2 context assembly
  (`../04_retrieval_augmentation/rag-foundations.md`) decides what evidence each node sees;
  KGoT explicitly couples L3 to retrieval. Above, L4 verification
  (`../07_neurosymbolic_and_verification/self-verification.md`) should replace or backstop the
  model's self-evaluation of nodes, and L5 belief
  (`../08_probabilistic_bayesian_layer/evidence-fusion.md`) can fuse the scores of competing
  leaves into a calibrated final pick. L7 routing decides *whether* to spend a tree at all.
  The compiler analogy in [[#connections]] frames the whole expand-score-prune cycle as
  optimizer passes over a "thought-IR."

The single most important design discipline: keep the **decision step external**. The
controller, not an in-prompt instruction, chooses to branch, to prune, and to stop — this is
the same "explicit external controller" the outer loop (§17,
`../17_synthesis_architecture/composition-and-control-loop.md`) insists on, and it is what
keeps tree search from degenerating into the model talking itself into a wrong branch.

## Connections

- Sibling docs in this group:
  - [test-time-compute-scaling.md](test-time-compute-scaling.md) — ToT/MCTS are *how* you
    spend a test-time-compute budget; Snell's compute-optimal allocation tells you how deep to
    search.
  - [self-improvement-loops.md](self-improvement-loops.md) — the Huang caveat on
    self-evaluation bounds how far you can trust the model scoring its own ToT/GoT nodes.
  - [self-consistency-and-ensembles.md](self-consistency-and-ensembles.md) — self-consistency
    is the cheapest "search": sample many independent chains and vote, no tree controller
    needed.
  - [decomposition-and-prompt-as-program.md](decomposition-and-prompt-as-program.md) —
    Least-to-Most and Plan-and-Solve are *structured chains* that pre-shape the reasoning the
    way a tree pre-shapes the search.
- Cross-group:
  - Verification of nodes → [program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
    and [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md).
  - Difficulty-gated deepening → [model-routing.md](../11_routing_cascades_ensembles/model-routing.md).
  - Context for each node → [rag-foundations.md](../04_retrieval_augmentation/rag-foundations.md).
- **§16 metaphor:** Feynman's path integral — summing over reasoning *paths* and letting the
  high-amplitude ones dominate — maps directly to sampling/searching many chains and weighting
  them: [physics-and-games.md](../16_metaphors_and_analogies/physics-and-games.md). The
  expand-score-prune cycle also mirrors compiler optimizer passes over an IR
  ([compilers.md](../14_systems_software_lessons/compilers.md)).
- **§15 prior art:** Cognos realizes the dual generator/evaluator roles and a blackboard for
  partial results: [cognos.md](../15_prior_art_local_repos/cognos.md).

## How to measure it

Central claim to prove: *adding thought structure raises accuracy on multi-step problems,
and the deeper structures buy further accuracy only at steeply rising cost.* The §18
evaluation that demonstrates it:

- **Datasets:** GSM8K and MATH (multi-step math), Game-of-24 and the ToT puzzles (search),
  BBH/StrategyQA (multi-hop). See
  [benchmarks-and-tasks.md](../18_evaluation_and_measurement/benchmarks-and-tasks.md).
- **Metric:** task accuracy (exact-match / pass) **plotted against inference cost** (model
  calls or total tokens), i.e. a quality-vs-cost Pareto curve, not a single accuracy number —
  see [cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
- **Comparison / ablation:** direct-answer → Zero-shot-CoT → Few-shot-CoT → ToT(b,D) →
  MCTS(n-sims), the *same frozen model* throughout, so the only variable is the control
  structure. The decisive figure is *accuracy per call*: it should rise then flatten,
  exposing the "shallow only" regime. Pair with seed-variance reporting
  ([ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md))
  because tree search has high run-to-run variance.

## Sources

- Wei et al., "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models," 2022,
  arXiv:2201.11903 (NeurIPS 2022).
- Kojima et al., "Large Language Models are Zero-Shot Reasoners," 2022, arXiv:2205.11916
  (NeurIPS 2022) — the "Let's think step by step" result (MultiArith 17.7%→78.7%).
- Yao et al., "Tree of Thoughts: Deliberate Problem Solving with Large Language Models,"
  2023, arXiv:2305.10601 (NeurIPS 2023) — Game-of-24 4%→74%.
- Long, "Large Language Model Guided Tree-of-Thought," 2023, arXiv:2305.08291.
- Besta et al., "Graph of Thoughts: Solving Elaborate Problems with Large Language Models,"
  2023, arXiv:2308.09687 (AAAI 2024) — ~62% lower error, ~31% lower cost vs ToT on sorting.
- Hao et al., "Reasoning with Language Model is Planning with World Model" (RAP), 2023,
  arXiv:2305.14992 (EMNLP 2023) — LLM-as-world-model MCTS.
- Feng et al., "AlphaZero-like Tree-Search for LLM" / "AlphaMath Almost Zero," 2024,
  arXiv:2404.03683 — MCTS with self-evaluated value.
- **Caveat sources:** the "cost explodes → shallow only" verdict is the Brief §3A synthesis;
  the unreliability of the model evaluating its own nodes follows from Huang et al.,
  "Large Language Models Cannot Self-Correct Reasoning Yet," 2023, arXiv:2310.01798 (ICLR
  2024) — see [self-improvement-loops.md](self-improvement-loops.md).
- On-repo: Cognos dual-role orchestration + blackboard, see
  [cognos.md](../15_prior_art_local_repos/cognos.md).
