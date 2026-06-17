# Bibliography — Deduplicated Reference Aggregate

This is the consolidated, theme-organized reference list for the whole corpus. It aggregates the
per-doc *Sources* sections (296 arXiv mentions across 70 docs) collected in
[`_raw_citations.txt`](_raw_citations.txt) and the curated `key_sources` arrays in
[`research/_inbox/*.json`](../_inbox/). **Every paper that recurs across docs appears exactly once
here** — e.g. Huang 2310.01798 (the self-correction bound, cited in ~15 docs), Wang 2203.11171
(self-consistency, ~10 docs), Snell 2408.03314 (test-time compute, ~6 docs), Lewis 2005.11401 (RAG),
Liu 2307.03172 (lost-in-the-middle, ~8 docs), and LoRA 2106.09685 are each a single entry, grouped by
the theme where they are most load-bearing and cross-noted where they recur. Entries give
**author(s) — title — arXiv-id / venue**; caveated results carry a one-clause caveat. The companion
curated starter set is in [`reading-list.md`](reading-list.md); systems-software texts are catalogued
separately in [`book-acquisition.md`](book-acquisition.md).

> **The one bound that governs the whole corpus:** Huang et al., *Large Language Models Cannot
> Self-Correct Reasoning Yet*, arXiv:2310.01798 (ICLR 2024) — *unaided* (intrinsic) self-correction
> frequently **degrades** reasoning; prior "gains" leaked oracle labels. It is filed under Reasoning
> below but is the caveat anchor for Verification, Routing, Agents, Prompt-Opt, Decoding, and
> Evaluation. Cited once; assumed everywhere.

---

## Inference-time reasoning (CoT, search, decomposition, self-improvement)

- Wei et al. — *Chain-of-Thought Prompting Elicits Reasoning in LLMs* — arXiv:2201.11903 (NeurIPS 2022).
- Kojima et al. — *Large Language Models are Zero-Shot Reasoners* — arXiv:2205.11916 (NeurIPS 2022); the "Let's think step by step" trigger (MultiArith 17.7%→78.7%).
- Wang et al. — *Self-Consistency Improves Chain of Thought Reasoning in Language Models* — arXiv:2203.11171 (ICLR 2023); +12–20% on reasoning (+17.9% GSM8K), the **N≈8 plateau**. *(Recurs in §08 evidence-fusion, §11 ensembles, §16, §18 as "agreement-as-confidence" and the diminishing-returns example.)*
- Aggarwal et al. — *Let's Sample Step by Step: Adaptive-Consistency (ReASC)* — arXiv:2305.11860 (EMNLP 2023); same accuracy at ~−70% samples (up to 6× fewer) via early stopping. With *Difficulty-Adaptive Self-Consistency*, arXiv:2408.13457 (per-query budget).
- Yao et al. — *Tree of Thoughts: Deliberate Problem Solving with LLMs* — arXiv:2305.10601 (NeurIPS 2023); Game-of-24 4%→74%. Companion: Long, *LLM-Guided Tree-of-Thought*, arXiv:2305.08291.
- Besta et al. — *Graph of Thoughts* — arXiv:2308.09687 (AAAI 2024); ~62% lower error, ~31% lower cost vs ToT on sorting.
- Hao et al. — *Reasoning with Language Model is Planning with World Model (RAP)* — arXiv:2305.14992 (EMNLP 2023); LLM-as-world-model MCTS.
- Feng et al. — *AlphaZero-like Tree-Search for LLM / AlphaMath Almost Zero* — arXiv:2404.03683; MCTS with self-evaluated value. *(Caveat: self-node-evaluation inherits the Huang bound; cost explodes → keep search shallow.)*
- Zhou et al. — *Least-to-Most Prompting* — arXiv:2205.10625 (ICLR 2023); **+40–70%** compositional generalization. *(Recurs in §14 compilers as parse-to-plan.)*
- Press et al. — *Measuring and Narrowing the Compositionality Gap (Self-Ask)* — arXiv:2210.03350; explicit follow-up Q/A, pairs with search.
- Wang et al. — *Plan-and-Solve Prompting* — arXiv:2305.04091 (ACL 2023); zero-shot plan-then-solve (PS/PS+).
- Madaan et al. — *Self-Refine: Iterative Refinement with Self-Feedback* — arXiv:2303.17651 (NeurIPS 2023). *(For open-ended generation, not logic — Huang-bounded.)*
- Shinn et al. — *Reflexion: Language Agents with Verbal Reinforcement Learning* — arXiv:2303.11366 (NeurIPS 2023); gains contingent on a reliable external verifier.
- Kumar et al. — *Training Language Models to Self-Correct via RL (SCoRe)* — arXiv:2409.12917. **Boundary: reliable self-correction achieved by *training*, not prompting.**
- Brown et al. — *Large Language Monkeys: Scaling Inference Compute with Repeated Sampling* — arXiv:2407.21787; coverage scales with samples (the parallel axis).
- Du et al. — *Improving Factuality and Reasoning through Multiagent Debate* — arXiv:2305.14325. *(Caveat: introspective aggregation, Huang-bounded, not a sound verifier.)*
- **Huang et al. — *Large Language Models Cannot Self-Correct Reasoning Yet* — arXiv:2310.01798 (ICLR 2024).** The governing self-correction bound (see banner above).

## Test-time compute scaling (boundary: long-thinking needs training)

- Snell, Lee, Xu, Kumar — *Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model Parameters* — arXiv:2408.03314; compute-optimal allocation, a small model beats a ~14× larger one at matched FLOPs, up to ~4× efficiency. *(Recurs in §16, §18, §15. The "not too far behind" precondition is stated here.)*
- DeepSeek-AI — *DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via RL* — arXiv:2501.12948. **Boundary: trained long-thinking, not inference-only.**
- OpenAI — *Learning to Reason with LLMs (o1)* — system card / blog, 2024. **Boundary: trained.**

## Activation & representation engineering (steering the residual stream)

