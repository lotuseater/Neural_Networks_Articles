# Recurrent memory follow-up: synthetic experiment and Qwen execution status

Date: 2026-11-26

## Execution status

I attempted Qwen/Qwen2.5-0.5B-Instruct locally and through a remote Hugging Face job. The remote job was rejected with HTTP 402 Payment Required. The local runtime has PyTorch 2.10.0 CPU-only, no CUDA, no transformers package, and no cached model weights. No actual Qwen inference or fine-tuning was completed.

## Synthetic associative-retrieval experiment

Each episode contains six facts, each a unique key paired with one of six values. Key IDs and values are randomly resampled each episode. The model receives a query key and must return its paired value. There are 24 possible keys, six values, and six facts per episode. Chance accuracy is 16.7%.

| Mechanism | Seeds | Steps/seed | Mean test accuracy |
|---|---:|---:|---:|
| LSTM final-state compression | 3 | 1,000 | 39.2% |
| GRU final-state compression | 3 | 1,000 | 39.7% |
| Mean-pool control | 3 | 1,000 | 40.1% |
| GRU + query attention | 3 | 1,200 | 99.997% |
| LSTM + query attention | 3 | 3,500 | 100.0% |

Recurrent attention selected the correct fact slot with 100% accuracy for all three LSTM seeds and all three GRU seeds.

## Interpretation

Do not force episodic key-value memory into a single recurrent summary vector when later queries must retrieve arbitrary individual facts. Keep a small bank/sequence of recurrent fact states and use query-conditioned attention to read it. LSTM can learn this, but the tested GRU configuration converged in fewer updates.

This is a synthetic mechanism test, not evidence that the design improves Qwen. It omits natural language, long noisy contexts, fact updates, contradictions, and general reasoning.

Separate two jobs:
- recurrent state evolution and memory maintenance;
- query-conditioned retrieval over retained fact/segment states.

A curiosity controller should decide which candidates deserve additional storage, refresh, or retrieval effort.

## Priority

1. Freeze Qwen 0.5B or 1.5B and train a small MemoryPrompt-style LSTM adapter emitting 4-16 continuous prefix vectors. Feed it contextual segment representations, not raw token IDs.
2. Add a bounded fact-slot bank alongside recurrent state; retrieve with query-conditioned attention.
3. Add curiosity only after the memory baseline works: relevance, uncertainty, learning progress, contradiction value, novelty, redundancy, and compute cost.
4. Ablate: no memory; text/retrieval; LSTM prefix; GRU prefix; LSTM + fact slots; then curiosity-gated writes and reads. Match token, parameter, and latency budgets.
5. Test continual updates: corrections to old facts, stale-fact retrieval, forgetting, and cross-conversation interference.

## Curiosity score candidate

C(u|q) = R(u,q) * [a*N(u) + b*U(u) + c*P(u) + d*G(u,q) + e*X(u,q)] - f*D(u)

R = task relevance; N = novelty; U = epistemic uncertainty; P = learning progress; G = expected information gain; X = contradiction/correction value; D = redundancy. Normalize terms and subtract storage/retrieval cost. Pure novelty can elevate irrelevant surprises, so curiosity must be task-conditioned and compared against a relevance-only baseline.

## Qwen target and references

Qwen2.5-0.5B-Instruct is a 0.49B-parameter, 24-layer causal LM. The model card describes RoPE, SwiGLU, RMSNorm, QKV bias, and tied embeddings.

- MemoryPrompt (LREC-COLING 2024): https://aclanthology.org/2024.lrec-main.976/
- Qwen2.5-0.5B-Instruct: https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct
