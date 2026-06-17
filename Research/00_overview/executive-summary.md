# Executive Summary

You have a fixed, quantized local model on your own hardware. You cannot — or do not want to —
retrain its weights. **The central finding of this corpus is that you do not need to.** A frozen
model is a fixed *inference engine*; almost all of the intelligence a deployed system exhibits comes
from the machinery wrapped *around* that engine — what you feed it, how many times you run it, how
you check its output, what state you attach, and how you route and budget compute. That machinery is
an **outer loop**, and it is cheap, fast to stand up, fully reversible, and — unlike a fine-tune —
improvable without a GPU cluster. This document is the on-ramp: the frozen core, the augmentation
stack that surrounds it, the highest-ROI moves, and what to adopt first.

## The frozen core and the eight-band stack

Picture the deployed system as eight bands, bottom to top. The bottom two are the engine itself; the
top six are the outer loop. Every technique in this corpus places itself in exactly one band and
declares how it talks to its neighbours (the full map is the [taxonomy](taxonomy-map.md); the
committed design is [§17 proposed-architecture](../17_synthesis_architecture/proposed-architecture.md)).

- **L0 — weights + serving runtime.** A quantized model fitting on local hardware. The 4–5-bit
  sweet spot (Q4_K_M / AWQ / GPTQ / NF4) cuts memory ~3.5–4× vs fp16 while losing only ~1–2 points
  of task accuracy, and often *speeds up* single-stream decode 1.5–3× because decode is
  bandwidth-bound ([§06 quantization](../06_decoding_and_speed/quantization-and-formats.md)).
- **L1 — decoding controller.** Constrained/guided decoding for 100% structural validity;
  speculative decoding for ~2–6.5× lossless single-stream speedups; contrastive decoding (DoLa) for
  factuality with no retrain ([§06](../06_decoding_and_speed/guided-and-constrained-decoding.md)).
- **L2 — context assembly.** Retrieve / compress / extend / cache — the layer that decides *what the
  model sees* (RAG §04, long-context §06b, compression §12).
- **L3 — reasoning.** CoT, decomposition, sampling, search — *how many times and in what shape* you
  run the engine ([§01](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)).
- **L4 — verification.** External checks: solvers, CoVe, process-reward reranking — *is the output
  right?* ([§07](../07_neurosymbolic_and_verification/self-verification.md)).
- **L5 — probabilistic belief + abstain.** A Jaynesian confidence layer in decibels that fuses
  signals and gates answer / escalate / abstain ([§08](../08_probabilistic_bayesian_layer/confidence-in-decibels.md)).
- **L6 — memory.** Episodic + procedural memory: how a frozen model "learns" across sessions without
  a weight update ([§05](../05_memory_and_continual/long-term-memory-architectures.md)).
- **L7 — routing / orchestration.** Difficulty- and skill-aware dispatch, cascades, the external
  control loop that ties the bands together ([§11](../11_routing_cascades_ensembles/model-routing.md)).

Above L7 plug the **boundary cases** that *do* touch weights — parameter-efficient overlays
(LoRA/QLoRA, §02) and activation steering (§03) — covered only where a tiny, swappable, reversible
edit beats staying purely inference-time.

## The top recommendations, by return on tokens

The single most important quantitative theme is that **the cheapest levers have the highest ROI, and
returns diminish sharply as you spend more.** The full ranking is the
[cost-quality cheat-sheet](cost-quality-cheatsheet.md); the headline order:

1. **Zero-shot Chain-of-Thought** ("Let's think step by step"): +5–15% on multi-step reasoning for a
   handful of extra tokens. Free. Always on.
2. **Constrained decoding + a quantized 4-bit model**: 100% parseable output and a 1.5–3× decode
   speedup, at L0/L1 — pure infrastructure wins before any "intelligence" is added.
3. **Self-Consistency at N=4–8** with *adaptive stopping*: +12–20% on reasoning — but it **plateaus
   by N≈8**, so adaptive stopping (ReASC) buys the same quality at ~−70% samples. The plateau is the
   canonical "stop spending" datapoint.
4. **Decomposition** (Least-to-Most, +40–70% compositional generalization) and **program-aided
   reasoning** (PAL, +8% GSM8K and *eliminates* arithmetic error by offloading to an interpreter).
5. **RAG** for any volatile or proprietary knowledge — the only honest fix for stale facts, and the
   only one that yields citations. (Advanced RAG multiplies calls 3–10× for often single-digit
   gains, so adopt the cheap parts by default and *gate* the expensive parts per query-class.)
6. **External verification** (CoVe; process-reward reranking solved ~78% of a MATH subset, beating
   majority vote) — turns extra inference compute into accuracy where a cheap independent check
   exists.
7. **A calibrated belief + abstain layer** (§08): the most *distinctive* extra layer. Declining the
   riskiest fraction of queries can lift accuracy-on-answered from ~70% to ~90%+ — the main lever for
   cutting hallucination harm.
8. **Memory + procedure compilation** (§05): cache a task's solution after ~3 successes, then route
   to the cached procedure for a **10–100× saving** — and Mem0-style reconciled memory reports ~90%
   token / ~91% p95-latency savings versus stuffing full history into context.
9. **Routing & cascades** (§11): RouteLLM reports 2×–3.5× cost reduction at equal quality; FrugalGPT
   up to 98% on favourable workloads. The gain is in *the switch* — cheap path for easy inputs, big
   model only for the hard tail.

## What to adopt first, and why

