# Dual-Process Theory (System 1 / System 2) as a Fast Path + Deliberation Controller

## 1. The source idea

Daniel Kahneman's *Thinking, Fast and Slow* popularizes a distinction developed across decades of cognitive psychology (Stanovich & West, Evans, Sloman): the mind runs **two modes of processing**. **System 1** is fast, automatic, parallel, effortless, associative, and *always on* — it produces an answer to almost any prompt instantly, but it is biased, overconfident, and substitutes easy questions for hard ones (the "what you see is all there is" / WYSIATI failure). **System 2** is slow, serial, effortful, deliberate, and *lazy* — it is invoked only when System 1 hits something it cannot resolve, and it can monitor, override, and correct System 1, but it costs scarce attention and is therefore rationed. The central economic claim is that cognition is a **budgeted resource**: you cannot afford to run System 2 on everything, so the brain spends deliberate effort *selectively*, triggered by signals of difficulty, novelty, conflict, or low confidence.

(There is no dedicated cognitive-psychology volume in this repo's `Books/`; this doc draws on Kahneman's framework as canonical cognitive science and on the inbox's LLM-mapping literature — *Reasoning on a Spectrum* arXiv:2502.12470, *Think More, Hallucinate Less* arXiv:2501.01306, *DynamicMind* arXiv:2506.05936.)

The metaphor's force for our problem: **a frozen LLM, in a single forward pass, is almost exactly System 1.** It is fast, parallel, associative, fluent, and confidently wrong on the hard cases. Chain-of-thought, self-consistency, search, verification, and tool-calls are the *effortful, serial* operations that constitute System 2. Crucially, you do not get System 2 by changing the model's weights — you get it by **wrapping the frozen System-1 engine in a deliberation controller** that decides, per input, how much slow processing to spend. You are not making the model smarter; you are giving it a prefrontal cortex.

## 2. The mapping

| Cognitive-science concept | Concrete LLM-augmentation mechanism |
|---|---|
| System 1: fast, automatic, parallel, always-on intuition | A single greedy/low-temperature forward pass of the frozen model — one decode, no scaffolding |
| System 2: slow, serial, effortful deliberation | A CoT / decompose / self-consistency / search / verify pipeline run *over* the frozen model (L3–L4) |
| System 2 is *lazy* and *rationed* (scarce attention) | A **difficulty router** that invokes the expensive path only when warranted ([[model-routing]], L7) |
| The trigger to engage System 2 (difficulty, conflict, surprise, low confidence) | A cheap probe: input length, a small embedding classifier, first-token entropy, or a draft-then-confidence check ([[metacognition]] gate) |
| Cognitive effort as a budgeted resource | A **token/latency budget** the controller allocates per query (CFS/cgroups analogy in [[operating-systems]]) |
| System 2 monitors & overrides System 1 | A verifier/critic pass that can reject the draft and re-run ([[self-verification]], L4) |
| "Good enough" stopping (bounded rationality, Simon) | A **satisficing stop-rule**: halt the iterative path once a quality threshold is met |
| Knowing you are unsure (metacognitive monitoring) | A calibrated confidence estimate gating {emit \| verify \| escalate \| abstain} |

## 3. What it donates

The single reusable design move is the **difficulty-conditioned compute router**: *spend deliberation only where it pays.* This is the controller that sits at the very front of the §17 outer loop (the **route** step, feeding L7 → L3). The router reads a cheap difficulty signal and chooses a path on a spectrum from "one forward pass" to "CoT" to "self-consistency@N" to "tree-search + verification + debate." The payoff is asymmetric: on a mixed workload where most queries are easy, you keep System-1 latency for the majority and pay System-2 cost only for the hard minority — large token/latency savings **at equal or better accuracy**.

Two corollary moves come bundled, both feeding the controller (§17's **decide** step): (a) a **satisficing stop-rule** (Simon's bounded rationality — stop at "good enough," do not maximize), which converts every unbounded scaling scheme into an adaptive, budgeted one; and (b) a **metacognitive confidence gate**, which is the signal the router and stop-rule consume. Together they are the "central executive" deciding *how much of the cognitive loop to run* for each input.

## 4. Where it cashes out

This framing is the motivating story behind several technique docs:

- **[[test-time-compute-scaling]]** (§01) — Snell et al. (arXiv:2408.03314) show *difficulty-adaptive* allocation of test-time compute can let a smaller model beat a 14× larger one; that is dual-process routing made quantitative. The dual-process lens explains *why* uniform max-scaling is wrong: you are paying System-2 cost on System-1-easy inputs.
- **[[model-routing]]** and **[[cascades-and-frugality]]** (§11) — RouteLLM-style difficulty dispatch and FrugalGPT cascades are the engineering realization of "engage System 2 selectively."
- **[[self-consistency-and-ensembles]]** (§01) — the ReASC adaptive-stop result (same quality at ~−70% cost) *is* the satisficing stop-rule.
- **[[predictive-processing-free-energy]]** (sibling) — supplies a concrete, free trigger signal (surprisal/variance) for *when* System 2 should fire.
- **[[cognitive-architectures]]** (sibling) — SOAR/ACT-R formalize the same fast-procedure-vs-deliberation split (production firing vs impasse-driven subgoaling) and add the *chunking* path that turns a System-2 result into a future System-1 reflex.
- **[[calibration-and-uncertainty]]** (§08) — the metacognitive gate needs a *calibrated* confidence signal; that is the Jaynes/conformal machinery.

## 5. Honest limits

The analogy breaks in instructive places, and each break is a real negative result:

- **Forcing System 2 can make answers *worse*, not just slower.** Overthinking simple questions is a documented failure: pushing a CoT/deliberate path on easy inputs wastes 5–20× tokens *and* can talk the model out of a correct intuition into a wrong one (the inbox's dual-process sources flag this directly). The gain is in the **switch**, never in "always slow."
- **The deepest break: the model does not engage System 2 on its own.** In humans, low confidence *automatically* recruits effort. In LLMs it does **not** — *LLMs Know When They Know, but Do Not Act on It* (arXiv:2605.14186) shows models can report calibrated uncertainty yet **fail to spontaneously think harder**. This "knowing–doing gap" means the dual-process controller must be an **explicit external layer**, not an in-prompt instruction to "engage System 2 if unsure." This is the single most important caveat in this whole group.
- **Unaided "slow" iteration is not reliably corrective.** Huang et al. (arXiv:2310.01798) show *unaided* self-correction can *degrade* reasoning — System 2 helps only when it brings an *external* check (a verifier, a tool, retrieval), not merely more self-talk. So "deliberation" must mean *grounded* deliberation.
- **The two-system story is a simplification even in psychology** (the field debates whether it is two discrete systems or a continuum of automaticity). For us this is fine — we treat it as a *spectrum* of compute (arXiv:2502.12470's framing), not a binary — but it warns against reifying a hard "fast brain / slow brain" boundary.
- **The trigger signal is imperfect.** Confident hallucinations have *low* surprisal and *high* verbalized confidence, so a difficulty router keyed on confidence will route some wrong-but-confident inputs to the cheap path. This is why the gate needs a *complementary* grounding signal (retrieval consistency), not confidence alone.

## 6. Source

- Daniel Kahneman, *Thinking, Fast and Slow* (2011) — the canonical dual-process synthesis (System 1/2, WYSIATI, effort as a scarce resource). Also Stanovich & West (2000); Evans (2008) dual-process review. *Not present as a `Books/` file*; cited as foundational cognitive science.
- *Reasoning on a Spectrum: Aligning LLMs to System 1 and System 2* — arXiv:2502.12470. The spectrum (not binary) framing.
- *Think More, Hallucinate Less: Mitigating Hallucination via Dual Process of Fast and Slow Thinking* — arXiv:2501.01306.
- *DynamicMind: A Tri-Mode Thinking System for LLMs* — arXiv:2506.05936 (fast/normal/slow modes; the router idea extended).
- *LLMs Know When They Know, but Do Not Act on It: A Metacognitive Harness for Test-time Scaling* — arXiv:2605.14186 (the knowing–doing gap; **caveat**: motivates an external controller).
- *Bounded Rationality for LLMs: Satisficing Alignment at Inference-Time* — arXiv:2505.23729 (Simon's satisficing as a stop-rule).
- S. Snell et al., *Scaling LLM Test-Time Compute Optimally...* — arXiv:2408.03314 (difficulty-adaptive allocation; **caveat**: the o1/R1 long-thinking variant needs *training*, a boundary case).
- J. Huang et al., *Large Language Models Cannot Self-Correct Reasoning Yet* — arXiv:2310.01798 (**caveat**: unaided self-correction degrades reasoning).

## Connections

- Sibling cog-sci docs: [predictive-processing-free-energy](predictive-processing-free-energy.md) (the trigger signal), [cognitive-architectures](cognitive-architectures.md) (impasse/chunking formalization), [global-workspace-and-blackboard](global-workspace-and-blackboard.md) (what the slow path coordinates).
- Technique docs this informs: [test-time-compute-scaling](../01_inference_time_reasoning/test-time-compute-scaling.md), [self-consistency-and-ensembles](../01_inference_time_reasoning/self-consistency-and-ensembles.md), [model-routing](../11_routing_cascades_ensembles/model-routing.md), [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md), [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) (Huang caveat).
- Confidence machinery: [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md).
- §16 metaphor: [time-and-mind](../16_metaphors_and_analogies/time-and-mind.md) (Camus/Sisyphus ↔ bounded rationality & graceful abstention; Bergson *durée* ↔ latency-aware compute).
- §14 systems metaphor: [operating-systems](../14_systems_software_lessons/operating-systems.md) (CFS/cgroups ↔ token budgeting the deliberation path).
- Realized in §17: the **route** and **decide** steps of [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md); placed in the stack by [proposed-architecture](../17_synthesis_architecture/proposed-architecture.md) (L7 router → L3 reason).
- [cognos](../15_prior_art_local_repos/cognos.md)
- [wizard erasmus](../15_prior_art_local_repos/wizard-erasmus.md)
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)