- Rimsky, Gabrieli, Schulz, Tong, MacDiarmid, Turner — *Steering Llama 2 via Contrastive Activation Addition (CAA)* — arXiv:2312.06681 (ACL 2024); on disk `First_Articles/Steering Llama 2 via Contrastive Activation Addition.pdf`. The canonical contrastive-mean-diff + scaled-add recipe.
- Li, Patel, Viégas, Pfister, Wattenberg — *Inference-Time Intervention (ITI)* — arXiv:2306.03341 (NeurIPS 2023); **TruthfulQA 32.5%→65.1%** from a few hundred examples.
- Zou et al. — *Representation Engineering: A Top-Down Approach to AI Transparency (RepE)* — arXiv:2310.01405; code github.com/andyzoujm/representation-engineering. The read(RepReading)+write(RepControl) umbrella.
- Turner, Thiergart, Udell, Leech, Mini, MacDiarmid — *Activation Addition (ActAdd)* — arXiv:2308.10248; single-pair difference vectors (the minimalist proof).
- Ilharco et al. — *Editing Models with Task Arithmetic* — arXiv:2212.04089 (ICLR 2023); code github.com/mlfoundations/task_vectors. Add/negate/compose skills in weight space.
- Todd, Li, Sharma, Mueller, Wallace, Bau — *Function Vectors in Large Language Models* — arXiv:2310.15213 (ICLR 2024); causal-mediation task vectors triggering ICL tasks zero-shot.
- Liu et al. — *In-context Vectors (ICV)* — arXiv:2311.06668 (ICML 2024); add the latent shift from demos instead of the demos.
- Templeton, Conerly, et al. (Anthropic) — *Scaling Monosemanticity* — transformer-circuits.pub/2024/scaling-monosemanticity/; production-scale interpretable SAE features ("Golden Gate Claude"). Foundation: Bricken, Templeton, et al. — *Towards Monosemanticity: Decomposing LMs with Dictionary Learning* — transformer-circuits.pub/2023/monosemantic-features/.
- Goodfire — *Open-source SAEs for Llama-3.1-8B / 3.3-70B* — goodfire.ai/blog/sae-open-source-announcement; makes feature steering runnable locally.
- (anon.) — *Improving Steering Vectors by Targeting Sparse Autoencoder Features* — arXiv:2411.02193; SAE-space directions can beat raw CAA.
- Belrose et al. — *LEACE: Perfect Linear Concept Erasure in Closed Form* — arXiv:2306.03819 (NeurIPS 2023); code github.com/EleutherAI/concept-erasure.
- Arditi et al. — *Refusal in Language Models Is Mediated by a Single Direction* — NeurIPS 2024; add to induce / ablate to disable refusal ("abliteration"); dual-use caveat.
- Lee et al. — *Programming Refusal with Conditional Activation Steering (CAST)* — arXiv:2409.05907 (ICLR 2025); code github.com/IBM/activation-steering. Conditional gating fixes always-on collateral.
- Heimersheim & Nanda — *How to Use and Interpret Activation Patching* — arXiv:2404.15255; and *Interpretability Illusions for Subspace Activation Patching* — arXiv:2311.17030 (a patched subspace can look causal without being the mechanism).
- **Tan, Marks, et al. — *Analyzing the Generalization and Reliability of Steering Vectors* — arXiv:2407.12404.** The key negative-results source: **anti-steerability (29–43% of samples move the wrong way)**, poor OOD generalization, capability trade-off at high strength. The honesty check on the entire steering area.

## Parameter-efficient overlays (BOUNDARY — these touch weights)

- Hu et al. — *LoRA: Low-Rank Adaptation of Large Language Models* — arXiv:2106.09685; on disk `First_Articles/LORA -- LOW-RANK ADAPTATION OF LARGE LAN.pdf`. `W=W₀+BA`, 10,000× fewer checkpoint params, 3× VRAM, no merged-inference latency. *(Recurs in §11 skill-routing.)*
- Dettmers, Pagnoni, Holtzman, Zettlemoyer — *QLoRA: Efficient Finetuning of Quantized LLMs* — arXiv:2305.14314 (NeurIPS 2023); on disk `First_Articles/QLORA - Efficient Finetuning of Quantized LLMs.pdf`. NF4 + double-quant + paged optimizers; 65B in <48GB. *(Also the NF4 source for §06 quantization.)*
- Houlsby et al. — *Parameter-Efficient Transfer Learning for NLP (Adapters)* — arXiv:1902.00751 (ICML 2019); on disk `First_Articles/Parameter-Efficient Transfer Learning for NLP.pdf`. Within 0.4% of full FT at 3.6% params.
- Li & Liang — *Prefix-Tuning: Optimizing Continuous Prompts for Generation* — arXiv:2101.00190 (ACL 2021); on disk `First_Articles/Optimizing Continuous Prompts for Generation.pdf`. 0.1% params, 1000× less storage.
- Zhang et al. — *LLaMA-Adapter: Zero-initialized Attention* — arXiv:2303.16199 (ICLR 2024); on disk `First_Articles/LLAMA-ADAPTER…pdf`. 1.2M params, <1h tuning, zero-init tanh gating.
- He et al. — *Towards a Unified View of Parameter-Efficient Transfer Learning* — arXiv:2110.04366 (ICLR 2022). Adapters/prefix/LoRA as one `Δh` family. *(Caveat: unification is functional-form; latency/robustness/mergeability still differ.)*
- Lester, Al-Rfou, Constant — *The Power of Scale for Parameter-Efficient Prompt Tuning* — arXiv:2104.08691 (EMNLP 2021); input-only prefix catching full FT at scale.
- Aghajanyan, Zettlemoyer, Gupta — *Intrinsic Dimensionality Explains the Effectiveness of LM Fine-Tuning* — arXiv:2012.13255 (ACL 2021); the low-rank-hypothesis basis.
- Sheng et al. — *S-LoRA: Serving Thousands of Concurrent LoRA Adapters* — arXiv:2311.03285; unified paging + batched kernels.
- Huang et al. — *LoRAHub: Cross-Task Generalization via Dynamic LoRA Composition* — arXiv:2307.13269; gradient-free composition of ~20 adapters. With *X-LoRA / Mixture-of-LoRA-Experts*, arXiv:2402.07148 (per-token learned gating).
- Xu, Xie, Qin, Tao, Wang — *Parameter-Efficient Fine-Tuning Methods: A Critical Review* — arXiv:2312.12148; on disk `First_Articles/Parameter-Efficient Fine-Tuning Methods for.pdf`. The taxonomy.

## Model & knowledge editing (BOUNDARY — surgical weight edits)

