# Cost-Quality Cheat-Sheet

This is the **single ROI table** for the whole corpus: every major augmentation, ranked by
*quality-delta-per-unit-cost*, with the published number, the cost multiplier, and the regime where it
pays. It re-sorts the [taxonomy](taxonomy-map.md)'s catalogue by *return on tokens* so you can decide
**what to spend on first**. The companion that makes any of these numbers reproducible on your own
workload is [§18 cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).

**Read the numbers as ceilings, not promises.** Every figure is from the technique's source paper on
*its* benchmark; your model, prompt baseline, and task will differ. And the single most important
meta-rule: **gains are not additive** — you cannot sum the deltas below. Self-Consistency on an
already-well-prompted model recovers far less than its standalone +17.9%; Mixture-of-Agents over strong
agents saturates or regresses. Measure the *stack*, not the parts
([§18 ab-testing](../18_evaluation_and_measurement/ab-testing-and-ablations.md)). "Cost" is relative to
one greedy forward pass; "×N" means N times the base inference.

## Tier 0 — free or infrastructural (adopt unconditionally)

| Technique | Quality delta (with numbers) | Cost | When to use | Doc |
|---|---|---|---|---|
| **Zero-shot CoT** ("think step by step") | **+5–15%** on multi-step reasoning | ~1× + a few tokens | Always; default-on for any reasoning | [§01](../01_inference_time_reasoning/chain-tree-graph-of-thought.md) |
| **4–5-bit quantization** (Q4_K_M/AWQ/GPTQ/NF4) | −1–2 pts accuracy for **~3.5–4× less VRAM**; often **1.5–3× faster** single-stream | <1× (saves) | Always, locally; the L0 starting point | [§06](../06_decoding_and_speed/quantization-and-formats.md) |
| **Constrained / guided decoding** | **100% structural validity**; raises task score by removing format errors | ~free per-token mask | Any output code must parse (JSON/SQL/tool args) | [§06](../06_decoding_and_speed/guided-and-constrained-decoding.md) |
| **Type/schema/compile check** | Catches malformed output deterministically | µs–ms subprocess | The cheapest verification tier; pair with constrained decode | [§07](../07_neurosymbolic_and_verification/type-checking-as-verification.md) |
| **Calibrated logprob / SEP probe** | ECE **−~50%** (Platt/temperature); SEP ≈ semantic-entropy quality at **~1/10 cost** | 0 extra generations (1 fwd pass) | Always when logprobs/hidden states available — the local sweet spot | [§08](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) |
| **Semantic answer cache** | Removes a whole generation per hit; at 30% hit-rate, −30% generations | ~ms on miss; *negative* on hit | Any workload with query repetition | [§04](../04_retrieval_augmentation/semantic-and-response-caching.md) |
| **Memory decay + Hebbian edges** | Keeps retrieval fast/on-topic as memory grows | arithmetic + a batched UPDATE | Every session, if you keep memory | [§05](../05_memory_and_continual/consolidation-and-decay.md) |

## Tier 1 — cheap, high-ROI (adopt early, gate by query-class)

