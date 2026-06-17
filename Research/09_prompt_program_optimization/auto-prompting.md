# Auto-Prompting: APE, OPRO, and Automatic Prompt Search

## What it is

**Auto-prompting** treats the *prompt itself* — the instruction string and, secondarily, the choice of few-shot exemplars — as a free variable to be **searched and optimized against a metric**, instead of hand-written by a human. The insight that makes this a first-class lever for a *frozen* local model: the prompt is the only part of the system you are allowed to change when the weights are fixed, and on narrow tasks a well-searched instruction routinely beats a competent human's hand-tuned one by **+8% to +50%** (OPRO on GSM8K / Big-Bench-Hard; Yang et al. 2309.03409). The economics are unusually favorable for local hardware: optimization is an **offline, one-time "compile"** (many scored model rollouts), and the resulting artifact is *a single short instruction string* that runs at **zero extra online latency** — it is just a different prompt of roughly the same length. You pay once, in a batch job you can run overnight on the same GPU that serves inference, and every subsequent query is free.

This family is the discrete-text counterpart of hyperparameter search. Its three canonical members are **APE** (propose a pool of candidate instructions, score them, keep the best), **OPRO** (let an LLM iteratively propose better instructions from a trajectory of past scores), and the gradient-flavored searchers **ProTeGi** and **EvoPrompt**. They differ only in *how they explore the space of instruction strings*; the scoring contract (a dev set + a metric) is shared.

## How it works

All auto-prompting methods instantiate the same loop — **propose → score → select → (resample)** — over the space of natural-language instructions. The variants differ in the proposal and selection operators.

**APE (Automatic Prompt Engineer; Zhou et al. 2211.01910).** APE first *induces* candidate instructions by **instruction induction**: it shows an LLM a handful of input→output examples and asks "what instruction would have produced these outputs?", generating *K* diverse candidates by forward/reverse-mode generation. Each candidate is then scored by **execution accuracy** — run it on a held-out dev set, measure how often the model's output matches the target. The top candidates are selected, and optionally APE does a **Monte-Carlo resample**: generate semantic variations *around* the winners and re-score, a cheap local hill-climb. APE famously *discovered* the zero-shot-CoT trigger "Let's work this out in a step by step way to be sure we have the right answer," which outperformed the human-written "Let's think step by step."

```
# APE (sketch — illustrative, not runnable system code)
candidates = induce_instructions(examples, K=50)        # LLM proposes
scored     = [(c, accuracy(c, dev_set)) for c in candidates]
winners    = top_k(scored, m=5)
for round in range(R):                                   # optional MC search
    candidates = [resample_near(w) for w in winners]
    winners    = top_k([(c, accuracy(c, dev_set)) for c in candidates], m=5)
best = argmax_accuracy(winners)
```

**OPRO (Optimization by PROmpting; Yang et al. 2309.03409).** OPRO drops the separate induction step and folds proposal and selection into one *trajectory-conditioned* prompt. A **meta-prompt** lists prior `(instruction, score)` pairs sorted by score, plus the task description and a few exemplars, and asks an **optimizer-LLM** to "write a new instruction that scores higher." The new instruction is scored on the dev set, appended to the trajectory, and the loop repeats for tens to ~a hundred iterations. The optimizer learns the *shape* of the objective from the score history — it sees that high-scoring instructions share certain phrasings and extrapolates. This is gradient-*free* black-box optimization where the LLM plays the role of both the surrogate model and the acquisition function.

```
trajectory = []                                          # list of (instruction, score)
for step in range(T):                                    # ~tens to ~hundred steps
    meta   = build_meta_prompt(trajectory_sorted_by_score, task_desc, exemplars)
    cand   = optimizer_llm(meta)                         # propose better instruction
    score  = accuracy(cand, dev_set)
    trajectory.append((cand, score))
best = max(trajectory, key=score)
```

**ProTeGi (Pryzant et al. 2305.03495)** adds a *direction* to the search: it runs the current prompt on a labeled minibatch, collects the *errors*, and asks an LLM to write a natural-language **"gradient"** — a critique of *why* the prompt failed — then edits the prompt in the *opposite semantic direction*. It wraps this in **beam search** over candidate edits and, crucially, a **bandit (best-arm-identification) scheduler** that decides which candidates to spend more dev-set evaluations on, so it never wastes scoring budget on obviously weak prompts. The bandit is the efficiency innovation: it cuts the dominant cost (number of dev-set scorings) by sampling where the signal is.