- Meng, Bau, Andonian, Belinkov — *Locating and Editing Factual Associations in GPT (ROME)* — arXiv:2202.05262 (NeurIPS 2022); causal tracing + closed-form rank-one MLP edit. **Boundary: edits base weights.**
- Meng et al. — *Mass-Editing Memory in a Transformer (MEMIT)* — arXiv:2210.07229 (ICLR 2023); ~10k bulk edits across MLP layers. **Boundary: edits base weights.**
- Dai et al. — *Knowledge Neurons in Pretrained Transformers* — arXiv:2104.08696 (ACL 2022); integrated-gradient fact localization.
- Mitchell et al. — *Fast Model Editing at Scale (MEND)* — arXiv:2110.11309 (ICLR 2022); hypernetwork gradient transform.
- Mitchell et al. — *Memory-Based Model Editing at Scale (SERAC)* — arXiv:2206.06520 (ICML 2022); scope classifier + edit memory, **no base weights modified** (the retrieval/memory boundary).
- Cohen et al. — *Evaluating the Ripple Effects of Knowledge Editing* — arXiv:2307.12976 (TACL 2024); the RippleEdits benchmark.
- Yao et al. — *Editing Large Language Models: Problems, Methods, and Opportunities* — arXiv:2305.13172 (EMNLP 2023); reliability/generalization/locality/portability survey.
- Gupta et al. — *Model Editing at Scale leads to Gradual and Catastrophic Forgetting* — arXiv:2401.07453; the caveat justifying non-parametric memory over editing.

## Retrieval-augmented generation (external paged knowledge)

- Lewis et al. — *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* — arXiv:2005.11401 (NeurIPS 2020). The canonical RAG paper; parametric + non-parametric memory. *(Caveat: original *fine-tunes*; frozen framing keeps only retrieve-then-read. Recurs in §02 Gate-1, §04 paging, §14.)*
- Karpukhin et al. (implied) / Khattab & Zaharia — *ColBERT: Efficient Passage Search via Late Interaction* — arXiv:2004.12832 (SIGIR 2020); and Santhanam et al. — *ColBERTv2* — arXiv:2112.01488 (NAACL 2022). *(Caveat: per-token index is many× larger; needs PLAID/quantization.)*
- Robertson & Zaragoza — *The Probabilistic Relevance Framework: BM25 and Beyond* — FnTIR 2009 (the sparse baseline).
- Cormack et al. — *Reciprocal Rank Fusion* — SIGIR 2009 (the RRF sparse+dense merge rule).
- Gao et al. — *Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE)* — arXiv:2212.10496 (ACL 2023).
- Ma et al. — *Query Rewriting for Retrieval-Augmented LLMs* — arXiv:2305.14283 (EMNLP 2023).
- Günther et al. — *Late Chunking: Contextual Chunk Embeddings* — arXiv:2409.04701 (Jina AI 2024).
- Sarthi et al. — *RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval* — arXiv:2401.18059 (ICLR 2024); ~+20% on QuALITY; build-time summarization is the cost. *(Recurs in §05 memory-as-graph.)*
- Edge et al. — *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* — arXiv:2404.16130 (Microsoft 2024); entity-relation graph + community summaries. *(Caveat: indexing = thousands of LLM calls; heavy on local hardware. Recurs in §05.)*
- Asai et al. — *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection* — arXiv:2310.11511 (ICLR 2024). *(Caveat: canonical method *trains* reflection tokens; frozen reimplementation as a prompted critic is less reliable.)*
- Yan et al. — *Corrective Retrieval Augmented Generation (CRAG)* — arXiv:2401.15884; plug-in retrieval evaluator + web fallback.
- Trivedi et al. — *Interleaving Retrieval with Chain-of-Thought (IRCoT)* — arXiv:2212.10509 (ACL 2023).
- Jiang et al. — *Active Retrieval Augmented Generation (FLARE)* — arXiv:2305.06983 (EMNLP 2023). *(Caveat: needs token-probability access + a tuned threshold; small-model calibration open.)*
- Bang (Zilliz) — *GPTCache: An Open-Source Semantic Cache for LLM Applications* — NLP-OSS @ EMNLP 2023; repo zilliztech/GPTCache. The cross-request embedding-keyed answer cache (distinct from §06 KV cache). *(Caveat: false-hit risk is intrinsic; tune the threshold.)*
- Denning — *The Working Set Model for Program Behavior* — CACM 1968 (the principle the paging↔RAG lens maps onto).

## Long-term memory & continual learning (no retraining)

- Packer et al. — *MemGPT: Towards LLMs as Operating Systems* — arXiv:2310.08560; core/recall/archival tiers, self-paging tool calls. *(Caveat: self-paging needs strong function-calling; small models flakier. Recurs in §12 working-set.)*
- Park et al. — *Generative Agents: Interactive Simulacra of Human Behavior* — arXiv:2304.03442; memory stream, recency×importance×relevance retrieval, reflection. *(Caveat: importance ratings cost one LLM call each and are noisy.)*
- Fountas et al. — *Human-inspired Episodic Memory for Infinite Context LLMs (EM-LLM)* — arXiv:2407.09450; surprise-based event segmentation + temporal-contiguity retrieval; beats InfLLM on LongBench/∞-Bench. *(Caveat: needs logit/KV access — not a pure prompt wrapper.)*
- Chhikara et al. — *Mem0: Production-Ready AI Agents with Scalable Long-Term Memory* — arXiv:2504.19413; extract/reconcile (add/update/delete); ~90% token savings, ~91% lower p95 latency vs full-context. *(Caveat: extraction is itself an LLM call.)*
- Salemi et al. — *LaMP: When LLMs Meet Personalization* — arXiv:2304.11406; ~12.2% avg zero-shot gain on a frozen model. *(Caveat: cold-start; retriever-dependent.)*
- Xu et al. — *A-MEM: Agentic Memory for LLM Agents* — arXiv:2502.12110; Zettelkasten note generation + dynamic linking + memory evolution; largest gains on multi-hop. *(Caveat: write-heavy; links grow noisy without pruning.)*
- Zhong et al. — *MemoryBank: Enhancing LLMs with Long-Term Memory* — arXiv:2305.10250; Ebbinghaus `R=exp(−Δt/S)` decay + recall reinforcement. *(Caveat: decay params heuristic; can drop rare-but-critical facts.)*
- Wang et al. — *Recursively Summarizing Enables Long-Term Dialogue Memory* — arXiv:2308.15022. *(Caveat: lossy; summary drift compounds.)*
- Anderson et al. — **ACT-R** (production / knowledge compilation); Laird, Rosenbloom, Newell — **SOAR** (chunking on impasse). The cognitive basis for caching deliberate step-sequences as fast productions (the 10–100× procedure-saving claim).
- Yang et al. — *Buffer of Thoughts: Thought-Augmented Reasoning* — arXiv:2406.04271 (NeurIPS 2024); meta-buffer of distilled thought-templates at ~12% of ToT cost. *(Caveat: cold-start; unverified templates pollute retrieval.)*
- Yasunaga et al. — *Large Language Models as Analogical Reasoners* — arXiv:2310.01714 (ICLR 2024); self-generate exemplars before solving. *(Caveat: self-generated analogues can be wrong.)*
- Gentner — *Structure-Mapping: A Theoretical Framework for Analogy* — *Cognitive Science* 1983 (analogy preserves relational structure). Aamodt & Plaza — *Case-Based Reasoning: Foundational Issues* — *AICom* 1994 (the retrieve→reuse→revise→retain cycle).

