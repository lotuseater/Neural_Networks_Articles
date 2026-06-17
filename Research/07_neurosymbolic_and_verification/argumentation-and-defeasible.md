# Argumentation and Defeasible Reasoning: Defeaters, Grounded Extensions, and Belief Revision

## What it is

Argumentation and defeasible reasoning are the **non-monotonic** verification layer: a formal machinery for holding beliefs that can be *withdrawn* in light of new information, for resolving conflicts between competing claims, and for revising a knowledge base consistently when a new fact contradicts an old one. Classical logic is monotonic — once proven, always proven — which is the wrong model for an LLM-driven agent whose "facts" are draft claims of uncertain reliability that later evidence may overturn. Defeasible logic instead treats conclusions as **tentative**: a claim holds *unless* a **defeater** (a counter-argument or exception) is present. **Dung's abstract argumentation framework** (Dung, 1995) formalizes which sets of arguments can coherently stand together (the *grounded extension* — the skeptical, no-doubt-survives core), and **AGM belief revision** (Alchourrón, Gärdenfors, Makinson, 1985) gives the rules for *minimally* changing a belief set to absorb a contradiction without throwing away more than necessary. Together they let a frozen LLM's outputs be governed by an **external, auditable belief controller** rather than by whatever the model last asserted.

This is squarely §07 **external** verification, and it is the most distinctive of the four §07 layers because it manages *belief over time and under conflict* rather than checking a single answer. The local proof-of-concept already exists: **Wizard_Erasmus implements defeasible argumentation** — defeaters attached to claims, grounded-extension computation, and a belief-revision history — alongside dB confidence and Brier self-calibration. The MCP surface (`mcp__wizard__add_defeater`, `get_defeaters`, `compute_grounded_extension`, `belief_revision_history`, `update_team_belief`) is a working reference implementation of exactly this layer.

## How it works

**Dung abstract argumentation.** An argumentation framework is a pair `AF = (Args, Attacks)` where `Args` is a set of arguments and `Attacks ⊆ Args × Args` says which argument attacks which. The question is: *which arguments can rationally be accepted together?* The key acceptability notions:
- An argument is **acceptable** w.r.t. a set S if every attacker of it is itself attacked by some member of S (S *defends* it).
- A set is **admissible** if it is conflict-free and defends all its members.
- The **grounded extension** is the *least* (most skeptical) admissible set — built by iteratively accepting all unattacked arguments, then everything they defend, to a fixpoint. It contains exactly the arguments that survive *no matter how* you resolve the doubtful ones, so it is the safe, no-regret belief core.

```
# grounded extension (skeptical acceptance) — the no-doubt-survives core
IN := { a in Args : no argument attacks a }      # seed: the undefeated
repeat:
    defended := { a : every attacker of a is attacked by something IN IN }
    IN := IN ∪ defended
until fixpoint
return IN     # the grounded extension: what the agent may safely commit to
```

For an LLM stack, each *claim* the model produces (with its supporting reasoning) is an argument; a *defeater* is an argument that attacks it (a counterexample, a contradicting retrieval result, a failed verification from [self-verification](self-verification.md), or an UNSAT-core from a solver in [program-aided-and-solvers](program-aided-and-solvers.md)). Computing the grounded extension tells the orchestrator **which claims are safe to act on** and which are currently defeated.

