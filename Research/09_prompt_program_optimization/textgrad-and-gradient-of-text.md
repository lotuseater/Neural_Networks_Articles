# TextGrad: The Gradient of Text

## What it is

**TextGrad** (Yuksekgonul et al., *Nature* 2024; arXiv:2406.07496) is **automatic "differentiation" via text**: it builds a computation graph in which the *variables are pieces of text* (prompts, intermediate solutions, code, even molecule descriptions) connected by **LLM calls as the operations**, and then **backpropagates natural-language "feedback" as a gradient** to edit the upstream text variables toward a downstream objective. It deliberately mirrors the **PyTorch autograd API** — you mark a text variable as requiring "gradients," run a forward pass, compute a textual "loss," call `.backward()`, and an optimizer step rewrites the variable. The point for a *frozen* local model is that TextGrad is the **most general optimizer in the prompt-program family**: where [[auto-prompting]] (APE/OPRO) optimizes a single instruction and [[dspy-and-compile]] optimizes instructions+demos in a program, TextGrad can optimize *any* text variable *anywhere* in a compound system — including the **intermediate solution to a specific problem** — as long as a downstream critique can be expressed in language. No weights move; the only thing being "trained" is text that wraps the model.

The reframing is "**prompts as differentiable programs**": the chain rule still applies, but each "partial derivative" is a *language critique* of how one text influenced the next, and the optimizer step is a *language-driven edit*. It generalizes ProTeGi's single-step textual gradient ([[auto-prompting]]) into a full backward pass over an arbitrary graph.

## How it works

TextGrad instantiates four autograd primitives in *text space*:

**1. Variables.** Each node is a string with an optional `requires_grad` flag and a `role` description (e.g. "system prompt to be improved," "candidate solution"). The role tells the gradient operator *what this text is for*, which conditions the critique.

**2. Forward pass.** LLM calls compose the variables into outputs: `solution = Solver(prompt, question)`; `loss_text = LossFn(solution, target_or_rubric)`. The "loss" is itself a *textual* object — a natural-language evaluation ("the answer is wrong because step 3 divides instead of multiplies"), optionally grounded by a metric or a reference.

**3. Backward pass (the textual gradient).** `.backward()` walks the graph in reverse. At each edge, a **gradient operator** — an LLM prompted in a fixed template — produces *feedback*: "to reduce this loss, the upstream variable should change in *this* direction." Formally TextGrad treats the feedback `∂loss/∂v` as the natural-language answer to "how should `v` change to improve the downstream objective?", and **chains** these critiques through intermediate nodes (the textual analogue of multiplying Jacobians) so that a loss at the output can flow back to a prompt several steps upstream.

**4. Optimizer step (TGD — "Textual Gradient Descent").** An optimizer LLM takes the variable *and* its accumulated textual gradient and **emits a revised variable** — the new prompt/solution that incorporates the feedback. Iterate for several "epochs," optionally with **momentum** (carry a summary of past feedback) and **mini-batches** (average gradients over several examples to denoise the signal).

```
# TextGrad (sketch — illustrative, not runnable system code)
prompt = Variable("You are a solver. Solve the problem.",
                  role="system prompt", requires_grad=True)
optimizer = TGD(parameters=[prompt])
for epoch in range(E):
    for batch in dev_batches:
        losses = []
        for q, target in batch:
            sol  = Solver(prompt, q)                    # forward (LLM op)
            loss = LossFn(sol, target)                  # textual loss (LLM op)
            losses.append(loss)
        backward(losses)                                # textual gradients flow to `prompt`
        optimizer.step()                                # LLM rewrites `prompt`
        optimizer.zero_grad()
    if validate(prompt, held_out) < best: revert()      # validation guard (REQUIRED)
```

Two **use modes** with very different cost profiles:
- **Optimize-then-freeze (offline)**: use TextGrad to refine a *prompt/instruction* against a dev metric, then ship the frozen prompt — online cost is zero, same as APE/OPRO/DSPy.
- **Test-time refinement (online)**: use TextGrad to iteratively improve *the answer to the current query* (the variable is the solution itself). This is powerful but adds **several LLM round-trips of latency per query** — forward + backward + step, repeated.

