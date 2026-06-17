# Self-Verification: CoVe, Process Reward Models, and Verifier-Reranking

## What it is

Self-verification is the family of **solver-free** external checks: instead of offloading to Z3 or a Python interpreter ([program-aided-and-solvers](program-aided-and-solvers.md)), you check the frozen model's output with *another inference pass* — sometimes the same model in a fresh, unbiased context, sometimes a separately-trained verifier, sometimes the execution environment itself. The unifying insight, drawn from the OpenAI "verifiers" line of work, is that **verifying a candidate answer is easier than generating it**, and a system that *generates many and verifies/selects* beats one that generates once. For a frozen local LLM this is decisive: you cannot make the weights smarter, but you *can* spend extra inference-time compute on checking, and a good verifier converts that compute into accuracy. Three sub-families matter: (1) **Chain-of-Verification (CoVe)** for factual generation; (2) **process- vs outcome-reward verifiers and verifier-reranking** for selecting among sampled reasoning chains; (3) **execution-feedback loops (Self-Debug, CodeT)** and **per-step deductive checking (Natural Program)** for code and long deductions.

The governing caveat — and the reason this is §07 (external verification) and not §01 (self-improvement) — is the **Huang result (2310.01798): *unaided* self-correction WORSENS reasoning.** When a model is asked to "review and fix" its own logic with no external signal, it often *degrades* a correct answer to a wrong one, because the critique is drawn from the same distribution that produced the error. Self-verification only reliably *adds* value when the check has an **independent source of truth or independence of context**: a verification question answered without seeing the draft (CoVe), an execution result (Self-Debug), a separately-trained reward model (PRM), or a per-step entailment check against minimal premises (Natural Program). "Just loop the model on itself" is precisely the move that does not work.

## How it works

**Chain-of-Verification (CoVe)** (Dhuliawala et al., ACL Findings 2024, 2309.11495). The mechanism is four staged passes designed to break the model's bias toward defending its own draft:

```
1. draft         := LLM(question)                       # baseline, may hallucinate
2. plan_checks   := LLM("what facts in <draft> need verifying?")  -> Q1..Qk
3. answer_checks := for each Qi: LLM(Qi)  # CRITICAL: fresh context, does NOT see draft
4. revise        := LLM(question, draft, {Qi: Ai})      # reconcile, drop contradicted claims
```

The load-bearing trick is **step 3's independence**: answering each verification question in an isolated context stops the model from rationalizing the draft, so genuine inconsistencies surface. CoVe-Llama beat InstructGPT, ChatGPT, and PerplexityAI on long-form factual generation and cut hallucinations on Wikidata-list and MultiSpanQA tasks. **Honest limit:** independent re-checking only helps if the model *knows* the fact; it fixes self-consistency errors, not pure knowledge gaps — so the verification step should be **backed by retrieval** when the gap is knowledge, not reasoning (see [advanced-rag](../04_retrieval_augmentation/advanced-rag.md)).

**Process reward models (PRM) > outcome reward models (ORM), and verifier-reranking.** When you sample N reasoning chains, you need to *select* the best. An **ORM** scores only the final answer; a **PRM** scores *each intermediate step*, catching a chain that reaches the right answer by a wrong path or that goes wrong midway. Lightman et al.'s *"Let's Verify Step by Step"* (2305.20050, the PRM800K work) showed **process supervision substantially outperforms outcome supervision** on MATH — a PRM-reranked solver solved 78% of a representative MATH subset, beating ORM-reranking and majority vote. Earlier, Cobbe et al. (2110.14168) showed a trained **verifier reranking GSM8K samples beat fine-tuning** the generator: at large sample counts, verification scaled better than making the model itself better. The pattern:

```
candidates := [LLM(problem) for _ in range(N)]          # diverse sampled chains
scores     := [PRM(c) for c in candidates]              # per-step reward, aggregated (min/product/mean)
answer     := candidates[argmax(scores)]                # verifier-reranked, not majority-voted
```

