# Self-Consistency and Ensembles

## What it is

Self-consistency and ensembling are the "sample many, then aggregate" branch of
inference-time reasoning. Instead of trusting one greedy chain-of-thought, you **draw
multiple independent reasoning paths from the frozen model** (temperature > 0) and combine
them — by majority vote over final answers (**Self-Consistency**, Wang et al., 2022,
arXiv:2203.11171), by having several model instances **debate** to a consensus (Du et al.,
2023, arXiv:2305.14325), or by stacking layers of proposer-and-aggregator agents
(**Mixture-of-Agents**, Wang et al., 2024, arXiv:2406.04692). For a frozen model this is the
purest expression of the thesis "intelligence from *how many times* we run it": the weights
never move, yet accuracy rises because the *correct* answer tends to be reached by more
independent paths than any single wrong answer — a marginalization over latent reasoning
paths that cancels idiosyncratic errors.

Self-Consistency is, after Zero-shot-CoT, the **highest-ROI inference-time technique** in the
corpus (Brief §3A): +12–20% on hard reasoning for a handful of extra samples, trivially
parallelizable, and needing no verifier, no tree controller, and no training.

## How it works

**Self-Consistency** (the core algorithm):

```
samples = [model.cot(x, temperature=0.7) for _ in range(N)]   # N independent chains
answers = [extract_final_answer(s) for s in samples]
return majority_vote(answers)        # or confidence-weighted vote
```

The reasoning *paths* differ (the model explores different derivations) but the *correct
destination* is shared, so the mode of the answer distribution is a far better estimate than
any single sample. This is exactly the Feynman path-integral intuition (§16): sum over paths,
let the constructively-interfering (consistent) answer dominate. It requires the answer to be
*aggregatable* (a number, a label, a short string) — it does not directly apply to long free-form
text, though variants vote over extracted claims.

