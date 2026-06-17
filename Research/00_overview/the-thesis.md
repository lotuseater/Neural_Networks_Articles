# The Thesis: Intelligence as an Outer Loop

A trained language model arrives as a single, frozen artifact: a fixed function from a token sequence
to a probability distribution over the next token. The dominant intuition is that to make it *smarter*
you must change that function — fine-tune it, distil it, retrain it on more or better data. This
corpus argues the opposite for the setting that matters most to a local practitioner: **intelligence
can be added as an outer loop around the frozen function, and for fast gains that loop beats
retraining.** The model is a fixed inference engine; the deployed system's apparent intelligence is
overwhelmingly a property of the *machinery wrapped around* the engine, not of the weights inside it.

## The five degrees of freedom you keep when the weights are frozen

Freeze the weights and you have *not* frozen the system. Five levers remain, and each is a band in the
stack:

1. **What you feed it** — context assembly: retrieval, compression, long-context handling, caching
   (L2). The model's "knowledge" at answer time is whatever is in its context window, and you control
   that completely. RAG turns a static parametric memory into a live, swappable, *citable* one.
2. **How many times you run it, and in what shape** — reasoning: Chain-of-Thought, decomposition,
   sampling many traces, tree/graph search (L3). The same frozen function, invoked along a thought
   trajectory or marginalized over many sampled trajectories, computes far more than a single greedy
   pass.
3. **How you check its outputs** — verification: solvers, execution, Chain-of-Verification,
   process-reward reranking (L4). Because *verifying a candidate is easier than generating one*, you
   can spend inference compute on checking and convert it into accuracy.
4. **What state you attach** — memory: episodic traces, a structured knowledge graph, compiled
   procedures (L6). This is how a frozen model accumulates competence across sessions with **zero**
   weight updates: it writes to an external store and conditions on it next time.
5. **How you route and budget compute** — routing and cascades (L7): difficulty- and skill-aware
   dispatch, escalate-on-low-confidence, pick the right tier or skill for each query.

None of these touches a single weight. All of them change what the system *does*. That gap — between a
fixed function and a flexible system built on it — is where the intelligence lives.

## Why the outer loop beats retraining for *fast* gains

Retraining is not wrong; it is the wrong *first* tool when you want gains quickly on a model you
already run. Compare the two paths on the axes a local practitioner actually feels:

- **Latency to first gain.** Zero-shot-CoT is a prompt edit you ship in a minute and it buys +5–15% on
  multi-step reasoning. A fine-tune is a data-collection, training, and evaluation cycle measured in
  days even when it is parameter-efficient. The outer loop's time-to-value is orders of magnitude
  shorter.
- **Reversibility and risk.** An outer-loop change is a config edit: swap the index, change the
  prompt, raise the abstain threshold, disable a verifier. Nothing about the base can break, because
  the base never changed. A weight update risks **catastrophic forgetting** and silent capability
  bleed — editing one fact can leave the model holding the new fact but the *old* logical consequences
  (Cohen et al., 2023), and you must re-evaluate unrelated capabilities to catch it.
- **Freshness.** Knowledge baked into weights is stale the moment training ends; you re-train to
  update it. Knowledge in a retrieval index is current the moment you re-index. *Knowledge wants to
  be retrieved, not memorized.*
- **Composability and auditability.** Outer-loop layers stack and can be inspected: a retrieval step
  shows its sources, a verifier shows its check, an abstention shows its confidence. A weight delta is
  an opaque, monolithic change you cannot point at.
- **The ceiling, honestly stated.** The outer loop *elicits and routes* latent capability; it does
  not *install* capability the weights never encoded. If the model fundamentally cannot do a thing
  few-shot, no scaffold conjures it — there is no function vector to extract, no procedure to compile,
  no prompt that summons absent knowledge. This is the **Wizard-of-Oz ceiling**: the Humbug grants a
  diploma, a heart, a medal — props that *license* courage, brains, and heart the recipients already
  had. When you hit that ceiling, a tiny trained overlay (§02) or a larger model in the cascade is the
  honest move; until you hit it, the loop is cheaper, faster, and safer
  ([§16 myth-literature](../16_metaphors_and_analogies/myth-literature-and-magic.md);
  [§02 when-overlays-vs-pure-inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md)).

The decision rule that falls out: **knowledge → retrieve; behaviour, occasional → prompt or steer;
behaviour, stable and high-volume → bake into a tiny overlay.** Retraining the *base* is almost never
on this list.

## The model proposes; the loop disposes

The deepest reason the outer loop works is a division of labour the frozen model cannot perform on its
own. A language model is a superb *proposer* — fluent, fast, broadly knowledgeable — but a poor *judge
of itself*. The decisive empirical boundary is **Huang et al. (2310.01798): unaided self-correction
worsens reasoning.** Asked to critique and fix its own logic with no external signal, a model draws
the critique from the same distribution that produced the error, and often degrades a correct answer
to a wrong one. The Caucus-race from *Alice* — everybody runs, everybody wins a prize, there is no
finish line — is the failure mode of ungrounded self-evaluation.

