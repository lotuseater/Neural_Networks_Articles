# Mixture-of-Agents & Cheap Ensembling: When Ensembling Pays

## What it is

**Ensembling** aggregates several model outputs into one better answer. Two flavors matter for a frozen local model. **Self-Consistency** is the cheap, flat version: sample *k* diverse chain-of-thought paths from one model and **majority-vote** the final answer (Wang et al., arXiv:2203.11171) — **+17.9% GSM8K, +12.2% AQuA, +11.0% SVAMP, +6.4% StrategyQA** over greedy CoT, no extra weights. **Mixture-of-Agents (MoA)** is the deep, expensive version: a *layered* architecture where multiple agents each read **all** previous-layer outputs as context, refine, and a final aggregator synthesizes (Wang et al., arXiv:2406.04692) — an open-source MoA scores **65.1% vs GPT-4 Omni's 57.5% on AlpacaEval 2.0**. The unifying insight: models **improve when shown peers' drafts**, even drafts from weaker models. The unifying *danger*, and the reason this doc leads with caveats: **the gains are non-additive and fragile** — more agents is not monotonically better, a single bad agent can collapse the ensemble, and the latency cost is the heaviest in this whole group. For a frozen local model the winning move is usually **Self-MoA** (one strong model, many diverse samples, one aggregation) rather than a literal multi-model crowd, because it captures most of the gain at one model's footprint while sidestepping the failure modes below.

## How it works

**Self-Consistency.** Decode `k` samples at temperature > 0 (diverse reasoning paths), extract each final answer, return the **mode**:
```
# Self-consistency, schematic — NOT runnable system code
answers = [extract_final(sample_cot(query, temperature=0.7)) for _ in range(k)]
return majority_vote(answers)        # plurality of the FINAL answer
```
It works only when answers are **aggregatable** (a discrete, comparable final value — arithmetic, multiple-choice, a normalized string). It is a **Raft-style quorum vote over independent reasoning replicas**: the correct answer is reached by many paths, wrong answers scatter, so the mode concentrates on truth. Returns **diminish past ~10-40 samples** and the cost is **linear in k** (5-40× a single decode) — which is why adaptive variants exist.

**Adaptive-Consistency / early-stopping.** Sample one-by-one and **stop once agreement is statistically decisive** — a Beta/Dirichlet stopping rule or a fixed-window agreement check — so easy queries stop after 2-3 samples and only hard ones spend the full budget. Adaptive-Consistency (Aggarwal et al., arXiv:2305.11860): **up to 6.0× fewer samples at <0.1% average accuracy drop**; ESC cuts samples **up to 80%**; Difficulty-Adaptive SC (arXiv:2408.13457) allocates the sample budget by per-query difficulty. This converts Self-Consistency's flat `k×` cost into **difficulty-proportional** cost — it is the literal "early-quorum termination" of the voting analogy, and the cleanest in-one-model realization of "allocate compute by difficulty."

**Mixture-of-Agents.** Stack `L` layers of `n` agents. Layer-1 agents each answer the query independently. Each subsequent layer's agents receive the query **plus the concatenated outputs of the previous layer** and produce a refined answer; a final aggregator collapses the last layer to one response:
```
# MoA, schematic — NOT runnable system code
outs = [agent(query) for agent in layer[0]]
for layer_k in layers[1:]:
    outs = [agent(query, peer_drafts=outs) for agent in layer_k]  # see ALL peers
return aggregator(query, peer_drafts=outs)
```
The mechanism exploits **collaborativeness**: even when a peer draft is individually weaker, exposing an agent to it improves the refinement. **Self-MoA** replaces the multi-model crowd with **repeated samples from a single strong model** (diverse via temperature/personas/prompt variants) plus one aggregation pass.

## Cost / quality & when to use — and when it backfires

This is the group's most cost-heavy family, and its honesty section is the point.

**Self-Consistency:** the single biggest no-retrain quality lever for *reasoning* — but only for **aggregatable** answers (poor fit for open-ended generation, where there is no "mode" to vote on) and with **diminishing returns past ~10-40 samples**. Always pair it with adaptive stopping; flat `k=40` is almost always wasteful.

**Mixture-of-Agents:** strong on instruction-following/chat (AlpacaEval, MT-Bench), but carries **documented negative results** that bound the hype:
- **Self-MoA beats classical multi-model MoA** by **~6.6% on AlpacaEval** and **~3.8% across MMLU/CRUX/MATH** (Li et al., *Rethinking Mixture-of-Agents* / the Self-MoA line). Mixing in weaker models often *hurts*; concentrating on your strongest sampler usually wins. For a single local model this is the decisive result: you already *have* only one model, and that is frequently the better configuration anyway.
- **A single deceptive/bad agent collapses the ensemble**: AlpacaEval win-rate drops **49.2% → 37.9%** when one agent is adversarial or low-quality (the "selection bottleneck," arXiv:2603.20324). The aggregator cannot reliably filter a confident wrong peer — ensembling is **not** robust to a bad member.
- **Latency is brutal:** **~4.07× latency serial, ~2.24× parallel**, plus N-model token cost. **Time-to-first-token is especially bad** because the first emitted token must wait for the *last* layer to finish — disqualifying for interactive/streaming use.

**The non-additivity warning (critical for the whole corpus).** Stacking ensembling on top of other gains does **not** add linearly. Self-Consistency on a model already boosted by good prompting recovers *less* than its standalone +17.9%; MoA over already-strong agents can saturate or regress. This is the headline caveat the evaluation group must enforce: **you cannot sum the published deltas of stacked techniques** ([[../18_evaluation_and_measurement/ab-testing-and-ablations]]).

