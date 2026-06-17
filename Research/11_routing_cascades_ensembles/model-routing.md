# Model Routing: Difficulty-Aware Dispatch

## What it is

A **router** is a small, cheap classifier that runs *before* generation and decides which tier of compute should answer a query — the weak/local model, a strong/remote model, or some intermediate effort level — based on the query alone. Unlike a cascade ([[cascades-and-frugality]]), which always pays for a cheap first pass and reacts to its output, a router *predicts up front* and dispatches directly, avoiding the wasted draft on queries it already knows are hard. The frozen base model is no longer treated as a monolith that answers everything; it becomes **one tier in a difficulty-aware compute scheduler**, and the router is the scheduler's admission controller. This matters enormously for a frozen local model: weight retraining is off the table, but you can wrap a 1-10 MB logistic/BERT classifier around the model that learns *which kinds of question this particular frozen model gets right*, and spend the expensive escalation budget only where it pays. RouteLLM reports **>2× (up to ~3.5× with data augmentation) cost reduction at no measurable quality loss** on MT-Bench/MMLU/GSM8K (Ong et al., arXiv:2406.18665); Hybrid LLM cuts large-model calls **up to 40% with no quality drop** (Ding et al., arXiv:2404.14618). The router is the single piece of machinery that turns "I have one model" into "I have a compute *policy*."

## How it works

A router is a function `r(query) → tier ∈ {local, escalate}` (binary in the simplest case; can be k-way). Three ingredients define it: the **features** it reads, the **labels** it trains on, and the **decision threshold**.

**Features.** The cheapest router reads only an *embedding* of the query (from the frozen model's own encoder or a small sentence-transformer) — no generation needed, runs in <10 ms on CPU. Richer routers add cheap metadata: query length, presence of code/math tokens, retrieved-context size.

**Labels.** This is the crux and the reason routing is "no-retrain" for the *base* model but *does* require training a tiny external head. RouteLLM trains on **preference/win-loss data**: pairs where the strong and weak models both answered and a judge (or human) said which won; the router learns `P(strong model wins | query)`. For a single local model with no sibling, you instead label by **correctness of the local model**: run the frozen model on a few hundred queries, score each against ground truth (or a verifier), and train a 2-class router `handle-locally vs escalate` on those labels. You are teaching a classifier the *competence boundary* of your specific frozen model.

**Algorithms.** RouteLLM evaluates four router families and finds they all beat random routing by a wide margin: (1) **similarity-weighted ranking** (Bradley-Terry over nearest labelled neighbors), (2) **matrix factorization** (a latent win-matrix model, their strongest), (3) a **BERT classifier**, and (4) a small **causal-LLM classifier**. The matrix-factorization and augmented routers are what deliver the 3.5× number. Crucially, these are all *cheap* — one forward pass of a small model, negligible against generation.

```
# Router training (offline), schematic — NOT runnable system code
labels = []
for q in calibration_queries:                  # a few hundred is enough
    a_local = frozen_model(q)                   # the model you actually run
    labels.append((embed(q), score(a_local) >= τ_correct))  # competence label
router = fit_logreg(labels)                     # or matrix-fact / small BERT

# Routing (online)
def route(q, escalation_rate_target):
    p_local_ok = router.predict(embed(q))       # calibrated P(local is right)
    return "local" if p_local_ok >= threshold(escalation_rate_target) else "escalate"
```

**Metacognitive System-1/2 routing.** A conceptually important variant frames the router as the model's *metacognition*: a fast "does this need slow thinking?" judgment (Kahneman's System 1 deciding when to invoke System 2 — see [[../13_cognitive_science_framings/dual-process-system12]]). Here "escalate" need not mean a bigger model; it can mean *more effort from the same frozen model* — greedy → chain-of-thought → self-consistency ([[mixture-of-agents]], [[../01_inference_time_reasoning/self-consistency-and-ensembles]]). The router maps a difficulty estimate to a *compute budget*, exactly as an OS scheduler maps process priority to a time-slice (see [[../14_systems_software_lessons/operating-systems]]).

**Difficulty- and uncertainty-based routing.** The most general router gate is a *calibrated difficulty/confidence signal*. Three sources, in increasing cost: **logprob/perplexity** of the query or a short draft (free — already computed); **hidden-state probes** (a tiny classifier on a mid-layer activation — one cheap pass); and **output-consistency / semantic entropy** (sample k drafts, measure disagreement — k× cost). The literature is blunt about which to trust: **probe-based and perplexity methods significantly outperform verbalized self-confidence** ("I'm 90% sure"), which is poorly calibrated (Leveraging Uncertainty Estimation for Efficient LLM Routing, arXiv:2502.11021; Confident or Seek Stronger, arXiv:2502.04428). A single calibrated `p(correct)` head is the ideal: it drives *both* whether to escalate effort *and* whether to abstain ([[../08_probabilistic_bayesian_layer/confidence-in-decibels]]).

**The quality dial (Hybrid LLM).** Because the router outputs a *score*, not a hard label, the escalation threshold is a continuous knob. Hybrid LLM exposes a **test-time quality target**: slide the threshold up to route more queries to the cheap tier (fast/cheap, slight quality cost) or down to route more to the strong tier (max quality). This is the cgroups CPU-quota analogy made literal — raise the local-tier quota under load, lower it when idle.

## Cost / quality & when to use

**Cost.** One classifier forward pass per query: ~1-10 ms on CPU for logreg/similarity, ~10-30 ms for a small BERT, *negligible* against the seconds a generation takes. The decisive advantage over a cascade: **no wasted cheap-model pass** — a cascade always runs tier-1 even on queries it will escalate; a router skips straight to the right tier. The honest cost to count is the **offline labelling budget** (a few hundred scored local outputs) plus periodic re-calibration.

**Quality.** RouteLLM: **2×-3.5× cost reduction at equal quality** (MT-Bench/MMLU/GSM8K); Hybrid LLM: **up to 40% fewer strong-model calls, no quality drop**. These are *cost-at-equal-quality* numbers — the only honest way to score routing (see [[../18_evaluation_and_measurement/cost-quality-and-latency-eval]]).

**When it wins.** When tier can be predicted from the query alone (clear easy/hard separation), when the cheap pass a cascade would pay is expensive relative to the classifier, and when query distribution is reasonably stable. **When it doesn't:** the universal failure mode is **distribution shift** — a router trained on one query mix degrades on new query types and *cannot* be fixed by re-prompting; it needs re-labelling/re-calibration (every routing paper flags this generalization weakness). A miscalibrated router either **leaks hard queries** to the local tier (quality drop) or **over-escalates** easy ones (no savings). Router > cascade when up-front prediction is reliable; cascade > router when difficulty is only legible *after* seeing a draft.

## How it augments a FROZEN local LLM

The router is an **admission controller bolted onto the front of the frozen model — band L7 (routing/escalation) in the stack**, the top band that orchestrates all others. It **reads** the query embedding (and optionally cheap logprob/probe signals from L1/L5) and **writes** a routing decision plus a budget allocation: which tier, how many samples, whether to attach retrieval, whether to abstain. It touches **no weights**; the frozen model is invoked unchanged downstream. Its adjacent-layer interactions: it consumes the confidence/calibration signal from L5 ([[../08_probabilistic_bayesian_layer/calibration-and-uncertainty]]); it *selects the effort tier* that L3 reasoning will run ([[../01_inference_time_reasoning/self-consistency-and-ensembles]]); and on "escalate-locally" it can also pick a **skill/adapter** rather than a bigger model ([[skill-and-adapter-routing]]) — routing to the right *skill* is the same decision as routing to the right *tier*. In the full outer loop (§17), the router is the **route** step immediately after admission, and its decision feeds the budget that every subsequent step honors.

## Connections

