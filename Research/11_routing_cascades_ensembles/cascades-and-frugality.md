# Cascades & Frugality: Cheap-First, Escalate-on-Low-Confidence

## What it is

A **cascade** runs the *cheapest* model first, scores its answer, and **escalates to a larger model only when the score falls below a tuned threshold**. Where a router ([[model-routing]]) predicts the tier up front from the query, a cascade is *reactive*: it lets the cheap model actually try, then judges the result. The canonical work is **FrugalGPT** (Chen, Zaharia & Zou, arXiv:2305.05176), which reports up to **98% cost reduction while *matching or exceeding* GPT-4 accuracy on some datasets** (notably HEADLINES) by querying a sequence of progressively stronger/costlier LLM APIs and stopping at the first answer a learned scorer trusts. The frugality is real but **dataset-specific and entirely contingent on a well-calibrated answer-scorer**. For a frozen local model, the cascade is the natural shape of "spend more effort only when needed": the model's own short answer is tier-1; a higher-effort pass (chain-of-thought, self-consistency) or a remote API is tier-2; the gate between them is a confidence estimate. This is the most direct realization of the thesis that you can make a frozen model *behave* smarter by deciding, per query, how hard to think — without ever touching its weights.

## How it works

A cascade is a sorted list of "experts" `E₁ … Eₙ` (cheap→expensive) plus a **scorer** `g(query, answer) → [0,1]` and per-tier **thresholds** `τ₁ … τₙ₋₁`:

```
# Cascade execution, schematic — NOT runnable system code
def cascade(query):
    for i, E in enumerate(experts):          # cheapest first
        answer = E(query)
        if i == last or g(query, answer) >= τ[i]:
            return answer                     # trust it; stop
    # falls through to the most expensive expert as last resort
```

**The scorer is the entire game.** FrugalGPT trains a lightweight scorer (a small regression/DistilBERT-style model) on `(query, candidate-answer) → P(answer is correct)`, using a few hundred labelled examples per task. The cascade stops at the first tier whose answer the scorer trusts above `τ`. Two design knobs:

1. **The scoring signal.** Options span the same spectrum as routing's difficulty gate, but evaluated on the *answer*, not the query: a trained scorer over `(q, a)` (FrugalGPT's choice, strongest); **self-consistency agreement** (sample k cheap answers, escalate if they disagree — naturally measures the cheap model's own uncertainty, see [[mixture-of-agents]]); **logprob/perplexity** of the cheap answer (free); a **verifier** pass ([[../07_neurosymbolic_and_verification/self-verification]]). Because the cascade has the *answer* in hand, it can use answer-level checks (does the code run? does the SAT solver accept it?) a pre-generation router cannot.

2. **Threshold tuning.** `τ` is fit to a cost/quality target on held-out data. This is an explicit optimization: FrugalGPT searches the joint `(which experts, what order, what thresholds)` configuration to maximize accuracy under a budget, or minimize cost at a quality floor. The thresholds are the dials a load-aware scheduler raises to save money (escalate less) or lowers to buy quality (escalate more) — the governor/thermostat analogy.

**The confidence-gated effort ladder (single-model cascade).** For a local model with no bigger sibling offline, "escalate" means *more compute from the same frozen model*. The literature's "Draft-then-Refine" / dynamic-routing survey (arXiv:2603.04445) frames a unified **effort scheduler**: `tier-0 greedy → tier-1 CoT → tier-2 adaptive self-consistency → tier-3 remote escalate`, each gate a calibrated confidence threshold. Tier-0 answers the easy heavy tail for free; only genuinely hard queries climb the ladder. This is the cascade idea collapsed *inside one model* — the OS scheduler allocating bigger time-slices to higher-priority (harder) work ([[../14_systems_software_lessons/operating-systems]]).

**Relation to speculative cascades.** A subtlety worth flagging: classic cascades are **serial at the response level** (run cheap, *then* maybe big), so worst-case latency = sum of all tiers. **Speculative cascades** (Narasimhan et al., arXiv:2405.19261; Google Research blog) merge the cascade with speculative decoding ([[../06_decoding_and_speed/speculative-and-parallel-decoding]]): the small model drafts, but a flexible **per-token deferral rule** — not rigid verification — decides token-by-token whether to keep the cheap draft or defer to the big model. This removes the serial bottleneck *and* relaxes speculative decoding's requirement that the draft exactly match the target, yielding a better cost-quality frontier than either pure cascade or pure speculative decoding on Gemma/T5 across summarization, translation, reasoning, coding, and QA. It is the cleanest theory of "the escalation gate" — the gate moves from the response level down to the token level.

## Cost / quality & when to use

**Cost.** The cheap model runs on **every** query plus a small scorer pass; only the escalated fraction pays for the expensive tier. So expected cost ≈ `c_cheap + scorer + p_escalate · c_expensive`. This is the cascade's structural difference from a router: it **always pays the cheap pass** (a router can skip it), but in exchange it gets to see the answer before deciding — strictly more information. Cascades are **serial by nature**, so the worst-case latency is the sum of all tiers' latencies; this matters for interactive use and is exactly what speculative cascades fix.

**Quality.** FrugalGPT: **up to 98% cost reduction at equal-or-better accuracy** on favorable datasets (HEADLINES); the headline is real but **not portable** — gains are dataset-specific and collapse if the scorer is miscalibrated. The dynamic-routing survey confirms the general pattern: quality scales smoothly with escalation rate when the gate is reliable.

**When it wins.** Workloads with a **heavy tail of easy queries** the cheap model already gets right, where cost is dominated by the occasional hard case — precisely where "answer cheaply, escalate rarely" pays. Also when difficulty is **only legible after a draft** (a router can't tell, but the cheap answer reveals it). **When it doesn't:** if most queries are hard, the cascade pays the cheap pass *and* escalates anyway (worse than routing straight to the big model); if the scorer is miscalibrated it either **leaks hard queries** (escalates too little → quality drop) or **over-escalates** (no savings). Latency-sensitive serial paths favor a router or a speculative cascade over a classic one.

## How it augments a FROZEN local LLM

A cascade adds **two external layers around the frozen model, both in band L7 (routing/escalation), reaching into L4/L5**: a **scorer** that *reads* `(query, cheap-answer)` — plus optional logprobs (L1) and verifier output (L4) — and *writes* an escalate/accept decision; and an **orchestrator** that holds the tier list and thresholds. The frozen model is invoked unchanged as tier-1 (and, in the local-only design, *again at higher effort* as tier-2 — same weights, more samples/tokens). It **writes** to memory on the way out: a successful cheap answer can be cached so a near-duplicate query never re-runs the cascade ([[../04_retrieval_augmentation/semantic-and-response-caching]]), and the escalation outcome is logged to recalibrate `τ`. Adjacent layers: the scorer *is* the L5 confidence signal applied to an answer ([[../08_probabilistic_bayesian_layer/evidence-fusion]]); the effort tiers it escalates into are L3 reasoning ([[../01_inference_time_reasoning/self-consistency-and-ensembles]]); and a low-confidence terminal state can **abstain** rather than answer ([[../08_probabilistic_bayesian_layer/confidence-in-decibels]]). In the outer loop (§17) the cascade *is* the route→reason→verify→decide sub-loop with "escalate" wired back to "route."

## Connections

- Sibling: [model-routing](model-routing.md) — the predictive (pre-draft) counterpart; cascades react to an answer, routers predict from the query.
- Sibling: [mixture-of-agents](mixture-of-agents.md) — self-consistency agreement is a natural cascade escalation signal; MoA is a high-effort tier.
- Sibling: [skill-and-adapter-routing](skill-and-adapter-routing.md) — escalation can swap in a specialist adapter instead of a bigger model.
- [speculative-and-parallel-decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md) — speculative cascades fuse the escalation gate down to the token level.
- [self-verification](../07_neurosymbolic_and_verification/self-verification.md) — answer-level verifiers are the strongest cascade scorers.
- [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) and [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md) — the calibrated answer-scorer is the L5 gate; its low end triggers abstention.
- [semantic-and-response-caching](../04_retrieval_augmentation/semantic-and-response-caching.md) — cache trusted cheap answers so duplicates skip the cascade.
- [operating-systems](../14_systems_software_lessons/operating-systems.md) — the **§16 metaphor**: cheap tier = L1 cache (frequent hits on easy queries), big tier = main memory (slow, only on misses), scorer = cache-hit predictor; thresholds = a frequency-governor dial.
- **§15 prior-art:** Cognos `evidence_fusion → FusionVerdict {deliver|replan|abstain}` is a working escalation/abstain gate; see [cognos](../15_prior_art_local_repos/cognos.md).
- **§18 measure:** [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
- **§02 boundary case (train-time frugality):** [workflow-distillation-into-weights](../02_parameter_efficient_overlays/workflow-distillation-into-weights.md) — a cascade saves cost by escalating rarely *per request*; distilling a proven workflow into a small model's weights saves cost by amortizing the whole procedure *once* (128–462× cheaper). The two halves of frugality: reactive routing vs. amortized compilation.
- [test time compute scaling](../01_inference_time_reasoning/test-time-compute-scaling.md)
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [self consistency and ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [calibration and uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md)
- [agent loops](../10_tool_use_and_agents/agent-loops.md)
- [working set and eviction](../12_context_management/working-set-and-eviction.md)
- [dual process system12](../13_cognitive_science_framings/dual-process-system12.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
## How to measure it

Measure the **cost-quality Pareto frontier as the threshold `τ` is swept**, exactly as for routing, but two cascade-specific costs must be counted honestly: (1) the **cheap pass is paid on every query** (include it in expected cost — a cloud-token accounting that omits the always-on tier-1 overstates savings), and (2) **worst-case latency = sum of tiers** for the serial design (report the latency *distribution*, not just the mean, on the target consumer hardware). Compare against a router on the same query set: routing wins when up-front prediction is reliable, cascading wins when the cheap answer carries decisive information. **Ablate the scorer**: replace the trained scorer with (a) random escalation and (b) a free logprob threshold to quantify how much the learned scorer actually buys; FrugalGPT's whole result lives or dies on this. Finally, run a **calibration / risk-coverage analysis** of the scorer (accuracy-on-accepted vs escalation-rate curve, [[../18_evaluation_and_measurement/calibration-and-selective-eval]]): the metric that predicts whether the cascade leaks hard queries is the scorer's calibration, not its average accuracy.

## Sources

- Chen, Zaharia & Zou, *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance*, arXiv:2305.05176. Up to 98% cost reduction at equal-or-better accuracy on favorable datasets. **Caveat:** gains are dataset-specific and depend entirely on a well-calibrated answer-scorer; a miscalibrated scorer leaks hard queries or over-escalates.
- Narasimhan et al., *Faster Cascades via Speculative Decoding*, arXiv:2405.19261 (+ Google Research, *Speculative Cascades* blog). Token-level deferral rule; better cost-quality frontier than pure cascade or pure speculative decoding. **Caveat:** needs a good plug-in estimate of the optimal deferral rule.
- *Dynamic Model Routing and Cascading Survey*, arXiv:2603.04445. The unified effort-scheduler framing (greedy → CoT → adaptive SC → remote). **Caveat:** refinement/escalation helps only when the critique signal is reliable; blind escalation wastes compute.
- Wang et al., *Self-Consistency Improves Chain of Thought Reasoning*, arXiv:2203.11171 (agreement as a cascade escalation signal).
- Repo: `Cognos` `evidence_fusion` → `FusionVerdict {deliver | replan | abstain}` (a working answer-level escalation/abstain gate).
