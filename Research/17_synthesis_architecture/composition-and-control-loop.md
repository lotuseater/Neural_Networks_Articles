# Composition and the Control Loop: The Outer Loop That Makes a Frozen Model Act

## Why a loop, and why it must be external

The eight bands of `../17_synthesis_architecture/proposed-architecture.md` are inert until something *drives* them — admits a request, picks a budget, assembles context, runs reasoning, checks it, weighs the evidence, and then commits to an action. That driver is the **outer control loop**, and the single most important claim of this corpus is that the loop's *decision* step must be an **explicit, external controller**, never an in-prompt self-judgment by the frozen model. This is how the architecture closes what the cognitive-architecture literature (`../13_cognitive_science_framings/cognitive-architectures.md`) calls the **knowing-doing gap**: a model can *represent* "I'm unsure" in its activations or even verbalize it, yet still emit a fluent, confident wrong answer, because nothing structurally couples that internal signal to its behavior. A frozen model has no native "I don't know" reflex and no native "think harder" reflex. The control loop supplies both by reading a *calibrated number* out of the belief band (L5) and *thresholding it from outside the model* — turning "knowing" (a dB ledger) into "doing" (answer / escalate / abstain). The loop is the conductor; the model is one instrument it cues.

## The loop, step by step

The canonical cycle the architecture commits to:

> **admit** → **route** → **assemble context** → **reason** → **verify** → **fuse evidence (dB, calibrate)** → **decide {answer | escalate & loop back to route | abstain}** → **write memory** → **emit + log**

Each step maps to a band and to concrete prior-art machinery.

**1. Admit.** Before any compute, screen the request: a guardrail/safety filter (`../10_tool_use_and_agents/guardrails-and-safety-filtering.md`) rejects malformed or adversarial input (prompt injection, jailbreak, PII leakage); a *dedup/semantic-cache* check (`../04_retrieval_augmentation/semantic-and-response-caching.md`) returns a stored answer for a near-duplicate query, short-circuiting the whole loop at ~0× model cost. Admission is the cheapest possible win: the request that is answered from cache never touches L0 at all. In OS terms (`../14_systems_software_lessons/operating-systems.md`) this is the page-cache hit before the disk read.

**2. Route.** A small classifier reads the query embedding (and optionally a cheap logprob/probe signal) and predicts a *difficulty/competence* label, which it turns into a **compute budget**: which tier (local frozen model, a bigger sibling, or "more effort from the same model"), how many reasoning samples, whether to attach retrieval, and which skill/adapter to load (`../11_routing_cascades_ensembles/model-routing.md`). RouteLLM-style routing buys 2×-3.5× cost reduction at equal quality precisely because most queries are easy and should be dispatched to a near-1× path. This is the metacognitive System-1/2 decision (`../13_cognitive_science_framings/dual-process-system12.md`): the router is System 1 deciding *whether* to invoke System 2. The budget set here is the contract every downstream step honors — it is the cgroup quota / scheduler time-slice for this request.

**3. Assemble context.** Under the routed budget, the context-assembly band (L2) pages the relevant working set into the window: retrieval (`../04_retrieval_augmentation/advanced-rag.md`) pulls candidate evidence, a reranker prunes it, prompt compression (`../12_context_management/prompt-compression.md`) squeezes it to fit the budgeted token count, the working-set/eviction policy (`../12_context_management/working-set-and-eviction.md`) evicts stale slots, and the KV/prefix cache (`../06_decoding_and_speed/kv-cache-and-prompt-cache.md`) is warmed so a shared prefix is not recomputed. The assembled prompt is the *entire* world the frozen engine perceives — context assembly is where most of the leverage over a fixed model actually lives.

**4. Reason.** The decoding controller (L1) runs the frozen engine (L0) over the assembled context in the *shape* the budget specified (L3): a single greedy pass for an easy query; N=4-8 self-consistency samples for a contested one (`../01_inference_time_reasoning/self-consistency-and-ensembles.md`); a Least-to-Most or PAL decomposition for a compositional problem (`../01_inference_time_reasoning/decomposition-and-prompt-as-program.md`); a *shallow* Tree/Graph-of-Thought search only for problems that genuinely need structured exploration (`../01_inference_time_reasoning/chain-tree-graph-of-thought.md`). The loop deliberately bounds this: depth-explosion is real, and *unaided* iterative self-refinement does not reliably help reasoning (Huang 2310.01798), so "reason" produces candidates, it does not self-grade them.