## Decoding-time methods & serving speed

- Frantar et al. — *GPTQ: Accurate Post-Training Quantization* — arXiv:2210.17323 (ICLR 2023); 4-bit error-compensated PTQ. Lin et al. — *AWQ: Activation-aware Weight Quantization* — arXiv:2306.00978 (MLSys 2024); protect the ~1% salient channels. Dettmers et al. — *LLM.int8()* — arXiv:2208.07339 (NeurIPS 2022); outlier-aware 8-bit. Plus **llama.cpp/GGUF** K-quants (`ggerganov/llama.cpp`) and **ExLlamaV2/EXL2** (`turboderp/exllamav2`). *(Caveat: "bigger-model-lower-precision wins" holds 8→4 bit but weakens/reverses ≤3-bit.)*
- Kwon et al. — *Efficient Memory Management for LLM Serving with PagedAttention (vLLM)* — arXiv:2309.06180 (SOSP 2023); ~24× throughput, prefix sharing (copy-on-write). *(Recurs in §04/§06b KV-cache and §18 latency.)*
- Yu et al. — *Orca: A Distributed Serving System for Transformer-Based Generative Models* — OSDI 2022 (iteration-level / continuous batching).
- Zheng et al. — *SGLang: Efficient Execution of Structured LM Programs* — arXiv:2312.07104 (NeurIPS 2024); RadixAttention automatic prefix-tree KV reuse.
- Aminabadi et al. — *DeepSpeed-Inference* — SC 2022; tensor/pipeline parallel + ZeRO-Inference offload. Plus **HuggingFace TGI** (continuous batching). *(Caveat: the ~24× figure is throughput vs naive HF, not single-stream latency.)*
- Leviathan, Kalman, Matias — *Fast Inference from Transformers via Speculative Decoding* — arXiv:2211.17192 (ICML 2023); lossless 2–3×, the rejection-sampling proof. Independent: Chen et al. (DeepMind) — *Accelerating LLM Decoding with Speculative Sampling* — arXiv:2302.01318.
- Zhang et al. — *Draft & Verify: Self-Speculative Decoding via Layer-Skip* — arXiv:2309.08168 (ACL 2024); no second model in VRAM.
- Cai et al. — *Medusa: Multiple Decoding Heads* — arXiv:2401.10774 (heads trained, base frozen — boundary). Li et al. — *EAGLE* (arXiv:2401.15077), *EAGLE-2* (arXiv:2406.16858), *EAGLE-3* (arXiv:2503.01840; ~6.5× SOTA, vLLM/SGLang drop-in).
- Fu et al. — *Break the Sequential Dependency of LLM Inference (Lookahead Decoding)* — arXiv:2402.02057; Jacobi fixed-point parallel decoding. *(Caveat: all speculative speedups assume low/single-stream batch; large-batch collapses to ≤1×.)*
- Dong et al. — *XGrammar: Flexible and Efficient Structured Generation* — arXiv:2411.15100 (MLSys 2025); pushdown automaton, ~<40 µs/token; default in vLLM/SGLang/TensorRT-LLM. Willard & Louf — *Efficient Guided Generation (Outlines)* — arXiv:2307.09702; FSM compilation, O(1) masking. Plus **llguidance** (`guidance-ai/llguidance`, Earley CFGs ~50 µs/token). Geng et al. — *Grammar-Constrained Decoding for Structured NLP Tasks without Finetuning* — EMNLP 2023 (arXiv:2305.13971). *(Caveat: over-tight grammars force valid-but-wrong content; "think free-form then constrain the final span." Recurs in §07 type-checking, §10 tools.)*
- Beurer-Kellner et al. — *LMQL: Prompting Is Programming* — arXiv:2212.06094 (PLDI 2023); constraints + types over output.
- Chuang et al. — *DoLa: Decoding by Contrasting Layers* — arXiv:2309.03883 (ICLR 2024); mature-vs-premature-layer contrast; code github.com/voidism/DoLa. Li et al. — *Contrastive Decoding: Open-ended Generation as Optimization* — arXiv:2210.15097 (ACL 2023). O'Brien & Lewis — *Contrastive Decoding Improves Reasoning* — arXiv:2309.09117. Sanchez et al. — *Stay on Topic with Classifier-Free Guidance* — arXiv:2306.17806. *(Caveat: gains factual-task-specific; need intermediate-layer logit access or a second pass; over-steer at high strength.)*
- Zhang et al. — *H2O: Heavy-Hitter Oracle for Efficient Generative Inference* — arXiv:2306.14048 (NeurIPS 2023); keep heavy-hitter + recent tokens. *(Caveat: loses mid-context recall.)*
- Xiao et al. — *Efficient Streaming Language Models with Attention Sinks (StreamingLLM)* — arXiv:2309.17453 (ICLR 2024); sinks + sliding window for infinite streaming; repo mit-han-lab/streaming-llm. *(Caveat: extends *generation length*, not *memory* — the middle is evicted; **does not extend effective context**. Recurs in §04, §06b, §12.)*

## Long-context without retraining (position scaling, recall)

