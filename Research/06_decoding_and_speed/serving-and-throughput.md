# Serving & Throughput: PagedAttention, Continuous Batching, and Parallelism

## What it is

The serving runtime is the engine that takes a frozen model's weights and actually *executes* requests against them — scheduling tokens, managing the KV cache, batching concurrent users, and spreading the model across devices. Choosing the right runtime (vLLM, SGLang, or TGI) and the right execution policy (continuous batching, prefix sharing, tensor/pipeline parallelism, weight/KV offload) is the single largest **lossless** speed-and-memory lever available to a frozen model: it changes *how the same matrix multiplies are organized*, never their results. It sits at **L0** alongside quantization — the substrate the entire augmentation stack runs on. The reason it matters for the thesis is concrete: the augmentation patterns in this corpus (self-consistency, best-of-N, debate, agent loops, RAG with a fixed system prompt) all turn *one* user request into *many* model calls that share structure. A naive runtime treats those as independent and pays full price each time; a modern runtime recognizes the shared prefix and the parallel batch and serves them at a fraction of the cost. Intelligence-as-an-outer-loop is *affordable* only because the serving layer makes the repeated inner calls cheap.

## How it works

Three innovations do most of the work, and they compose.

**1. PagedAttention (vLLM, Kwon et al. 2309.06180).** The KV cache — the per-token keys/values every attention step must read — is the dominant runtime memory cost and grows with sequence length × batch. Naive serving allocates one *contiguous* buffer per sequence sized to the max length, wasting 60–80% of it to internal fragmentation and reservation. PagedAttention borrows **OS virtual memory**: the cache is split into fixed-size **blocks** ("pages"), stored non-contiguously, indexed by a per-sequence **block table**. This (a) almost eliminates fragmentation (waste drops to <4%), so far more sequences fit in the same VRAM, and (b) makes **prefix sharing** trivial — two requests with the same system prompt point their block tables at the *same physical pages* (copy-on-write if they later diverge). The paging analogy is exact and is defined canonically in [§14 operating-systems](../14_systems_software_lessons/operating-systems.md); prefix sharing is page-level **copy-on-write**.

**2. Continuous (in-flight) batching.** Static batching waits for a whole batch to finish before starting the next, so one long generation stalls many short ones (head-of-line blocking) and the GPU idles. Continuous batching schedules at the **token** granularity: as soon as any sequence emits its EOS and frees its pages, a queued request is admitted into the running batch *mid-flight*. This keeps the GPU saturated and is the chief source of vLLM's throughput multiplier. Because decode is memory-bandwidth-bound, adding more concurrent sequences is nearly free until compute saturates — you amortize the cost of streaming the weights across many tokens at once.

**3. Parallelism and offload (for models too big for one device).**
- **Tensor parallelism (TP):** shard each weight matrix across N GPUs; every layer does a partial matmul then an all-reduce. Cuts per-GPU memory ~N× and adds latency, but needs fast interconnect (NVLink ideal); communication-heavy, so it scales best within a node.
- **Pipeline parallelism (PP):** put different *layers* on different GPUs and stream micro-batches through the stages. Less communication than TP (only activations cross the boundary), tolerates slower links, but introduces pipeline "bubbles" that hurt single-stream latency.
- **Weight / KV offload:** when even sharding is not enough, keep some layers' weights (or KV pages) in CPU RAM or on NVMe and stream them in per step (DeepSpeed-Inference, llama.cpp `-ngl` partial GPU offload, vLLM CPU-offload). This trades a large **latency** hit (PCIe bandwidth ≪ VRAM bandwidth) for the ability to run a model that otherwise would not fit at all — the "it runs slowly" vs "it doesn't run" trade.

**The runtimes.** *vLLM* is the de-facto open serving substrate built around PagedAttention + continuous batching + automatic prefix caching, with AWQ/GPTQ quant and speculative/EAGLE drop-ins. *SGLang* adds **RadixAttention** — a radix tree over KV pages that automatically caches and reuses *any* shared prefix across requests (not just an exact system prompt), plus a front-end language for structured/multi-call programs, making it especially strong for agent and tree-search workloads. *TGI* (HuggingFace Text Generation Inference) is the production-hardened server with similar continuous batching, tensor parallel, and a polished serving surface. All three are *adoption-cost-only*: you swap the runtime, the model weights are untouched.

## Cost / quality & when to use

**Quality is unchanged — every technique here is bit-exact lossless.** The wins are throughput and memory:

- **PagedAttention + continuous batching:** the vLLM paper reports up to **~24× higher throughput** than naive HuggingFace `generate` serving (and ~2–3.5× over earlier optimized servers like the original TGI/Orca-style batching) at the same latency target, by fitting larger batches and never idling. The win is **batch-size-dependent**: at **batch=1** the throughput multiplier collapses to roughly the prefix-caching benefit alone — PagedAttention is a *throughput and memory-fit* win, not a per-token single-stream speedup. So: serve agents/multi-user/RAG-with-shared-prompt under vLLM/SGLang and the gains are large; for a strictly single-user, single-stream chatbot the main benefits are big-context fit and prefix caching, while *latency* comes from quantization ([quantization-and-formats.md](quantization-and-formats.md)) and speculative decoding ([speculative-and-parallel-decoding.md](speculative-and-parallel-decoding.md)) instead.
- **Prefix sharing / RadixAttention:** for N agent calls sharing a long system prompt or document, prefill of that prefix is paid **once**, not N times — and prefill often dominates total cost for long prompts (see prompt caching in [kv-cache-and-prompt-cache.md](kv-cache-and-prompt-cache.md)).
- **Parallelism:** TP/PP let a model exceed one GPU's memory at the cost of interconnect-bound latency; **caveat:** TP without NVLink (e.g. across PCIe) can be communication-bound and disappointing; PP bubbles hurt latency at low batch. Offload is the last resort — it *enables* but heavily *slows*.

