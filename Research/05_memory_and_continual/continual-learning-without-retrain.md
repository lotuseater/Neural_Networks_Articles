# Continual Learning Without Retraining

## What it is

"Continual learning" usually means updating a network's weights on a stream of new data without catastrophically forgetting old data. For a **frozen** local LLM that path is closed by definition — and, as we will see, it is *risky* even when attempted surgically. This document reframes the goal: **learning, for a frozen model, IS the accumulation of external state — memory writes plus procedure compilation — not weight change.** The model is a fixed inference engine; what improves over time is *what it is given to read* (facts, corrections, retrieved solved cases) and *which cached procedure it follows* instead of re-reasoning from scratch. This reframing is liberating and load-bearing: every "the system got smarter at task T" claim resolves to a **write** somewhere in the L6 memory layer or the L7 routing layer, never to a gradient step. The classic cognitive model for it is **ACT-R production compilation**; the boundary case that *does* touch weights (ROME/MEMIT knowledge editing) is included only to argue why the non-parametric alternative dominates here.

## How it works

**Declarative learning = memory writes.** The simplest continual learning is storing a new fact, correction, or preference so it is retrieved next time the topic comes up — the entire L6 subsystem ([[long-term-memory-architectures.md]], [[memory-as-knowledge-graph.md]]). A **correction** is the sharpest example: rather than editing the weights that emit an outdated fact, store the correction as a **high-importance, zero-decay semantic memory** that is *always* retrieved for its trigger query — a **"memory override"**. Functionally it achieves ROME/MEMIT's effect (the model stops emitting the wrong fact) with **none** of the weight-editing risk, and it is **reversible** (delete the record). This is the corpus's recommended substitute for parametric editing.

**Procedural learning = compilation (ACT-R).** Humans don't re-derive long division every time; after solving a class of problem enough, the *steps* compile into a fast production rule. ACT-R formalizes this as **production compilation**: collapse a sequence of deliberate steps into a single cached procedure after repeated successful use. Ported to a frozen LLM: the controller records the **action sequence** that solved a task; after the *same pattern succeeds enough times*, it **compiles** that sequence into a **procedural memory**, and thereafter a fast path **follows the cached procedure** instead of re-reasoning. Wizard implements this precisely — `record_procedure` (`Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py:293`) records each successful pattern step with preconditions/postconditions and, **when the success count reaches 3**, writes a `procedural` memory ("Compiled procedure: <name>", confidence 0.9); `recall_procedure` retrieves it for matching queries and instructs *"Follow these steps."* The mechanism, verbatim in spirit:

```
on task success:
    record_pattern_step(name, steps, pre, post)
    if success_count(name) == 3:          # ACT-R compile threshold
        save_memory(type="procedural", title=f"Compiled procedure: {name}",
                    content=steps, confidence=0.9, source="compiled")
on new task:
    if (p := recall_procedure(query)):    # fast path
        return execute(p.steps)           # no re-reasoning
    else:                                  # slow path
        steps = reason_from_scratch(...)   # and feed record_procedure
```

**System-1/System-2 routing closes the loop.** The compiled procedure is *System 1* (fast, cached, cheap); from-scratch reasoning is *System 2* (slow, deliberate). A metacognitive router checks for a matching compiled procedure first and only escalates to full reasoning on a miss or low confidence — the classic dual-process split ([[../13_cognitive_science_framings/dual-process-system12.md]], [[../11_routing_cascades_ensembles/model-routing.md]]). The reported leverage of this cache is large: skipping re-derivation of an already-solved procedure saves on the order of **10–100×** the tokens/latency of re-running the full reasoning chain, because a cache hit replaces an entire multi-step CoT/search with a short recall + replay.

**Where the boundary case sits: ROME / MEMIT (edits weights — flagged).** Locate-and-edit methods *do* change parameters: **ROME** (Meng et al., arXiv:2202.05262) identifies the MLP layer that causally mediates a fact and applies a **rank-one** update; **MEMIT** (Meng et al., arXiv:2210.07229) scales this to insert **~10,000** facts in bulk across layers. They are genuinely impressive — bulk, generalizing factual edits with limited bleedover on GPT-J/NeoX — and are the *parametric* form of "continual learning." **But they violate the frozen-model constraint**, and the literature documents a serious cost: *Model Editing at Scale leads to Gradual and Catastrophic Forgetting* (Gupta et al., arXiv:2401.07453) shows sequential edits cause **representation shattering** and progressively degrade **unrelated** knowledge — silent collateral damage that is hard to detect and hard to undo. On a single frozen local model you maintain over months, that risk is rarely worth it.

## Cost / quality & when to use

**Declarative writes** (facts, corrections, memory-overrides) are cheap — one embedding + a store write — and pay off whenever the same knowledge recurs; the override pattern is the **clear win** for correcting outdated facts. **Procedure compilation** front-loads a tiny bookkeeping cost (record each successful trace) and pays off massively on **repetitive task families** (the 10–100× cache-hit saving); on one-off tasks it never compiles and costs almost nothing. **Knowledge editing (ROME/MEMIT)** has *one-time* compute (no full training run) but is a **weight write**, and its expected cost must include the **catastrophic-forgetting tail risk** above.

