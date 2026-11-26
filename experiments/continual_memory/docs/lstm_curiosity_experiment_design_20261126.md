# LSTM and curiosity experiments (2026-11-26)

Status: prototype modules and synthetic CPU smoke only. No pretrained Qwen efficacy run was possible in this execution environment.

## Implemented
- `LSTMHiddenBridge`: explicit per-session (h,c) state; hidden-state residual bridge for insertion between lower and upper Transformer blocks.
- `LSTMSoftPrefix`: compresses a segment into recurrent state and emits continuous prefix vectors for the next segment. This is the least invasive frozen-Qwen integration path.
- `CuriosityAttentionBias`: bounded additive prior over attention key logits, zero-initialized so the initial model is unchanged. Modes: novelty, uncertainty, uncertainty×relevance, learning-progress×relevance, balanced, learned.
- `multiscale_pool`: token/phrase/paragraph pooling primitive.

Run the smoke:
```bash
python experiments/continual_memory/tools/lstm_curiosity_prototype.py
```

## Curiosity formulation
For information unit u and topic/subquestion q, estimate relevance R, topic-conditioned novelty N, epistemic uncertainty U, learning progress P, expected information gain G, contradiction value C, and redundancy D:

`Curiosity(u|q) = R(u,q) * [aN + bU + cP + dG + eC] - fD`.

Novelty alone is unsafe: an irrelevant surprise can dominate. High uncertainty can also describe irreducible ambiguity. Calibrate each term and compare equal-budget controls. Compute scores at token, phrase, sentence, paragraph, and concept-graph scales. Use max plus normalized pooling rather than raw sums, which reward long documents.

## Alternatives to test
1. Additive key-logit bias: `A(q,k) += beta*C(k|q)`.
2. Multiplicative temperature/QK gain, with entropy-collapse guard.
3. Curiosity-gated value path while leaving attention weights unchanged.
4. Hierarchical routing: select paragraphs/concepts, then fine-grain spans.
5. Curiosity-controlled LSTM write gate, separate from readout gate.
6. Active information seeking: trigger retrieval, subquestions, tools, or another pass using expected answer improvement per cost.
7. Head-specialized novelty/uncertainty/progress/contradiction heads.
8. Small-Qwen specialists coordinated by an LSTM controller; compare against one Qwen at the same total token/call budget.

## Staged experiment plan
- Toy benchmark: delayed key-value binding across chunks, update/revision, distractors, multi-hop. Compare no memory, LSTM prefix, LSTM bridge, GRU, learned memory tokens, recurrent KV. Eight paired seeds.
- Qwen 1.5B/2B frozen backbone: baseline, retrieval/prompt memory, LSTM prefix, GRU prefix, LSTM bridge, learned memory tokens, LoRA, LSTM+LoRA. Train memory module only first.
- Curiosity ablations: standard attention, novelty, uncertainty, information-gap, progress, balanced, learned, hierarchical, value-gated, LSTM write gate, active retrieval. Match token/tool-call budgets.
- Specialist Qwen mix only after the single-Qwen recurrent baseline passes.
- Qwen 27B only after multi-seed small-model gains, wording robustness, task-free recall and protected-capability checks.

## Smoke result and limits
PyTorch 2.10.0+cpu, Python 3.13.5, CPU, four threads, seed 20261126. Batch 8, sequence 24, d_model 64, LSTM state 32. **PASS** for shapes, state continuation/reset, gradient flow, near-identity initialization with a small nonzero recurrent output projection, six curiosity modes, bounded bias, and multi-scale pooling. This validates mechanics only.

The current container has no CUDA, no `transformers` package, and no mounted Hugging Face model cache. Therefore no Qwen weights were loaded and no Qwen accuracy, latency, memory, or quality result is claimed.

## Research anchors
- [MemoryPrompt (LREC 2024)](https://aclanthology.org/2024.lrec-main.976.pdf): frozen pretrained LM with an LSTM memory module producing recurrent continuous prompts.
- [Recurrent Memory Transformer (NeurIPS 2022)](https://proceedings.neurips.cc/paper_files/paper/2022/file/47e288629a6996a17ce50b90a056a0e1-Paper-Conference.pdf): recurrent read/write memory tokens and segment recurrence.
- [Transformer-XL](https://arxiv.org/abs/1901.02860): segment recurrence with cached hidden states.
- [Persistent Recurrent Memory between Transformer layers (2026 preprint)](https://arxiv.org/abs/2609.17251): recurrent state inserted between lower/upper layers; inspect independently before relying on reported gains.
- [LSTMem (2026 preprint)](https://arxiv.org/abs/2609.33268): separates accumulated cell memory from exposed hidden readout.
- [Curiosity and attention review](https://pmc.ncbi.nlm.nih.gov/articles/PMC4193662/): distinguishes novelty, surprise, uncertainty, information gain and learning progress.
- [LLM information salience (Findings ACL 2025)](https://aclanthology.org/2025.findings-acl.1204/): behavioral evidence for hierarchical salience in LLM summarization.