**The plateau and adaptive stopping.** The accuracy gain is **steeply diminishing**: most of
the benefit arrives by N≈4–8, and **by N≈8 it plateaus** (Brief §3A). Running a fixed large
N (say 40) therefore wastes ~70%+ of the samples on easy items that agreed after 3 draws.
**ReASC / adaptive-consistency** (Aggarwal et al., "Let's Sample Step by Step: Adaptive
Consistency," EMNLP 2023, arXiv:2305.11860) fixes this: sample *incrementally* and **stop as
soon as the answer distribution is confidently peaked**, using a lightweight statistical
test (e.g. a Beta/Dirichlet posterior on the lead answer's share). Result: **same accuracy at
roughly −70% samples** — the canonical "adaptive stopping beats fixed N" datapoint.

```
votes = Counter()
for n in 1..N_max:
    a = extract(model.cot(x, temperature=0.7)); votes[a] += 1
    if posterior_prob(top(votes) is the true mode) > 0.95:   # plateau detector
        break
return top(votes)
```

**Multi-Agent Debate** runs several model instances that each produce an answer, then read
each other's answers and *revise* over a few rounds, converging toward agreement (Du et al.,
2023). It can outperform single-sample self-consistency on some reasoning/factuality tasks,
but the gains are inconsistent and the cost is N_agents × rounds. **Crucially, debate is
*introspective* aggregation** — the agents are the same frozen model judging each other — so
it inherits the Huang self-correction hazard ([[self-improvement-loops]]); it is not a sound
verifier and should not be treated as one.

**Mixture-of-Agents (MoA)** layers it: layer-1 agents (often *different* models) propose;
each subsequent layer's agents take all previous proposals as context and synthesize an
improved answer. With open-source models MoA reached GPT-4-class scores on AlpacaEval 2.0 —
impressive, but the cost is the number of agents × the number of layers, and it shines for
*open-ended generation* more than for closed logic.

## Cost / quality & when to use

| Method | Extra cost | Quality delta | Regime |
|---|---|---|---|
| Self-Consistency @ N=4–8 | ~4–8× (fully parallel) | **+12–20%** on reasoning; **plateaus by N≈8** | The default upgrade to CoT on aggregatable answers |
| Adaptive (ReASC) | ~1.3–3× (stops early) | **same as fixed-N, −~70% samples** | Always prefer over fixed N for SC |
| Multi-Agent Debate | N_agents × rounds | mixed +; introspective ⇒ Huang-bounded | Some factuality/reasoning; not a sound verifier |
| Mixture-of-Agents | agents × layers | strong on open-ended (GPT-4-class on AlpacaEval) | Generation quality, not closed logic |

**When it wins:** any reasoning task with a *checkable, aggregatable* final answer and a
budget for a few parallel samples — this is the sweet spot of the whole §01 group. Because
the samples are independent, they run **concurrently**, so self-consistency buys accuracy at
almost no *latency* cost on parallel hardware (unlike sequential revision). **When it does
not:** (a) past N≈8 the curve is flat — spending more is waste, hence *use adaptive stopping*;
(b) if every sample shares the *same systematic* error (the model is confidently wrong in one
direction), voting only re-confirms it — ensembling reduces *variance*, not *bias*, so it
cannot rescue a capability the model lacks; (c) debate/MoA are *not* substitutes for a sound
external verifier (§07) — they aggregate opinion, and the Huang caveat applies. A practical
note on **non-additivity** (Brief §3A, and §18): stacking self-consistency *on top of* other
gains rarely adds linearly — measure the *combined* system, never sum the parts.

## How it augments a FROZEN local LLM

Self-consistency/ensembling sits at **L3 (reasoning)**, tightly coupled to the **L5 belief**
layer (the vote distribution *is* a confidence signal) and governed by the test-time-compute
allocator ([[test-time-compute-scaling]]).

- **What it reads:** the query; N stochastic completions from the *same* frozen model
  (or, for MoA, several models).
- **What it writes:** the winning answer **plus the vote distribution** — the agreement ratio
  is a cheap, useful uncertainty estimate the L5 layer can convert to a calibrated confidence
  and the controller can use to decide *abstain vs answer vs escalate*.
- **The extra layer:** a **sampler + aggregator + plateau-detector**. The model is unchanged;
  the layer owns the sampling budget, the voting rule, and the early-stop test. The aggregator
  and the stop-test are pure outer-loop logic.
- **Adjacent bands.** It is driven by the L7/effort allocator
  (`../11_routing_cascades_ensembles/model-routing.md`,
  [[test-time-compute-scaling]]); its vote distribution feeds L5 calibration and abstention
  (`../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md`,
  `../08_probabilistic_bayesian_layer/confidence-in-decibels.md`); when the vote is *split*,
  that low-agreement signal is the natural trigger to escalate to verification (§07) or a
  bigger tier (`../11_routing_cascades_ensembles/cascades-and-frugality.md`). MoA is itself a
  routing/ensembling pattern, detailed in
  `../11_routing_cascades_ensembles/mixture-of-agents.md`. The systems analogy for "fork N
  cheap hypotheses and keep the best" is copy-on-write
  (`../14_systems_software_lessons/operating-systems.md`).

The discipline: aggregate **and** read out confidence. A self-consistency layer that throws
away the vote distribution is wasting its best by-product — the agreement ratio is exactly the
"know what you don't know" signal the outer loop needs to decide whether to stop, escalate, or
abstain.

## Connections

- Sibling docs:
  - [test-time-compute-scaling.md](test-time-compute-scaling.md) — self-consistency is the
    *parallel* axis of test-time compute; ReASC's plateau-N is its adaptive-stop primitive.
  - [chain-tree-graph-of-thought.md](chain-tree-graph-of-thought.md) — SC is the cheapest
    "search": many flat chains + vote, no tree controller.
  - [self-improvement-loops.md](self-improvement-loops.md) — debate/MoA are *introspective*
    aggregation and inherit the Huang self-correction hazard; prefer SC voting over sequential
    self-fix on logic.
  - [decomposition-and-prompt-as-program.md](decomposition-and-prompt-as-program.md) — you can
    vote *per sub-answer* for finer-grained robustness.
- Cross-group:
  - Vote-ratio → calibrated confidence & abstention → [calibration-and-uncertainty.md](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md),
    [confidence-in-decibels.md](../08_probabilistic_bayesian_layer/confidence-in-decibels.md),
    [evidence-fusion.md](../08_probabilistic_bayesian_layer/evidence-fusion.md).
  - MoA / ensembling economics → [mixture-of-agents.md](../11_routing_cascades_ensembles/mixture-of-agents.md),
    [cascades-and-frugality.md](../11_routing_cascades_ensembles/cascades-and-frugality.md).
  - Sound verification (when voting can't fix bias) → [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md).
  - Non-additivity of stacked gains → [ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md).
- **§16 metaphor:** Feynman path integral — sum over reasoning paths, the consistent answer
  has the highest amplitude → [physics-and-games.md](../16_metaphors_and_analogies/physics-and-games.md).
- **§15 prior art:** Cognos' evidence fusion turns multiple agreeing/ disagreeing signals into
  a single FusionVerdict — the natural home for a vote distribution →
  [cognos.md](../15_prior_art_local_repos/cognos.md).
- [advanced rag](../04_retrieval_augmentation/advanced-rag.md)
- [serving and throughput](../06_decoding_and_speed/serving-and-throughput.md)
- [speculative and parallel decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md)
- [program aided and solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
- [jaynes foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md)
- [model routing](../11_routing_cascades_ensembles/model-routing.md)
- [dual process system12](../13_cognitive_science_framings/dual-process-system12.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [jaynes robot inference engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
- [benchmarks and tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md)
- [cost quality and latency eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)
## How to measure it

Central claim to prove: *majority voting over N chains lifts reasoning accuracy, the gain
plateaus by N≈8, and adaptive stopping reaches the same accuracy at ~70% fewer samples.* The
§18 evaluation:

- **Datasets:** GSM8K, MATH, ARC/StrategyQA — tasks with a single aggregatable answer; see
  [benchmarks-and-tasks.md](../18_evaluation_and_measurement/benchmarks-and-tasks.md).
- **Metric:** accuracy vs **N (samples)** — the saturating curve — and **samples-to-target**
  for fixed-N vs adaptive, per
  [cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
- **Comparison / ablation:** greedy CoT (N=1) → SC at N∈{2,4,8,16,40} → **ReASC adaptive**, on
  the same frozen model. The decisive figures: the accuracy curve flattening near N≈8, and
  ReASC matching peak accuracy at ~−70% samples. Additionally, **calibrate** the vote ratio
  against actual correctness (reliability diagram / ECE,
  [calibration-and-selective-eval.md](../18_evaluation_and_measurement/calibration-and-selective-eval.md))
  to validate using agreement as a confidence signal, and report seed variance
  ([ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)).

## Sources

- Wang et al., "Self-Consistency Improves Chain of Thought Reasoning in Language Models,"
  2022, arXiv:2203.11171 (ICLR 2023) — +12–20% on reasoning; the plateau by N≈8.
- Aggarwal et al., "Let's Sample Step by Step: Adaptive Consistency for Efficient Reasoning
  and Coding with LLMs" (ReASC / Adaptive-Consistency), 2023, arXiv:2305.11860 (EMNLP 2023) —
  **same accuracy at ~−70% samples** via early stopping.
- Du et al., "Improving Factuality and Reasoning in Language Models through Multiagent
  Debate," 2023, arXiv:2305.14325 — **caveat:** introspective aggregation, Huang-bounded, not a
  sound verifier.
- Wang et al., "Mixture-of-Agents Enhances Large Language Model Capabilities," 2024,
  arXiv:2406.04692 — GPT-4-class on AlpacaEval 2.0 with open models; cost = agents × layers.
- Brown et al., "Large Language Monkeys: Scaling Inference Compute with Repeated Sampling,"
  2024, arXiv:2407.21787 — coverage/voting scaling with samples.
- **Caveat sources:** the N≈8 plateau and non-additivity are the Brief §3A synthesis; the
  introspective-aggregation hazard is Huang et al., 2023, arXiv:2310.01798 (see
  [self-improvement-loops.md](self-improvement-loops.md)); ensembling reduces variance not bias
  (standard ensemble theory).
- On-repo: Cognos `evidence_fusion` → FusionVerdict, see
  [cognos.md](../15_prior_art_local_repos/cognos.md).