**5. Verify.** The candidate(s) are checked by an **independent** signal in L4 (`../07_neurosymbolic_and_verification/self-verification.md`): a solver/interpreter executes a generated program or accepts/rejects a formal claim (`../07_neurosymbolic_and_verification/program-aided-and-solvers.md`); a CoVe pass re-answers verification questions in a *fresh context* that never sees the draft; a process-reward model scores each reasoning step; a type/grammar check rejects malformed chains (`../07_neurosymbolic_and_verification/type-checking-as-verification.md`); contradictions become *defeaters* feeding belief revision (`../07_neurosymbolic_and_verification/argumentation-and-defeasible.md`). Verification emits a *revised answer* (CoVe, Self-Debug) and/or a *score* (PRM, CodeT consensus). The independence is load-bearing: this is the step that escapes the knowing-doing gap on the *content* axis, just as decide escapes it on the *action* axis.

**6. Fuse evidence (dB, calibrate).** L5 collapses the heterogeneous signals — calibrated logprob, semantic entropy, self-consistency vote share, verifier score, retrieval support — into one **decibel ledger** via Kalman/Bayesian fusion (`../08_probabilistic_bayesian_layer/evidence-fusion.md`), with a credible interval and a top-two separation. The decibel form (`../08_probabilistic_bayesian_layer/jaynes-foundations.md`) makes the ledger *linear and auditable*: "+14 dB of evidence, a −5 dB contradicting source still leaves +9 dB, above my +6 dB bar." Calibration and conformal prediction (`../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md`) make the inputs honest so the threshold means what it says.

**7. Decide — the external controller.** The controller thresholds the fused ledger (`../08_probabilistic_bayesian_layer/confidence-in-decibels.md`):

```
if ledger_db >= θ_answer:        emit the answer                 # high confidence
elif ledger_db <= θ_abstain:     abstain / defer to human/model  # confidently uncertain
else:                            escalate: raise the budget, loop back to ROUTE
```

with an extra guard: also escalate (not emit) when the credible interval *straddles* `θ_answer` or the top-two separation is thin — i.e. abstain/escalate on *uncertain confidence*, not only low confidence. This is the realization of Cognos' working `FusionVerdict::{DeliverGroundedAnswer | ReplanBeforeAnswer | StopOrAbstain}`. The **escalate** arrow is what makes this a *loop*: it returns to step 2 with a richer budget (more samples, a bigger tier, fresh retrieval), so the system spends more only on the contested minority. Because the decision is a comparison performed *outside* the model on an *auditable number*, the system's uncertainty is wired to a real change in behavior — the knowing-doing gap is closed by construction, not by hoping the model honors an in-prompt instruction to be cautious.

**8. Write memory.** On a confident answer, L6 persists the outcome (`../05_memory_and_continual/long-term-memory-architectures.md`): the episode is stored with its dB confidence as epistemic status; if this *task type* has now been solved successfully enough times, it is **compiled into a procedure** (`../05_memory_and_continual/continual-learning-without-retrain.md`) so the next occurrence is recognized at admit/route and follows the cached steps instead of re-reasoning — the ACT-R production-compilation move, worth 10-100× on repeat tasks. Consolidation, Ebbinghaus decay, and Hebbian edge-strengthening (`../05_memory_and_continual/consolidation-and-decay.md`) keep the store from growing without bound and let frequently-co-activated memories retrieve together. This is how a frozen model "learns" between requests with no weight update.

**9. Emit + log.** The answer (or abstention) is returned, and the full trace — budget, samples, verifier scores, dB ledger, decision, latency, cost — is logged for the evaluation harness (`../18_evaluation_and_measurement/ab-testing-and-ablations.md`, `cost-quality-and-latency-eval.md`). You cannot improve, or even trust, a loop you do not measure.

## Per-request layer interaction (how the bands actually talk)

