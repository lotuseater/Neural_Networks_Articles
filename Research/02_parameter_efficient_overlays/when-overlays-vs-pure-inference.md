# When a Tiny Trained Overlay Beats Staying Inference-Only

## What it is

This is the **decision doc** for the whole parameter-efficient-overlays group: a procedure for choosing whether to cross the corpus's central boundary. On one side is **pure inference-time augmentation** — prompting, retrieval ([RAG](../04_retrieval_augmentation/rag-foundations.md)), [steering vectors](../03_activation_representation_engineering/steering-vectors.md), decoding tricks, [memory](../05_memory_and_continual/external-memory.md), tool use, [routing/ensembles](../11_routing_cascades_ensembles/model-routing.md) — none of which touches a single weight. On the other side is a **tiny trained overlay** — a [LoRA/QLoRA](lora-qlora.md) delta or an [adapter/prefix](adapters-prefix-llama-adapter.md) — which *does* learn weights, but few, cheap, and swappable. The default in this corpus is **stay inference-only**; the overlay is the deliberate escape hatch. The job here is to say *precisely when* the escape hatch pays for its fixed cost.

The core trade is **amortization**: an overlay converts a *recurring per-inference cost* (tokens spent re-explaining the task, retrieved context, multi-sample voting, long reasoning chains) into a *one-time training cost* plus a near-zero (LoRA-merged) or small (adapter) per-inference cost. So the question is essentially: **does the behavior repeat often enough, stably enough, and is it learnable-in-subspace enough, that baking it in beats paying for it every time?**

## How it works (the decision procedure)

Walk these gates in order. The **first** that fires decides; you only reach an overlay if none of the "stay inference-only" gates trip.

**Gate 1 — Is the need *knowledge* or *behavior*?**
- *Volatile/large/auditable knowledge* (facts that change, a big corpus, anything needing citations or freshness guarantees) → **RAG, not an overlay.** Overlays bake knowledge into weights where it goes stale, can't be cited, and risks hallucinated half-memories. This is the sharpest rule in the doc. (See the [knowledge-editing](model-knowledge-editing.md) boundary for the *single-fact* exception.)
- *Behavior / skill / style / format / dialect / tool-protocol* that is stable → continue to Gate 2.

**Gate 2 — How much supervised data do you have?**
- **0 examples** → prompting / few-shot / [steering vectors](../03_activation_representation_engineering/steering-vectors.md). You can't train an overlay without a signal.
- **<~100 examples** → still prefer prompting or steering; overlays under-fit and overfit simultaneously at this scale. Prefix-tuning's low-data edge (+2.9 BLEU) is the *upper* end of this band, not a floor.
- **~10²–10⁴ examples** → overlay is now viable; continue to Gate 3.
- **»10⁴ examples and you own the base** → an overlay still usually wins on cost, but this is the regime where heavier fine-tuning is at least on the table (out of scope for this frozen-model corpus).

**Gate 3 — Is the target *in-subspace* (low intrinsic rank)?**
- *A re-weighting of capabilities the model already has* (tone, format, a domain it has seen, a fixed reasoning template) → **overlay fits beautifully** — this is exactly the low-rank regime LoRA exploits.
- *A genuinely new capability or reasoning the base lacks* → an overlay won't conjure it; reconsider the base model, or compose tools/[programmatic inference](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md). Low rank means *small* adjustments.

**Gate 4 — What's the recurring inference cost you'd be amortizing?**
Estimate the per-request overhead of the inference-only solution: prompt/few-shot tokens, retrieved-context tokens, number of samples for self-consistency, reasoning-chain length. Multiply by request volume. If that recurring cost is **large and the behavior is hit often**, the overlay's fixed training cost (LoRA: ~MB artifact, ~hours on one GPU via QLoRA) amortizes fast. If the behavior is **rare or one-off**, the training cost never amortizes — stay inference-only.