**Defeaters and defeasible rules.** A defeasible rule `p ⇒ q` reads "p *normally* implies q." Two defeater types (Pollock's distinction): a **rebutting** defeater argues directly for ¬q; an **undercutting** defeater attacks the *connection* between p and q without asserting ¬q (it says "the rule doesn't apply here"). Concretely, a frozen model asserts "the deployment is safe" (q) from "tests pass" (p); an *undercutting* defeater is "the tests don't cover the changed module" — it doesn't claim the deploy is unsafe, it removes the support. Encoding defeaters explicitly lets the agent **reason about exceptions** instead of silently overriding, and makes the belief state *auditable*: you can ask *why* a claim is or isn't currently held.

**AGM belief revision.** When a new fact contradicts the current belief set K, you cannot just add it (that yields inconsistency, from which classical logic proves everything). AGM defines three operations governed by rationality postulates: **expansion** (add a consistent fact), **contraction** (remove a belief and its consequences), and **revision** (add a contradicting fact while restoring consistency). The governing principle is **minimal change / informational economy**: give up as few beliefs as possible, and prefer giving up less-entrenched ones (epistemic entrenchment ordering). For an agent, this is the difference between "a new retrieval contradicts a stored memory" causing a *surgical* withdrawal of the stale belief versus a wholesale reset — it is how a frozen model "learns" a correction *without weight updates*, by editing the external belief base consistently (see [continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md)).

```
revise(K, φ):                       # absorb φ even if it contradicts K
    if K ∪ {φ} is consistent: return K ∪ {φ}            # expansion
    K' := contract(K, ¬φ)           # remove ¬φ and just enough to restore consistency
    return K' ∪ {φ}                 # minimal-change revision (Levi identity)
```

## Cost / quality & when to use

The compute is **negligible** — grounded-extension computation is polynomial in the number of arguments under the standard fixpoint construction (the hard cases in argumentation theory are the *credulous*/preferred semantics, not grounded), and AGM operations are set edits — so the cost is *not* GPU time but the **modeling effort** of extracting arguments/defeaters from NL and maintaining the belief base. There is no published single-number "accuracy delta" the way PAL has +8% on GSM8K; the value is **systemic**: fewer contradictions held simultaneously, auditable belief change, graceful handling of new evidence, and a principled basis for **abstention** (when the grounded extension does not contain a confident answer, abstain rather than guess). **When it wins:** long-running agents that accumulate beliefs and must reconcile conflicting evidence over time; multi-source settings where retrieval and the model disagree; any system that needs to *explain why* it holds a position. **When it does not:** single-shot factual QA with no conflict and no persistence — the argumentation machinery is overhead with nothing to manage.

**Honest limits.** (1) **Argument/defeater extraction is the weak link** — exactly as translation is for the solver layer ([program-aided-and-solvers](program-aided-and-solvers.md)): if the frozen LLM mis-identifies what attacks what, the grounded extension is computed correctly over the *wrong* graph. (2) **Defeaters from the same model share its blind spots** (the Huang concern, 2310.01798) — a model that didn't see the flaw when generating won't see it when proposing defeaters; the strongest defeaters come from *independent* sources (retrieval, a solver, a different engine), not self-critique. (3) **AGM is idealized** — it assumes logically-closed belief sets and a fixed entrenchment ordering; real agents approximate this with bounded, possibly-inconsistent stores and heuristic priorities. (4) **Confidence inputs are only as calibrated as the model's self-reported plausibility**, which is shaky (pair with [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md)).

## How it augments a FROZEN local LLM

This straddles **L4 (verification)** and **L6 (memory)**, and it is the formal control structure under **L5 (belief)**. The extra layer is a **belief controller** that: reads claims + their supports from the model's output and from other verifiers; maintains an argumentation graph and a revisable belief base on disk; computes the grounded extension to decide what is currently held; attaches defeaters when verification/retrieval/solvers contradict a claim; and runs AGM revision when a new fact conflicts with stored memory. The model's weights are untouched — *all* belief lives in the external, editable structure, which is precisely how a frozen model accrues and corrects knowledge over a session and across sessions.

**Adjacent-layer interactions.** It *consumes* outputs from the rest of §07: a failed CoVe check, a solver UNSAT, or a CodeT consensus-miss ([self-verification](self-verification.md), [program-aided-and-solvers](program-aided-and-solvers.md)) each become a **defeater** attacking the relevant claim. It *feeds* the probabilistic layer: the grounded-extension membership plus per-claim dB confidence drives the **fuse → decide {answer | escalate | abstain}** step (see [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)). It *is* the consistency engine for **memory**: structured, linked, *defeasible* memory with typed edges and epistemic status is the §05 knowledge-graph realized (see [memory-as-knowledge-graph](../05_memory_and_continual/memory-as-knowledge-graph.md)), and AGM revision is how that memory stays coherent as it grows ([continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md)). Typed, schema-constrained belief records ([type-checking-as-verification](type-checking-as-verification.md)) make a malformed claim unrepresentable before it can enter the graph. The Wizard MCP surface is the concrete home: `add_defeater`/`get_defeaters` (defeaters), `compute_grounded_extension` (Dung), `belief_revision_history`/`memory_revise` (AGM), `update_team_belief` (shared belief state).

## How to measure it

There is no single accuracy benchmark; measure the *systemic* properties the layer claims:
- **Contradiction rate:** number of mutually-inconsistent claims the system simultaneously holds, with vs without the grounded-extension gate, over a multi-turn evidence-accumulation task. The gate should drive it toward zero.
- **Revision minimality:** when a contradicting fact arrives, how many beliefs are withdrawn — AGM predicts *minimal*; compare against a naive "drop everything related" baseline.
- **Selective-prediction quality:** treat "claim ∈ grounded extension with confidence ≥ θ" as the answer condition and plot the **risk-coverage curve** — accuracy on answered vs fraction answered (see [calibration-and-selective-eval](../18_evaluation_and_measurement/calibration-and-selective-eval.md)). A good belief controller pushes the curve up-and-right (more correct, fewer wrong commitments) and *abstains* exactly where it should.
- **Defeater-source ablation (the honest control):** compare defeaters from *self-critique* vs from *independent sources* (retrieval/solver) — confirm independent defeaters catch errors that self-defeaters miss (the Huang guard applied to argumentation).

See [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) for the paired-A/B method and [regression-harness](../18_evaluation_and_measurement/regression-harness.md) for snapshotting belief-base states.

## Connections

- Sibling L4 docs: [self-verification](self-verification.md) (failed verifications become defeaters), [program-aided-and-solvers](program-aided-and-solvers.md) (UNSAT-cores/solver disagreement become defeaters; defeasible logic is itself a non-monotonic solver backend), [type-checking-as-verification](type-checking-as-verification.md) (typed belief records gate what may enter the argumentation graph).
- L5 belief it formalizes: [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) (dB confidence per claim + grounded membership → abstain/answer), [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md) (fuse defeater-adjusted confidences), [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) (selective prediction / abstention).
- L6 memory it keeps consistent: [memory-as-knowledge-graph](../05_memory_and_continual/memory-as-knowledge-graph.md) (defeasible, typed-edge memory — the structural home), [continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md) (AGM revision = "learning" a correction without weights), [consolidation-and-decay](../05_memory_and_continual/consolidation-and-decay.md) (entrenchment ↔ memory strength/decay).
- L3 it bounds: [self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md) (the Huang caveat — self-generated defeaters share blind spots; prefer independent ones).
- Knowledge for defeaters: [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) (contradicting retrieval = a rebutting defeater).
- §16 metaphor: [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md) — *proposer vs prosecutor / verification-as-adversarial-game* (the model proposes, defeaters prosecute, the grounded extension is the surviving verdict; von Neumann/Morgenstern). Also [time-and-mind](../16_metaphors_and_analogies/time-and-mind.md) (Camus/Sisyphus ↔ bounded rationality & **graceful abstention** when no claim is safely grounded) and [jaynes-robot-inference-engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) (consistency desiderata).
- §15 prior-art that realizes it: [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) (**defeaters, grounded extensions, belief-revision history — the working implementation**), [cognos](../15_prior_art_local_repos/cognos.md) (dual-role + replan/abstain verdict).
- §14 systems mapping: [linux-kernel](../14_systems_software_lessons/linux-kernel.md) (RCU-style read-mostly belief base; namespaces ↔ per-agent belief isolation via `update_team_belief`).
- §13 cog-sci: [cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md) (truth-maintenance / SOAR impasses ↔ unresolved attacks).
- [representation engineering survey](../03_activation_representation_engineering/representation-engineering-survey.md)
- [jaynes foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md)
## Sources

- Dung, **On the Acceptability of Arguments and its Fundamental Role in Nonmonotonic Reasoning, Logic Programming and n-Person Games**, *Artificial Intelligence* 77(2), 1995 — abstract argumentation frameworks; grounded/preferred/stable extensions.
- Alchourrón, Gärdenfors & Makinson, **On the Logic of Theory Change: Partial Meet Contraction and Revision Functions**, *Journal of Symbolic Logic* 50(2), 1985 — the AGM postulates; minimal-change revision.
- Pollock, **Defeasible Reasoning**, *Cognitive Science* 11(4), 1987 — rebutting vs undercutting defeaters.
- Gärdenfors, **Knowledge in Flux: Modeling the Dynamics of Epistemic States**, MIT Press, 1988 — epistemic entrenchment.
- Modgil & Caminada, **Proof Theories and Algorithms for Abstract Argumentation Frameworks** (in *Argumentation in AI*, 2009) — grounded-extension computation complexity (grounded is tractable; preferred is hard).
- Huang et al., **Large Language Models Cannot Self-Correct Reasoning Yet**, arXiv:2310.01798 (ICLR 2024) — *caveat:* self-generated defeaters share the generator's blind spots; independent defeaters are stronger.
- Repo (working implementation): `C:\Users\Oleh\Documents\GitHub\Wizard_Erasmus` — defeaters, grounded extensions, Brier self-calibration; Wizard MCP tools `mcp__wizard__add_defeater`, `get_defeaters`, `compute_grounded_extension`, `belief_revision_history`, `memory_revise`, `update_team_belief`. *Caveat: argument/defeater extraction from NL by the frozen model is the weak link; AGM is idealized vs the bounded on-disk store.*
