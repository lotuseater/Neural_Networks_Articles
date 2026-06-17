# Program-Aided Reasoning and Symbolic Solver Offload

## What it is

Program-aided and solver-aided reasoning is the single most powerful move in the neurosymbolic toolkit: **stop trusting the frozen LLM to *execute* reasoning, and use it only as a *semantic parser*.** The model's job is to translate a messy natural-language problem into a formal artifact — a Python program (PAL/PoT), a set of declarative constraints (SatLM/Z3), first-order logic (Logic-LM/LINC), an answer-set program (clingo/ASP), or a probabilistic logic program (ProbLog) — and a deterministic external engine performs the actual inference. This **decouples two independent error sources.** The LLM only has to get the *translation* right; the soundness of the deduction or the exactness of the arithmetic is *guaranteed by the solver*, not hoped-for from a stochastic next-token sampler. A frozen 7B model that can describe a problem but reliably miscomputes 17 × 23 becomes, with a Python interpreter bolted on, exact at arithmetic forever. The competence migrates from the weights into the wrapper. This is why §07 is **external** verification — a different engine checks/computes — as opposed to §01's self-improvement, where the model critiques itself and is bounded by its own blind spots (the Huang result, 2310.01798).

For a frozen local LLM this matters disproportionately. Consumer-grade models (7B–34B) are far weaker at multi-step arithmetic and formal deduction than at parsing language, so the technique that converts a parsing-strength model into a deduction-strength system is exactly the lever a frozen local stack needs. The headline evidence: **LINC lets a 15.5B StarCoder+ beat GPT-4 chain-of-thought by 10% (and GPT-3.5 by 38%) on ProofWriter** by offloading deduction to a first-order logic prover (Olausson et al., EMNLP 2023, 2310.15164). A small model plus a sound solver outranks a frontier model reasoning in its head.

## How it works

The offload spectrum runs from imperative to declarative to pure logic, trading off how much of the *solution procedure* the model must invent versus merely *describe*:

**1. Imperative code — PAL / Program-of-Thoughts.** The model writes Python whose execution *is* the reasoning; a sandboxed interpreter runs it and the printed result is the answer. The model never does mental math.

```
# frozen-model emits (PAL style):
def solve():
    cafeterias_apples = 23
    used = 20
    bought = 6
    return cafeterias_apples - used + bought   # interpreter computes 9, exactly
```

PAL + Codex beat PaLM-540B CoT by **+8% on GSM8K** (Gao et al., 2211.10435); Program-of-Thoughts (Chen et al., 2211.12588) generalizes it to numeric/financial reasoning. Cost is minimal: one generation + one millisecond-scale sandboxed exec.

**2. Declarative constraints — SatLM.** Instead of writing the *procedure*, the model states the *constraints* and an SMT/SAT solver (Z3) derives the answer. This wins precisely when the model could state the problem but would botch inventing the search/solve algorithm. SatLM beats PAL by **+23% on a hard GSM subset** and sets SOTA on LSAT and BoardgameQA (Ye et al., NeurIPS 2023, 2305.09656). The solver can return an UNSAT-core that explains *which constraints conflict*, surfacing over-constraint back to the user.

**3. Pure logic — Logic-LM, LINC, ASP, Prolog/ProbLog.** The model translates premises + query into FOL / logic-programming form; Prover9, clingo, or Prolog runs sound deduction and returns a proof trace.
- **Logic-LM** (Pan et al., EMNLP Findings 2023, 2305.12295) adds a *self-refinement loop*: when the parse is unsatisfiable or malformed, the solver's **error message is fed back to the model to repair the spec**, bounded to ~3 rounds. Result: **+39.2% over standard prompting, +18.4% over CoT** on ProofWriter/FOLIO/AR-LSAT.
- **LINC** translates to FOL and **majority-votes over k parses** through Prover9 to average out translation noise (2310.15164).
- **ProbLog / ASP** handle *uncertainty* and combinatorial logic: the model supplies facts + plausibility priors + a query, and the engine computes a posterior or stable models with explicit proof traces.

A crucial empirical finding — *"Intermediate Languages Matter"* (Hofmann et al., 2025, 2502.17216) — is that **the choice of formal target language itself swings accuracy** across models and tasks; there is no universally best IR, which motivates per-domain selection or routing.

**The control flow** is the same template across all five backends:

```
parse:    formal_spec = LLM(problem, target_language)       # the weak link
solve:    result, trace = SOLVER(formal_spec)               # sound, deterministic
guard:    if SOLVER raised error and rounds < MAX:
              formal_spec = LLM(problem, error_message)      # self-refine
              goto solve
return:   answer = render(result), proof = trace            # faithful by construction
```