**Gate 5 — Latency and serving shape.**
- Need **zero added latency** and a single specialization → **LoRA, merged.**
- Need **many specializations over one base** → **LoRA, hot-swapped** (S-LoRA / [adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md)); accept small unmerged overhead.
- Can tolerate +20–30% latency, want robust quality → **adapters.**
- Want the smallest artifact / good low-data / generation task → **prefix-tuning** (but it eats context tokens forever).

**Gate 6 — Operational constraints.**
Can you tolerate a (short) training run, a labeled dataset, MLOps to version/serve cartridges, and regression-testing for catastrophic forgetting? If *no* (no data pipeline, no eval harness, must ship today, must guarantee base behavior untouched) → **stay inference-only** even if Gates 1–5 favored an overlay. Inference-only methods are reversible and weight-neutral by construction; an overlay is an asset you must maintain.

## Cost / quality & when to use — the comparison table

| Dimension | Pure inference-time | Tiny trained overlay (LoRA/adapter/prefix) |
|---|---|---|
| Touches weights? | No (fully reversible) | Yes, but tiny + swappable |
| Setup cost | ~0 (write a prompt / index a corpus) | Labeled data + training run (hrs on 1 GPU via QLoRA) |
| Per-inference cost | **Recurring**: extra tokens / samples / retrieval | **~0 merged** (LoRA) / small (adapter) / context tax (prefix) |
| Freshness | Excellent (swap the index/prompt instantly) | Poor (stale until retrained) |
| Citations / auditability | Yes (retrieval shows sources) | No |
| Best for | Volatile knowledge, one-offs, no-data, must-not-touch-base | Stable repeated behavior, format/persona/dialect, high-volume |
| Forgetting risk | None | Low but nonzero — must regression-test |
| Artifact to manage | Prompt / vector DB | Versioned MB-scale cartridge per skill |

**Rule of thumb:** *Knowledge → retrieve. Behavior, occasional → prompt/steer. Behavior, stable + high-volume → bake into an overlay.* And the combiner that is usually best in practice: **overlay for the durable skill/format + RAG for the volatile facts + prompting for the per-request specifics** — these compose, they are not exclusive. A LoRA that fixes your output schema and tool-call dialect, feeding a retriever that supplies fresh facts, behind a router that picks the right cartridge, is the canonical "frozen local LLM made smarter" stack.

## How it augments a FROZEN local LLM

This doc is the **L7 control-loop policy** that decides which augmentation layer to engage for a given workload — it sits above the individual techniques and routes between them. In stack terms it answers: *for this request class, do we modify L0 (load an overlay), enrich L2 (retrieve/prompt), or adjust L4–L6 (steer/decode/sample)?* The concrete artifact is a **decision policy** (the gates above) wired into the router: high-volume stable skills get a pre-trained cartridge attached; everything else is served by the frozen base plus inference-time augmentation. Because overlays and inference-time methods **compose**, the policy is not either/or per system — it's per *capability*: bake the stable parts, retrieve the fresh parts, prompt the rest.

The honest framing the corpus insists on: **prefer the reversible, weight-neutral option until an overlay clearly wins on amortized cost.** Inference-only augmentation has no training run, no forgetting risk, instant freshness, and full auditability; you give those up only when a behavior is so stable and so frequently invoked that paying for it every inference is the more expensive mistake. Most "should I fine-tune?" questions, examined through these gates, resolve to "no — retrieve or prompt instead"; the overlay is the *minority* answer, reserved for the genuinely stable, genuinely repeated, in-subspace behavior.

## Connections