- Su et al. — *RoFormer: Enhanced Transformer with Rotary Position Embedding* — arXiv:2104.09864 (the RoPE being rescaled).
- Chen, Wong, Chen, Tian (Meta) — *Extending Context Window of LLMs via Position Interpolation (PI)* — arXiv:2306.15595; PPL-blowup + 1000-step recovery FT.
- bloc97 — *NTK-Aware Scaled RoPE* and *Dynamic-NTK* — r/LocalLLaMA 2023; training-free base-rescaling, later folded into HF `rope_scaling`.
- Peng, Quesnelle, Fan, Shippole — *YaRN: Efficient Context Window Extension* — arXiv:2309.00071; NTK-by-parts + attention temperature; 64k–128k Llama-2 with ~400 steps. *(Caveat: headline numbers include a short continued-pretraining pass.)*
- Han et al. — *LM-Infinite: Simple On-the-Fly Length Generalization* — arXiv:2308.16137; Λ-shaped mask + distance ceiling, >32k zero-FT. *(Caveat: local+global only.)*
- Jin et al. — *LLM Maybe LongLM: Self-Extend Without Tuning* — arXiv:2401.01325; grouped (floor-div) attention, 2–4×, training-free. *(Caveat: lossy for precise long-range ordering.)*
- **Liu et al. — *Lost in the Middle: How Language Models Use Long Contexts* — arXiv:2307.03172 (TACL 2024).** The U-shaped recall curve / ~20-point edge-vs-middle gap; the reorder corollary. *(The single most-cited caveat after Huang — recurs in §04, §06, §06b, §12, §14, §18; pairs with LangChain `LongContextReorder` and "Found in the Middle," arXiv:2406.16008.)*
- Kamradt — *Needle In A Haystack — Pressure Testing LLMs* — github.com/gkamradt/LLMTest_NeedleInAHaystack 2023. *(Caveat: verbatim-string recall is easy; passing NIAH ≠ long-context competence.)*
- Hsieh et al. — *RULER: What's the Real Context Size of Your Long-Context LLMs?* — arXiv:2404.06654; nominal ≫ effective (many "32k" models effective ~4–16k). Bai et al. — *LongBench* — arXiv:2308.14508. Zhang et al. — *∞Bench: Beyond 100K Tokens* — arXiv:2402.13718.
- Jiang et al. — *LongLLMLingua: Accelerating and Enhancing LLMs in Long Context via Prompt Compression* — arXiv:2310.06839 (ACL 2024); +21.4% NaturalQuestions @ ~4× fewer tokens + lost-in-the-middle reranking. *(Listed in full under Context management.)*

## Neurosymbolic reasoning & verification (external checks)

- Gao et al. — *PAL: Program-aided Language Models* — arXiv:2211.10435 (ICML 2023); +8% GSM8K over PaLM-540B CoT. *(The highest-ROI offload; recurs in §01, §10, §14.)*
- Chen et al. — *Program of Thoughts Prompting* — arXiv:2211.12588 (TMLR 2023); code-as-reasoning, deterministic execution.
- Ye et al. — *SatLM: Satisfiability-Aided Language Models* — arXiv:2305.09656 (NeurIPS 2023); +23% over PAL on hard GSM; SOTA LSAT/BoardgameQA.
- Pan et al. — *Logic-LM: Empowering LLMs with Symbolic Solvers* — arXiv:2305.12295 (EMNLP Findings 2023); +39.2% over standard, +18.4% over CoT; code github.com/teacherpeterpan/Logic-LLM. *(Caveat: NL→formal translation is the primary remaining failure mode.)*
- Olausson et al. — *LINC: A Neurosymbolic Approach Combining LMs with FOL Provers* — arXiv:2310.15164 (EMNLP 2023); a 15.5B model beats GPT-4 CoT by 10% on ProofWriter; code github.com/benlipkin/linc. *(Caveat: brittle to mis-parses; k-sample voting multiplies cost.)*
- Hofmann et al. — *Intermediate Languages Matter: Formal Languages and LLMs affect Neurosymbolic Reasoning* — arXiv:2502.17216 (2025). Plus the ASP case study — *LLM + Answer Set Programming for logic puzzles* — arXiv:2307.07699; and **ProbLog** (KU Leuven, dtai.cs.kuleuven.be/problog/). *(Caveat: LLM-supplied priors are weakly calibrated.)*
- Dhuliawala et al. — *Chain-of-Verification Reduces Hallucination (CoVe)* — arXiv:2309.11495 (ACL Findings 2024); CoVe-Llama beats ChatGPT/PerplexityAI on long-form. *(Caveat: fixes self-consistency errors, not knowledge gaps — pair with retrieval.)*
- Lightman et al. — *Let's Verify Step by Step* — arXiv:2305.20050 (ICLR 2024; PRM800K); process supervision > outcome supervision on MATH (~78% subset). **Boundary: trains a small auxiliary PRM, not the generator.**
- Cobbe et al. — *Training Verifiers to Solve Math Word Problems (GSM8K)* — arXiv:2110.14168; verifier-reranking beats fine-tuning at high sample counts. *(The GSM8K dataset anchor; recurs in §18.)*
- Chen et al. — *Teaching Large Language Models to Self-Debug* — arXiv:2304.05128 (ICLR 2024); +up to 12% MBPP/TransCoder; SOTA Spider. *(Caveat: silent-wrong-but-runs code uncaught without tests.)*
- Chen et al. — *CodeT: Code Generation with Generated Tests* — arXiv:2207.10397 (ICLR 2023); +18.8% pass@1 HumanEval. *(Caveat: systematically-wrong tests can lock consensus onto a wrong solution.)*
- Ling et al. — *Deductive Verification of Chain-of-Thought Reasoning (Natural Program)* — arXiv:2306.03872 (NeurIPS 2023); solver-free per-step entailment checks. *(Caveat: same-model verifier shares blind spots.)*

## Argumentation, defeasible reasoning & belief revision

- Dung — *On the Acceptability of Arguments and its Fundamental Role in Nonmonotonic Reasoning, Logic Programming and n-Person Games* — *Artificial Intelligence* 77(2), 1995; abstract argumentation frameworks, grounded/preferred/stable extensions.
- Alchourrón, Gärdenfors & Makinson — *On the Logic of Theory Change: Partial Meet Contraction and Revision Functions* — *J. Symbolic Logic* 50(2), 1985; the AGM postulates, minimal-change revision.
- Pollock — *Defeasible Reasoning* — *Cognitive Science* 11(4), 1987; rebutting vs undercutting defeaters.
- Gärdenfors — *Knowledge in Flux: Modeling the Dynamics of Epistemic States* — MIT Press, 1988; epistemic entrenchment.
- Modgil & Caminada — *Proof Theories and Algorithms for Abstract Argumentation Frameworks* — in *Argumentation in AI*, 2009; grounded extension is tractable, preferred is hard.

## Probabilistic / Bayesian confidence layer (Jaynes, calibration, abstention)