## Cost / quality & when to use

**Quality.** TextGrad reports **strong, general gains across diverse domains** — question answering, coding (e.g. improving LeetCode-Hard solutions), scientific problem-solving (GPQA), prompt optimization, and even molecule/treatment-plan design — and the work was published in *Nature*, signaling cross-domain generality rather than a single-benchmark trick (2406.07496). Its distinguishing strength is **flexibility**: it is the only member of this family that optimizes *intermediate* text and *non-prompt* artifacts, so it reaches problems APE/OPRO/DSPy cannot express.

**Honest caveats (mandatory).** TextGrad's "gradients" are **noisy and non-stationary** — they are LLM opinions, not exact derivatives, so optimization can **oscillate or even regress** without a **validation guard** (the `if validate(...) < best: revert()` step is not optional). The signal quality **hinges entirely on the critic model's capability**: a weak local model gives weak/misleading gradients. And it is the **heaviest per-step** of the prompt-opt family — *every* backward pass is **extra LLM calls** (one or more per edge), multiplied by epochs and batch size. There is no closed-form step size; the "learning rate" is implicit in how aggressively the optimizer-LLM rewrites, which is itself unstable.

**Cost.** Per optimization step ≈ `forward LLM calls + backward (gradient) LLM calls + 1 optimizer call`, over multiple epochs — concretely several× the calls of OPRO per step. **Offline (optimize-then-freeze): zero online cost.** **Online (test-time refinement): several extra round-trips per query** — often *prohibitive on consumer hardware* where latency matters.

**When it wins.** (a) You need to optimize something *other than a single instruction* — an intermediate solution, a code artifact, a per-stage prompt in a compound pipeline; (b) a **stronger critic model is available** to produce good gradients during an **offline** compile; (c) the task value justifies the heaviest offline budget in the family. **When it doesn't:** latency-sensitive online serving on a small local model (avoid the test-time-per-query variant); tasks where a single instruction suffices (use the lighter OPRO/APE); or when only a weak critic is available — the gradients will be too noisy to converge.

## How it augments a FROZEN local LLM

The recommended pattern is **TextGrad as the *offline* optimizer engine** sitting across **L2/L3** and feeding the same disk-cached prompt-profile compiler as [[dspy-and-compile]]. It **reads** the program's per-stage text variables, a dev set, and a (textual or metric) loss; it **writes** the **refined, frozen** per-stage instructions to the `(model-hash, task-id)`-keyed profile cache. Online inference then runs the frozen result with **no extra latency** — you have converted TextGrad's expensive backward passes into a one-time compile cost.

The **optimizer ≠ runtime** decoupling is *especially* important here because gradient quality depends on the critic: **let a bigger model play the critic** (produce the textual gradients) during the offline compile, while the **small frozen local model is the runtime** that ships the optimized prompt. This is the inbox's central recommendation — *use TextGrad offline with a stronger critic, freeze the result, and avoid the test-time-per-query variant on consumer hardware*.

Adjacent layers and a key boundary ruling: TextGrad's *test-time* variant overlaps with **§01 self-improvement** ([[../01_inference_time_reasoning/self-improvement-loops]]) and inherits its hazard — **Huang et al. (arXiv:2310.01798) show that *unaided* self-correction can *worsen* reasoning**. TextGrad partially escapes this critique precisely because its "gradient" is grounded by a **downstream loss / external metric** rather than a bare self-judgment — but only when that loss is real (a metric, a test suite, a stronger critic), *not* when the same model grades itself with no external signal. Treat TextGrad's external-loss grounding as the dividing line: with a genuine downstream signal it is **§07-style external verification** ([[../07_neurosymbolic_and_verification/self-verification]]); without one it collapses back into the Huang failure mode. The validation guard is what enforces this in practice.

## Connections

