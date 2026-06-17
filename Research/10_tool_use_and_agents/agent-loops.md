# Agent Loops: ReAct, Planner–Executor, and the External Controller

## What it is

An agent loop is the **outer control loop** that turns a single forward pass into a multi-step process: the frozen model reasons, acts (calls a tool), observes the result, and repeats until it can answer. The canonical form is **ReAct** (Yao et al., arXiv:2210.03629): interleave a free-text *Thought*, a structured *Action* (a tool call, per [function-calling-and-tools](function-calling-and-tools.md)), and an *Observation* (the tool's result), looping until the model emits a final answer. ReAct's value is *grounding*: each step is anchored in a real observation rather than a hallucinated one, which reduces fabrication versus pure chain-of-thought and lifts multi-hop accuracy. For a frozen model this is the mechanism by which it "acts in the world" without any weight change — intelligence added as an outer loop, exactly the thesis of this corpus.

But the loop is also where the **frozen-small-model story turns honest**. Every extra step does two damaging things: it *multiplies* failure probability (per-step success `p` over `n` steps gives `p^n` — a reliability budget that a weak local model burns through fast), and it *grows the transcript* (each step re-reads all prior observations, so latency and token cost climb super-linearly while the model's attention dilutes). On small models, unconstrained ReAct *wanders*: thoughts ramble, the loop fails to terminate, or it loops on a failing action. Gains shrink and can **invert**. This is the same family of result as Huang et al. (arXiv:2310.01798) on *unaided* self-correction making reasoning *worse*: more autonomous looping is not free improvement. The winning local recipe is therefore **shallow, constrained, verifiable** loops (1–3 tool calls, a hard step cap, validated arguments, a final verifier) — not open-ended ReAct/AutoGPT-style autonomy.

## How it works

**ReAct (interleaved).** One persona, one transcript:

```
state ← {query}
for step in 1..MAX_STEPS:               # MAX_STEPS small, e.g. 3
    thought  ← model(state)             # short; "what do I need next?"
    action   ← grammar_constrained(model, tool_schema)   # valid call guaranteed
    if action == FINISH: return action.answer
    if action == last_action: break     # loop-detector: abort on repeat
    obs      ← run(action)               # trap into the kernel
    state    ← summarize(state ⊕ obs)    # bound the transcript, don't append raw
return verifier_fallback(state)
```

Three thin additions convert fragile ReAct into a reliable local layer: a **hard step budget**, a **loop-detector** that aborts on a repeated identical action, and **observation summarization** so context does not grow unbounded (an open question is exactly how much summarization vs raw transcript changes accuracy/latency on small models — typically a large latency win for a small accuracy cost).

**Planner–Executor (decoupled).** Instead of deciding the next step myopically, one role produces the *whole plan* up front; a separate executor carries out each step, optionally re-planning on failure (Plan-and-Solve, Wang et al., arXiv:2305.04091). This is more globally coherent on long-horizon tasks and *isolates* planning failures from execution failures (each is separately inspectable and verifiable). The key frozen-model move: run planner and executor as **two prompt personas on the same frozen local model** — no second model, no extra weights — with a **validator between them** that rejects empty, circular, or trivially-malformed plans *before* any execution begins. Cheap separation-of-concerns that raises reliability. The limit: a bad up-front plan with no re-planning is brittle, and small models write shallow plans, so a re-plan trigger on executor failure is worth its cost.

**Reflexion (verbal self-correction).** After a *failed* attempt — and crucially, *failure caught by an external signal* (a unit test, a checker, a source re-check) — the model writes a short verbal reflection on what went wrong and retries, keeping reflections in an episodic buffer (Shinn et al., arXiv:2303.11366). This is reinforcement via language, not gradients — the safe, frozen-model way to get self-improvement. The **non-negotiable gate**: never reflect without a deterministic pass/fail signal. With a trustworthy verifier, Reflexion yields sizable gains on coding/decision tasks; *without* one it just rationalizes wrong answers, and a small model often "reflects" incorrectly and loops. An important open question is whether a deterministic verifier *alone* (re-run the test, re-check the citation; no reflection text) captures most of the gain on a frozen local model, side-stepping the bad-reflection trap.

**The external controller (the `cognitive_pulse` pattern).** The decisive architectural commitment of this corpus is that the **decide** step — answer vs escalate-and-loop vs abstain — is an **explicit external controller**, *not* an in-prompt self-judge. A model asked "are you sure?" inside its own transcript is the unreliable self-correction Huang warns about. Lifting the decision *out* of the prompt into deterministic code closes the **knowing–doing gap**: the controller, not the model's prose, gates the loop. The control loop this realizes (admit → route → assemble context → reason → verify → fuse evidence → **decide** → write memory → emit) is detailed in [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md). The local prior art is real: Wizard_Erasmus implements a `cognitive_pulse` hook (`src/mcp/cognitive_pulse_hook.py`) that fires deterministically on each turn — scanning memory, compiling procedures, and *injecting required tool calls* the model must make — i.e. an out-of-band scheduler/controller wrapped around the frozen model, not advice the model may ignore.

## Cost / quality & when to use

- **Latency / tokens.** `N` tool calls ⇒ `N+` forward passes; cost grows linearly in steps and the transcript balloons (each step re-reads history) — summarization caps this. Planner–executor has a higher *fixed* cost (a planning pass) but fewer wasted exploratory steps. Reflexion multiplies cost by the retry count `k` (≈ `k×` passes) — only worth it when the verifier is cheap and accurate.
- **Quality delta.** ReAct reduces hallucination and improves multi-hop QA *when grounded and capped*; uncapped on a small model it can *invert*. Reflexion gives sizable lifts *only* with a reliable external signal. Planner–executor is more coherent on long-horizon tasks and easier to debug.
- **When it wins.** Multi-hop QA and exploratory tasks where the next action depends on prior observations (ReAct); long, decomposable tasks where interleaved reasoning drifts (planner–executor); tasks with a cheap, accurate success signal where a second try can succeed (Reflexion).
- **When it hurts.** Deep autonomous loops on weak local models frequently *degrade* quality — the reliability budget `p^n` collapses and latency explodes. Single-tool, single-shot tasks need no loop at all.

## How it augments a FROZEN local LLM

The extra layer is a **deterministic controller process** at **L7 (routing/escalation)** that orchestrates the model's L3 reasoning and L1/L7 tool calls, and that owns the **decide** node of the §4 control loop. It **reads**: the running state/transcript, tool observations, and the verifier's pass/fail (from L4). It **writes**: the next action's prompt, the step counter, the loop-detector state, summarized observations back into L2 context, and — on success — an episode to L6 memory. Adjacent layers: it *consumes* [function-calling-and-tools](function-calling-and-tools.md) for each step; it *gates on* L4 [self-verification](../07_neurosymbolic_and_verification/self-verification.md) (Reflexion's required signal); it *escalates into* [model-routing](../11_routing_cascades_ensembles/model-routing.md) and [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) when confidence is low; and it *writes* compiled procedures to [continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md) so a solved loop becomes a cached fast-path. No weights move — the loop *is* the added intelligence.

## Connections

- Sibling: [function-calling-and-tools](function-calling-and-tools.md) (each step is a structured call), [agentic-rag-and-environments](agentic-rag-and-environments.md) (loops acting over retrieval/environments), [guardrails-and-safety-filtering](guardrails-and-safety-filtering.md) (the controller enforces step caps and permission gates as hard guards).
- Cross-group: [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) (ReAct/Reflexion + the **Huang caveat** on unaided self-correction), [self-verification](../07_neurosymbolic_and_verification/self-verification.md) (the deterministic signal Reflexion requires), [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md) (the external **decide** controller), [model-routing](../11_routing_cascades_ensembles/model-routing.md) and [cascades-and-frugality](../11_routing_cascades_ensembles/cascades-and-frugality.md) (escalation target), [cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md) (ACT-R/SOAR impasse-driven control).
- §16 metaphor: ReAct as a polling event loop; tool errors as exceptions to catch; compounding error `p^n` as a reliability budget; the controller as the OS scheduler — see [operating-systems](../14_systems_software_lessons/operating-systems.md) and [time-and-mind](../16_metaphors_and_analogies/time-and-mind.md) (Camus/Sisyphus ↔ bounded rationality & graceful abstention).
- §15 prior-art: `Wizard_Erasmus/src/mcp/cognitive_pulse_hook.py` (the external controller as a real hook); `Cognos/src/orchestration/team_orchestrator.{h,cpp}` (blackboard-mediated multi-role orchestration) — see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) and [cognos](../15_prior_art_local_repos/cognos.md).
- [kv cache and prompt cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
- [global workspace and blackboard](../13_cognitive_science_framings/global-workspace-and-blackboard.md)
- [context reducer lab](../15_prior_art_local_repos/context-reducer-lab.md)
## How to measure it

Central claim: **a capped, verified loop beats both single-shot and uncapped autonomy on a small local model.** On a multi-hop QA set (HotpotQA) and a coding set (HumanEval/MBPP): plot **accuracy vs step-budget** `n ∈ {1,2,3,5,8}` to find the empirical sweet spot and the point where `p^n` makes accuracy *fall* (the inversion the inbox flags as an open question). Ablate: ReAct with/without the loop-detector and with/without observation summarization (accuracy *and* latency). For Reflexion, the decisive ablation is **verifier-gated retry vs verifier-only (no reflection text) vs ungated reflection** — does the reflection prose add anything over the deterministic signal alone? Report end-to-end latency and which step (forward pass vs tool round-trip) dominates on consumer hardware.

## Sources

- Yao et al., *ReAct: Synergizing Reasoning and Acting in Language Models*, arXiv:2210.03629 — the Thought/Action/Observation loop; honest about when grounding helps.
- Wang et al., *Plan-and-Solve Prompting*, arXiv:2305.04091 — plan-then-execute vs interleaved.
- Shinn et al., *Reflexion: Language Agents with Verbal Reinforcement Learning*, arXiv:2303.11366 — verbal, weight-frozen self-correction via an episodic buffer; **caveat:** gains are contingent on a reliable external verifier.
- Huang et al., *Large Language Models Cannot Self-Correct Reasoning Yet*, arXiv:2310.01798 — **caveat:** *unaided* self-correction can worsen reasoning; bounds "just loop more" and motivates the external controller.
- *Blackboard system* (classic AI architecture), https://en.wikipedia.org/wiki/Blackboard_system — shared-state orchestration vs a linear transcript.
- Repo: `Wizard_Erasmus/src/mcp/cognitive_pulse_hook.py` (deterministic per-turn controller/hook); `Cognos/src/orchestration/team_orchestrator.{h,cpp}` (multi-role blackboard orchestration).