- [PEFT overview](peft-overview.md) — the boundary this doc turns into a procedure.
- [LoRA & QLoRA](lora-qlora.md) — the overlay you pick at Gate 5 for zero-latency / multi-skill serving.
- [Adapters, Prefix-Tuning, LLaMA-Adapter](adapters-prefix-llama-adapter.md) — the additive overlays for the other Gate-5 branches.
- [Model knowledge editing](model-knowledge-editing.md) — the *single-fact* exception to Gate 1's "knowledge → retrieve."
- [RAG foundations](../04_retrieval_augmentation/rag-foundations.md) — the Gate-1 winner for volatile/auditable knowledge.
- [Steering vectors](../03_activation_representation_engineering/steering-vectors.md) — the Gate-2 (<100 examples) and training-free behavior alternative.
- [External memory](../05_memory_and_continual/external-memory.md) — the non-weight way to "remember" new information.
- [Model routing](../11_routing_cascades_ensembles/model-routing.md) & [skill & adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — where this decision policy is enforced at serve time.
- [Decomposition & prompt-as-program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md) — the prompting baseline an overlay must beat to be worth it.
- **§16 metaphor:** [myth, literature & magic](../16_metaphors_and_analogies/myth-literature-and-magic.md) — choosing between *carrying a reference scroll* (retrieve), *speaking the right words each time* (prompt), and *forging the skill into the blade* (overlay).
- **§15 prior-art:** [what is already built vs missing](../15_prior_art_local_repos/what-is-already-built-vs-missing.md) — the local repos sit entirely on the inference-only side (memory + compiled procedures); this doc marks where an overlay would be the first weight-touching step.
- [test time compute scaling](../01_inference_time_reasoning/test-time-compute-scaling.md)
## How to measure it

You're validating a **policy**, so the metric is *cost-at-equal-quality across the whole workload*, not a single task score:
1. **Amortization curve.** For a target behavior, build both an inference-only solution (best prompt + retrieval) and an overlay (LoRA). Plot **total cost vs request volume**: inference-only is a steeper line (recurring per-request tokens), the overlay is a high intercept (training) + shallow slope. The **crossover request-count** is the decision threshold — below it, stay inference-only; above it, bake. Report it per behavior class.
2. **Equal-quality check.** Confirm both solutions hit the same task quality (so you're comparing cost honestly, not buying cheapness with quality loss) — per [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md).
3. **Freshness / forgetting probes.** For the overlay, measure (a) staleness: accuracy on facts that changed after training; (b) catastrophic forgetting: regression on a held-out suite of base skills the overlay shouldn't have touched. Inference-only scores ~0 staleness and ~0 forgetting by construction — that's the cost of crossing the boundary, and it must be quantified per [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md).
4. **Composition test.** Verify overlay + RAG + prompt *together* beats any one alone on a mixed workload (stable-skill + fresh-fact + per-request-specific) — the practical recommendation this doc makes.

## Sources

- Hu et al. *LoRA: Low-Rank Adaptation of Large Language Models.* arXiv:2106.09685, 2021. (On disk: `First_Articles/LORA -- LOW-RANK ADAPTATION OF LARGE LAN.pdf`.) — the low-rank/in-subspace basis for Gate 3 and the zero-latency merge for Gate 5.
- Dettmers et al. *QLoRA: Efficient Finetuning of Quantized LLMs.* arXiv:2305.14314, 2023. (On disk: `First_Articles/QLORA - Efficient Finetuning of Quantized LLMs.pdf`.) — the "hours on one GPU" training-cost figure that makes overlays cheap to amortize.
- Li & Liang. *Prefix-Tuning.* ACL 2021, arXiv:2101.00190. (On disk: `First_Articles/Optimizing Continuous Prompts for Generation.pdf`.) — the low-data (+2.9 BLEU) edge that sets the upper bound of Gate 2's "<100 examples" band, and the context-token cost in Gate 5.
- Xu et al. *Parameter-Efficient Fine-Tuning Methods for Pretrained Language Models.* arXiv:2312.12148, 2023. (On disk: `First_Articles/Parameter-Efficient Fine-Tuning Methods for.pdf`.) — the method menu the Gate-5 branches choose from.
- Lewis et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020, arXiv:2005.11401. — the Gate-1 alternative (retrieve volatile knowledge rather than bake it). *(Caveat: the crossover threshold is workload-specific — there is no universal request-count at which baking wins; measure it per behavior, per traffic pattern.)*