- Sibling: [[auto-prompting]] — TextGrad's backward pass *generalizes* ProTeGi's minibatch textual "gradient" into a full multi-step graph; OPRO/APE are the lighter single-instruction alternatives.
- Sibling: [[dspy-and-compile]] — TextGrad can serve as a teleprompter-style optimizer engine for a DSPy-style program; both write to the same cached prompt profile.
- Self-improvement boundary + Huang caveat: [[../01_inference_time_reasoning/self-improvement-loops]] (the test-time variant is iterative refinement; grounding by an external loss is what keeps it on the right side of Huang).
- External verification (what a *grounded* textual loss really is): [[../07_neurosymbolic_and_verification/self-verification]], [[../07_neurosymbolic_and_verification/program-aided-and-solvers]] (a code/test loss is the strongest gradient).
- Reasoning it can refine: [[../01_inference_time_reasoning/chain-tree-graph-of-thought]], [[../01_inference_time_reasoning/decomposition-and-prompt-as-program]].
- Cost/latency of the online variant: [[../11_routing_cascades_ensembles/cascades-and-frugality]] (only escalate to test-time refinement on low-confidence queries), [[../06_decoding_and_speed/kv-cache-and-prompt-cache]].
- **§16 metaphor:** *textual gradients as numerical-gradient surrogates* — the LLM critique is the finite-difference signal; the validation guard / revert is the line-search step-size controller; backprop-through-text is the chain rule in language. See [[../16_metaphors_and_analogies/physics-and-games]] and [[../16_metaphors_and_analogies/inspiration-bank]]. The compile-time/run-time split maps to [[../14_systems_software_lessons/compilers]].
- **§15 prior-art:** the offline-optimize-then-freeze pattern parallels the **dual-role generate/critique** loop in [[../15_prior_art_local_repos/cognos]] and [[../15_prior_art_local_repos/wizard-erasmus]] (one role proposes, another critiques — TextGrad's Solver/LossFn split made differentiable).

## How to measure it

**Central claim to prove:** *backprop-through-text refines a prompt (offline) or a solution (test-time) to beat the un-optimized baseline — and the textual gradient is a real signal, not noise.* The proof:
- **Dataset:** **GPQA** (graduate-level science QA, a TextGrad headline result) and/or a **LeetCode-Hard / HumanEval** coding split (where the loss is an *objective test-suite pass rate* — the cleanest gradient).
- **Metric:** accuracy / test-pass-rate on a **held-out split**, plus a **convergence/oscillation trace** (dev score per epoch — to demonstrate the gradients descend rather than oscillate) and the **total LLM-call budget** (forward + backward + step) so the gain is reported *per LLM call*.
- **Comparison (ablations):** (1) baseline prompt/solution; (2) TextGrad offline-frozen prompt; (3) TextGrad test-time refinement — *with* and *without* the **validation-guard revert** (to show the guard is load-bearing against regression), and *with a strong critic vs the local model as its own critic* (to quantify the critic-capability dependence and the **Huang self-correction** failure when ungrounded). A win requires the held-out lift to survive *and* the convergence trace to be monotone-ish under the guard. See [[../18_evaluation_and_measurement/ab-testing-and-ablations]] and [[../18_evaluation_and_measurement/regression-harness]].

## Sources

- **Yuksekgonul, Bianchi, Boen, Liu, Huang, Guestrin, Zou, "TextGrad: Automatic 'Differentiation' via Text," *Nature* (2024); arXiv:2406.07496** — text-variable computation graph; natural-language feedback as gradient; PyTorch-style API; gains across QA, coding, GPQA, problem-solving, molecule design. *Caveats (per paper):* textual gradients are noisy/non-stationary and can oscillate/regress without a validation guard; each backward pass is extra LLM calls (heaviest per-step in the family); gradient quality hinges on critic-model capability.
- **Pryzant et al., "ProTeGi," arXiv:2305.03495** — the single-step textual-gradient + beam/bandit precursor that TextGrad generalizes (full treatment in [[auto-prompting]]).
- **Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet," arXiv:2310.01798** — *unaided* self-correction worsens reasoning; bounds the test-time-refinement variant and motivates grounding the textual loss in an external metric/critic. (Caveat carried wherever TextGrad's online self-refinement is proposed.)
- **Khattab et al., DSPy, arXiv:2310.03714** — the program/optimizer/metric contract TextGrad can plug into as an alternative optimizer engine (see [[dspy-and-compile]]).