A single request is not a clean bottom-to-top sweep; it is a **descend-then-ascend** flow with one conditional back-edge:

- **Downward (control):** L7 sets the budget → L2 assembles within it → L1/L0 execute → L3 chooses the run-shape. Each lower band is *parameterized* by the band above; nothing below L7 decides its own effort.
- **Upward (evidence):** L1 emits logprobs → L3 emits sample agreement → L4 emits verifier scores → L5 fuses them into the dB ledger. Each higher band *consumes* the band below as evidence.
- **The back-edge (the loop):** L5's decide step can send control *back* to L7 (escalate), which re-enters with a larger budget. This single feedback arrow is what distinguishes a *loop* from a feed-forward pipeline, and it is the only place the system spends extra compute.
- **The two cross-cutting writes:** L5's verdict and L6's memory write are *side-effects* that outlive the request — the verdict becomes the stored answer's confidence, and a successful trace becomes a cached procedure. These are what make the *next* request cheaper, closing the loop in time as well as in space.

Activation steering (`../03_activation_representation_engineering/representation-engineering-survey.md`) threads through this flow as an L7-controlled, L1-acting overlay: its **read** (RepReading a concept level) feeds L5 as a live belief signal, its **write** (a gated vector-add) shapes L1, and its **fallback** (post-steer monitor still bad → abstain/escalate) is literally the decide step — another component that offloads the correctness call to the *external* controller rather than trusting the model's self-report.

## Composition: why the loop, not just the parts, is the contribution

Any single band gives a modest gain; the loop is what lets them *compose without their costs compounding on every request*. Three composition principles the loop enforces:

1. **Conditional engagement.** The expensive bands (N-sample reasoning at 4-8×, solver verification, remote escalation at 5-40×) run *only* in the escalate path, gated by the dB ledger. Average latency stays near 1× because the cheap path (admit-hit, route-to-local, single pass) absorbs the easy majority; worst-case quality rises because the hard minority gets the full stack. This is the cascade economics (`../11_routing_cascades_ensembles/cascades-and-frugality.md`) generalized over the whole stack.
2. **Independence of checks.** Reasoning *proposes*; verification *disposes*; the controller *decides* — three separated roles, never one model grading itself. This is the von Neumann/Morgenstern verification-as-adversarial-game framing (`../16_metaphors_and_analogies/physics-and-games.md`) and the Cognos dual-role (proposer / critic) realized as loop structure.
3. **State that compounds.** Memory writes (L6) and the semantic cache (admit) mean the loop *amortizes* across requests: a hard query solved once becomes a cheap cache hit or a compiled procedure next time. The loop is not memoryless; it gets cheaper and more accurate on a stationary workload as its memory fills.

**Honest limit.** The loop's gains are *not additive* and can *interfere* (`../17_synthesis_architecture/open-problems.md`): a calibrated decide step is only as good as the calibration feeding it; an escalate path that loops too eagerly burns the budget routing was supposed to save; and the same consistent-falsehood blind spot defeats both verification and the gate when every signal agrees on the same wrong fact. The loop is a *policy for spending compute well*, not a guarantee of correctness — which is precisely why step 9 (measure everything) is non-optional.

## Connections