The fix is structural: the *decide* step must be an **explicit external controller**, never an
in-prompt "are you sure?". The model proposes candidates; a separate verifier (L4) checks them against
an independent source of truth; a separate belief layer (L5) fuses the signals on a calibrated scale
and gates answer / escalate / abstain; a separate memory (L6) records what worked. This is the
**knowing–doing gap** closed by architecture: the system *knows* how confident it should be because an
external module computed it, and *acts* on that knowledge because an external controller, not the
fluent text, makes the call.

## "Learning" without weight updates

If the weights never change, in what sense does the system improve? In the sense an organization
improves without rewiring any individual brain: it **writes things down and re-reads them**. A
correction stored as a memory override fires the next time the trigger matches. A reasoning trace that
solved a problem is retrieved as a worked example for the next similar one (case-based reuse at ~12% of
multi-query search cost). A task solved three times has its steps **compiled into a cached procedure**,
and the System-1 path follows the procedure instead of re-deriving it — the ACT-R skill-acquisition
move, worth 10–100× on repetitive task families. Forgetting is modelled too: Ebbinghaus decay and
Hebbian edge-strengthening keep the store fast and on-topic as it grows. The weights are the long-term
crystallized knowledge; the outer loop is the **working memory, the notebook, and the habit-formation
mechanism** the frozen model lacks.

## Borrowed blueprints: this loop has been built before

The outer loop is not a novel architecture to invent from scratch — it is a *known* engineering
pattern wearing new terminology. Operating systems already solved "a fast, finite working store backed
by a slow, vast one": demand paging is RAG (context = RAM, store = disk, prefetch / evict / OOM). The
Linux kernel already solved "admit new behaviour into a running system safely": eBPF is
runtime-*verified* skill injection, and loadable modules are hot-plug skills. Compilers already solved
"normalize, check, and optimize a computation": an SSA intermediate form is a checkable "thought-IR",
type-checking is verification, and JIT + profile-guided optimization is memoized reasoning. Cognitive
science supplies the control-layer vocabulary — Kahneman's System 1/2 (the gain is in the *switch*),
ACT-R procedure compilation, SOAR impasse-driven subgoaling, Simon's satisficing (adaptive stopping).
These mappings (§13, §14, §16) are not decoration; they are a battle-tested pattern library that tells
you *which* outer-loop component to reach for and *where it fails*
([§13 cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md);
[§16 inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md)).

## The thesis as a constraint on every document

Every doc in this corpus is a facet of one claim, and is held to one test: *what concrete extra layer
does this add around a frozen model, what does it read and write, where does it sit in the L0–L7
stack, and where does it fail?* A method that requires changing base weights is admitted only as a
flagged boundary case with an explicit justification for when the tiny, reversible cost beats staying
inference-time. The promise is bounded and honest — not "any model can be made to do anything," but
"a frozen model's latent competence can be elicited, checked, remembered, and routed into a system far
smarter than the bare engine, fast and reversibly." That is intelligence as an outer loop.

## Connections

- The on-ramp this argument supports: [executive-summary.md](executive-summary.md),
  [taxonomy-map.md](taxonomy-map.md), [cost-quality-cheatsheet.md](cost-quality-cheatsheet.md).
- The bounding caveat, in full: [§01 self-improvement-loops](../01_inference_time_reasoning/self-improvement-loops.md)
  (the Huang result), [§07 self-verification](../07_neurosymbolic_and_verification/self-verification.md)
  (why an *external* check escapes it).
- "Learning" without weights: [§05 continual-learning-without-retrain](../05_memory_and_continual/continual-learning-without-retrain.md),
  [§13 cognitive-architectures](../13_cognitive_science_framings/cognitive-architectures.md) (ACT-R
  procedure compilation, SOAR impasses).
- The boundary where retraining wins: [§02 when-overlays-vs-pure-inference](../02_parameter_efficient_overlays/when-overlays-vs-pure-inference.md).
- The committed realization of the loop: [§17 proposed-architecture](../17_synthesis_architecture/proposed-architecture.md),
  [§17 composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md).
- Framings that donate design moves: [§16 myth-literature-and-magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
  (the Oz ceiling, the Caucus-race), [§16 inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md)
  (every metaphor → mechanism).

## Sources

- **Huang et al., Large Language Models Cannot Self-Correct Reasoning Yet**, arXiv:2310.01798 — the
  empirical boundary mandating an external decide step.
- Wei et al., **Chain-of-Thought Prompting**, arXiv:2201.11903; Kojima et al., **Zero-Shot
  Reasoners**, arXiv:2205.11916.
- Cohen et al., **Evaluating the Ripple Effects of Knowledge Editing**, 2023 — the inconsistency risk
  of weight edits.
- Anderson, **ACT-R** (procedure compilation / skill acquisition); Laird & Newell, **SOAR**
  (impasse-driven subgoaling); Kahneman, **Thinking, Fast and Slow** (System 1/2); Simon
  (satisficing).
- Baum, **The Wonderful Wizard of Oz** (the elicitation-only ceiling); Carroll, **Alice's Adventures
  in Wonderland** (the Caucus-race / ungrounded self-eval).
- Local proof: `C:\Users\Oleh\Documents\GitHub\{Cognos, Wizard_Erasmus, context-reducer-lab}` —
  documented in [§15](../15_prior_art_local_repos/cognos.md).
