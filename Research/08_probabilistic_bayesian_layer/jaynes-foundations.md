# Jaynes Foundations: Probability as the Logic of a Frozen Reasoner

## What it is

A frozen local LLM is an extraordinary pattern-completer with **no native belief state**. It emits tokens and a softmax distribution over the next token, but that distribution is not a calibrated statement about *how strongly the system should believe its own answer* — it is systematically over-confident (Guo et al. 2017) and, after RLHF, badly distorted (Tian et al. 2023). The Jaynes-foundations layer supplies the missing ingredient: a **principled calculus for plausible reasoning** that turns whatever evidence the system can extract — token logprobs, agreement across samples, retrieval hits, verifier verdicts — into a single, reason-about-able number on a linear scale, and that prescribes *exactly* how to combine and update those numbers.

E. T. Jaynes' *Probability Theory: The Logic of Science* (2003) is the canonical source. Its central claim is radical and exactly what we need here: **the rules of probability are not merely rules for frequencies of random variables — they are the unique consistent rules for conducting inference (plausible reasoning) of any kind** (Jaynes Preface; "probability theory as extended logic"). If you accept a handful of common-sense desiderata about how degrees of plausibility should behave, then — by the consistency theorems of R. T. Cox (1946) layered on top of Pólya's qualitative conditions — *any* scheme for representing and updating plausibility that disagrees with the product and sum rules will provably generate inconsistencies (Jaynes Ch. 1-2). For a frozen model this matters because we are *bolting an inference engine onto the outside* of an oracle whose internal numbers we cannot trust; Jaynes tells us the engine's arithmetic is not a free design choice — it is forced.

## How it works

**1. The robot and the desiderata.** Jaynes frames the whole theory around an imaginary **reasoning robot** (Ch. 1.4, "Introducing the robot") that must assign real-number degrees of plausibility `(A | B)` — "how plausible A is, given that B is known." The robot is constrained by three desiderata (Ch. 1.7): (I) degrees of plausibility are real numbers; (II) it reasons in *qualitative correspondence with common sense* (more supporting evidence ⇒ higher plausibility, monotonically); (III) it is **consistent** — if a conclusion can be reached more than one way, every way yields the same value; it uses all the evidence; and equivalent states of knowledge get equal plausibility. This robot is the direct ancestor of the [[jaynes-robot-inference-engine]] metaphor and of the "explicit external controller" the synthesis insists on: the belief logic lives *outside* the prompt, in code we can audit, never as an in-context self-judgement the model grades for itself.

**2. The product and sum rules.** Cox's theorem (Jaynes Ch. 2) shows the desiderata force, up to a monotone rescaling into ordinary probabilities `p ∈ [0,1]`:

- **Product rule:** `p(AB | C) = p(A | C) · p(B | AC)`. Conjunction decomposes into a chain of conditionals.
- **Sum rule:** `p(A | C) + p(¬A | C) = 1`. A proposition and its negation exhaust the probability mass.

From these two, **Bayes' theorem** is a one-line corollary: `p(H | D) = p(H) · p(D | H) / p(D)` — posterior ∝ prior × likelihood. Everything the probabilistic layer does (calibration, fusion, abstention) is an application of these two rules; nothing in the layer is ad hoc.

**3. Odds and the decibel form (the distinctive device).** Bayes' theorem in *odds* form is multiplicative, so taking logs makes it **additive** — the single most useful trick for an evidence-accumulating wrapper. Define odds `O(H) = p(H) / (1 − p(H))`. Then for evidence `E`:

```
O(H | E) = O(H) · [ p(E | H) / p(E | ¬H) ]          # posterior odds = prior odds × likelihood ratio
log O(H | E) = log O(H) + log [ p(E | H) / p(E | ¬H) ]
```

Jaynes (Ch. 4, "Elementary hypothesis testing", the Mrs. Stewart ESP example) measures these log-odds in **decibels**: `e(H) = 10 · log10[ O(H) ]`, and likewise each piece of evidence contributes `10 · log10[ p(E|H)/p(E|¬H) ]` **decibels of evidence**. Concrete anchors on this scale:

| probability `p` | odds | decibels |
|---|---|---|
| 0.5 | 1 : 1 | 0 dB |
| 0.33 | 1 : 2 | −3 dB |
| 0.67 | 2 : 1 | +3 dB |
| 0.91 | 10 : 1 | +10 dB |
| 0.99 | 100 : 1 | +20 dB |
| 0.999 | 1000 : 1 | +30 dB |