PRM-reranking *combines well* with self-consistency: take the majority among the top-k verifier-scored chains (verifier-weighted voting). **Boundary note:** training a PRM touches weights — but it trains a *small auxiliary* model around a frozen generator, not the generator itself, so it stays within "no base-weight retraining." A purely inference-time approximation is to use the **frozen model as its own step-scorer** (asking it to rate each step's validity), trading some reliability for zero training.

**Execution-feedback loops.** For code, the verifier is the runtime:
- **Self-Debug** (Chen et al., ICLR 2024, 2304.05128): generate code → execute → read the traceback/result → "rubber-duck" explain it → patch; no human feedback, no training. **+up to 12% on TransCoder/MBPP**, SOTA on Spider text-to-SQL. *Limit: silent-wrong code that runs but is semantically wrong isn't caught without tests; loops can stall on hard bugs.* Bound iterations to ≤3.
- **CodeT** (Chen et al., ICLR 2023, 2207.10397): the model generates *both* candidate solutions and candidate tests, runs all solutions × tests, and picks the **RANSAC-style consensus** set of solutions that agree on the same tests. **+18.8% pass@1 on HumanEval.** *Limit: if the model's tests are systematically wrong, consensus locks onto a wrong solution; needs solution diversity.* The consensus fraction *is* a confidence score.

**Per-step deductive checking — Natural Program** (Ling et al., NeurIPS 2023, 2306.03872). Force the reasoning to be written so each step lists the **minimal set of premises** it uses; then a separate pass verifies each step *in isolation* against only those premises, rejecting any chain with an invalid step. This is solver-free, so it works on pure-NL reasoning where no formalization exists, and it *localizes* errors. **Limit:** the verifier is the same frozen model, so it shares blind spots, and it checks *logical step-validity, not the factual truth of premises* — pair it with retrieval/solvers for those.

## Cost / quality & when to use

| Technique | Extra passes | Quality delta | Independence source | Best for |
|---|---|---|---|---|
| CoVe | ~3–4 sequential | beat ChatGPT/PerplexityAI on long-form | fresh-context re-answering | factual / list / long-form |
| PRM-rerank | N samples + scoring | 78% MATH (vs ORM/majority) | per-step reward model | selecting among sampled chains |
| Verifier-rerank (ORM) | N samples + scoring | beat fine-tuning at high N | trained outcome verifier | math word problems |
| Self-Debug | ≤3 (gen+exec) | +up to 12% MBPP; SOTA Spider | execution traceback | code, text-to-SQL |
| CodeT | K sol × M tests execs | +18.8% pass@1 HumanEval | dual-execution agreement | code selection w/o tests |
| Natural Program | +1 per step | filters invalid chains | minimal-premise isolation | long NL deductions |

**When it wins:** generation is unreliable but a *cheap independent check exists* — execution, retrieval-backed re-answering, a reward model, or premise-isolation. The accuracy-per-extra-token is high precisely because verification is easier than generation. **When it does not:** (a) when there is no independent signal and you fall back to unaided self-critique — the Huang failure mode; (b) when the cost of N samples + scoring exceeds the cost of simply routing to a stronger model (CoVe's 3–4 passes and CodeT's K×M executions add up); (c) pure knowledge gaps, which verification cannot manufacture — only retrieval can. Verification answers in CoVe and step-checks in Natural Program **parallelize**, cutting wall-clock latency even when total token cost rises.

## How it augments a FROZEN local LLM

This is an **L4 (verification)** layer that reads the frozen model's draft (or N sampled drafts) and writes back either a *revised* answer (CoVe, Self-Debug) or a *selected* answer + a *confidence score* (PRM-rerank, CodeT consensus). The model's weights are untouched; the new machinery is (i) a small **verifier/reranker** (a frozen-model scorer, or an optional tiny PRM as a flagged boundary case), (ii) a **sandboxed executor** for code, and (iii) an **orchestration controller** that runs the staged passes and applies the decision rule. It sits above **L3 reasoning** (§01 produces the candidates) and feeds the resulting confidence up to **L5 belief** (§08), where the verifier score, the CodeT consensus fraction, or the CoVe contradiction count become calibratable evidence.

**Adjacent-layer interactions.** Upward: a verifier score is a confidence signal the belief layer fuses and that drives **abstain/escalate** (see [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)) — a low verifier score routes the query to a bigger model rather than emitting a guess. Sideways: PRM-reranking is the *trained-verifier* complement to [self-consistency](../01_inference_time_reasoning/self-consistency-and-ensembles.md)'s majority-vote (combine them: verifier-weighted voting), and CoVe is a structured, debiased instance of the self-refinement family in [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) (which carries the Huang caveat in full). Downward: CoVe's verification questions should hit [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) for knowledge gaps, and code execution uses the same sandbox as [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md). The whole pattern is the **Cognos dual-role** (a proposer pass and a separate critique pass) realized without a solver — the project's `mcp__wizard__confidence_check` / `bayesian_confidence` give a ready home for the verifier score (see [cognos](../15_prior_art_local_repos/cognos.md)).

## How to measure it

Prove the central claim — *external verification turns extra inference compute into accuracy* — with the source benchmarks:
- **CoVe:** long-form factual precision/recall on Wikidata-list and MultiSpanQA; the ablation that matters is *step-3-independent* vs *step-3-sees-draft* — independence should be what produces the gain.
- **PRM vs ORM:** MATH accuracy under best-of-N, PRM-rerank vs ORM-rerank vs majority vote (replicate "process > outcome"). Plot accuracy vs N to show verification scaling beats generator scaling (the Cobbe result).
- **Self-Debug / CodeT:** HumanEval/MBPP pass@1 and Spider execution accuracy, with vs without the loop; report the iteration cap's effect.
- **The Huang guard (mandatory negative control):** run *unaided* self-correction on a reasoning set (GSM8K/MATH) and confirm it does **not** beat — and may underperform — the no-correction baseline, demonstrating *why* an independent signal is required.

See [calibration-and-selective-eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md) for turning verifier scores into risk-coverage curves, and [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) for paired A/B method.

## Connections

- Sibling L4 docs: [program-aided-and-solvers](program-aided-and-solvers.md) (the *solver* alternative to solver-free checking — use a solver when a formal artifact exists, self-verify when it doesn't), [type-checking-as-verification](type-checking-as-verification.md) (form/type checks are the cheapest verification tier), [argumentation-and-defeasible](argumentation-and-defeasible.md) (CoVe contradictions feed defeaters and belief revision).
- L3 reasoning it checks: [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) (**the Huang caveat lives here** — CoVe/Self-Debug are the *externally-grounded* versions that escape it), [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md) (verifier-weighted voting), [test-time-compute-scaling](../01_inference_time_reasoning/test-time-compute-scaling.md) (verification is how Snell-style test-time compute converts to accuracy).
- L5 belief it feeds: [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md).
- Knowledge backing: [rag-foundations](../04_retrieval_augmentation/rag-foundations.md), [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) (back CoVe's verification questions with retrieval).
- Execution sandbox: [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md), [agentic-rag-and-environments](../10_tool_use_and_agents/agentic-rag-and-environments.md).
- Routing: [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) (escalate on low verifier score).
- §16 metaphor: [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — verification-as-adversarial-game (von Neumann/Morgenstern); the verifier is the prosecutor cross-examining the proposer.
- §15 prior-art: [cognos](../15_prior_art_local_repos/cognos.md) (dual-role generate/critique, FusionVerdict), [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) (`confidence_check`, Brier self-calibration).
- §14 systems mapping: [compilers](../14_systems_software_lessons/compilers.md) (a verification *pass* over the reasoning IR).
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [sae and feature steering](../03_activation_representation_engineering/sae-and-feature-steering.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [contrastive decoding](../06_decoding_and_speed/contrastive-decoding.md)
- [agent loops](../10_tool_use_and_agents/agent-loops.md)
- [guardrails and safety filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md)
- [mixture of agents](../11_routing_cascades_ensembles/mixture-of-agents.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [operating systems](../14_systems_software_lessons/operating-systems.md)
- [jaynes robot inference engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
- [benchmarks and tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md)
## Sources

- Dhuliawala et al., **Chain-of-Verification Reduces Hallucination in Large Language Models**, arXiv:2309.11495 (ACL Findings 2024). CoVe-Llama beats ChatGPT/PerplexityAI on long-form. *Caveat: helps self-consistency errors, not pure knowledge gaps — pair with retrieval.*
- Lightman et al., **Let's Verify Step by Step**, arXiv:2305.20050 (ICLR 2024; PRM800K). Process supervision > outcome supervision on MATH (~78% subset). *Boundary: trains a small auxiliary PRM, not the generator.*
- Cobbe et al., **Training Verifiers to Solve Math Word Problems** (GSM8K), arXiv:2110.14168 (2021). Verifier-reranking beats fine-tuning at high sample counts.
- Chen et al., **Teaching Large Language Models to Self-Debug**, arXiv:2304.05128 (ICLR 2024). +up to 12% MBPP/TransCoder; SOTA Spider. *Caveat: silent-wrong-but-runs code uncaught without tests.*
- Chen et al., **CodeT: Code Generation with Generated Tests**, arXiv:2207.10397 (ICLR 2023). +18.8% pass@1 HumanEval. *Caveat: systematically-wrong tests can lock consensus onto a wrong solution.*
- Ling et al., **Deductive Verification of Chain-of-Thought Reasoning** (Natural Program), arXiv:2306.03872 (NeurIPS 2023). *Caveat: same-model verifier shares blind spots; checks step-validity not premise truth.*
- Huang et al., **Large Language Models Cannot Self-Correct Reasoning Yet**, arXiv:2310.01798 (ICLR 2024) — *unaided* self-correction worsens reasoning; the boundary that mandates an independent verification signal.
- Repo: `mcp__wizard__confidence_check`, `mcp__wizard__bayesian_confidence`, `mcp__wizard__calibration_stats` (Wizard MCP) — a place to store/calibrate verifier scores; Cognos dual-role at `C:\Users\Oleh\Documents\GitHub\Cognos`.