**EvoPrompt (Guo et al. 2309.08532)** maintains a *population* of prompts and evolves them with **LLM-driven genetic operators** — mutation (rephrase) and crossover (blend two parent prompts) — selecting by dev-set fitness across generations (GA or Differential-Evolution variants). A population beats greedy hill-climbing on *rugged, multimodal* landscapes where the best instruction is not reachable by local edits.

The shared, non-negotiable scaffolding is the **scoring contract**: a small labeled **dev set** and a **scalar metric** (execution accuracy, F1, exact-match, or an LLM-judge score). The optimizer is only ever as good as this metric, which is the source of every failure mode below.

## Cost / quality & when to use

**Quality (with numbers).** OPRO's best prompts beat human-designed instructions by **up to +8% on GSM8K and up to +50% on individual Big-Bench-Hard tasks** (2309.03409). EvoPrompt reports **up to +25% over human-engineered prompts and +14% over prior auto-methods across 9 datasets** (2309.08532). APE **matches or exceeds human-level instructions on 24/24 instruction-induction tasks** (2211.01910). ProTeGi outperforms Monte-Carlo search and RL-based prompt editors on several NLP classification tasks at a fraction of the evaluation budget (2305.03495). These are *large* gains for *zero* weight changes — but they are concentrated on **narrow, single-instruction, cleanly-scorable tasks** (classification, math word problems, BBH-style puzzles). On open-ended generation with no crisp metric, the gains shrink and the methods are hard to even run.

**Cost.** The entire cost is **offline**. Roughly:
- **APE**: `K` induction calls + `K × |dev|` scoring runs (+ `R` resample rounds). Cheapest cold-start.
- **OPRO**: `T` proposal calls + `T × |dev|` scorings, `T ≈ 50–200`. Moderate; one generation per step.
- **ProTeGi**: `beam_width × depth` candidates, each scored on *bandit-selected* minibatches — the most **sample-efficient**.
- **EvoPrompt**: `pop_size × generations × |dev|` scorings — the most **eval-hungry** of the family.

**Online cost is essentially zero for all of them**: you deploy one short instruction with no runtime search and no extra round-trips. This compile-once/run-free split is exactly why auto-prompting is ideal for latency-sensitive local deployment (see the PGO framing in [[compilers]]).

**When it wins.** Use it whenever (a) the task is *stable and repeated* enough to amortize the offline compile, (b) you have or can label a *small dev set* (tens to low-hundreds of examples), and (c) the metric is *trustworthy*. **When it doesn't:** one-off queries (no amortization), tasks with no measurable metric, or when your dev set is too small/unrepresentative to resist overfitting — the literature is explicit that searched prompts **overfit the dev set/metric**, are **brittle across models** (an instruction tuned for one quant may regress on another), and are sensitive to **meta-prompt format** and **demo count/order**. A **held-out validation split** is mandatory: optimize on dev, *select and report* on a held-out set you never touched during search.

## How it augments a FROZEN local LLM

The concrete extra layer is an **offline prompt-compiler** that sits at the boundary between context assembly (**L2**) and reasoning (**L3**), feeding routing (**L7**). It **reads**: the task's labeled example pool and a metric definition. It **writes**: a disk-cached *prompt profile* — the winning instruction string (and any selected demos) — keyed by `(model-hash, task-id)`. At serve time the controller loads the profile and prepends it; no search happens online.

