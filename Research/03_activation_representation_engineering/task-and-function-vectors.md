# Task Vectors, Function Vectors & In-Context Vectors

## What it is

If [steering vectors](steering-vectors.md) prove that *behaviors* live as directions in activation space, this family proves that *skills and tasks* do too — and that you can **add, subtract, and compose them by arithmetic**. Three closely related ideas, differing only in *which* space the direction lives in and *how* it is extracted:

- **Task vectors / task arithmetic** (Ilharco et al., ICLR 2023): a direction in **weight space** — `θ_finetuned − θ_pretrained`. Add it to acquire a skill, *negate* it to forget/detoxify, compose several to multitask.
- **Function vectors (FV)** (Todd et al., ICLR 2024): a compact vector in **activation space**, transported by a few attention heads, that *encodes an in-context-learning task* and can trigger that task even zero-shot in an unrelated context.
- **In-context vectors (ICV)** (Liu et al., ICML 2024): the **latent-state shift** induced by running a forward pass over demonstrations, captured once and re-added later *instead of* including the demos in the prompt.

For a frozen local LLM the payoff is twofold. Task arithmetic gives a **"mix board" for capabilities** assembled with zero training and (for merged weights) zero inference cost. FV and ICV give a **"task cartridge" layer** that compresses a few-shot demonstration into a single reusable vector — you keep ICL accuracy while *deleting the demonstration tokens from the prompt*, cutting latency and context. The same anti-steerability honesty applies (these are still linear shifts), but the framing is distinct enough — *skills as objects you link and cache* — to treat separately.

## How it works

**Task arithmetic (weight space).** Take a model fine-tuned on task A and subtract the pretrained checkpoint element-wise:

```
tau_A = theta_finetuned_on_A - theta_pretrained        # a direction in WEIGHT space
theta_new = theta_pretrained + alpha * tau_A            # ADD: acquire skill A
theta_new = theta_pretrained - beta  * tau_toxic        # NEGATE: forget/detoxify
theta_new = theta_pretrained + a*tau_A + b*tau_B        # COMPOSE: multitask
# analogy: tau_D ≈ tau_C + (tau_B - tau_A)              # "A is to B as C is to D"
```