- Sibling: [cascades-and-frugality](cascades-and-frugality.md) — the reactive (post-draft) counterpart; routers predict, cascades react.
- Sibling: [mixture-of-agents](mixture-of-agents.md) — what "escalate to high effort" tier escalates *into*.
- Sibling: [skill-and-adapter-routing](skill-and-adapter-routing.md) — routing to the right *skill/LoRA* is the same gate as routing to the right *tier*.
- [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — the effort tier a difficulty router dispatches into.
- [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) and [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) — the calibrated `p(correct)` that *is* the routing gate.
- [operating-systems](../14_systems_software_lessons/operating-systems.md) — the **§16 metaphor**: router = CPU scheduler, difficulty = process priority, compute budget = time-slice; the quality dial = a cgroup CPU quota under contention.
- [compilers](../14_systems_software_lessons/compilers.md) — JIT tiered compilation (interpret → baseline → optimizing) triggered by profiling is the same tier-up-on-hot-input pattern.
- [dual-process-system12](../13_cognitive_science_framings/dual-process-system12.md) — metacognitive routing = System 1 deciding when to invoke System 2.
- **§15 prior-art:** Wizard_Erasmus `metacognitive_route` / `resolve_metacognitive` MCP tools realize a working difficulty router; see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).
- **§18 measure:** [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [test time compute scaling](../01_inference_time_reasoning/test-time-compute-scaling.md)
- [lora qlora](../02_parameter_efficient_overlays/lora-qlora.md)
- [when overlays vs pure inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)
- [model knowledge editing](../02_parameter_efficient_overlays/model-knowledge-editing.md)
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [agent loops](../10_tool_use_and_agents/agent-loops.md)
- [agentic rag and environments](../10_tool_use_and_agents/agentic-rag-and-environments.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
- [working set and eviction](../12_context_management/working-set-and-eviction.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
## How to measure it

The central claim is **cost-at-equal-quality**, so the measurement is a **Pareto curve**, not a single number. Procedure: fix a query set (e.g. MT-Bench + GSM8K + MMLU mix), define cost = expected tokens/$ (or wall-clock on the target consumer hardware, *including the router's own forward pass*), and quality = accuracy or judge-win-rate. Sweep the router threshold to trace the cost-vs-quality frontier and compare three baselines: (1) **always-local** (cost floor, quality floor), (2) **always-escalate** (quality ceiling, cost ceiling), (3) **random routing** at each escalation rate (the trivial baseline a real router must beat). Report the **cost reduction at the escalation rate that matches always-escalate quality** (RouteLLM's "2×" is exactly this). Add an **ablation** isolating the router's contribution from the tiers themselves ([[../18_evaluation_and_measurement/ab-testing-and-ablations]]), and a **calibration check** (ECE / reliability diagram on `p(local-ok)`) since a router is only as good as its calibration. Critically, test **under distribution shift**: hold out a query *type* unseen in router training and measure how much the frontier degrades — this quantifies the generalization weakness every routing paper warns about.

## Sources

- Ong et al., *RouteLLM: Learning to Route LLMs with Preference Data*, arXiv:2406.18665 (and the lm-sys/RouteLLM framework). >2× (up to ~3.5× augmented) cost reduction at equal quality. **Caveat:** router generalization across new model pairs/domains is fragile and needs re-calibration when models change.
- Ding et al., *Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing*, arXiv:2404.14618. Up to 40% fewer large-model calls, no quality drop; introduces the runtime quality dial. **Caveat:** the difficulty predictor is trained per model-pair.
- *Leveraging Uncertainty Estimation for Efficient LLM Routing*, arXiv:2502.11021. Probe/perplexity routing signals outperform verbalized confidence.
- *Confident or Seek Stronger: Uncertainty-Based On-Device LLM Routing*, arXiv:2502.04428. On-device escalation gated by calibrated uncertainty. **Caveat:** free-form output makes UQ hard; self-reported confidence is unreliable.
- Kahneman, *Thinking, Fast and Slow* (System 1/2 framing for metacognitive routing).
- Repo: `Wizard_Erasmus` `metacognitive_route`, `resolve_metacognitive`, `decompose_task` MCP tools (a working difficulty router).