## Cost / quality & when to use

| Backend | Extra calls | Latency | Quality delta | Best for |
|---|---|---|---|---|
| PAL / PoT | 1 gen + 1 exec | ~ms exec | +8% GSM8K vs CoT | arithmetic, algorithmic, counting/date |
| SatLM (Z3) | 1 gen + 1 solve | ms–s | +23% over PAL (hard GSM) | constraints easy, procedure hard (scheduling/eligibility) |
| Logic-LM | 1 gen + ≤3 refine + solve | s | +39% over standard | multi-step deduction, constraint puzzles |
| LINC (k-vote) | k gens + k proves | k× | small model **beats GPT-4 CoT** | entailment / logical validity |
| ProbLog / ASP | 1 gen + 1 engine run | ms–s | grades uncertainty; lowers translation burden | reasoning under uncertainty, graded answers |

**When it wins:** any task where the answer is *computable or derivable* and the model's errors are execution errors, not comprehension errors. **When it does not:** soft natural-language judgement (tone, summarization quality, open-ended writing) has no formal artifact to compute over — the solver layer adds latency and nothing else. The **dominant honest limit across every technique is translation/formalization error**: once the NL→formal step is wrong, the solver *faithfully proves the wrong theorem*. A perfect Z3 will confidently return the wrong model for a wrong constraint set. This is the metaphor's whole point — guard the parser, not the optimizer. Logic-LM's own error analysis names translation (ambiguous scope, predicate grounding, symbol mapping) as the primary remaining failure mode that solver error messages alone cannot fully fix. Mitigations: round-trip back-translation (does the formal spec re-render to the original problem?), k-parse voting (LINC), and a second model as analytic critic on the *formalization* — but none fully solves it, so confidence from this layer is high *given a correct parse* and unknown otherwise.

A second cost caveat for local hardware: LINC-style k-sample voting multiplies generation cost by k (often 10×). On a single consumer GPU this can exceed the cost of simply routing the query to a larger model — so the wrapper must be **gated** (route only formal-shaped queries into it; see [model-routing](../11_routing_cascades_ensembles/model-routing.md)).

## How it augments a FROZEN local LLM

This is a pure **L4 (verification/symbolic)** layer that reads the model's draft and writes back an executed/proven result, sitting directly above **L3 reasoning** (§01) and feeding calibrated outcomes up to **L5 belief** (§08). Concretely, the extra layer is a **compute-offload interceptor**: it detects arithmetic / counting / date / constraint / logic subgoals in the frozen model's output, prompts the model to emit the appropriate formal artifact, runs it in a local solver, and splices the executed result back. The model's weights never change; the interpreter and Z3 are the new "skills."

The solver backends are all **local-hardware-friendly**: a Python sandbox (PAL), Z3/SMT (SatLM — ms–s on puzzle sizes), Prover9 (LINC), clingo (ASP), and ProbLog/clingo (probabilistic). Footprints are tens of MB; none needs a GPU. This makes the offload **strictly additive** to a local serving stack — it's CPU-side compute the GPU-bound model pages out to, exactly the OS-paging-of-compute pattern (see [operating-systems](../14_systems_software_lessons/operating-systems.md): the solver is external memory/compute the model offloads to, like a syscall).

**Adjacent-layer interactions.** Downward, the formal artifact is itself best produced with **grammar-constrained decoding** so the spec is syntactically valid by construction (see [type-checking-as-verification](type-checking-as-verification.md) and [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md)). Upward, a **ProbLog posterior** or a **k-vote agreement fraction** is a calibrated confidence the orchestrator's belief layer fuses (see [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)). Sideways, LINC's k-parse voting is the verification analogue of [self-consistency](../01_inference_time_reasoning/self-consistency-and-ensembles.md). And the whole pattern realizes the **Cognos dual-role** (proposer LLM + separate analytic checker): here the checker *is the solver*. The project already ships the symbolic backend — `mcp__wizard__prolog_create_kb`, `prolog_add_facts`, `prolog_query` — so the "analytic verifier" is not greenfield (see [cognos](../15_prior_art_local_repos/cognos.md)).

## How to measure it

Prove the central claim — *the solver makes a small frozen model deduce above its weight* — with the exact benchmarks the source papers use:
- **PAL/PoT:** GSM8K and SVAMP accuracy, frozen-model CoT vs PAL on the *same* model. The claim holds if PAL ≥ CoT + several points with no weight change.
- **Logic-LM / LINC:** ProofWriter, FOLIO, AR-LSAT accuracy; the decisive ablation is *small open model + prover* vs *the same model with CoT only* — replicating "15.5B + FOL beats GPT-4 CoT."
- **SatLM:** the hard-GSM subset + LSAT, SatLM vs PAL on one model (target +20-ish points).
- **Translation-error isolation (the honest metric):** measure *parse accuracy* separately from *solve accuracy* by hand-checking a sample of formal specs; report the gap, because that gap is the entire remaining error budget.