The "optimizer ≠ target" decoupling is the key local-hardware move (inbox metaphor #5): the **frozen local model is the runtime that ships the result**, but the **optimizer-LLM during the offline compile can be a *bigger* model** (e.g., a hosted model used only for the proposal/critique step), because a weak 3–8B local model may propose poor edits or noisy gradients. You decouple *optimize-time capability* from *run-time cost* — borrow intelligence once, deploy cheaply forever. When no bigger model is available, self-optimization (local model as both optimizer and scorer) still works but with smaller, noisier gains — one of the open questions below.

Adjacent-layer interactions: auto-prompting can **bake in** triggers from the reasoning layer — an optimized instruction often *rediscovers* CoT or self-consistency cues (APE found the CoT trigger). This composes with [[chain-tree-graph-of-thought]] and [[self-consistency-and-ensembles]] but raises a **double-counting** hazard: if you optimize the prompt on a metric *already* using self-consistency, you cannot then add self-consistency on top and claim both gains. It also pairs with the demo-selection machinery in [[dspy-and-compile]] (BootstrapFewShot) and shares the local embedding index with kNN demo retrieval ([[rag-foundations]]).

## Connections

- Sibling: [[dspy-and-compile]] — DSPy's COPRO is OPRO-as-a-teleprompter; MIPROv2 jointly optimizes the instruction (the APE/OPRO surface) *and* demos.
- Sibling: [[textgrad-and-gradient-of-text]] — TextGrad generalizes ProTeGi's textual "gradient" to backprop through any text variable.
- Reasoning layer it can bake in: [[../01_inference_time_reasoning/chain-tree-graph-of-thought]], [[../01_inference_time_reasoning/self-consistency-and-ensembles]].
- Demo selection overlap: [[../04_retrieval_augmentation/rag-foundations]] (kNN exemplar retrieval shares the embedding index).
- Eval discipline (held-out split, overfitting guard): [[../18_evaluation_and_measurement/ab-testing-and-ablations]], [[../18_evaluation_and_measurement/benchmarks-and-tasks]].
- Bayesian explore/exploit for the eval budget (ProTeGi bandit ≈ Thompson sampling): [[../08_probabilistic_bayesian_layer/jaynes-foundations]].
- **§16 metaphor:** *profile-guided optimization* — the dev set is the profiling run, the metric is the objective, the compiled instruction is the optimized binary specialized to *this* model. See [[../16_metaphors_and_analogies/inspiration-bank]] and the compiler mapping in [[../14_systems_software_lessons/compilers]].
- **§15 prior-art:** no repo realizes auto-prompting directly, but the cached-artifact-keyed-by-(model,task) pattern mirrors the procedure-compilation cache in [[../15_prior_art_local_repos/wizard-erasmus]].
- [regression harness](../18_evaluation_and_measurement/regression-harness.md)
## How to measure it

**Central claim to prove:** *a searched instruction beats the human baseline on this model+task at zero online cost.* The proof is a **paired A/B on a frozen held-out set**:
- **Dataset:** GSM8K (math word problems) or a Big-Bench-Hard subtask — the OPRO/APE home turf where the +8%/+50% numbers were established.
- **Metric:** exact-match / execution accuracy on a **held-out split never seen during optimization**, plus the **generalization gap** (dev-set score minus held-out score) as the overfitting indicator.
- **Comparison:** four arms — (1) human-written instruction, (2) APE-searched, (3) OPRO-searched, (4) EvoPrompt-searched — each scored on the *same* held-out set, with **seed variance** (re-run the search with 3–5 seeds; report mean ± std, since prompt search is high-variance). Confirm online latency is identical across arms (same prompt length class). A win exists only if the held-out lift survives the generalization gap and seed variance. See [[../18_evaluation_and_measurement/ab-testing-and-ablations]].

## Sources

- **Zhou et al., "Large Language Models Are Human-Level Prompt Engineers" (APE), arXiv:2211.01910** — instruction induction + score-and-select; 24/24 instruction-induction tasks; the auto-discovered CoT trigger.
- **Yang et al., "Large Language Models as Optimizers" (OPRO), arXiv:2309.03409** — meta-prompt trajectory of `(instruction, score)`; +8% GSM8K, up to +50% on BBH tasks. Code: github.com/google-deepmind/opro. *Caveat (per paper):* needs a reasonably capable optimizer-LLM; sensitive to meta-prompt format; can overfit the scoring set.
- **Pryzant et al., "Automatic Prompt Optimization with 'Gradient Descent' and Beam Search" (ProTeGi), arXiv:2305.03495** — minibatch-error textual gradients + beam search + bandit eval scheduler. *Caveat:* needs labeled data; edits can overfit the minibatch distribution.
- **Guo et al., "EvoPrompt: Connecting LLMs with Evolutionary Algorithms," arXiv:2309.08532** — population + LLM genetic operators; up to +25% over human prompts, +14% over prior auto-methods across 9 datasets. *Caveat:* most eval-hungry; risk of converging on dev-overfit prompts; needs diverse initial population.
- **Honig et al. / Auto-CoT context, arXiv:2210.03493** — diversity-sampled automatic CoT demos (the demo-building counterpart; detailed in [[dspy-and-compile]]).
