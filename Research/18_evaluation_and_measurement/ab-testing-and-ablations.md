# A/B Testing, Ablations & the Non-Additivity of Stacked Layers

## What it is

An **ablation** answers *"how much did layer X contribute?"* by running the full augmentation stack with X removed and measuring the drop. A **paired A/B test** answers *"is variant B better than variant A?"* by running both on the **same fixed query set** and testing the difference for significance. These two methods are the difference between *believing* an outer-loop layer helped and *knowing* it. For a frozen model the stakes are unusual: because the weights never change, **every claimed improvement is a claim about an added layer** (retrieval, self-consistency, a verifier, a steering vector, a memory read), and the only honest way to attribute the gain to that specific layer — rather than to luck, prompt format, or a different layer it was bundled with — is a controlled ablation with a paired comparison. This doc also carries the single most important warning for anyone *composing* this corpus's techniques: **the gains are not additive.** Two layers that each add +10 alone routinely add far less than +20 together, and sometimes *interfere* to net negative. Measuring the stack means measuring the *interactions*, not summing the brochure numbers.

## How it works

**Paired A/B over a fixed query set (the core protocol).** Freeze one evaluation set `Q = {q₁ … q_N}`. Run variant A and variant B on *every* `qᵢ`. Because each item is scored under both variants, you get **paired** outcomes `(aᵢ, bᵢ)` and can test the *within-item* difference — far more powerful than comparing two independent means, since per-item difficulty (the dominant variance source) cancels:

```
# Paired evaluation — schematic, NOT runnable system code
for q in Q:
    a = run(variant_A, q);  b = run(variant_B, q)
    score_A[q] = grade(a, gold[q]);  score_B[q] = grade(b, gold[q])
delta = mean(score_B) - mean(score_A)
# significance on the PAIRED differences:
#   binary correct/incorrect  -> McNemar's test on the discordant pairs
#   continuous metric         -> paired t-test / Wilcoxon signed-rank
#   + bootstrap CI by resampling items
```

The right significance test depends on the metric: **McNemar's test** for correct/incorrect flips (it looks only at the *discordant* pairs — items A got right and B wrong, and vice-versa — which is exactly the signal), a **paired t-test or Wilcoxon signed-rank** for continuous scores, and a **paired bootstrap** (resample items with replacement, recompute the delta thousands of times, take the 2.5/97.5 percentiles) for a confidence interval on almost any metric. The rule the corpus enforces: **report a delta with its confidence interval, never a bare number.** "+2.0 points" with a 95% CI of [−1.5, +5.5] is *not* an improvement; it is noise dressed as a result.

**Seed and sampling variance (why single runs lie).** LLM evaluation has at least three variance sources that a single run hides: (1) **decoding stochasticity** — temperature > 0 means the same prompt gives different answers; self-consistency, debate, and best-of-N are *defined* by this; (2) **few-shot exemplar choice and order** — which and in what order the in-context examples appear moves scores by several points; (3) **prompt-template wording.** Madaan/Yang-style reruns and the broader reproducibility literature show **point-scale swings from seed/format alone that exceed many published "gains."** The defenses: run each variant over **multiple seeds** (≥3-5, ideally more) and report **mean ± std or a CI**; fix the few-shot set and template across A and B so they are not a confound; and when comparing a *stochastic* method (self-consistency at N) to a deterministic one, hold the sampling budget explicitly and report the *distribution*, not the best run. A "+1.5 point" claim inside a ±2 point seed band is unfalsifiable.

**Ablations (attributing the gain).** To credit a layer, build the stack and **remove one component at a time** (leave-one-out) or **add one at a time** (additive build-up), measuring the metric at each step:

```
# Leave-one-out ablation of a 3-layer stack
full        = retrieve + self_consistency + verifier
no_retrieve =            self_consistency + verifier   # delta = retrieval's marginal value
no_SC       = retrieve +                    verifier   # delta = self-consistency's marginal value
no_verify   = retrieve + self_consistency              # delta = verifier's marginal value
```

