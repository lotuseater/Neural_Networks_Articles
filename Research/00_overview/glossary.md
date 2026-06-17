# Glossary

Terms, acronyms, and shorthand used across the corpus, grouped by band. Each entry is one line: what
it means *here* (not a general dictionary) and where it lives. The recurring frame — **frozen model =
inference engine; intelligence = the outer loop around it** — is the [thesis](the-thesis.md); the band
labels (L0–L7) are defined in the [executive summary](executive-summary.md).

## Core frame

- **Frozen model / inference engine** — a fixed, quantized model whose weights are *not* changed; the
  fixed function the outer loop wraps.
- **Outer loop** — the augmentation machinery around the engine: context, reasoning, verification,
  belief, memory, routing. Where the system's added intelligence lives.
- **L0–L7 stack** — the eight bands: L0 weights+runtime · L1 decoding · L2 context · L3 reasoning ·
  L4 verification · L5 belief/abstain · L6 memory · L7 routing/orchestration.
- **Control loop** — admit → route → assemble context → reason → verify → fuse → **decide**
  {answer | escalate | abstain} → write memory → emit/log. The *decide* step is an **external
  controller**, never an in-prompt self-judge.
- **Wizard-of-Oz ceiling** — the outer loop *elicits and routes* latent capability; it cannot *install*
  capability the weights never encoded. The honest upper bound on inference-time gains.
- **Non-additivity** — stacked techniques' published deltas do **not** sum; measure the whole stack.
- **Boundary case** — a method that touches weights (PEFT §02, steering §03, knowledge editing,
  YaRN-style adapt) — admitted only when a tiny, reversible cost beats staying inference-only.

## L0 / L1 — weights, runtime, decoding

- **Quantization** — storing weights at lower bit-width. **Q4_K_M / Q5_K_M / Q8_0** (GGUF k-quants),
  **GPTQ**, **AWQ**, **NF4** (bitsandbytes 4-bit), **EXL2** (variable-bpw) — formats trading accuracy
  for VRAM/speed. The 4–5-bit band is the sweet spot.
- **GGUF** — llama.cpp's model file format (CPU/Mac/offload). **bpw** — bits per weight.
- **PPL (perplexity)** — a weak proxy for model quality; low PPL ≠ usable long-context recall.
- **KV cache** — cached key/value tensors so past tokens aren't recomputed; the *working memory of
  decoding* (intra-request, §06 — distinct from the cross-request semantic cache in §04).
- **PagedAttention / vLLM** — paged KV memory + continuous batching for high-throughput serving.
  **SGLang** — a similar serving/runtime stack.
- **Continuous batching** — adding/removing requests mid-flight to keep the GPU busy.
- **Speculative decoding** — a small draft model proposes tokens a big model verifies in parallel;
  lossless low-batch speedup. **Medusa / EAGLE / lookahead** — specific variants.
- **Constrained / guided decoding** — masking logits to a grammar/schema (**GBNF**, **Outlines**,
  **XGrammar**) for 100% structural validity.
- **Contrastive decoding / DoLa / CFG** — contrasting two distributions (layers, or
  conditional/unconditional) to raise factuality or constraint-adherence.
- **StreamingLLM / attention sinks** — pin the first few tokens to stream unbounded length at constant
  memory (drops the middle).

## L2 — context, retrieval, long context, compression

- **RAG (Retrieval-Augmented Generation)** — retrieve relevant text, put it in context, then answer;
  turns parametric memory into a swappable, citable one.
- **Embedding / reranker** — vector representation for retrieval; a second-stage model that re-scores
  retrieved candidates. **ANN** — approximate nearest-neighbour search.
- **HyDE** — generate a hypothetical answer, embed *it* to retrieve (helps vague/zero-shot queries).
- **Self-RAG / CRAG** — RAG variants that critique/correct retrieval (reflection tokens; corrective
  web fallback). **FLARE** — uncertainty-gated retrieval during long generation.
- **RAPTOR** — recursive summary tree over a corpus (local+global synthesis). **GraphRAG** — knowledge
  graph + community summaries for whole-corpus sensemaking (heavy build; route only).
- **Late chunking** — embed with full-document context, then split; near-free quality win.
- **Semantic / response cache** — embedding-keyed cache of whole answers (cross-request; the page-cache
  for answers).
- **Lost-in-the-middle** — degraded recall of facts placed mid-context (Liu 2307.03172).
- **Needle-in-a-haystack / RULER** — recall benchmarks; RULER exposes "32k-claimed" models with an
  *effective* length of 4k–16k.