| Technique | Quality delta (with numbers) | Cost | When to use | Doc |
|---|---|---|---|---|
| **PAL / Program-aided** | **+8% GSM8K**; *eliminates* arithmetic error | 1 gen + 1 exec (~ms) | Any computational core: math, dates, units, counting | [§07](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) |
| **Decomposition** (Least-to-Most) | **+40–70% compositional generalization** | ~k× (one call/sub-step) | Problems harder than your exemplars; structured tasks | [§01](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) |
| **Self-Consistency @ N=4–8** | **+12–20%**; **plateaus by N≈8** | 4–8× (parallel) | Aggregatable answers; the default CoT upgrade | [§01](../01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| **Adaptive SC (ReASC)** | **Same as fixed-N at −~70% samples** | ~1.3–3× | Always prefer over fixed-N Self-Consistency | [§01](../01_inference_time_reasoning/self-consistency-and-ensembles.md) |
| **RAG (cheap parts: late-chunk + rerank)** | The only honest fix for stale facts; yields citations | +1 retrieval | Volatile / proprietary knowledge | [§04](../04_retrieval_augmentation/rag-foundations.md) |
| **Prompt compression** (LongLLMLingua) | **+21.4% NaturalQuestions**; LLMLingua-2 **2.9× lower latency** | small/CPU scorer; net latency usually *drops* | Long, redundant prompts (many RAG chunks, long history) | [§12](../12_context_management/prompt-compression.md) |
| **Contrastive decoding** (DoLa/CFG) | Factuality / instruction-adherence gain | ~2 forward passes/step | When the model under-follows constraints; gate off otherwise | [§06](../06_decoding_and_speed/contrastive-decoding.md) |
| **Auto-prompting** (OPRO/APE/EvoPrompt) | OPRO **+8% GSM8K / +50% on some BBH**; EvoPrompt **+25%** vs human | offline search budget | Narrow, single-instruction, cleanly-scored tasks | [§09](../09_prompt_program_optimization/auto-prompting.md) |
| **DSPy compile** (BootstrapFewShot) | Multi-point→tens-of-points; **small compiled ≈ larger hand-prompted** | offline compile; demos are the cheap win | Multi-stage pipelines with a metric | [§09](../09_prompt_program_optimization/dspy-and-compile.md) |

## Tier 2 — correctness & control (adopt when wrong answers are costly)

| Technique | Quality delta (with numbers) | Cost | When to use | Doc |
|---|---|---|---|---|
| **CoVe (Chain-of-Verification)** | Beats ChatGPT/Perplexity on long-form factuality | ~3–4 sequential passes | Factual / list / long-form output | [§07](../07_neurosymbolic_and_verification/self-verification.md) |
| **PRM-rerank** (process-reward) | **~78% MATH** (beats ORM & majority vote) | N samples + scoring | Selecting among sampled reasoning chains | [§07](../07_neurosymbolic_and_verification/self-verification.md) |
| **Self-Debug** | **+up to 12% MBPP**; SOTA text-to-SQL | ≤3 (gen+exec) | Code, text-to-SQL (executable feedback) | [§07](../07_neurosymbolic_and_verification/self-verification.md) |
| **CodeT** (dual-execution agreement) | **+18.8% pass@1 HumanEval** | K solutions × M tests | Code selection without given tests | [§07](../07_neurosymbolic_and_verification/self-verification.md) |
| **Solver bridge** (Z3/SatLM, Logic-LM) | SatLM **+23% over PAL**; Logic-LM **+39% over standard** | 1 gen + 1 solve (ms–s) | Constraints easy / procedure hard; deduction puzzles | [§07](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) |
| **Calibrated dB belief + abstain gate** | Accuracy-on-answered **~70%→~90%+** by declining the riskiest fraction | ~free at runtime (1–2 comparisons) | When hallucination harm matters — the distinctive layer | [§08](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) |
| **Evidence fusion** (Bayesian/Kalman) | Improves accuracy *and* calibration; degrades gracefully | a few multiplies per decision | When ≥2 semi-independent signals exist | [§08](../08_probabilistic_bayesian_layer/evidence-fusion.md) |
| **Semantic entropy** | Best black-box confabulation detector (Nature 2024) | K + NLI clustering | Open-ended QA, contested cases *only* | [§08](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) |
| **Conformal threshold** | Formal `1−α` coverage bound | 0 at runtime (cal-set offline) | When a *guaranteed* error rate is required | [§08](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) |

## Tier 3 — amortized & systemic (adopt when work repeats / cost bites)

| Technique | Quality delta (with numbers) | Cost | When to use | Doc |
|---|---|---|---|---|
| **Procedure compilation** (memory) | **10–100× saving** on repeated task families | tiny per-trace bookkeeping | Tasks that recur (cache the solution after ~3 successes) | [§05](../05_memory_and_continual/continual-learning-without-retrain.md) |
| **Reconciled memory** (Mem0-style) | **~90% token / ~91% p95-latency** savings vs full-history stuffing | 1–3 extra calls/turn | Long multi-session conversations | [§05](../05_memory_and_continual/long-term-memory-architectures.md) |
| **Case-based reuse** (Buffer-of-Thoughts) | Higher accuracy at **~12% of ToT multi-query cost** | template instantiation | Recurring problem structure with a populated library | [§05](../05_memory_and_continual/case-based-and-analogical-reasoning.md) |
| **Model routing** (RouteLLM) | **2×–3.5× cost reduction at equal quality** | 1 cheap classifier pass | Mixed-difficulty workloads | [§11](../11_routing_cascades_ensembles/model-routing.md) |
| **Cascades** (FrugalGPT) | **up to 98% cost reduction** at equal/better accuracy (favourable data) | cheap pass + gated escalation | Heavy tail of easy queries | [§11](../11_routing_cascades_ensembles/cascades-and-frugality.md) |
| **Skill/adapter routing** (S-LoRA, LoRAHub) | Picks the right *skill* per query | small matmul + classifier | A library of LoRA cartridges | [§11](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) |
| **Speculative decoding** (Medusa/EAGLE) | **~2–6.5× lossless** single-stream speedup | draft+verify (low-batch only) | Single-user / low-batch latency | [§06](../06_decoding_and_speed/speculative-and-parallel-decoding.md) |
| **PagedAttention serving** (vLLM) | up to **~24× throughput** (multi-user) | batch-dependent | Concurrent / multi-user / shared-prompt serving | [§06](../06_decoding_and_speed/serving-and-throughput.md) |
| **KV-cache eviction** (H2O/SnapKV) | ~20% KV at **~29× throughput**; SnapKV 8.2× mem / 3.6× speed | scoring overhead | Decode-time memory pressure / long prompts | [§12](../12_context_management/working-set-and-eviction.md) |

## Tier 4 — boundary cases that touch weights, and the long tail

| Technique | Quality delta (with numbers) | Cost | When to use | Doc |
|---|---|---|---|---|
| **Tree-of-Thought** | 4%→**74% Game-of-24** | b·D·k calls (explodes) | *Search* puzzles only; shallow trees | [§01](../01_inference_time_reasoning/chain-tree-graph-of-thought.md) |
| **LoRA / QLoRA overlay** | On par with full FT (WikiSQL **73.8→74.0**); 65B on one 48GB GPU | offline train; **~0 merged** at inference | Stable, high-volume behaviour/format — *not* knowledge | [§02](../02_parameter_efficient_overlays/lora-qlora.md) |
| **YaRN / dynamic-NTK** | Unlocks 32k–128k window (frozen, dynamic-NTK; tiny adapt for YaRN) | config flag → few hundred GPU-h | Need a longer window — *verify real recall with RULER* | [§06b](../06b_long_context_without_retraining/position-interpolation-and-yarn.md) |
| **Self-Extend** (training-free) | Llama-2-7B 4k→**16k**, recall ≈ trained extensions | one floor-div per pair | Read a 16k–32k doc now, no training | [§06b](../06b_long_context_without_retraining/training-free-extension.md) |
| **Steering vectors** (ITI/CAA) | ITI TruthfulQA **32.5%→65.1%** — but **29–43% of samples move the WRONG way** | ~free (one vector add) | Cheap behavioural nudge; *control, never correctness* | [§03](../03_activation_representation_engineering/steering-vectors.md) |
| **Knowledge editing** (ROME/MEMIT) | Edits facts in weights | one-time compute | Only when retrieval can't guarantee the trigger fires | [§02](../02_parameter_efficient_overlays/model-knowledge-editing.md) |
| **Mixture-of-Agents** | Self-MoA **+6.6% AlpacaEval**; but **~4× latency** & one bad agent collapses it | agents × layers | Open-ended generation only; *not* closed logic | [§11](../11_routing_cascades_ensembles/mixture-of-agents.md) |

## How to read the table (and the traps)

- **Diminishing returns are the rule.** Self-Consistency plateaus by N≈8; advanced RAG multiplies calls
  **3–10× for often single-digit gains**; LINC k-voting is **k× (~10×)** and can cost more than just
  routing to a bigger model. Spend the cheap tiers fully before buying the expensive ones.
- **Cost flips with batch size.** Speculative decoding and 4-bit decode *speedups* exist at low batch and
  **shrink to ~1× or negative at large batch**; PagedAttention's **~24×** is the *opposite* regime
  (throughput under concurrency). Match the technique to your serving profile.
- **Every "control" number has a per-sample caveat.** Steering's headline +33pp hides a third of cases
  getting worse; verbalized/self-reported confidence is shaky and needs calibration. Caveats travel with
  the claim — see each linked doc.
- **The honest ceiling.** No row *installs* capability the weights lack; the loop elicits and routes
  latent competence (the [thesis](the-thesis.md)). When you hit that ceiling, escalate in the cascade or
  add a tiny overlay — measured, never assumed.

## Connections

- The reader's entry point: [executive-summary.md](executive-summary.md).
- The full catalogue these rows re-sort: [taxonomy-map.md](taxonomy-map.md).
- Why cheap-first is the right order: [§17 cheap-wins-first](../17_synthesis_architecture/cheap-wins-first.md).
- The non-additivity rule this table depends on:
  [§18 ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md).
- Making these numbers reproducible on your workload:
  [§18 cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).

## Sources

Each figure is sourced in its linked technique doc; the load-bearing anchors are Wei 2201.11903
(CoT), Wang 2203.11171 (Self-Consistency, plateau), Zhou 2205.10625 (Least-to-Most), Gao 2211.10435
(PAL), Dhuliawala 2309.11495 (CoVe), Lightman 2305.20050 (PRM ~78% MATH), Chen 2207.10397 (CodeT),
Ong 2406.18665 (RouteLLM), Chen 2305.05176 (FrugalGPT), Tan 2407.12404 (steering anti-steerability),
and the Mem0 / vLLM / EAGLE / YaRN / Self-Extend reports cited in §05, §06, and §06b.