**Decision rule.** Use a **non-parametric memory override** by default. Reach for a parametric edit **only** when *all* of: (1) the fact must change **everywhere the model uses it unprompted** (retrieval can't guarantee the trigger fires), (2) the edit count is **small and one-shot** (not a long sequential stream — that's where forgetting compounds), and (3) you can **re-evaluate unrelated capability** afterward to catch bleedover. Otherwise the override strictly dominates: same effect, reversible, zero collateral, frozen weights. **Honest failure modes of the non-parametric path:** an override only works if its **trigger reliably matches** the query (retrieval miss → stale answer leaks through); compiled procedures can **over-generalize** (a procedure that worked for 3 instances misfires on a near-miss 4th — hence preconditions/postconditions and a confidence gate, plus recording **failures** to demote bad procedures, which Wizard's `record_pattern_failure` does).

## How it augments a FROZEN local LLM

The extra layer spans **L6 (memory writes) and L7 (routing)**. It **reads** task traces, outcomes, and queries; it **writes** declarative memories, corrections/overrides, and — after the success threshold — **compiled procedural memories**. The fast/slow router at L7 consults the procedural store *before* invoking the reasoning stack (L3) and the verification stack (L4), so a cache hit short-circuits the whole expensive pipeline. Adjacent layers: the confidence that gates "trust the cached procedure vs re-reason" is the dB belief/calibration signal (L5, [[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]]); the solved-case retrieval that seeds new procedures is case-based reasoning ([[case-based-and-analogical-reasoning.md]]); and the whole loop is the control loop's **"write memory (episode + compiled procedure on success)"** step ([[../17_synthesis_architecture/composition-and-control-loop.md]]). None of it changes a single weight — it is realized today in `Wizard_Erasmus` (`record_procedure`/`recall_procedure`) and the Cognos memory subsystem ([[../15_prior_art_local_repos/cognos.md]]).

## How to measure it

The claim is *the system measurably improves at a recurring task over time with frozen weights — via memory + procedure compilation — and the non-parametric override matches weight-editing without its collateral damage*. Run a **repeated-task learning curve**: present a task family repeatedly and plot **tokens/latency per solve** and **accuracy** across exposures — compilation should produce a step-drop in cost (System-2 → System-1) at no accuracy loss. For corrections, compare **memory-override vs ROME/MEMIT vs base** on (a) the corrected fact (both fix it) and (b) a **held-out unrelated-knowledge suite** (MMLU subset) measured **before/after** — the override leaves it unchanged while sequential edits should show the Gupta-et-al. degradation. Report procedure **misfire rate** (precondition violations) to bound over-generalization. See [[../18_evaluation_and_measurement/ab-testing-and-ablations.md]] and [[../18_evaluation_and_measurement/regression-harness.md]].

## Connections

- Sibling docs: [[long-term-memory-architectures.md]] (declarative store), [[memory-as-knowledge-graph.md]] (corrections as `supersedes` edges; procedures as node type), [[consolidation-and-decay.md]] (override = zero-decay max-importance record; promotion to procedures), [[case-based-and-analogical-reasoning.md]] (solved traces seed procedures).
- Cross-group: [[../13_cognitive_science_framings/cognitive-architectures.md]] (ACT-R production compilation, SOAR chunking), [[../13_cognitive_science_framings/dual-process-system12.md]] (System-1 cache vs System-2 reasoning), [[../11_routing_cascades_ensembles/model-routing.md]] (procedure-hit fast path), [[../02_parameter_efficient_overlays/model-knowledge-editing.md]] (ROME/MEMIT detailed there as the parametric boundary case), [[../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md]] (when a trained overlay beats memory).
- §16 metaphor: **Memory override instead of brain surgery** — a high-salience no-decay record replaces a weight edit (see [[../16_metaphors_and_analogies/inspiration-bank.md]]); ACT-R "practice compiles to a reflex."
- §15 prior-art that realizes it: [[../15_prior_art_local_repos/wizard-erasmus.md]] (`record_procedure`/`recall_procedure`, compile-after-3 mechanism), [[../15_prior_art_local_repos/cognos.md]].
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [wizard erasmus](../15_prior_art_local_repos/wizard-erasmus.md)
## Sources

- J. R. Anderson et al., **ACT-R** (production compilation / knowledge compilation) — the cognitive model of caching deliberate step-sequences into fast productions after repeated success. See also Laird, **SOAR** (chunking on impasse resolution).
- K. Meng et al., **"Locating and Editing Factual Associations in GPT (ROME),"** arXiv:2202.05262 — rank-one MLP edit of a causally-mediating layer. **BOUNDARY: edits base weights.**
- K. Meng et al., **"Mass-Editing Memory in a Transformer (MEMIT),"** arXiv:2210.07229 — ~10k bulk factual edits across layers. **BOUNDARY: edits base weights.**
- A. Gupta et al., **"Model Editing at Scale leads to Gradual and Catastrophic Forgetting,"** arXiv:2401.07453 — sequential edits cause representation shattering + forgetting of unrelated knowledge. *This is the caveat that justifies preferring the non-parametric memory-override.*
- Repo paths: `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` (`record_procedure` L293 — compiles a `procedural` memory at `success_count == 3`, with pre/postconditions; `recall_procedure` L322); `Wizard_Erasmus/src/mcp/wizard_db.py` (`recall_procedure` L2847). *These prove procedure compilation runs on a frozen model with zero weight change.*