The honest summary: the serving layer is the highest-leverage lossless win **when you have concurrency or shared structure**, and a modest one when you genuinely have a single serial stream.

## How it augments a FROZEN local LLM

The serving runtime is the **execution environment** the frozen weights live in — the closest analog to an operating system for the model. It **reads** incoming requests and the (quantized) weights; it **writes** the KV-cache pages, the block tables, and the output tokens; it **owns** the scheduling and memory policy. In the L0–L7 stack it is **L0**, directly under the **L1 decoding controller** (sampler, constraints, draft strategy — the rest of this group) which it hosts as plugins: speculative/EAGLE decoding, constrained decoding (XGrammar is vLLM/SGLang's default backend, [guided-and-constrained-decoding.md](guided-and-constrained-decoding.md)), and quantized weights all attach *here*. Its upward interactions are what make the higher layers cheap: **L3 reasoning** that fans out into self-consistency or best-of-N ([§01](../01_inference_time_reasoning/self-consistency-and-ensembles.md)) runs those N samples as **one continuous batch**, hiding their latency; **L2 context assembly** that prepends a fixed RAG document or system prompt gets that prefill **shared/cached for free** ([§04](../04_retrieval_augmentation/rag-foundations.md)); **L7 skill routing** that hot-swaps LoRA adapters relies on the server's multi-adapter support (S-LoRA, [§11](../11_routing_cascades_ensembles/skill-and-adapter-routing.md)). In short: the serving layer does not make the model smarter, but it is the **economic enabler** that makes every smartness-adding loop above it affordable to run.

## Connections

- [quantization-and-formats.md](quantization-and-formats.md) — quantized weights (AWQ/GPTQ) are what the runtime loads; the two L0 levers compose.
- [kv-cache-and-prompt-cache.md](kv-cache-and-prompt-cache.md) — PagedAttention is the *mechanism* behind automatic prefix/prompt caching; KV eviction is a serving-layer memory policy.
- [speculative-and-parallel-decoding.md](speculative-and-parallel-decoding.md) — speculative/EAGLE decoding are runtime plugins; they help single-stream where batching does not.
- [guided-and-constrained-decoding.md](guided-and-constrained-decoding.md) — XGrammar/llguidance run *inside* vLLM/SGLang as the default structured-output backend.
- [§01 self-consistency](../01_inference_time_reasoning/self-consistency-and-ensembles.md) — N-sample voting is hidden behind continuous batching.
- [§04 RAG foundations](../04_retrieval_augmentation/rag-foundations.md) — a shared retrieved prefix is prefilled once via prefix sharing.
- [§11 skill/adapter routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — S-LoRA-style multi-adapter serving lives here.
- **§14 systems-software:** [operating-systems.md](../14_systems_software_lessons/operating-systems.md) defines the paging↔KV, scheduler↔batching, OOM↔eviction analogy canonically — this doc links *back* to it.
- **§16 metaphor:** the runtime as the *kernel/scheduler* over fixed hardware (the frozen model = CPU); see [§16 inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md).
- **§15 prior-art:** the local repos assume a vLLM/llama.cpp serving substrate; see [§15 context-reducer-lab](../15_prior_art_local_repos/context-reducer-lab.md).
- [position interpolation and yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md)
- [time and mind](../16_metaphors_and_analogies/time-and-mind.md)
- [cost quality and latency eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)
- [contrastive decoding](contrastive-decoding.md)
## How to measure it

Central claim: *PagedAttention + continuous batching deliver large throughput gains under concurrency and big-context fit, but little single-stream latency benefit.* To prove it: serve one frozen model under (a) naive HF `generate`, (b) static batching, (c) vLLM continuous batching, and measure **throughput (requests/s and tokens/s)** and **p50/p99 latency** under a fixed request trace at batch sizes {1, 8, 32, 128}, plus **max concurrent sequences before OOM**. The diagnostic is the throughput-vs-concurrency curve: vLLM should pull far ahead as concurrency rises and converge toward the others at batch=1. For prefix sharing, run N requests with an identical 2k-token system prompt and confirm prefill time is paid once (measure time-to-first-token for request 1 vs request N). Report on the latency/throughput Pareto front ([§18 cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)).

## Sources

- Kwon et al., **"Efficient Memory Management for Large Language Model Serving with PagedAttention,"** arXiv:2309.06180 (SOSP 2023). vLLM; the ~24× throughput result, fragmentation analysis, prefix sharing.
- Yu et al., **"Orca: A Distributed Serving System for Transformer-Based Generative Models,"** OSDI 2022. Origin of iteration-level / continuous batching.
- Zheng et al., **"SGLang: Efficient Execution of Structured Language Model Programs,"** arXiv:2312.07104 (NeurIPS 2024). RadixAttention automatic prefix-tree KV reuse + structured front-end.
- **HuggingFace Text Generation Inference (TGI)** — production server with continuous batching and tensor parallelism. Project documentation.
- Aminabadi et al., **"DeepSpeed-Inference,"** SC 2022 — tensor/pipeline parallel + ZeRO-Inference weight offload for models exceeding device memory.
- *Caveat:* the ~24× figure is vs *naive* HF serving at a fixed latency target and is throughput, not single-stream latency; TP-without-NVLink and PP-bubble caveats are standard practitioner findings, not from the vLLM paper.