- **Jaynes — *Probability Theory: The Logic of Science* — Cambridge University Press, 2003**; on disk `Books/JaynesProbabilityTheory.txt` (Ch. 1 plausible reasoning / the robot §1.4, §1.7; Ch. 2 product §2.1 & sum §2.2 rules; Ch. 4 odds/decibels of evidence; Ch. 11 maximum entropy §11.3). The dB-evidence and plausible-reasoning foundation the whole §08 layer implements. *(Caveat: the on-disk file is an excerpt; the worked decibel passage is reproduced from the canonical edition.)*
- Cox — *Probability, Frequency and Reasonable Expectation* — *Am. J. Phys.* 14 (1946); the consistency theorem under the product/sum rules. Pólya — *Mathematics and Plausible Reasoning* — Princeton 1954 (the qualitative desiderata). Shannon — *A Mathematical Theory of Communication* — *Bell Syst. Tech. J.* 27 (1948) (entropy → MaxEnt prior).
- Guo, Pleiss, Sun, Weinberger — *On Calibration of Modern Neural Networks* — arXiv:1706.04599 (ICML 2017); temperature/Platt scaling, ECE, ~50%+ ECE reduction at zero inference cost, accuracy-preserving. *(The calibration foundation; recurs in §08 fusion/decibels and §18.)*
- Tian et al. — *Just Ask for Calibration* — arXiv:2305.14975 (EMNLP 2023); verbalized confidence beats RLHF logprobs (~50% relative ECE cut). *(Caveat: clusters at round numbers; gameable.)*
- Kuhn, Gal, Farquhar — *Semantic Uncertainty* — arXiv:2302.09664 (ICLR 2023); semantic entropy over entailment clusters.
- **Farquhar, Kossen, Kuhn, Gal — *Detecting hallucinations in LLMs using semantic entropy* — *Nature* 630 (2024).** The flagship confabulation detector. *(Caveat: detects confabulation, not consistent falsehoods.)*
- Kossen et al. — *Semantic Entropy Probes (SEP)* — arXiv:2406.15927; single-pass hidden-state probe at ~1/10 cost. *(Caveat: per-model/per-layer training; OOD drift.)*
- Yadkori, Kuzborskij, György, Szepesvári — *Mitigating LLM Hallucinations via Conformal Abstention* — arXiv:2405.01563; distribution-free risk-bounded abstention. *(Caveat: marginal coverage, shift-fragile.)* Su, Cardie et al. — *API Is Enough: Conformal Prediction for LLMs Without Logit-Access* — arXiv:2403.01216 (logit-free nonconformity scores).
- Wen, Liu et al. — *Know Your Limits: A Survey of Abstention in LLMs* — TACL 2024; selective prediction is only as good as its confidence signal.
- Kalman — *A New Approach to Linear Filtering and Prediction Problems* — *Trans. ASME J. Basic Eng.* 82 (1960); the gain-weighted estimate+variance update Cognos' evidence-fuser implements.

## Automatic prompt / program optimization (offline "compiler")

- Zhou et al. — *Large Language Models Are Human-Level Prompt Engineers (APE)* — arXiv:2211.01910; instruction induction + score-and-select; 24/24 instruction-induction tasks; the auto-discovered CoT trigger.
- Yang et al. — *Large Language Models as Optimizers (OPRO)* — arXiv:2309.03409; meta-prompt `(instruction, score)` trajectory; +8% GSM8K, up to +50% on BBH; code github.com/google-deepmind/opro. *(Caveat: needs a capable optimizer-LLM; can overfit the scoring set.)*
- Pryzant et al. — *Automatic Prompt Optimization with "Gradient Descent" and Beam Search (ProTeGi)* — arXiv:2305.03495; textual gradients + beam search + bandit eval scheduler. *(Caveat: needs labeled data; can overfit the minibatch.)*
- Guo et al. — *EvoPrompt: Connecting LLMs with Evolutionary Algorithms* — arXiv:2309.08532; up to +25% over human prompts across 9 datasets. *(Caveat: most eval-hungry; dev-overfit risk.)*
- Wei et al. — *Automatic Chain-of-Thought Prompting (Auto-CoT)* — arXiv:2210.03493; diversity-clustered automatic CoT demos. *(Caveat: auto chains can contain errors; filter by final-answer correctness.)*
- Khattab et al. — *DSPy: Compiling Declarative LM Calls into Self-Improving Pipelines* — arXiv:2310.03714; Signatures/Modules/teleprompters, BootstrapFewShot; small-compiled beats large-hand-prompted on GSM8K/HotPotQA. Plus **MIPROv2** (dspy.ai/api/optimizers/MIPROv2/, joint instruction+demo Bayesian/TPE). *(Caveat: overfits small dev sets; optima are model-specific — recompile per model.)*
- Yuksekgonul et al. — *TextGrad: Automatic "Differentiation" via Text* — *Nature* (2024); arXiv:2406.07496; NL-feedback-as-gradient over a text-variable graph; gains across QA/coding/GPQA/molecule design. *(Caveat: textual gradients noisy/non-stationary; heaviest per-step call cost; critic-capability-dependent; ground in an external metric per Huang.)*

## Tool use & agentic scaffolding

- Yao et al. — *ReAct: Synergizing Reasoning and Acting in Language Models* — arXiv:2210.03629 (ICLR 2023); the Thought/Action/Observation loop. *(Recurs in §01 self-improvement, §10 agent-loops.)*
- Schick et al. — *Toolformer: Language Models Can Teach Themselves to Use Tools* — arXiv:2302.04761; the when/which-tool selection signal (transfer it to a frozen-model router, not the fine-tuning).
- Qin et al. — *ToolLLM: Facilitating LLMs to Master 16000+ Real-world APIs* — arXiv:2307.16789; neural API retriever. *(Caveat: end-to-end accuracy capped by retriever recall@k.)* Code: github.com/openbmb/toolbench.
- Zhou et al. — *WebArena: A Realistic Web Environment for Building Autonomous Agents* — arXiv:2307.13854. *(Caveat: open-web agent success is low/brittle, worse for small local models.)*
- Greshake et al. — *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection* — arXiv:2302.12173. *(Caveat: prompt injection is open/unsolved; least-privilege at the tool boundary is the durable defense.)*
- Inan et al. — *Llama Guard: LLM-based Input-Output Safeguard* — arXiv:2312.06674; a small local safety classifier. Plus **NeMo-Guardrails** (Rebedea et al., EMNLP 2023 demo; github.com/NVIDIA/NeMo-Guardrails), **Guardrails-AI** (github.com/guardrails-ai/guardrails), and **OWASP Top 10 for LLM Applications** (LLM01 prompt injection, insecure output handling, excessive agency).
- **Blackboard system** (classic AI architecture) — en.wikipedia.org/wiki/Blackboard_system; shared-state orchestration vs a linear transcript. **Berkeley Function-Calling Leaderboard (BFCL)** — the tool-call validity/accuracy standard. Outlines (github.com/dottxt-ai/outlines) and llama.cpp GBNF grammars are the structured-call substrate (cited under Decoding). *(Caveat: grammar guarantees well-formed, not semantically correct, calls.)*

## Routing, cascades & ensembles (allocate compute by difficulty)