Adopt in **ROI order, cheapest-first**, because the early layers are nearly free and the late layers
are expensive, brittle, and only worth it once the cheap wins are banked (the roadmap is
[§17 cheap-wins-first](../17_synthesis_architecture/cheap-wins-first.md)):

- **Day one (free, always on):** a quantized 4-bit model, constrained decoding for structured
  output, and Zero-shot-CoT. These cost essentially nothing and never regress.
- **Week one (cheap, high-ROI):** Self-Consistency *with adaptive stopping* on aggregatable answers;
  decomposition / PAL for anything with a computational core; a semantic answer cache (every cache
  hit removes a whole generation).
- **When facts are volatile or proprietary:** RAG — and *only* the cheap parts (late chunking, a
  reranker) by default; gate HyDE / decomposition / GraphRAG behind a per-query trigger.
- **When wrong answers are costly:** external verification (L4) feeding a **calibrated dB belief +
  abstain gate** (L5). This pair is what converts a fluent guesser into a system that knows when it
  does not know.
- **When work repeats across sessions:** structured memory + procedure compilation (L6).
- **When cost or latency bites:** difficulty/skill routing and cascades (L7) on top.
- **Only as flagged boundary cases:** a tiny LoRA/QLoRA cartridge for a *stable, high-volume*
  behaviour or output format, or activation steering for a cheap behavioural nudge — never for
  knowledge (retrieve that) and never as a correctness layer.

## Three caveats that govern everything

This is not a pile of additive wins. Three honest limits, documented as first-class throughout, bound
the whole enterprise:

1. **Unaided self-correction worsens reasoning** (Huang et al., 2310.01798). A model asked to "review
   and fix" its own logic with no *external* signal often degrades a correct answer. Self-refinement
   is for open-ended generation; correctness needs an *independent* check (execution, retrieval, a
   separate verifier). This is why the *decide* step in the control loop is an **external controller,
   never an in-prompt self-judge**.
2. **Gains are not additive.** You cannot sum the published deltas of stacked techniques —
   Self-Consistency on an already-well-prompted model recovers less than its standalone +17.9%; MoA
   over strong agents saturates or regresses. Measure the *stack*, not the parts
   ([§18 ab-testing](../18_evaluation_and_measurement/ab-testing-and-ablations.md)).
3. **Activation steering is unreliable per-sample.** A steering vector is a *mean* effect; 29–43% of
   individual samples can move the *wrong* way (Tan et al., 2407.12404). It is a control layer, never
   a correctness one.

And the meta-rule that makes any of it trustworthy: **you cannot claim a gain you cannot measure.**
Every technique doc names the dataset, metric, and ablation that would prove its central claim, and
§18 is the harness that keeps an augmentation from silently regressing.

## The proof it works

This is not speculative. Three local repositories already implement most of the stack: **Cognos**
(dual-role generate/critique, a decibel belief engine, Kalman-style evidence fusion → a
deliver/replan/abstain verdict, a ProbLog bridge), **Wizard_Erasmus** (decibel confidence, defeasible
argumentation, Brier self-calibration, procedure compilation, the cognitive-tool inventory), and
**context-reducer-lab** (measured prompt-economy strategies). They are documented in
[§15](../15_prior_art_local_repos/cognos.md) as existing proof plus gap analysis — the architecture
in §17 is an integration of working parts, not a greenfield design.

## Connections

- The argument behind this summary: [the-thesis.md](the-thesis.md).
- The full inventory of levers: [taxonomy-map.md](taxonomy-map.md).
- The ROI ranking with numbers: [cost-quality-cheatsheet.md](cost-quality-cheatsheet.md).
- Terms and acronyms: [glossary.md](glossary.md).
- The committed design + roadmap + control loop:
  [§17 proposed-architecture](../17_synthesis_architecture/proposed-architecture.md),
  [§17 cheap-wins-first](../17_synthesis_architecture/cheap-wins-first.md),
  [§17 composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md).
- The open problems that bound it: [§17 open-problems](../17_synthesis_architecture/open-problems.md).
- How to measure any of it: [§18 benchmarks](../18_evaluation_and_measurement/benchmarks-and-tasks.md).

## Sources

The claims above are sourced in their technique docs; the load-bearing anchors:

- Wei et al., **Chain-of-Thought Prompting**, arXiv:2201.11903; Kojima et al., **Large Language
  Models are Zero-Shot Reasoners**, arXiv:2205.11916 (+5–15% free).
- Wang et al., **Self-Consistency**, arXiv:2203.11171 (+12–20%, plateau by N≈8).
- Zhou et al., **Least-to-Most Prompting**, arXiv:2205.10625 (+40–70% compositional); Gao et al.,
  **PAL**, arXiv:2211.10435 (+8% GSM8K).
- Lewis et al., **Retrieval-Augmented Generation**, arXiv:2005.11401.
- Dhuliawala et al., **Chain-of-Verification**, arXiv:2309.11495; Lightman et al., **Let's Verify
  Step by Step**, arXiv:2305.20050 (~78% MATH).
- **Huang et al., LLMs Cannot Self-Correct Reasoning Yet**, arXiv:2310.01798 (the bounding caveat).
- Tan et al., **Analyzing the Generalization and Reliability of Steering Vectors**, arXiv:2407.12404
  (29–43% anti-steerability).
- Ong et al., **RouteLLM**, arXiv:2406.18665; Chen et al., **FrugalGPT**, arXiv:2305.05176.
- Jaynes, **Probability Theory: The Logic of Science** (the decibel belief scale).
- Local repos: `C:\Users\Oleh\Documents\GitHub\{Cognos, Wizard_Erasmus, context-reducer-lab}`.
