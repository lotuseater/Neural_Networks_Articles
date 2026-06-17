# DSPy: Compiling Prompt-Programs Against a Metric

## What it is

**DSPy** (Khattab et al., arXiv:2310.03714) reframes "prompting" as **programming**: you write a small declarative *program* of LLM calls — `Signatures` (typed input→output contracts) wired into `Modules` (e.g. `ChainOfThought`, `ReAct`, `Retrieve`) — and then a **teleprompter** (an optimizer) **compiles** that program by *searching for the actual prompt strings* (instructions and few-shot demonstrations) that maximize a metric on a small dev set. The slogan is "**programming, not prompting**." The reason this matters acutely for a *frozen* local model: in a multi-stage pipeline (RAG → reasoning → answer; or a multi-hop agent) there are *many* sub-prompts, each of which interacts with the others, and **hand-tuning every sub-prompt is intractable** — especially because the optimum is *specific to your local model and quantization*. DSPy automates that search, and it splits cost exactly the way auto-prompting does: an **expensive one-time offline compile** (many scored rollouts) followed by **online inference at no extra latency** — the compiled artifact is just longer static prompts (demos add prefill tokens only, no extra round-trips).

DSPy is best understood as the **orchestration and caching layer** that turns the individual optimizers of [[auto-prompting]] (and the textual-gradient idea of [[textgrad-and-gradient-of-text]]) into a reusable compiler with a clean program/optimizer/metric separation. APE/OPRO optimize *one* instruction; DSPy optimizes a *whole program* of instructions **and** demonstrations jointly.

## How it works

DSPy has three layers that map directly onto a compiler's **source / IR / optimizer**:

**1. Signatures (the source).** A Signature is a short typed declaration of *what* a step does, not *how* — e.g. `question -> answer` or `context, question -> reasoning, answer`. It is the human-written "source code"; it deliberately contains *no* prompt wording.

**2. Modules (the IR).** A Module binds a Signature to a prompting *strategy*: `dspy.Predict` (direct), `dspy.ChainOfThought` (inserts a reasoning field), `dspy.ReAct` (tool loop), `dspy.Retrieve` (RAG). Composing Modules into a `dspy.Module` subclass builds the **pipeline graph** — the intermediate representation the compiler will optimize. Crucially the *prompt text is left as a hole* to be filled by compilation.

**3. Teleprompters (the optimizer passes).** A teleprompter takes the program, a **metric** (`metric(example, prediction) -> score/bool`), and a **trainset/dev set**, and searches for the prompts that maximize the metric. The principal teleprompters, cheapest-first:

- **`BootstrapFewShot`** — the workhorse and the single biggest *cheap* win. It runs the *un-compiled* program on training inputs, **keeps the traces whose final output passes the metric**, and uses those self-generated correct traces as **few-shot demonstrations** for each Module. This is *self-distillation of demonstrations*: the model teaches itself by example from its own successes. A few rollouts per demo candidate; very cheap.
- **`BootstrapFewShotWithRandomSearch`** — generate several bootstrapped demo sets, random-search over which set scores best on dev.
- **`MIPROv2`** (Mult-prompt Instruction PRoposal Optimizer v2) — the heavy hitter: it **jointly optimizes instructions *and* demonstrations** using **Bayesian optimization**. It (a) *proposes* candidate instructions with an LLM (grounded on the data, the program, and bootstrapped demos), (b) *proposes* candidate demo sets, then (c) uses a **Bayesian surrogate (TPE-style)** over the combinatorial space of (instruction × demo-set) assignments per Module, running dozens-to-hundreds of scored mini-batch trials to find the best joint configuration. This is the principled eval-budget allocator (the explore/exploit calculus that connects to [[../08_probabilistic_bayesian_layer/jaynes-foundations]]).
- **`COPRO`** — coordinate/ascent **instruction** optimization (an OPRO-style proposer used as a teleprompter); optimizes instructions only, no demo search.

```
# DSPy compile (sketch — illustrative)
class MultiHopQA(dspy.Module):
    def __init__(self):
        self.gen_query = dspy.ChainOfThought("context, question -> search_query")
        self.answer    = dspy.ChainOfThought("context, question -> answer")
    def forward(self, question):
        ctx = []
        for hop in range(2):
            q   = self.gen_query(context=ctx, question=question).search_query
            ctx += retrieve(q)
        return self.answer(context=ctx, question=question)

program  = MultiHopQA()
compiled = MIPROv2(metric=answer_exact_match).compile(
               program, trainset=dev, max_bootstrapped_demos=4)
# compiled now carries optimized instruction + demos PER module; runs free online
```