Each delta is that layer's **marginal** contribution *in the presence of the others* — which is the only contribution that matters once the stack is deployed, and which is generally **not** equal to the layer's standalone effect. Run the ablation as a paired A/B (same `Q`, same seeds) so the deltas are comparable. For component-internal choices (which reranker, which chunk size, which steering layer), this is the same machinery at finer grain.

## Cost / quality & when to use

**Cost.** An ablation of a `k`-layer stack is roughly `k+1` full eval runs (full + each leave-one-out), times the number of seeds, times the query-set size — multiplicative, and the dominant eval expense in this corpus. **Right-size it** (estimate-and-right-size): ablate on a *representative subset* of `Q` first to find which layers matter, then confirm the survivors on the full set with full seeds; don't run the full factorial when a fractional design answers the question. **When A/B/ablation is mandatory:** *any* claim that an added layer improved the frozen model — i.e. the central claim of essentially every technique doc here. **When a quick single run suffices:** a smoke check that a change didn't break the harness, or a first-look triage before the rigorous paired run. The quality payoff is epistemic: ablation is what separates "we added six layers and the number went up" (uninterpretable, possibly one layer doing all the work and five adding cost) from "retrieval +8, verifier +5, self-consistency +3, the other three ≈0 — so ship the first three and drop the rest."

