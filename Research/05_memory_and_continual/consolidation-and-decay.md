# Consolidation, Decay & Replay

## What it is

An external memory that only ever **grows** quickly becomes useless: retrieval slows, noise drowns signal, the prompt budget is wasted on stale records, and contradictory facts pile up. Biological memory solves this with three coupled processes that this document ports to a frozen LLM's memory subsystem: **decay** (unrevisited memories weaken and eventually drop — Ebbinghaus's forgetting curve), **consolidation** (a scheduled offline pass replays recent episodes, synthesizes higher-level beliefs, and promotes durable facts up the tier stack — sleep-like), and **Hebbian reinforcement** (co-used memories strengthen their connections and resist forgetting). Together they keep the working set **small, relevant, and current** without any change to the model's weights. Forgetting here is **a feature, not a bug** — the same way an OS evicts cold pages to keep RAM useful. This is the *maintenance path* of the L6 memory layer.

## How it works

**Ebbinghaus decay with reinforcement.** Each memory carries a **strength** that decays exponentially with elapsed time and is **reset/boosted on each recall**. The biologically-grounded model is **MemoryBank** (Zhong et al., arXiv:2305.10250): retention `R = exp(-Δt / S)`, where `S` (memory stability) grows every time the memory is accessed, so a fact recalled often becomes nearly permanent while one never revisited fades. The Wizard implementation refines this with a **use-count term** — verbatim from `Wizard_Erasmus/src/mcp/wizard_db.py:2053` (`decay_memories`):

```
retention = exp( -(age_days * decay_rate) / (1 + log1p(use_count)) )
new_confidence = max(min_confidence, confidence * retention)
# memories below min_confidence past max_age_days are DELETED
```

The `1 + log1p(use_count)` denominator means **frequently-used memories resist forgetting** — doubling use-count slows decay sub-linearly, matching the spacing effect. Decay is pure arithmetic over timestamps and access counts (no LLM call), so it is **trivially cheap and runs as a background sweep**, batched in one DB round-trip.

