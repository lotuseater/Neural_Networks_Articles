# Prompt Compression: LLMLingua, Selective Context, and Soft (Gist/ICAE) Compression

## What it is

Prompt compression is the family of techniques that **shrink the token count of a prompt before the expensive frozen model ever reads it**, while trying to preserve the prompt's *task-relevant* information. It matters for a frozen local LLM for two compounding reasons. First, attention cost is quadratic in sequence length, so halving a long RAG or few-shot prompt is a super-linear speedup at the attention layer and a strict KV-memory saving. Second — and less obvious — quality is *non-uniform across positions*: a model with a nominal 8K window does not use those 8K tokens equally well, so feeding it less but better-placed text can *raise* accuracy, not just lower cost. Compression is therefore the cheapest of the context-management levers: it requires no weight change, often no extra model, and it pays you twice (fewer tokens *and* better placement). It splits cleanly into **hard / text compression** (drop or summarize the literal tokens — fully local, no model access required) and **soft / embedding compression** (replace text with trained dense vectors — more powerful, but needs an adapter).

## How it works

**Hard compression — perplexity / self-information pruning.** The core idea (Selective Context, ACL 2023; LLMLingua, EMNLP 2023) is that a token a small language model can already predict carries little *new* information, so deleting it costs little. You run a cheap scorer LM forward over the prompt, take each token's self-information $I(x_i) = -\log p(x_i \mid x_{<i})$, and drop the units that fall below a budget-controlled threshold. LLMLingua does this **coarse-to-fine**: a budget controller first allocates how aggressively to compress each segment (instruction vs. demonstrations vs. question), then an iterative token-level pass prunes within segments while tracking the conditional dependencies between kept tokens. Pseudocode:

```
budget per segment   ← controller(prompt_segments, target_ratio)   # instructions kept richer than demos
for segment in prompt:
    scores ← small_LM.token_logprobs(segment)        # one forward pass, no grad
    keep   ← tokens whose -logp ≥ threshold(budget[segment])
    emit   ← regroup(keep) into phrase units (spaCy dep-parse guards coherence)
```

**LongLLMLingua** (ACL 2024) specializes this for RAG: it makes the scoring **question-aware** (score documents by how much they lower the perplexity of the *question*, not in isolation) and adds **document reordering + dynamic budget allocation**, which doubles as a "lost-in-the-middle" fix by putting the most question-relevant passages at the extrema. **LLMLingua-2** (Findings ACL 2024) replaces the unidirectional-perplexity heuristic with a *learned, bidirectional* one: it distills GPT-4 "keep/drop" labels into a small **XLM-RoBERTa / mBERT token classifier**, so each token gets a retain/discard probability from an encoder that can see both sides and whose objective is *aligned to the compression task* rather than to next-token prediction. **RECOMP** (ICLR 2024) compresses at the *document* level instead of the token level: an extractive dual-encoder ranks sentences by query similarity, and/or an abstractive seq2seq summarizes across docs, with a selective gate that skips augmentation entirely when retrieval would only add noise.

**Soft compression — vectors instead of text.** **Gist Tokens** (NeurIPS 2023) trains the model so a fixed prompt is squeezed into a few "gist" KV vectors purely by *modifying the attention mask* — later tokens cannot attend to the original prompt, only to the gist prefix, which forces the compression. The gist KV is then cached and reused forever. **ICAE** (In-Context Autoencoder, ICLR 2024) adds a LoRA-light encoder (~1% extra params) that compresses an *arbitrary* long context into a handful of "memory slots" (soft embeddings) the frozen base conditions on, pretrained with autoencoding + LM objectives. These are far more powerful per token than text pruning, but they are **opaque** (you cannot read a memory slot) and they **require training** — which is why they sit at the boundary of the frozen-model constraint.

## Cost / quality & when to use

| Method | Compression | Quality delta | Extra model | Frozen-safe? |
|---|---|---|---|---|
| Selective Context | ~2× (≈50% drop) | minimal QA loss at moderate ratios | reuse target LM (1 fwd pass) | **yes** |
| LLMLingua | 2–20× | task-dependent; degrades >5–10× | small LM (GPT2/7B) | **yes** |
| LongLLMLingua | ~4× | **+21.4% on NaturalQuestions** @ GPT-3.5 | small LM | **yes** |
| LLMLingua-2 | 2–5× | more faithful than entropy; **2.9× lower end-to-end latency** | BERT-sized encoder (CPU) | **yes** |
| RECOMP | docs → 5–10% of tokens | ≤10% relative QA drop at that budget | tiny dual-encoder (extractive) | **yes** |
| Gist | up to **26×** on the fixed prompt; ~40% FLOP cut | minimal on the gisted prompt | — | **boundary: needs finetune** |
| ICAE | 4× context | answers well at 4× | ~1% LoRA params | **boundary: needs adapter** |

**When it wins:** long, redundant prompts — RAG with many chunks, long few-shot demonstrations, long-doc summarization, multi-turn histories. The net latency usually *drops* even after paying for the scorer, because the big model processes far fewer tokens; the small scorer pass is CPU/low-VRAM feasible. **When it doesn't:** entity-, number-, or negation-heavy tasks at high ratios. Perplexity pruning is *unidirectional and not aligned to importance* — it will keep a rare-but-irrelevant token and **drop a common-but-critical one like "not"**, silently inverting a fact. Above ~5–10× hard ratios, exact entities and digits start disappearing; this is the failure mode LLMLingua-2's learned, bidirectional objective explicitly targets but does not fully eliminate (it is still *extractive*, so it cannot rephrase to save more, and it inherits the domain of its distillation data — MeetingBank — so code and math shift hurt it).