**⚠️ The non-additivity warning (the corpus's headline caveat).** Stacked inference-time layers **do not add**. Mechanisms:
- **Overlap / redundancy** — two layers that fix the *same* failures share credit; self-consistency and a verifier both catch arithmetic slips, so stacking them yields far less than the sum (diminishing returns, like Amdahl's law on the same bottleneck).
- **Saturation / ceiling** — once accuracy is high, each added layer has fewer remaining errors to fix; +10 from 50%→60% does not repeat from 85%→95%.
- **Destructive interference** — layers can fight: an aggressive steering vector can *degrade* reasoning even as it improves truthfulness ([[../03_activation_representation_engineering/representation-engineering-survey.md]] anti-steerability); a retrieval layer that injects a distracting passage can *worsen* an answer the model knew unaided; and **unaided self-correction can make reasoning *worse*** (Huang et al., 2023, arXiv:2310.01798) — stacking a self-refine loop on top of a working reasoner can net *negative*. So a stack's measured gain ≤ (often ≪) the sum of standalone gains, and is occasionally below the best single layer. **Therefore: always measure the assembled stack end-to-end, and run an ablation to find the layers actually carrying the gain — never quote a stacked total by summing the individual brochure numbers.** This is exactly the "evaluation-under-stacking" open problem (§17 [[../17_synthesis_architecture/open-problems.md]]).

## How it augments a FROZEN local LLM

A/B and ablation are not a band in the L0-L7 stack; they are the **attribution instrument** that lets the outer-loop controller (§17) decide *which* bands to keep. Concretely, the harness **reads** the per-item scores of multiple stack configurations (each configuration = the frozen model wrapped in a different subset of layers) and **writes** a marginal-value-per-layer table + a significance verdict. That table is the direct input to two control decisions: which layers earn their latency/token cost on the **cost-quality Pareto** ([[cost-quality-and-latency-eval.md]]), and which layer combination becomes the **golden-set baseline** to defend against regressions ([[regression-harness.md]]). The frozen-model lens is what makes ablation tractable here at all: because the base weights are fixed, an ablation perturbs *only the added scaffolding*, so a clean leave-one-out genuinely isolates the layer — there is no confound of "the model also drifted." This is the empirical backbone of "intelligence as an outer loop": you can only justify each loop component by ablating it out and watching the number fall.

## Connections

- [benchmarks-and-tasks](benchmarks-and-tasks.md) — supplies the metric and the contamination-resistant query set the paired A/B runs over.
- [cost-quality-and-latency-eval](cost-quality-and-latency-eval.md) — the marginal-value table from ablation is the *y*-axis; cost is the *x*-axis; together they decide what to ship.
- [regression-harness](regression-harness.md) — the winning ablated stack becomes the golden baseline; every later change is a paired A/B against it.
- [calibration-and-selective-eval](calibration-and-selective-eval.md) — a layer can improve calibration without improving accuracy (or vice-versa); ablate against *both* metrics.
- [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) — the Huang self-correction caveat is the textbook destructive-interference case for ablation to catch.
- [representation-engineering-survey](../03_activation_representation_engineering/representation-engineering-survey.md) — anti-steerability is interference an ablation surfaces (steering helps truthfulness, hurts reasoning).
- [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) — a distracting retrieved passage is a layer that can net negative, found only by ablating retrieval out.
- [open-problems](../17_synthesis_architecture/open-problems.md) — "evaluation under stacking / non-additivity" is listed there as unresolved; this doc is its methodology.
- [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md) — the loop keeps only layers that ablation proves carry their cost.
- **§16 metaphor:** [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — ablation as a controlled experiment / one-variable-at-a-time; non-additivity as interfering waves (constructive *and* destructive).
- **§15 prior art:** [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) — its `analyze_git_diff` + `smart_test` gate is a per-change paired comparison against the prior golden state.
- [self consistency and ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md)
- [mixture of agents](../11_routing_cascades_ensembles/mixture-of-agents.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
- [context reducer lab](../15_prior_art_local_repos/context-reducer-lab.md)
- [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
## How to measure it

This doc's claims are themselves benchmarkable. **For non-additivity:** pick three layers each with a known standalone gain on GSM8K (CoT, self-consistency, a verifier-rerank), measure each alone as a paired delta over the no-augmentation baseline, then measure all 2- and 3-way combinations. The thesis is confirmed when `gain(A+B) < gain(A) + gain(B)` for overlapping layers and when at least one combination (e.g. add an unaided self-refine loop) is **≤ the best single layer** — demonstrating sub-additivity and interference with confidence intervals that exclude additivity. **For seed variance:** run the *identical* configuration under ≥10 seeds and report the standard deviation; the warning is vindicated when that std is comparable to or larger than typical published "+1-2 point" gains, proving single-run claims in that band are unfalsifiable. **For the paired-test power claim:** show that the paired bootstrap CI on the same data is tighter than the unpaired CI, justifying the fixed-query-set design.

## Sources

- McNemar (1947) — paired binary significance test on discordant pairs; standard for correct/incorrect flips between two models on the same items.
- Wilcoxon (1945) signed-rank / paired *t*-test — paired continuous-metric significance; Efron & Tibshirani, *An Introduction to the Bootstrap* (1993) — paired bootstrap CIs for arbitrary metrics.
- Huang, Chen, Mishra et al., *Large Language Models Cannot Self-Correct Reasoning Yet*, arXiv:2310.01798 — unaided self-correction can *worsen* reasoning; the canonical destructive-interference / non-additivity result for stacked self-refine loops.
- Wang et al., *Self-Consistency Improves Chain of Thought Reasoning*, arXiv:2203.11171 — gains plateau (~N≈8), an empirical case of diminishing returns under stacking/scaling.
- Mirzadeh et al. (Apple), *GSM-Symbolic*, arXiv:2410.05229 — large score swings from name/number perturbation, i.e. variance/robustness that single-run, single-seed evals hide.
- Reproducibility / prompt-sensitivity literature: e.g. Sclar et al., *Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design* (FormatSpread), arXiv:2310.11324 — multi-point swings from format/seed alone, motivating multi-seed reporting with CIs. *Caveat:* the magnitude is model- and task-specific; always measure it for your own setup rather than assuming a fixed band.
- Repo (prior art): `Wizard_Erasmus` `analyze_git_diff` / `smart_test` and `Cognos` evidence-fusion verdicts — working per-change comparison gates against a prior baseline.