- The bands this loop drives: `../17_synthesis_architecture/proposed-architecture.md`; the adoption order: `../17_synthesis_architecture/cheap-wins-first.md`; the unresolved risks: `../17_synthesis_architecture/open-problems.md`.
- Decide/gate (L5): `../08_probabilistic_bayesian_layer/confidence-in-decibels.md`, `../08_probabilistic_bayesian_layer/evidence-fusion.md`, `../08_probabilistic_bayesian_layer/jaynes-foundations.md`, `../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md`.
- Route (L7): `../11_routing_cascades_ensembles/model-routing.md`, `../11_routing_cascades_ensembles/cascades-and-frugality.md`, `../11_routing_cascades_ensembles/skill-and-adapter-routing.md`.
- Admit/emit: `../10_tool_use_and_agents/guardrails-and-safety-filtering.md`, `../04_retrieval_augmentation/semantic-and-response-caching.md`, `../10_tool_use_and_agents/agent-loops.md`.
- Reason (L3): `../01_inference_time_reasoning/self-consistency-and-ensembles.md`, `../01_inference_time_reasoning/decomposition-and-prompt-as-program.md`, `../01_inference_time_reasoning/chain-tree-graph-of-thought.md`.
- Verify (L4): `../07_neurosymbolic_and_verification/self-verification.md`, `../07_neurosymbolic_and_verification/program-aided-and-solvers.md`, `../07_neurosymbolic_and_verification/argumentation-and-defeasible.md`.
- Assemble (L2): `../04_retrieval_augmentation/advanced-rag.md`, `../12_context_management/prompt-compression.md`, `../12_context_management/working-set-and-eviction.md`, `../06_decoding_and_speed/kv-cache-and-prompt-cache.md`.
- Write memory (L6): `../05_memory_and_continual/long-term-memory-architectures.md`, `../05_memory_and_continual/continual-learning-without-retrain.md`, `../05_memory_and_continual/consolidation-and-decay.md`.
- Steering thread: `../03_activation_representation_engineering/representation-engineering-survey.md`.
- Cog-sci basis of the loop: `../13_cognitive_science_framings/cognitive-architectures.md` (the knowing-doing gap; impasse-driven control), `../13_cognitive_science_framings/dual-process-system12.md` (route = System 1 invoking System 2), `../13_cognitive_science_framings/global-workspace-and-blackboard.md` (the shared state the loop reads/writes).
- **§16 metaphor:** `../16_metaphors_and_analogies/physics-and-games.md` (verification-as-adversarial-game), `../16_metaphors_and_analogies/jaynes-robot-inference-engine.md` (the robot's consistent decision procedure), `../16_metaphors_and_analogies/time-and-mind.md` (graceful abstention).
- **§15 prior art:** `../15_prior_art_local_repos/cognos.md` (`FusionVerdict` = the decide step; `assess_action` = the tool-gating interlock), `../15_prior_art_local_repos/wizard-erasmus.md` (`metacognitive_route`, `evidence_fusion`, `cognitive_pulse` = the route/fuse/loop controller).
- Measurement: `../18_evaluation_and_measurement/ab-testing-and-ablations.md`, `../18_evaluation_and_measurement/cost-quality-and-latency-eval.md`, `../18_evaluation_and_measurement/calibration-and-selective-eval.md`.

## Sources

- **Newell, *Unified Theories of Cognition* (SOAR); Anderson, ACT-R** — the production/impasse control architecture and the knowing-doing gap that motivate an *external* controller and procedure compilation.
- **Kahneman, *Thinking, Fast and Slow*** — System-1/2; the route step as metacognitive dispatch.
- **Ong et al., "RouteLLM…," arXiv:2406.18665**; **Ding et al., "Hybrid LLM," arXiv:2404.14618** — routing economics (2×-3.5×; up to 40% fewer strong-model calls) and the runtime quality dial that sets the per-request budget.
- **Chen, Zaharia & Zou, "FrugalGPT," arXiv:2305.05176** — cheap-first / escalate-on-low-confidence: the cascade shape of the loop's escalate back-edge.
- **Wang et al., "Self-Consistency…," ICLR 2023, arXiv:2203.11171** — the K-sample reason shape the escalate path pays for.
- **Dhuliawala et al., "Chain-of-Verification…," ACL Findings 2024, arXiv:2309.11495**; **Lightman et al., "Let's Verify Step by Step," ICLR 2024, arXiv:2305.20050** — the independent verify step.
- **Huang et al., "LLMs Cannot Self-Correct Reasoning Yet," ICLR 2024, arXiv:2310.01798** — why "reason" must not self-grade; bounds the escalate-and-loop arrow.
- **Yadkori et al., "Mitigating LLM Hallucinations via Conformal Abstention," arXiv:2405.01563** — the conformal threshold that makes the decide step's `θ` risk-bounded.
- **Repos:** `Cognos/src/orchestration/evidence_fusion.{h,cpp}` (`FusionVerdict` = decide; `assess_action` = tool-gate interlock); `Wizard_Erasmus` (`metacognitive_route`, `evidence_fusion`, `cognitive_pulse`) — the loop's route/fuse/control steps realized and running.