## How it augments a FROZEN local LLM

Prompt compression is an **L2 (context-assembly)** layer that sits **between the retriever and the frozen model**, reading raw retrieved/historical text and writing a token-budgeted prompt. Concretely it is the "compactor" stage of the context **MMU** (see [working-set-and-eviction](working-set-and-eviction.md)): the retriever pages candidate text in, the compressor strips it to a budget, the packer orders it, and only then does the frozen L0 model see it. The standout frozen-friendly design is to **reuse the target model itself as the self-information scorer** (one forward-only pass, no extra model on disk), making compression *pure software wrapped around the existing weights*. For the *stable, always-present* slice of context — system prompt, tool schemas, project conventions — the soft methods become attractive despite their training cost, because you amortize one compression over millions of reuses; the frozen-pure way to approximate Gist is **prefix-KV reuse** (cache the encoded system prompt's KV and never re-encode it), which gets much of the benefit without a finetune. Compression composes downward with **KV-cache eviction** (StreamingLLM/H2O/SnapKV) — but watch for **double-counting**: both prune attention signal, so stacking an aggressive text compressor *and* an aggressive heavy-hitter evictor can destructively remove the same load-bearing token twice (an open question flagged in this group's seed).

## Connections

- [context-reducer-lab-lessons](context-reducer-lab-lessons.md) — the local repo's Keep/Compact/Digest/Artifact/Omit ladder is the *policy* layer deciding **when** to compress vs. keep raw; this doc is the *mechanism* layer.
- [working-set-and-eviction](working-set-and-eviction.md) — compression is the "zswap/zram" compressed tier of the context MMU; eviction is its sibling.
- [rag-foundations](../04_retrieval_augmentation/rag-foundations.md) and [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) — RECOMP, LongLLMLingua reranking, and Self-RAG-style selective augmentation live at the retriever↔model seam.
- [long-context-retrieval-and-recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md) — the "lost-in-the-middle" U-curve that compression's reordering exploits.
- [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md) — prefix-KV reuse is the frozen-pure stand-in for Gist; KV eviction composes (and risks double-counting) with text compression.
- [operating-systems](../14_systems_software_lessons/operating-systems.md) — **§16 metaphor**: compression = page-compression (zswap) of cold-but-maybe-needed context instead of outright eviction (the OS-paging analogy is *defined once* there).
- [jaynes-foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md) — self-information / surprise is the "importance prior" the pruner uses; MaxEnt underpins "drop what carries least new information."
- **§15 prior-art:** `context-reducer-lab` (`C:\Users\Oleh\Documents\GitHub\context-reducer-lab`) implements text-side reduction primitives (`prompt_reduce.rs`, `prompt_economics.rs`).
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [compilers](../14_systems_software_lessons/compilers.md)
- [context reducer lab](../15_prior_art_local_repos/context-reducer-lab.md)
## How to measure it

Prove the central claim — *fewer tokens at equal or better quality* — with a **paired A/B on a fixed RAG query set** (NaturalQuestions / HotpotQA / LongBench-QA): hold retrieval fixed, vary only the compressor, and plot **task accuracy (EM/F1) vs. token count** to trace the cost-quality Pareto front (see [cost-quality-and-latency-eval](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)). The LongLLMLingua claim is the target shape: ~4× fewer tokens *and* +21.4% EM. Critically, add an **entity/number/negation faithfulness probe** — a held-out slice of facts that hinge on a single token — and measure the *drop rate of load-bearing tokens* as a function of compression ratio; this is the cheap early-warning detector for the silent "dropped 'not'" failure that aggregate accuracy hides. Report latency end-to-end (scorer pass + reduced-prompt decode) to confirm the net speedup, not just the big-model saving.

## Sources

- *LLMLingua: Compressing Prompts for Accelerated Inference of LLMs*, Jiang et al., EMNLP 2023 — arXiv:2310.05736.
- *LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression*, Jiang et al., ACL 2024 — arXiv:2310.06839. (+21.4% NaturalQuestions @ ~4× fewer tokens, GPT-3.5.)
- *LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression*, Pan et al., Findings of ACL 2024 — arXiv:2403.12968. (2–5× compression, 2.9× lower end-to-end latency; bidirectional encoder.)
- *Selective Context / Compressing Context to Enhance Inference Efficiency of LLMs*, Li et al., EMNLP 2023 — aclanthology 2023.emnlp-main.825. **Caveat:** self-information is unidirectional; can keep rare-irrelevant tokens and drop critical ones (e.g. "not").
- *Learning to Compress Prompts with Gist Tokens*, Mu et al., NeurIPS 2023 — arXiv:2304.08467. **Boundary case:** requires a (light) finetune; compresses a *fixed* prompt only.
- *In-context Autoencoder for Context Compression in a Large Language Model* (ICAE), Ge et al., ICLR 2024 — arXiv:2307.06945; repo `getao/icae`. **Boundary case:** ~1% trained LoRA params; soft slots are opaque.
- *RECOMP: Improving Retrieval-Augmented LMs with Compression and Selective Augmentation*, Xu et al., ICLR 2024 — arXiv:2310.04408. **Caveat:** abstractive summarizer can hallucinate/omit; extractive misses multi-hop synthesis.
- *Prompt Compression for Large Language Models: A Survey*, 2024 — arXiv:2410.12388 (hard- vs. soft-compression landscape).
- Repo: `context-reducer-lab/src/prompt_reduce.rs`, `src/prompt_economics.rs` (`C:\Users\Oleh\Documents\GitHub\context-reducer-lab`).