The compiled program is then **serialized to disk**. The whole pipeline is the loop: *propose prompts → run program on dev → score with metric → keep best assignment*. The optimizer never touches weights; it only edits text that lives *around* the frozen model.

## Cost / quality & when to use

**Quality (with numbers).** The DSPy paper reports that compiling pipelines for **GSM8K and the multi-hop HotPotQA** task yields **multi-point to tens-of-points** gains over expert-written few-shot prompts, and — its headline finding — that **small models compiled with DSPy can match or beat much larger models running hand-written prompts** on those pipelines (2310.03714). MIPROv2's joint instruction+demo Bayesian search is what extracts the top end; **`BootstrapFewShot` alone typically captures most of the lift cheaply**, with MIPROv2 adding the final points at much higher cost. Demonstration choice frequently dominates instruction wording for in-context performance — the bootstrapped/selected demos are often "the single largest cheap win in DSPy compiles."

**Cost.** Offline only, and it is the entire cost:
- `BootstrapFewShot`: a handful of rollouts to harvest correct traces — **cheap**.
- `MIPROv2`: instruction proposal calls + **dozens-to-hundreds of scored mini-batch trials** — **pricier**, the dominant offline expense.
**Online:** **zero extra round-trips**; the only marginal cost is the **prefill tokens** of the baked-in demos. Note the real tradeoff: *too many* demos waste the local model's (often small) effective context and can *hurt* — there is a sweet spot, and **demo order is also sensitive**.

**When it wins.** Multi-stage pipelines (RAG, multi-hop QA, agents) where per-sub-prompt hand-tuning is hopeless **and** you have a metric + small dev set. The recommended escalation ladder for a local model: **run `BootstrapFewShot` first (cheap, captures most lift); escalate to `MIPROv2`/random-search *only if* the dev score plateaus.** **When it doesn't:** single-instruction tasks (use bare [[auto-prompting]] — OPRO/APE are lighter); tasks with no reliable metric; or when the dev set is too small — DSPy **overfits small dev sets**, gains **shrink on already-strong base prompts**, and optima are **model-specific (you must recompile per local model/quant)**. A **held-out validation split is mandatory**.

## How it augments a FROZEN local LLM

The concrete extra layer is a **thin DSPy-style compiler wrapping the frozen local model**, sitting across context assembly (**L2**) and reasoning (**L3**) and feeding routing (**L7**). It **reads** the program definition (Signatures/Modules), the labeled dev set, and the metric. It **writes** a **disk-cached compiled program** — the optimized instruction + demo set *per Module* — keyed by `(model-hash, task-id)`. At serve time the controller loads the cached profile; online inference is a static-prompt run with no search. This is build-artifact caching applied to prompts (inbox cross-link: "compiled prompt profiles are cacheable artifacts").

The **optimizer ≠ runtime** decoupling applies: the **proposer LLM** inside MIPROv2 (which writes candidate instructions) **can be a bigger model used only at compile time**, while the small frozen local model is the *target runtime* that ships the result — you borrow reasoning capability for the one-time compile and pay nothing for it online. When a quant changes, a **cheap re-score** of the cached profile on a small dev sample can *detect staleness* before forcing a full recompile (open question).

Adjacent layers: DSPy's `Retrieve` Module is the natural integration point with [[../04_retrieval_augmentation/rag-foundations]] (and BootstrapFewShot's demos can themselves be *retrieved* per-query via a kNN index — a two-tier demo layer); `dspy.ReAct` integrates the agent loop ([[../10_tool_use_and_agents/agent-loops]]); and `ChainOfThought` bakes in the reasoning layer ([[../01_inference_time_reasoning/chain-tree-graph-of-thought]]). The same **double-counting** caveat from [[auto-prompting]] holds: if the metric already includes self-consistency, don't re-add it and claim both gains.

## Connections