- Ong et al. — *RouteLLM: Learning to Route LLMs with Preference Data* — arXiv:2406.18665 (lm-sys/RouteLLM); >2× (up to ~3.5× augmented) cost reduction at equal quality. *(Caveat: router generalization across new model pairs/domains is fragile.)*
- Ding et al. — *Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing* — arXiv:2404.14618; up to 40% fewer large-model calls + a runtime quality dial. *(Caveat: difficulty predictor trained per model-pair.)*
- (anon.) — *Leveraging Uncertainty Estimation for Efficient LLM Routing* — arXiv:2502.11021; probe/perplexity signals beat verbalized confidence. (anon.) — *Confident or Seek Stronger: Uncertainty-Based On-Device LLM Routing* — arXiv:2502.04428.
- Chen, Zaharia & Zou — *FrugalGPT: Using LLMs While Reducing Cost and Improving Performance* — arXiv:2305.05176; up to 98% cost reduction at equal-or-better accuracy. *(Caveat: gains dataset-specific; depend entirely on a calibrated answer-scorer. Recurs in §18 cost-quality.)*
- Narasimhan et al. — *Faster Cascades via Speculative Decoding* — arXiv:2405.19261 (+ Google *Speculative Cascades* blog); token-level deferral rule, better cost-quality frontier than pure cascade or pure speculative decoding.
- (anon.) — *Dynamic Model Routing and Cascading Survey* — arXiv:2603.04445; the unified effort-scheduler framing (greedy → CoT → adaptive SC → remote).
- Wang et al. — *Mixture-of-Agents Enhances LLM Capabilities* — arXiv:2406.04692; open-source MoA 65.1% vs GPT-4 Omni 57.5% on AlpacaEval 2.0. *(Caveat: ~4.07× serial / ~2.24× parallel latency + N-model token cost.)*
- (anon.) — *Rethinking Mixture-of-Agents / Self-MoA* — Self-MoA beats multi-model MoA by ~6.6% AlpacaEval. **Negative result favoring single-model ensembling.** (anon.) — *When Agents Disagree: the Selection Bottleneck* — arXiv:2603.20324; one deceptive agent collapses win-rate 49.2%→37.9%.

## Context-window management (the "MMU for the prompt")

- Jiang et al. — *LLMLingua: Compressing Prompts for Accelerated Inference of LLMs* — arXiv:2310.05736 (EMNLP 2023); and *LongLLMLingua* — arXiv:2310.06839 (ACL 2024); +21.4% NaturalQuestions @ ~4× fewer tokens. Pan et al. — *LLMLingua-2: Data Distillation for Task-Agnostic Prompt Compression* — arXiv:2403.12968 (2–5× compression, 2.9× lower latency).
- Li et al. — *Selective Context / Compressing Context to Enhance Inference Efficiency* — EMNLP 2023 (aclanthology 2023.emnlp-main.825). *(Caveat: self-information is unidirectional; can drop critical tokens like "not".)*
- Mu et al. — *Learning to Compress Prompts with Gist Tokens* — arXiv:2304.08467 (NeurIPS 2023). **Boundary: a light finetune; compresses a *fixed* prompt only.** Ge et al. — *In-context Autoencoder for Context Compression (ICAE)* — arXiv:2307.06945 (ICLR 2024); repo getao/icae. **Boundary: ~1% trained LoRA params; soft slots opaque.**
- Xu et al. — *RECOMP: Improving Retrieval-Augmented LMs with Compression and Selective Augmentation* — arXiv:2310.04408 (ICLR 2024). *(Caveat: abstractive summarizer can hallucinate; extractive misses multi-hop.)* Plus *Prompt Compression for LLMs: A Survey* — arXiv:2410.12388 (the hard- vs soft-compression map).
- Li et al. — *SnapKV: LLM Knows What You Are Looking For Before Generation* — arXiv:2404.14469 (NeurIPS 2024). *(Caveat: tuned for long-prompt/short-output; multi-turn drift.)* (anon.) — *PyramidKV: Dynamic KV Cache Compression* — arXiv:2406.02069 (layer-wise budget).
- Li et al. — *Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach (Self-Route)* — arXiv:2407.16833 (EMNLP 2024). *(Caveat on local hardware: small models lack usable long context *and* weak self-reflection → the router itself is unreliable.)*

## Cognitive-science & architecture framings

- Sumers, Yao, Narasimhan, Griffiths — *Cognitive Architectures for Language Agents (CoALA)* — arXiv:2309.02427; the canonical vocabulary (working / episodic / semantic / procedural memory; internal vs external actions; propose→evaluate→select→execute). The backbone framing for the whole corpus.
- (anon.) — *Theater of Mind: A Cognitive Architecture Based on Global Workspace Theory* — arXiv:2604.08206; central broadcast hub + specialized agents (the GWT→LLM blueprint). Baars — *A Cognitive Theory of Consciousness* (Global Workspace) and Minsky — *The Society of Mind* are the theory anchors.
- (anon.) — *LLMs Know When They Know, but Do Not Act on It* — arXiv:2605.14186; the **knowing–doing gap** that justifies an *external* metacognitive controller (also *CogRec: Fusing LLMs and Soar*, arXiv:2512.24113, for impasse-as-trigger + chunking-as-learning).
- (anon.) — *Bounded Rationality for LLMs: Satisficing Alignment at Inference-Time* — arXiv:2505.23729; Simon's satisficing as an inference-time stop-rule. Simon — *A Behavioral Model of Rational Choice* — *QJE* 69 (1955) is the source theory.
- (anon.) — *Revisiting Multi-Agent Debate as Test-Time Scaling* — arXiv:2505.22960; honest study of when debate beats equal-budget self-consistency. Plus *Reasoning on a Spectrum: Aligning LLMs to System 1 and System 2* — arXiv:2502.12470; and *Think More, Hallucinate Less* — arXiv:2501.01306. Kahneman — *Thinking, Fast and Slow* (System-1/2) and Friston (free-energy / active inference) are the framing anchors.

## Evaluation & measurement (you cannot claim a gain you cannot measure)