So **−3 dB ≈ 50% odds (a coin-flip-ish update), +10 dB = a 10× swing in belief, +20 dB = 100×, +30 dB = 1000×** — exactly the legend the local prior art prints (`Cognos/src/core/probability.cpp`; `Wizard_Erasmus` `bayesian_confidence`'s `jaynes_note`). Independent pieces of evidence simply *add their decibels to a running ledger*; the answer/abstain gate is a threshold on the ledger (developed in [[confidence-in-decibels]] and [[evidence-fusion]]). The decibel scale's virtue is psychological-ergonomic: it is *linear and unbounded*, so a human or a controller can reason about "this retrieval hit is worth about +6 dB, that contradicting sample is −4 dB" far more naturally than about products of probabilities crowding against 0 or 1.

**4. Maximum-entropy priors.** Bayesian updating needs a prior, and Jaynes' answer (Ch. 11, "Discrete prior probabilities: the entropy principle", building on Shannon's theorem 11.3) is the **Principle of Maximum Entropy**: choose the prior that maximizes Shannon entropy subject to the constraints you actually know, and *nothing more*. MaxEnt "creates a model out of our data" that is maximally non-committal about everything unstated — it "protects us against drawing conclusions not warranted by the data" (Jaynes Preface). For the augmentation layer this is the formal license for the **uninformative default**: before any signal arrives, a proposition sits at `p = 0.5` (0 dB) — precisely the initialization in the Cognos `BeliefEngine` (`probability_of` returns 0.5 for an unseen proposition) and the `prior_db = 0.0` default in Wizard's `bayesian_confidence`. MaxEnt says that default is not laziness; it is the *correct* state of maximal ignorance.

## Cost / quality & when to use

The Jaynes layer is **almost free at runtime** — it is arithmetic on numbers other layers already produced (a few multiplies/adds and a logarithm per decision; the Cognos `prob_to_db` is literally one `std::log10`). Its cost is *conceptual* and *one-time*: you must define the propositions, decide what counts as a unit of evidence, and (critically) ground the numbers empirically via calibration ([[calibration-and-uncertainty.md]]) — raw LLM logprobs plugged in unscaled will give a beautifully consistent but *wrong* ledger.

The quality payoff is not a benchmark accuracy bump per se; it is **a correct, auditable, composable belief substrate**. Concretely it buys: (a) a linear confidence axis on which thresholds are interpretable and tunable; (b) a *forced* combination rule, so multi-signal fusion can't be invented ad hoc and silently double-count; (c) a defensible "I don't know" line. Use it whenever the system must *act* on its beliefs (abstain, escalate, choose a tool, gate a destructive action) rather than merely emit text.

**Honest limits.** (1) Jaynes' rules are correct *given* the inputs; they cannot conjure calibration the inputs lack — garbage-in still gives garbage-out, just consistently. (2) The decibel-additivity trick assumes **conditionally independent** evidence; samples drawn from *one* frozen model are strongly correlated, so naively adding their decibels over-counts and yields over-confidence — the central caveat carried into [[evidence-fusion.md]] (this is also the inbox's first open question: a cheap effective-sample-size discount). (3) MaxEnt needs a well-defined sample space; for open-ended generation "the space of possible answers" is not cleanly enumerable, which is exactly why semantic-clustering ([[calibration-and-uncertainty.md]]) is needed to *construct* a usable space before the rules can bite. (4) Jaynes is a normative theory of *ideal* inference; the LLM is not an ideal sensor, so the layer is only as honest as its weakest calibrated signal.

## How it augments a FROZEN local LLM

This doc defines the **logic of band L5** (probabilistic belief + abstain) in the L0-L7 stack — the band the whole `08` group occupies. It adds **no weights and no extra forward passes of its own**; it is a thin computational shell that:

- **reads** the upstream signals — calibrated logprobs (L1 decoding), retrieval evidence (L2/L4), reasoning-sample agreement (L3), verifier verdicts (L4) — each expressed as a plausibility or a likelihood ratio;
- **maintains** a belief ledger per proposition in decibels (the `confidence_db` field of Cognos' `Belief`; the running `posterior_db` of Wizard's `bayesian_confidence`);
- **applies** the product/sum/Bayes rules to update it, and a MaxEnt-default prior to initialize it;
- **writes** a single fused confidence + a verdict downward to the control loop's **decide** step ({answer | escalate & loop | abstain}) and into memory (L6) as the epistemic-status tag on whatever gets stored.

Adjacent-layer interactions: it is *downstream* of every signal-producing band and *upstream* of routing (L7) — a low ledger triggers escalation to a larger model or more samples; a ledger that clears the bar releases the answer; one that straddles the bar triggers abstention. It is the formal heart that [[calibration-and-uncertainty.md]] grounds, [[evidence-fusion.md]] operationalizes as a fusion engine, and [[confidence-in-decibels.md]] turns into the concrete dB gate.

## Connections