**When it wins:** Self-Consistency for arithmetic/logic/multiple-choice with a verifiable discrete answer; (Self-)MoA for squeezing chat/instruction quality from local models when latency is *not* binding and you can afford the token multiplier. **When it loses:** open-ended generation (nothing to vote on), latency-sensitive paths (TTFT), any setting where an unreliable agent might enter the pool, and whenever the cheaper difficulty-gated effort ladder ([[cascades-and-frugality]]) already clears the quality bar.

## How it augments a FROZEN local LLM

Ensembling is the **high-effort tier of band L3 (reasoning)**, orchestrated by the L7 router — it adds a **sampler + aggregator** loop around the frozen model and touches no weights. It **reads** the query (and, for adaptive stopping, the running set of sampled answers); it **writes** the voted/synthesized answer plus an *agreement signal* that doubles as a confidence estimate (high disagreement = low confidence → escalate or abstain, feeding L5 — [[../08_probabilistic_bayesian_layer/calibration-and-uncertainty]]). The frozen model is invoked `k` times (Self-Consistency) or `L×n` times (MoA), always unchanged. The crucial composition: **ensembling must be difficulty-gated, not always-on** — the router ([[model-routing]]) escalates only hard/low-confidence queries *into* the `k`-sampling tier; easy ones get greedy decoding. This is the bridge that makes an otherwise prohibitively expensive technique affordable: spend the `k×` budget only where the cascade's confidence gate says it's needed. In the outer loop (§17), self-consistency's vote-agreement is *also* the verify/fuse signal, closing the loop between reasoning and the escalation decision.

## Connections

- Sibling: [model-routing](model-routing.md) — gates *which* queries get the expensive ensembling tier.
- Sibling: [cascades-and-frugality](cascades-and-frugality.md) — self-consistency agreement is a cascade escalation signal; ensembling is a cascade's top tier.
- Sibling: [skill-and-adapter-routing](skill-and-adapter-routing.md) — an alternative "ensemble of skills" via multiple LoRAs instead of multiple samples.
- [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — the §01 home of Self-Consistency / Debate / MoA as reasoning techniques (this doc is the routing/cost-allocation lens on the same methods).
- [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) — vote-agreement / semantic entropy as the confidence signal.
- [self-verification](../07_neurosymbolic_and_verification/self-verification.md) — a verifier can replace/augment majority vote when answers aren't cleanly aggregatable.
- [global-workspace-and-blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md) — MoA's "every agent sees all peer drafts" is a blackboard/global-workspace.
- [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — the **§16 metaphor**: summing over many reasoning paths is a Feynman path-integral; majority vote = the dominant-amplitude path. (Also: quorum/Raft consensus over reasoning replicas.)
- **§18 measure:** [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) — enforces the non-additivity caveat.
- [evidence fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md)
## How to measure it

The central claim — "ensembling lifts quality" — is cheap to *assert* and easy to *over-credit*, so measurement must control three things. (1) **Quality vs k curve** on an aggregatable benchmark (GSM8K/AQuA for Self-Consistency; AlpacaEval/MT-Bench for MoA): plot accuracy/win-rate against samples to *locate the diminishing-returns knee* (~10-40) and to prove adaptive stopping recovers the quality at a fraction of the samples (target: Adaptive-Consistency's 6× fewer samples, <0.1% drop). (2) **The non-additivity ablation** ([[../18_evaluation_and_measurement/ab-testing-and-ablations]]): measure the ensembling delta *standalone* and *on top of* prompting/retrieval/steering on the **same fixed query set with seed-variance error bars**; the stacked delta will be smaller than the sum — report the gap. (3) **The robustness stress test for MoA**: inject one deliberately low-quality/deceptive agent and measure the win-rate collapse (expect the ~49%→38% effect) to quantify the selection-bottleneck fragility before trusting any multi-agent pool. Always report **cost** alongside quality (samples × tokens, and TTFT/latency on the target hardware) so the ROI is a Pareto point, not a bare accuracy number ([[../18_evaluation_and_measurement/cost-quality-and-latency-eval]]).

## Sources

- Wang et al., *Self-Consistency Improves Chain of Thought Reasoning in Language Models*, arXiv:2203.11171. +17.9% GSM8K / +12.2% AQuA / +11.0% SVAMP / +6.4% StrategyQA over greedy CoT. **Caveat:** aggregatable answers only; diminishing returns past ~10-40 samples; `k×` cost.
- Aggarwal et al., *Let's Sample Step by Step: Adaptive-Consistency*, arXiv:2305.11860. Up to 6.0× fewer samples at <0.1% accuracy drop. With *Difficulty-Adaptive Self-Consistency*, arXiv:2408.13457 (per-query budget allocation). **Caveat:** still answer-aggregatable tasks only.
- Wang et al., *Mixture-of-Agents Enhances Large Language Model Capabilities*, arXiv:2406.04692. Open-source MoA 65.1% vs GPT-4 Omni 57.5% on AlpacaEval 2.0. **Caveat:** ~4.07× serial / ~2.24× parallel latency + N-model token cost; high TTFT (first token waits for the last layer).
- *Rethinking Mixture-of-Agents / Self-MoA* (Self-MoA beats multi-model MoA by ~6.6% AlpacaEval, ~3.8% across MMLU/CRUX/MATH). **Negative result** favoring single-model ensembling.
- *When Agents Disagree: the Selection Bottleneck*, arXiv:2603.20324. One deceptive agent collapses AlpacaEval win-rate 49.2% → 37.9%. **Caveat:** ensembling is not robust to a bad member.