- **RoPE / PI / NTK / YaRN** — rotary position embeddings and their scaling methods (Position
  Interpolation, NTK-aware, **dynamic-NTK** zero-cost, **YaRN** best-quality) to extend the window.
- **Self-Extend / LM-Infinite** — training-free window extension (grouped-attention floor-div; Λ-mask).
- **Prompt compression** — **LLMLingua / LongLLMLingua / LLMLingua-2** (perplexity/learned token
  dropping), **Selective Context**, **RECOMP** (extractive), **Gist / ICAE** (learned, boundary).
- **Working set / eviction** — treating the window as a managed cache (**H2O** heavy-hitters,
  **SnapKV / PyramidKV** prompt-snapshot). **OperationIntent / Keep-Compact-Digest-Artifact-Omit** —
  context-reducer-lab's reduction taxonomy.

## L3 — reasoning

- **CoT (Chain-of-Thought)** — eliciting explicit intermediate steps; **Zero-shot-CoT** = "let's think
  step by step". **Few-shot CoT** = with worked exemplars.
- **ToT / GoT (Tree / Graph of Thought)** — search over branching/merging thought structures for
  puzzle/planning tasks. **MCTS / RAP** — Monte-Carlo tree search over reasoning.
- **Self-Consistency (SC)** — sample many CoT traces, take the majority; plateaus by N≈8.
  **ReASC / adaptive stopping** — stop sampling once consensus is reached (~−70% samples).
- **Decomposition** — **Least-to-Most**, **Plan-and-Solve**, **Self-Ask**; break a problem into
  sub-steps. **PAL / PoT (Program-Aided / Program-of-Thought)** — emit code, run it, use the result.
- **Self-Refine / Reflexion / ReAct** — iterate with critique. **ReAct** interleaves reasoning + tool
  actions (grounded); **Reflexion** uses an environment pass/fail signal.
- **MoA (Mixture-of-Agents)** — layered ensemble of model outputs; **Self-MoA** concentrates on the
  strongest single sampler (usually wins).

## L4 — verification

- **CoVe (Chain-of-Verification)** — draft → generate verification questions → re-answer in fresh
  context → revise.
- **PRM / ORM (Process / Outcome Reward Model)** — verifiers scoring each step vs the final answer;
  PRM-reranking solved ~78% MATH.
- **Self-Debug / CodeT** — code verification via execution traceback / dual-execution agreement.
- **Solver bridge** — offloading the formal part to **Z3 / SMT** (SAT-modulo-theories), a **CAS**
  (computer-algebra system), **ProbLog** (probabilistic logic), or **ASP** (answer-set programming).
  **SatLM / Logic-LM / LINC** — LLM↔solver pipelines.
- **Defeasible reasoning / AGM** — argument graphs with **defeaters**, **grounded extension**
  (the consistent accepted set), and AGM belief-revision operators (expand/contract/revise).
- **Translation / formalization error** — the dominant failure mode of the solver layer: a wrong NL→
  formal parse makes the solver "faithfully prove the wrong theorem".

## L5 — probabilistic belief & abstention

- **Jaynes / plausible reasoning** — probability as extended logic; product & sum rules. **MaxEnt** —
  maximum-entropy priors.
- **Decibels of evidence (dB)** — log-odds × 10; +10 dB = 10:1 odds, +20 dB = 100:1. The scale the
  belief layer fuses and thresholds on.
- **Calibration / ECE (Expected Calibration Error)** — agreement between stated confidence and actual
  accuracy; **Brier score**, **reliability diagram** measure it. **Platt / temperature scaling** —
  post-hoc calibration.
- **Verbalized confidence** — the model stating a probability in words (shaky; needs calibration).
- **Semantic entropy / SEP** — uncertainty over *meaning-clusters* of sampled answers; **SEP** is a
  cheap hidden-state probe approximating it (~1/10 cost — the local sweet spot).
- **Conformal prediction** — calibration-set method giving a formal `1−α` coverage guarantee.
- **Evidence fusion** — combining multiple weak signals (Bayesian/Kalman) into one belief.
- **Selective prediction / abstention** — declining the riskiest fraction to lift accuracy-on-answered
  (risk-coverage trade). **Risk-coverage curve** plots it.

## L6 — memory

- **Episodic / semantic / procedural memory** — recent events / distilled facts / compiled skills.
- **MemGPT / Letta** — OS-style paged memory (core vs archival, page in/out). **EM-LLM** — episodic
  memory for LLMs. **Mem0** — reconciled memory reporting ~90% token / ~91% p95-latency savings.