**The salience-vs-recency tension (and how to resolve it).** Pure decay has a known flaw: a **rare-but-critical** fact (the user's allergy, a safety override) can fade simply because it is seldom revisited. Park's **importance** rating (1–10, in [[long-term-memory-architectures.md]]) is the fix — let **important memories decay slower** by scaling `decay_rate` down with importance, so the retrieval score `α_rec·decay(Δt) + α_imp·importance + α_rel·relevance` keeps high-importance records alive even when cold. Park and MemoryBank each solve only half (salience vs recency); combining them is the design move. This is also where a **"memory override"** record lives: a correction stored at maximum importance and zero decay, always retrieved for its trigger query — the non-parametric substitute for a ROME/MEMIT weight edit (see [[continual-learning-without-retrain.md]]).

**Consolidation = sleep.** A scheduled offline pass (every N turns, or "nightly") **replays** recent episodes and compresses them upward through the tiers. Three concrete realizations:

1. **Reflection** (Generative Agents): periodically ask the frozen model *"what high-level beliefs do these recent memories support?"* and write the synthesized **semantic** memories back. Ablations in Park et al. show reflection materially improves behavioral coherence/believability.
2. **Recursive summarization** (Wang et al., arXiv:2308.15022): fold `summarize(previous_summary + new_turns) → new_summary`, keeping a compact running state that holds continuity while the vector store preserves detail. Cost is **bounded** — roughly one summarization call per chunk, prompt tokens stay ~constant regardless of history length.
3. **Extract-and-reconcile** (Mem0): pull candidate facts and run **add/update/delete** against the store, deduping and resolving conflicts so semantic memory stays non-contradictory.

The unifying operation is **promotion between tiers**: episodic events → consolidated semantic facts → (on repetition) compiled procedures. Pseudocode for the maintenance sweep:

```
on schedule (every N turns / idle):
    decay_all()                                  # cheap arithmetic
    hebbian_strengthen(recently_co_recalled)     # cheap edge upsert
    clusters = cluster(recent_episodic)
    for c in clusters:                           # the only LLM calls
        semantic = frozen_LLM("reflect/summarize", c)
        promote(semantic -> semantic_store, importance, low_decay)
    prune(low_strength_nodes, weak_edges)        # graph hygiene
```

**Experience replay & Hebbian edges.** Replay is the ML-flavored sibling of consolidation: re-presenting stored episodes to *re-derive* structure. In a frozen-model setting we cannot replay-to-train weights, so replay instead **re-activates** memories to (a) strengthen co-activation edges via Hebbian learning (`hebbian_strengthen`, `wizard_db.py:2206` — "fire together wire together") and (b) feed reflection. This is how the **graph learns structure without touching the LLM** (detailed in [[memory-as-knowledge-graph.md]]). Wizard exposes the cadence as `spaced_review` / `schedule_review` — spacing recall to reinforce stability exactly as the forgetting curve prescribes.

## Cost / quality & when to use

Decay and Hebbian strengthening are **near-free** (arithmetic + a batched UPDATE) and should run **every session**. Consolidation's cost is the **LLM calls in the reflection/summarization step**, so it is **scheduled, not per-turn** — nightly or every-N-turns, ideally on idle/background compute so it never blocks interactivity. The quality payoff: retrieval stays fast and on-topic as memory scales; semantic promotion gives the model **abstractions** it could not form itself (its weights are fixed); and bounded summarization keeps prompt tokens flat, directly enabling Mem0's ~90% token / ~91% p95-latency savings ([[long-term-memory-architectures.md]]).

**Honest failure modes — the negative results matter here:** (1) **Consolidation drift** — each recursive-summary or reflection fold is lossy; errors **compound** across folds and the running state can silently corrupt. Detection (periodically re-derive the summary from raw episodes and diff; or cap fold depth and re-anchor to source) is an *open question* — there is no clean theory for how many folds are safe. (2) **Over-aggressive decay** drops rare-but-critical facts (mitigated by importance-weighting, never eliminated). (3) **Conflict resolution at scale**: when add/update/delete faces contradictory user statements over time, naive overwrite loses history while naive accumulation grows unbounded contradiction — defeasible edges (`supersedes`, keep-but-demote) are the principled middle, but the policy is unsettled. These are flagged in the corpus's open problems ([[../17_synthesis_architecture/open-problems.md]]).

## How it augments a FROZEN local LLM

The extra layer is the **maintenance daemon at L6**: a background process that **reads** the episodic/semantic stores and **writes** updated strengths, edges, promoted semantic memories, and prunes. It runs the read/write tiers of [[long-term-memory-architectures.md]] and the graph of [[memory-as-knowledge-graph.md]] in steady state. Adjacent layers: importance ratings come from a cheap reasoning pass (L3) or a calibrated confidence signal (L5, [[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]]); the **Bayesian-surprise** clock that decides *when an episode boundary occurs* (and thus what to consolidate) is the same negative-log-likelihood spike EM-LLM uses for segmentation — a free-energy framing ([[../13_cognitive_science_framings/predictive-processing-free-energy.md]]). Because consolidation is just LLM calls over stored text, it is fully **inference-time** — "learning" (durable structure) emerges from **writes and decay**, never weight updates ([[continual-learning-without-retrain.md]]).

## How to measure it

The claim is *decay + consolidation keep retrieval quality high and prompt size bounded as memory grows, without losing critical facts*. Measure on a **long-horizon multi-session** benchmark (LoCoMo, or a day-to-week simulated companion): plot **retrieval precision and answer accuracy vs number of stored memories** for (a) no-maintenance (grow-only), (b) decay-only, (c) decay+consolidation — showing maintenance preserves accuracy while grow-only degrades and bloats. Run a **critical-fact survival** probe: inject a rare important fact early, exercise hundreds of unrelated turns, then test recall under pure-decay vs importance-weighted-decay (demonstrating the salience fix). For drift, **re-summarize-from-source vs incremental-fold** and report divergence after k folds. See [[../18_evaluation_and_measurement/ab-testing-and-ablations.md]] and [[../18_evaluation_and_measurement/calibration-and-selective-eval.md]].

## Connections

- Sibling docs: [[long-term-memory-architectures.md]] (the tiers this maintains; reflection/recursive-summary/Mem0 introduced there), [[memory-as-knowledge-graph.md]] (Hebbian edges + pruning operate on its graph), [[continual-learning-without-retrain.md]] (promotion to procedures; memory-override as no-decay record), [[case-based-and-analogical-reasoning.md]] (consolidating solved cases).
- Cross-group: [[../13_cognitive_science_framings/predictive-processing-free-energy.md]] (Bayesian surprise as the write-clock), [[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]] (confidence ≈ memory strength), [[../12_context_management/working-set-and-eviction.md]] (decay ≈ cache eviction), [[../17_synthesis_architecture/open-problems.md]] (consolidation-drift, conflict resolution as unsolved).
- §16 metaphor: **Sleep consolidation** (a scheduled offline replay that promotes durable facts up the tier stack) and **forgetting-as-a-feature** (Ebbinghaus decay = OS cold-page eviction) — see [[../16_metaphors_and_analogies/inspiration-bank.md]] and [[../14_systems_software_lessons/operating-systems.md]].
- §15 prior-art that realizes it: [[../15_prior_art_local_repos/wizard-erasmus.md]] (`decay_memories`, `hebbian_strengthen`, `spaced_review`/`schedule_review`), [[../15_prior_art_local_repos/cognos.md]] (`src/memory/memory_consolidator.{h,cpp}`).
- [self improvement loops](../01_inference_time_reasoning/self-improvement-loops.md)
- [argumentation and defeasible](../07_neurosymbolic_and_verification/argumentation-and-defeasible.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [wizard erasmus](../15_prior_art_local_repos/wizard-erasmus.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## Sources

- W. Zhong et al., **"MemoryBank: Enhancing Large Language Models with Long-Term Memory,"** arXiv:2305.10250 — Ebbinghaus `R = exp(-Δt/S)` decay + recall reinforcement + personality-profile synthesis. *Caveat: decay params are heuristic; pure recency/strength can drop rare-but-critical facts unless importance-weighted.*
- J. S. Park et al., **"Generative Agents,"** arXiv:2304.03442 — reflection (synthesize semantic from episodic); importance rating; recency decay. *Caveat: importance ratings noisy and cost one LLM call each.*
- Q. Wang et al., **"Recursively Summarizing Enables Long-Term Dialogue Memory,"** arXiv:2308.15022 — recursive fold to a bounded running state. *Caveat: lossy; errors compound across folds (summary drift) — detection is unsolved.*
- P. Chhikara et al., **"Mem0,"** arXiv:2504.19413 — extract-then-reconcile (add/update/delete) for non-contradictory semantic memory. *Caveat: aggressive consolidation loses nuance; conflict policy at scale unsettled.*
- Repo paths: `Wizard_Erasmus/src/mcp/wizard_db.py` (`decay_memories` L2053 — use-count-aware `exp(-(age·dr)/(1+log1p(use_count)))`; `hebbian_strengthen` L2206); `Cognos/src/memory/memory_consolidator.{h,cpp}`. *These demonstrate the maintenance path running locally; they are mechanisms, not benchmark numbers.*