- Sibling: [[auto-prompting]] — COPRO ≈ OPRO-as-teleprompter; MIPROv2's instruction proposer is the APE/OPRO surface, now joined with demo search.
- Sibling: [[textgrad-and-gradient-of-text]] — an alternative optimizer engine (textual backprop) that can drive the same program/metric contract; DSPy 2.5+ even exposes TextGrad-style optimizers.
- RAG integration: [[../04_retrieval_augmentation/rag-foundations]], [[../04_retrieval_augmentation/advanced-rag]] (DSPy was first demonstrated on multi-hop retrieval pipelines).
- Reasoning Modules: [[../01_inference_time_reasoning/chain-tree-graph-of-thought]], [[../01_inference_time_reasoning/decomposition-and-prompt-as-program]].
- Agent Modules: [[../10_tool_use_and_agents/agent-loops]], [[../10_tool_use_and_agents/function-calling-and-tools]].
- Bayesian eval-budget allocation (MIPROv2's TPE search): [[../08_probabilistic_bayesian_layer/jaynes-foundations]], [[../08_probabilistic_bayesian_layer/evidence-fusion]].
- Caching the compiled artifact: [[../06_decoding_and_speed/kv-cache-and-prompt-cache]] (prefix-cache the static compiled prefix), [[../04_retrieval_augmentation/semantic-and-response-caching]].
- Eval discipline: [[../18_evaluation_and_measurement/ab-testing-and-ablations]], [[../18_evaluation_and_measurement/regression-harness]].
- **§16 metaphor:** *profile-guided / ahead-of-time compilation* — Signatures = source, Modules = IR, teleprompter = optimizer pass, dev-set evals = profiling counters, compiled program = optimized binary. See [[../14_systems_software_lessons/compilers]] and [[../16_metaphors_and_analogies/inspiration-bank]].
- **§15 prior-art:** the `(model-hash, task-id)`-keyed compiled-prompt cache mirrors the **procedure-compilation cache** in [[../15_prior_art_local_repos/wizard-erasmus]] and the build-artifact reuse in [[../15_prior_art_local_repos/context-reducer-lab]].
- [guided and constrained decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [regression harness](../18_evaluation_and_measurement/regression-harness.md)
## How to measure it

**Central claim to prove:** *compiling the prompt-program lets the frozen local model match a much larger model (or its own hand-prompted baseline) at zero online round-trip cost.* The proof:
- **Dataset:** **HotPotQA** (multi-hop retrieval QA — DSPy's flagship pipeline task) and/or **GSM8K**, where the paper's gains were established.
- **Metric:** answer exact-match / F1 on a **held-out split** untouched during compilation, **plus** the offline compile cost (total scored rollouts) and online prefill-token overhead, so the gain is reported *per offline token* and *per online token*.
- **Comparison (ablation ladder):** (1) hand-written few-shot baseline; (2) `BootstrapFewShot`; (3) `MIPROv2` joint optimization — each on the *same* held-out set, with the **generalization gap** (dev − held-out) reported as the overfitting check, and a **cross-model arm** (compile for model A, evaluate on quant B) to quantify cross-model brittleness / recompile need. A claimed "small beats large" result must hold on held-out data, not the dev set. See [[../18_evaluation_and_measurement/ab-testing-and-ablations]].

## Sources

- **Khattab et al., "DSPy: Compiling Declarative Language Model Calls into Self-Improving Pipelines," arXiv:2310.03714** — Signatures/Modules/teleprompters; BootstrapFewShot self-distillation of demos; small-compiled-beats-large-hand-prompted on GSM8K and HotPotQA. *Caveat (per paper):* overfits small dev sets; gains shrink on strong base prompts; optima are model-specific (recompile per model).
- **MIPROv2 optimizer documentation — dspy.ai/api/optimizers/MIPROv2/** — joint instruction+demo Bayesian (TPE-style) optimization; instruction proposal grounded on data + program + bootstrapped demos. *Caveat:* dozens-to-hundreds of scored trials is the dominant offline cost.
- **Yang et al., OPRO, arXiv:2309.03409** and **Zhou et al., APE, arXiv:2211.01910** — the instruction-optimizer primitives that COPRO/MIPRO build on (full treatment in [[auto-prompting]]).
- **Wei et al., "Auto-CoT," arXiv:2210.03493** — diversity-clustered automatic CoT demos; the "diversity mitigates shared-mistake demos" insight underpinning bootstrapped demonstration quality. *Caveat:* auto-generated chains can contain reasoning errors; filter by final-answer correctness.