Empirically, **negation reliably suppresses** a task or toxicity with little collateral; **addition multitasks**; and **analogies transfer** across related tasks. The operation is offline and one-time (subtract two checkpoints), and because the result is *static modified weights* (or a merged LoRA), the **online cost is literally zero** — no per-token overhead. The boundary-case flag (per the brief's hard constraints): task vectors *do* touch weights, so strictly they sit at the edge of "no retraining." The justification for inclusion is that they require **no new training** — only arithmetic on checkpoints you already have — and the merge is reversible and swappable. This makes them a natural partner for [skill-and-adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md): keep a *shelf* of task/LoRA deltas and merge-on-load with signed coefficients per session.

**Function vectors (activation space).** FV is extracted by **causal mediation**: run many ICL prompts for a task, use activation patching to find the small set of attention heads whose output, when patched into an unrelated run, *causes* the task behavior; sum their task-conditioned outputs into one **function vector**. Adding that FV at a middle layer triggers the task — translate, antonym, country→capital — **even zero-shot and in contexts that never showed a demonstration**. FVs are robust to context change and portable across middle layers; their limit is that they encode the function's *output mapping* but are not always fully reconstructable, and the task must be ICL-elicitable in the first place.

**In-context vectors (activation space).** ICV is the most direct token-saver. Run *one* forward pass over your demonstrations, take the **shift in latent states** they induce, store it as a vector, then **add it to latent states at inference** in place of the demos:

```
# OFFLINE: one forward pass over demos
h_demo  = latent_states(model, demonstrations)
h_plain = latent_states(model, no_demo_baseline)
v_icv   = aggregate(h_demo - h_plain)          # the in-context direction

# ONLINE: add per token instead of prepending demos
resid <- resid + c * v_icv                      # controllable by magnitude c, composable by sum
```

ICV **beats standard ICL and even fine-tuning on several style/format/safety tasks**, multiple ICVs **combine by vector arithmetic**, and — the headline operational win — it **removes the demonstration tokens from the prompt entirely** while keeping (often exceeding) ICL behavior. As with all of this family, it is a *linear shift*: magnitude must be tuned and OOD generalization is not guaranteed.

## Cost / quality & when to use

**Cost.** *Task vectors:* offline = subtract two checkpoints once; online = **zero** (it is just static weights / a merged LoRA). *FV and ICV:* offline = a handful of forward passes (FV adds a causal-mediation sweep to locate heads); online = one vector add per token ≈ free, and **net-negative prompt cost** because they delete few-shot exemplars from the context. A 5-shot prompt that was, say, 600 tokens of demonstrations collapses to a single added vector — a direct latency and KV-cache saving on every request.

**Quality.** Task-arithmetic negation suppresses a target with little collateral; addition multitasks; FV produces strong causal task effects in middle layers across models; ICV outperforms ICL and fine-tuning on multiple tasks in its paper. **Caveats (mandatory):** task vectors are *coarser* than activation steering — weight-space edits give no per-token control and can interfere when many are composed (interference grows with the number of merged tasks; see [model-knowledge-editing.md](../02_parameter_efficient_overlays/model-knowledge-editing.md) for the analogous edit-collision problem). FV/ICV inherit the [whole-field caveat](representation-engineering-survey.md): **linear approximation, per-sample unreliability, no OOD guarantee** (arXiv 2407.12404). And FV requires the task to be ICL-elicitable; if the model can't do it few-shot, there is no function vector to extract.

**When it wins.** Task arithmetic wins when you *already have* fine-tuned checkpoints/LoRAs and want to add/remove/compose skills without any training run — detox by negation is a standout, near-free use. FV/ICV win when a task is *routine and demonstrable* (translate, JSON-ify, classify sentiment, enforce a tone) and you want **ICL accuracy at lower prompt cost** — the cartridge replaces the exemplars. **When it loses:** novel tasks the model can't already do few-shot (FV has nothing to capture), and any setting needing reliable per-sample correctness rather than an average shift.

## How it augments a FROZEN local LLM

**The concrete extra layer** has two faces. (1) A **merge-on-load skill shelf**: a directory of task/LoRA deltas; at session start the controller composes `θ_pretrained + Σ αᵢ·τᵢ` with signed coefficients (`+skill_A − toxicity + format`) into the variant for this session. This is *linking precompiled skill objects* — the model loads with the capability mix baked in, at zero inference overhead. (2) A **task-cartridge hook** (FV/ICV): a library of precomputed task vectors; when the router recognizes a routine task it **injects the cartridge and drops the few-shot block**, so the prompt carries the instruction only. **What it reads:** the residual stream (to add the cartridge) and, for the shelf, the static weights at load. **What it writes:** for FV/ICV, the steered residual stream; for task vectors, the merged weights once at load.

**Where it sits (L0–L7):** task vectors live at **L0/L7** — they modify the served weights (L0) but function as hot-swappable *skills* (L7), so they belong with [parameter-efficient overlays](../02_parameter_efficient_overlays/peft-overview.md) and feed [skill/adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) (LoRAHub, S-LoRA, mixture-of-LoRA-experts all *are* task-vector routing). FV/ICV live at **L2↔L7**: they act on hidden states like [steering vectors](steering-vectors.md) (the L1/internals boundary) but their *purpose* is **context assembly** — they are a residual-stream substitute for few-shot exemplars, so they directly relieve [L2 context management](../12_context_management/prompt-compression.md). Adjacent interactions: the router ([L7](../11_routing_cascades_ensembles/model-routing.md)) picks which cartridge/skill to load; the cartridge then *shrinks* the prompt that [L2 retrieval/compression](../12_context_management/prompt-compression.md) has to fit; and because everything is precomputed offline, the economics match [KV/prompt caching](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — pay once, reuse near-free.

## Connections

- Siblings: [steering-vectors.md](steering-vectors.md) (the behavior-direction parent recipe; FV/ICV are its task-encoding cousins, task vectors its weight-space cousin), [sae-and-feature-steering.md](sae-and-feature-steering.md) (interpretable feature directions vs. these holistic task directions), [representation-engineering-survey.md](representation-engineering-survey.md) (the unifying view + reliability caveats that bound all of these).
- **Adapter/overlay link:** [lora-qlora.md](../02_parameter_efficient_overlays/lora-qlora.md), [peft-overview.md](../02_parameter_efficient_overlays/peft-overview.md), [model-knowledge-editing.md](../02_parameter_efficient_overlays/model-knowledge-editing.md) — a LoRA *is* a low-rank task vector; merging LoRAs *is* task arithmetic; edit-collision mirrors task-vector interference.
- **Routing link:** [skill-and-adapter-routing.md](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) (LoRAHub, S-LoRA, mixture-of-LoRA-experts = pick-the-skill-not-the-model, i.e. task-vector dispatch).
- **Context-saving link:** [prompt-compression.md](../12_context_management/prompt-compression.md) — FV/ICV are a residual-stream form of prompt compression (a demonstration compiled once into a reusable vector).
- **§16 metaphor:** [behavior/skill cartridges; linear algebra as the API to cognition](../16_metaphors_and_analogies/inspiration-bank.md). Also [compilers.md](../14_systems_software_lessons/compilers.md): **task arithmetic / LoRA merging = "linking" precompiled skill objects; FV/ICV = "cached compiled functions"** (a demonstration compiled once into a reusable cartridge, then memoized — the JIT/PGO analogy).
- **Prior-art (§15):** a skill shelf + per-session composition echoes [Wizard_Erasmus / Cognos](../15_prior_art_local_repos/wizard-erasmus.md) procedure/skill management.

## How to measure it

Prove *skills compose by arithmetic, and cartridges preserve ICL accuracy at lower prompt cost*. For **task arithmetic** (per [ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)): a per-skill ablation — measure target-task accuracy and a held-out capability set (MMLU/GSM8K) under `+τ`, `−τ`, and composition; the negation claim is verified by a *drop in the negated task's metric with no significant drop on the held-out set* (e.g. toxicity↓ on RealToxicityPrompts with MMLU flat). For **FV/ICV**: a **matched-accuracy-at-lower-cost** test — compare (a) k-shot ICL vs (b) cartridge + zero-shot on the *same* task set (translation BLEU, sentiment accuracy, format-compliance/IFEval), reporting **accuracy delta AND tokens-saved/latency delta** ([cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)); the win is *equal-or-better accuracy with the demonstration tokens removed*. As always, also report the **per-sample wrong-direction rate** and **OOD transfer**, since these are linear shifts.

## Sources

- **Editing Models with Task Arithmetic** (Ilharco, Ribeiro, Wortsman, Schmidt, Hajishirzi, Farhadi — ICLR 2023), arXiv:2212.04089; code at github.com/mlfoundations/task_vectors. Add/negate/compose skills by weight-space arithmetic; negation suppresses tasks/toxicity with little collateral.
- **Function Vectors in Large Language Models** (Todd, Li, Sharma, Mueller, Wallace, Bau — ICLR 2024), arXiv:2310.15213. Causal-mediation-extracted task vectors that trigger ICL tasks zero-shot in unrelated contexts; strong middle-layer causal effects; saves demonstration tokens.
- **In-context Vectors: Making In-Context Learning More Effective and Controllable Through Latent Space Steering** (Liu, Yang, Wang, Wang, et al. — ICML 2024), arXiv:2311.06668. Capture the latent shift from demos, add it instead of the demos; beats ICL and fine-tuning on several tasks; ICVs combine by arithmetic.
- *Caveat source* — **Analyzing the Generalization and Reliability of Steering Vectors** (Tan, Marks, et al., 2024), arXiv:2407.12404: linear-approximation ceiling, per-sample unreliability, poor OOD generalization — applies to FV/ICV (and to task-vector interference when many are composed). Treated in full in [representation-engineering-survey.md](representation-engineering-survey.md).