- **Procedure compilation** — caching a repeated task's solution as a reusable procedure (ACT-R
  skill-acquisition; 10–100× on repeats).
- **Case-based reasoning (CBR) / Buffer-of-Thoughts (BoT)** — retrieve and adapt past solved cases
  (~12% of multi-query cost).
- **Ebbinghaus decay / Hebbian strengthening** — forgetting curve / "fire together, wire together"
  edge-weighting to keep memory fast.
- **Memory override** — a non-parametric stored correction that fires when its trigger matches
  (preferred over a weight edit).
- **ROME / MEMIT / MEND / SERAC** — model knowledge-editing methods (locate-then-edit, mass-edit,
  meta-learned, retrieval-wrapped). **Ripple effects** — edits that fail to propagate logical
  consequences, leaving inconsistent beliefs.

## L7 — routing, orchestration, boundary cases

- **Routing** — dispatching by difficulty/skill. **RouteLLM** (2×–3.5× cost at equal quality),
  **Hybrid-LLM**, **metacognitive / System-1-2 routing**.
- **Cascade / FrugalGPT** — cheap model first, escalate on low confidence (up to 98% cost cut on
  favourable data).
- **Skill/adapter routing** — pick the right LoRA cartridge: **LoRAHub**, **S-LoRA**, **MoLE**.
- **Agent loop / function calling / guardrails** — ReAct-style planner-executor, tool/JSON-schema
  calls, **Llama-Guard / NeMo** input/output filtering.
- **PEFT (Parameter-Efficient Fine-Tuning)** — training a tiny add-on, not the base. **LoRA** (low-rank
  delta, ~0 merged latency), **QLoRA** (4-bit base + LoRA; 65B on one 48GB GPU), **adapters**
  (bottleneck MLPs, +20–30% latency), **prefix/prompt tuning** (soft tokens; context tax).
- **Activation / representation engineering** — steering the residual stream. **CAA** (contrastive
  activation addition), **ITI** (inference-time intervention), **RepE**, **ActAdd**, **function/task
  vectors**, **ICV** (in-context vector). **SAE (sparse autoencoder)** — dictionary of interpretable
  features for named steering. **Anti-steerability** — 29–43% of samples moving the *wrong* way; why
  steering is control, never correctness.

## Prompt-program optimization & cognitive framings

- **APE / OPRO / EvoPrompt / ProTeGi** — automatic prompt search. **DSPy** — declarative LLM programs
  you *compile* (signatures, **BootstrapFewShot**, **MIPROv2**). **TextGrad** — textual backprop over
  prompts and artifacts.
- **System 1 / System 2** — fast intuitive vs slow deliberate processing (Kahneman); the gain is in
  the *switch*. **GWT (Global Workspace Theory) / blackboard** — shared state for multi-agent
  orchestration. **Predictive processing / free energy** — surprise-driven compute. **ACT-R / SOAR** —
  cognitive architectures (procedure compilation; impasse-driven subgoaling). **Satisficing** —
  Simon's "good enough" stopping.

## Evaluation

- **MMLU / GSM8K / BBH / GPQA / HumanEval / MBPP / IFEval / LongBench** — standard benchmarks
  (knowledge / grade-school math / Big-Bench-Hard / graduate QA / code / instruction-following /
  long-context).
- **Ablation / A/B / paired test** — isolating one layer's contribution; **golden set / regression
  harness** — a fixed suite so an augmentation can't silently regress. **Contamination / saturation** —
  test data leaked into training / a benchmark too easy to discriminate. **LLM-as-judge** — using a
  model to score outputs (with its own caveats).

## Local prior-art repos

- **Cognos / Wizard_Erasmus / context-reducer-lab** — local repositories implementing much of the
  stack (dual-role critique + dB belief + fusion; the cognitive-tool inventory; measured
  prompt-economy). See [§15](../15_prior_art_local_repos/cognos.md).

## Connections

- The frame these terms serve: [the-thesis.md](the-thesis.md),
  [executive-summary.md](executive-summary.md).
- Where each technique sits: [taxonomy-map.md](taxonomy-map.md).
- The numbers behind the named techniques: [cost-quality-cheatsheet.md](cost-quality-cheatsheet.md).

## Sources

Definitions are distilled from the technique docs in groups 01–18; each term's authoritative treatment
(with citations) is in its band's group, reachable via the [taxonomy map](taxonomy-map.md).