- [[calibration-and-uncertainty.md]](./calibration-and-uncertainty.md) — empirically grounds the plausibilities this calculus consumes; without it the ledger is consistent but mis-scaled.
- [[evidence-fusion.md]](./evidence-fusion.md) — operationalizes the additive log-odds rule as a multi-signal fusion engine, with the correlation discount Jaynes' independence assumption demands.
- [[confidence-in-decibels.md]](./confidence-in-decibels.md) — turns the decibel ledger into the runtime "know-what-you-don't-know" abstention gate.
- [[../07_neurosymbolic_and_verification/argumentation-and-defeasible.md]](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md) — the symbolic complement: defeaters and grounded extensions are the logical-attack counterpart to probabilistic down-weighting; both feed the same belief node.
- [[../07_neurosymbolic_and_verification/program-aided-and-solvers.md]](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) — the Cognos ProbLog bridge (`src/logic/problog_bridge.{h,cpp}`) lets the same belief atoms be queried symbolically.
- [[../01_inference_time_reasoning/self-consistency-and-ensembles.md]](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — self-consistency's vote share is the canonical multi-sample evidence this calculus fuses.
- **§16 metaphor:** [[../16_metaphors_and_analogies/jaynes-robot-inference-engine.md]](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) — the reasoning *robot* whose consistency desiderata are the design constraints on the belief layer.
- **§15 prior art:** [[../15_prior_art_local_repos/cognos.md]](../15_prior_art_local_repos/cognos.md) — `Cognos/src/core/probability.cpp` realizes `prob_to_db`, `update_belief` (the sum rule), and `get_evidence_weight` (the dB likelihood ratio) literally.
- [prompt compression](../12_context_management/prompt-compression.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)
- [calibration and selective eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)
## How to measure it

The Jaynes layer's central claim is *"a calibrated decibel ledger is a usable, honest confidence signal."* The proof is a **reliability/selective-prediction evaluation** ([[../18_evaluation_and_measurement/calibration-and-selective-eval.md]]): on a held-out QA set (e.g. TriviaQA or GSM8K with checkable answers), bin predictions by their ledger-implied probability and plot a **reliability diagram**; the dB layer earns its keep iff **Expected Calibration Error (ECE)** of the fused-and-calibrated confidence is materially lower than raw-logprob confidence, and iff the **risk-coverage curve** (accuracy on the answered subset as a function of coverage, gated by the dB threshold) dominates the no-confidence baseline. The decisive comparison is *ledger-with-calibration* vs *ledger-from-raw-logprobs* vs *no-confidence* on the same fixed query set and seed — isolating that the *combination logic plus grounding*, not any single signal, is what produces the honest curve.

## Sources

- **E. T. Jaynes, *Probability Theory: The Logic of Science*, Cambridge University Press, 2003** — on disk at `Books/JaynesProbabilityTheory.txt` (front matter + Part I excerpt). Ch. 1 (plausible reasoning, the robot, desiderata; §1.4, §1.7); Ch. 2 (product rule §2.1, sum rule §2.2); Ch. 4 (elementary hypothesis testing, odds/decibels, Mrs. Stewart §5.2 in the full text); Ch. 11 (maximum entropy, Shannon's theorem §11.3). *Caveat:* the on-disk file is an excerpt — its table of contents lists the decibel-bearing Ch. 4 material, but the worked decibel passage itself lives in the full edition; the dB device is reproduced faithfully from the canonical text and matches the local implementations below.
- **R. T. Cox, "Probability, Frequency and Reasonable Expectation," *Am. J. Phys.* 14 (1946) 1-13** — the consistency theorem underpinning the product/sum rules (cited throughout Jaynes Ch. 1-2).
- **G. Pólya, *Mathematics and Plausible Reasoning*, Princeton, 1954** — the qualitative desiderata Jaynes formalizes.
- **C. E. Shannon, "A Mathematical Theory of Communication," *Bell Syst. Tech. J.* 27 (1948)** — entropy, the basis of the MaxEnt prior (Jaynes §11.3).
- **Guo, Pleiss, Sun, Weinberger, "On Calibration of Modern Neural Networks," ICML 2017, arXiv:1706.04599** — modern nets (and LLM softmaxes) are over-confident; motivates grounding the plausibilities.
- **Tian et al., "Just Ask for Calibration," EMNLP 2023, arXiv:2305.14975** — RLHF distorts logprobs; the input numbers cannot be trusted unscaled.
- **Repo (prior art):** `Cognos/src/core/probability.cpp` — `JaynesianConfidence::prob_to_db` = `10·log10(p/(1−p))`; `update_belief` = `prior_db + evidence_db` (additive log-odds = the sum/product rule in dB); `get_evidence_weight` = `10·log10(L_H/L_¬H)`; `BeliefEngine` Beta(α,β) posteriors. `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` — `bayesian_confidence()` with `jaynes_note: "Evidence in decibels: +10db=10:1 odds, +20db=100:1, +30db=1000:1"`.