- Hendrycks et al. — *Measuring Massive Multitask Language Understanding (MMLU)* — arXiv:2009.03300; with **MMLU-Pro** (arXiv:2406.01574) and MMLU-Redux. *(Caveat: saturated + web-contaminated + label errors.)*
- Cobbe et al. — *GSM8K* — arXiv:2110.14168 (listed under Verification); with **GSM-Symbolic / GSM-NoOp**, Mirzadeh et al. (Apple) — arXiv:2410.05229 (perturbations reveal pattern-matching). Hendrycks et al. — *MATH* — arXiv:2103.03874.
- Suzgun et al. — *Challenging BIG-Bench Tasks and Whether CoT Can Solve Them (BBH)* — arXiv:2210.09261 (canonical CoT-helps evidence).
- Rein et al. — *GPQA: A Graduate-Level Google-Proof Q&A Benchmark* — arXiv:2311.12022; contamination-resistant by construction.
- Chen et al. — *Evaluating LLMs Trained on Code (HumanEval / pass@k)* — arXiv:2107.03374; with **EvalPlus** (arXiv:2305.01210) and **LiveCodeBench** (post-cutoff). Execution-grounded, judge-free.
- Zhou et al. — *Instruction-Following Eval (IFEval)* — arXiv:2311.07911; deterministic checkers, no judge.
- Liang et al. — *Holistic Evaluation of Language Models (HELM)* — arXiv:2211.09110 (efficiency/cost as first-class metrics); EleutherAI **lm-evaluation-harness**; Zheng et al. — *Chatbot Arena* — arXiv:2403.04132.
- Jimenez et al. — *SWE-bench* — arXiv:2310.06770; Mialon et al. — *GAIA* — arXiv:2311.12983 (harder/agentic targets).
- Zheng et al. — *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* — arXiv:2306.05685 (NeurIPS 2023); position + verbosity bias, order-swap mitigation. Dubois et al. — *Length-Controlled AlpacaEval* — arXiv:2404.04475 (+ Arena-Hard). Panickssery, Bowman, Feng — *LLM Evaluators Recognize and Favor Their Own Generations* — arXiv:2404.13076 (**self-preference bias**). Gu et al. — *LLMs-as-judges survey* — arXiv:2411.15594.
- Statistical/robustness methodology: McNemar (1947) paired binary test; Wilcoxon (1945) signed-rank; Efron & Tibshirani — *An Introduction to the Bootstrap* (1993) paired CIs; Sclar et al. — *Quantifying LMs' Sensitivity to Spurious Features in Prompt Design (FormatSpread)* — arXiv:2310.11324; Golchin & Surdeanu — contamination detection — arXiv:2308.08493.
- Calibration/selective metrics: Brier (1950) proper scoring rule; Murphy (1973) reliability/resolution/uncertainty decomposition; Naeini, Cooper, Hauskrecht (AAAI 2015) ECE/binning; Geifman & El-Yaniv — *Selective Classification for Deep Neural Networks* — NeurIPS 2017, and *SelectiveNet* — ICML 2019 (risk-coverage, AURC). Snapshot/approval testing: Jest snapshots, `cargo insta`.

## Prior-art local repositories (the reference implementation)

- **Cognos** — `C:/Users/Oleh/Documents/GitHub/Cognos` (C++17, CMake). Key: `src/orchestration/team_orchestrator.h` (IntuitiveRole/AnalyticRole/ActionExecutor, CognitiveBlackboard, MissionReport, PromptPrefixCache); `src/orchestration/evidence_fusion.{h,cpp}` (`EvidenceFusionEngine::fuse`, Kalman `gain=prior_var/(prior_var+meas_var)`, `FusionVerdict {DeliverGroundedAnswer, ReplanBeforeAnswer, StopOrAbstain}`); `src/core/probability.cpp:138-190` (`JaynesianConfidence::prob_to_db = 10·log10(p/(1−p))`, `update_belief = prior_db + evidence_db`, `assess_action`, `BeliefEngine` Beta(α,β)); `src/logic/problog_bridge.h` (+ `tools/problog_bridge.py`); `src/memory/{knowledge_base, memory_consolidator, ontology_projection}.{h,cpp}`. *(Caveat: fusion priors / `assess_action` coefficients are hand-tuned defaults, not measured optima.)*
- **Wizard_Erasmus** — `C:/Users/Oleh/Documents/GitHub/Wizard_Erasmus` (Python MCP server + hooks over SQLite). Key: `src/mcp/wizard_db_reasoning.py` (dB↔p↔Beta core, hypotheses, ACT-R procedures `compiled` at success_count==3, SOAR impasses); `src/mcp/wizard_db_graph.py` (`spreading_activation` decay 0.7, `hebbian_strengthen` cap 5.0, `traverse_knowledge_graph`); `src/mcp/wizard_mcp_reasoning_tools.py` (`bayesian_confidence`, `multi_hypothesis`, `abductive_explain`, `add_defeater`/`get_defeaters`, `calibration_stats`/`resolve_calibration` + `log_calibration` Brier ledger); `src/mcp/wizard_mcp_server.py` (`evidence_fusion` L2827 "ported from Cognos", `assess_action` L2897, `metacognitive_route`, `counterfactual_reason`, `experience_replay`, `analogical_transfer`); `src/security/governor.cpp`; `src/mcp/{cognitive_pulse_hook, visual_verify_hook}.py`. *(Caveat: several scores are heuristic constants; the calibration loop is provisioned but not yet fitted.)*
- **context-reducer-lab** — `C:/Users/Oleh/Documents/GitHub/context-reducer-lab` (Rust workspace). Key: `src/lib.rs:238-410` (`OperationIntent`, `operation_intent()`, `direct_replacement_safe()`); `src/prompt_reduce.rs` (`reduce_prompt_packet`, `ReductionAction`, `CandidateDisposition`, turn-audit report); `src/context_pack.rs` (`graphify_scout_pack`, `gsd2_artifact_pack`); `src/prompt_economics.rs` (`VariantFamily`, `MetricSource::DeterministicProxy`); `reports/{prompt-economics-compare-2026-06-11, codex-context-pack-canary-results-2026-05-08, batch-programming-metrics-r3-2026-06-16}.md`; `Cognos/docs/wizard_erasmus_to_cognos_cross_pollination_2026_05_13.md` (the two-way port record). *(Caveat: committed numbers are deterministic proxies at saturated quality — efficiency at equal quality, not quality gains.)*

## Connections

- Companion source docs: [`reading-list.md`](reading-list.md) (the curated ~13-paper starter set, organized by L0–L7 layer) and [`book-acquisition.md`](book-acquisition.md) (the freely/legally acquired systems-software texts feeding §14 — not duplicated here).
- This aggregate is built from [`_raw_citations.txt`](_raw_citations.txt) and the curated `key_sources` in [`research/_inbox/`](../_inbox/).
- Every technique doc's own *Sources* section remains the authoritative per-doc citation; this file is the deduplicated cross-corpus index. The governing caveat (Huang, arXiv:2310.01798) and the most-recurring empirical caveat (Liu *Lost in the Middle*, arXiv:2307.03172) are stated once here and assumed across the technique docs.