See [benchmarks-and-tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md) for dataset hygiene (contamination/saturation) and [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) for the paired-A/B and per-layer-ablation method that isolates the solver's contribution.

## Connections

- Sibling L4 docs: [self-verification](self-verification.md) (solver-free checking: CoVe, PRM, Self-Debug, CodeT), [type-checking-as-verification](type-checking-as-verification.md) (grammar-constrained decoding produces the formal spec; semantic checks guard the artifact), [argumentation-and-defeasible](argumentation-and-defeasible.md) (defeasible logic as a non-monotonic solver backend).
- L3 reasoning it sits above: [decomposition-and-prompt-as-program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) (PAL also lives here as a decomposition strategy), [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md) (LINC k-vote is sampling-ensembling for parses).
- L5 belief it feeds: [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md), [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) (ProbLog posteriors as a calibrated gate).
- Decoding support: [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) (emit valid specs by construction).
- Routing: [model-routing](../11_routing_cascades_ensembles/model-routing.md), [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) (gate the solver tax; escalate on UNSAT/low-confidence).
- Tools as offload: [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md), [agentic-rag-and-environments](../10_tool_use_and_agents/agentic-rag-and-environments.md) (sandboxing the interpreter).
- §16 metaphor: [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — *proposer vs prosecutor*: the model proposes, the solver cross-examines, only solver-survivable claims pass (von Neumann/Morgenstern verification-as-adversarial-game). Also the "flaky compiler front-end" framing in [type-checking-as-verification](type-checking-as-verification.md).
- §15 prior-art that realizes it: [cognos](../15_prior_art_local_repos/cognos.md) (dual-role proposer/checker + ProbLog bridge), [what-is-already-built-vs-missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md).
- §14 systems mapping: [operating-systems](../14_systems_software_lessons/operating-systems.md) (solver = external compute the model pages out to), [compilers](../14_systems_software_lessons/compilers.md) (parse→IR→sound backend).
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [jaynes foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md)
## Sources

- Gao et al., **PAL: Program-aided Language Models**, arXiv:2211.10435 (ICML 2023). +8% GSM8K over PaLM-540B CoT.
- Chen et al., **Program of Thoughts Prompting**, arXiv:2211.12588 (TMLR 2023).
- Ye et al., **SatLM: Satisfiability-Aided Language Models via Declarative Prompting**, arXiv:2305.09656 (NeurIPS 2023). +23% over PAL on hard GSM; SOTA LSAT/BoardgameQA.
- Pan et al., **Logic-LM: Empowering LLMs with Symbolic Solvers for Faithful Logical Reasoning**, arXiv:2305.12295 (EMNLP Findings 2023). +39.2% over standard, +18.4% over CoT. *Caveat: paper's own error analysis names NL→formal translation as the primary remaining failure mode.* Code: github.com/teacherpeterpan/Logic-LLM.
- Olausson et al., **LINC: A Neurosymbolic Approach Combining LMs with First-Order Logic Provers**, arXiv:2310.15164 (EMNLP 2023). 15.5B model beats GPT-4 CoT by 10% on ProofWriter. *Caveat: brittle to mis-parses; relies on k-sample voting that multiplies cost.* Code: github.com/benlipkin/linc.
- Hofmann et al., **Intermediate Languages Matter: Formal Languages and LLMs affect Neurosymbolic Reasoning**, arXiv:2502.17216 (2025). The formal-language choice itself swings accuracy.
- ASP case study: **LLM + Answer Set Programming for logic puzzles**, arXiv:2307.07699 (2023).
- **ProbLog** (probabilistic logic programming), KU Leuven, dtai.cs.kuleuven.be/problog/. *Caveat: LLM-supplied probability priors are weakly calibrated; posteriors only as good as the extracted priors.*
- Huang et al., **Large Language Models Cannot Self-Correct Reasoning Yet**, arXiv:2310.01798 (ICLR 2024) — the boundary that motivates *external* (solver) verification over self-checking.
- Repo backend: `mcp__wizard__prolog_create_kb` / `prolog_add_facts` / `prolog_query` (Wizard MCP) — a ready-made local symbolic verification engine; see `C:\Users\Oleh\Documents\GitHub\Cognos` for the dual-role ProbLog bridge.
