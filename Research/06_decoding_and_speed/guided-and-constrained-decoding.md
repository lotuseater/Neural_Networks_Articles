# Guided & Constrained Decoding: Guaranteeing Structure from a Frozen Model

## What it is

Constrained (guided) decoding forces a frozen model's output to conform to a formal structure — a JSON schema, a regular expression, a context-free grammar, a fixed set of classification labels, or a function-call signature — by **masking the logits at every step so the model can only sample tokens that keep the output valid**. The model still chooses *which* allowed token (its learned preferences are untouched); the constraint only removes the tokens that would break the structure. This is an **L1** decoding-controller layer and one of the highest-ROI quality levers for a frozen local model, because it converts a *probabilistic* generator into one with a **hard guarantee**: 100% structurally valid output, at near-zero overhead, with no training and no second model. For the thesis, it is the piece that makes the *rest of the augmentation stack reliable*. Agent loops, tool calls, RAG pipelines, and verifiers all need to **parse** the model's output; a single malformed brace or an extra prose sentence breaks the parse and aborts the loop. Constrained decoding eliminates that entire failure class structurally rather than by retrying or prompt-begging. The metaphor the seed offers is exact: **rails on a bowling lane** — the model still throws the ball (picks among allowed tokens) but cannot land in the gutter (invalid structure); shape is guaranteed, aim is still the model's job.

## How it works

A grammar/schema is compiled into a **finite-state machine or pushdown automaton** that, given the tokens emitted so far, knows exactly which *next tokens* keep the output on a valid path. At each decode step the controller (1) asks the automaton for the set of allowed next tokens in the current state, (2) sets the logits of all disallowed tokens to −∞ (a mask), (3) lets the sampler pick among the survivors, and (4) advances the automaton state by the chosen token. The output is therefore *guaranteed* to be accepted by the grammar. The engineering challenge is doing the mask cheaply: a vocabulary has ~32k–256k tokens, and naively checking each against the automaton every step would dominate latency.

The production engines solve this with precomputation and clever data structures:
- **Outlines (2307.09702)** compiles a regex/JSON-schema into an FSM and **precomputes**, per FSM state, the set of allowed token indices, so per-step masking is an O(1) table lookup rather than a scan — making structured generation roughly as fast as unconstrained.
- **llguidance (Microsoft)** uses a Rust **Earley parser** for full context-free grammars, computing the allowed-token mask incrementally at **~50 µs/token**, fast enough to never be the bottleneck, and supporting richer grammars than pure FSMs.
- **XGrammar (2411.15100)** builds a **pushdown automaton** with a byte-level prefix structure and splits the vocabulary into *context-independent* tokens (decidable from a precomputed adaptive token mask) and a small set of *context-dependent* ones (checked live), achieving **~under 40 µs/token** and large end-to-end speedups over prior masking. It is the **default constrained-decoding backend across vLLM, SGLang, and TensorRT-LLM**.

A subtle correctness point handled by these engines is **token–grammar misalignment**: the model's BPE tokens do not line up with grammar terminals (one token may span a quote and a letter), so the automaton must operate at the **byte** level and handle tokens that partially complete a terminal — which is why naive "regex on the decoded string" is insufficient and a real parser is needed.

In pseudocode (no runnable system):

```
state ← grammar.start
for each step:
    logits ← model.forward(context)          # frozen model, untouched
    allowed ← grammar.allowed_tokens(state)   # precomputed/incremental
    logits[¬allowed] ← −∞                      # the mask
    tok ← sample(logits)                       # model still chooses
    state ← grammar.advance(state, tok)
    emit tok
```

## Cost / quality & when to use

**Quality / validity.** The headline is **100% structural validity** — parse failures go to zero. This *also* often raises *task* accuracy on structured benchmarks, simply by removing format errors that were being scored as wrong (e.g. on JSON-output and function-calling tasks, where unconstrained models lose points to malformed output rather than wrong content). Use it for **any** output that downstream code must parse: tool/function arguments, JSON/YAML, SQL, regex-typed fields, classification labels, multiple-choice letters.

**Cost.** Near-zero: with XGrammar/llguidance/Outlines the per-token masking overhead is tens of microseconds, negligible against the model's own forward pass; the grammar automaton is compiled/cached once and reused. No training, no extra model, no extra VRAM of note.

**The honest caveat — over-constraining.** A grammar guarantees *shape*, not *semantics*: it can force **valid-but-wrong** content (if the only allowed continuations are all incorrect, the model must pick a wrong one) and a **too-tight** grammar can *hurt reasoning* by truncating the model's natural distribution at a point where it needed freedom to think. The well-established mitigation — and a controller pattern worth defaulting to — is **"think free-form, then constrain"**: let the model generate its reasoning/chain-of-thought *unconstrained* first, then switch the controller into constrained mode only for the **final structured span** (the JSON object, the answer field). This keeps the validity guarantee where it is needed (the machine-readable output) without strangling the reasoning that produced it. A second caveat is **accessibility**: constrained decoding needs logit-level access, which is trivial locally (vLLM/SGLang/llama.cpp) but unavailable or limited through some closed APIs — a point *in favor* of the local-frozen-model setting this corpus targets.

## How it augments a FROZEN local LLM

The extra layer is a **grammar-driven logit mask** in the decode loop. It **reads** the model's logits and the running automaton state; it **writes** a masked logit vector (and advances the automaton). It sits at **L1**, and is the natural **output stage** of the decoding controller — typically the *last* transform applied, after sampler choice and after any speculative drafting (the grammar mask can be applied during speculative verification, [speculative-and-parallel-decoding.md](speculative-and-parallel-decoding.md)). Its upward role is to make the **L7 tool/agent** layer ([§10](../10_tool_use_and_agents/function-calling-and-tools.md)) and **L4 verification** ([§07](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)) trustworthy: function-calling is *only* safe when the arguments are guaranteed to match the tool's JSON schema, and a symbolic solver/verifier can only consume the model's output if that output is in the solver's grammar (e.g. emitting valid SMT-LIB or Prolog). It is the **counterpart to RAG and DoLa** as a *no-external-knowledge* reliability layer: DoLa makes the content more factual ([contrastive-decoding.md](contrastive-decoding.md)), constrained decoding makes the form always valid — they target orthogonal failure modes (semantics vs structure) and should be **composed**, not chosen between. This is also where the corpus's **compiler/formal-language** lessons cash out directly: a grammar masking the token alphabet is parsing theory applied to generation — the same Earley/pushdown machinery a compiler front-end uses ([§14 compilers](../14_systems_software_lessons/compilers.md), and the "type system for reasoning" idea in [§07 type-checking-as-verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)).

## Connections

- [speculative-and-parallel-decoding.md](speculative-and-parallel-decoding.md) — the grammar mask can be applied during speculative verification; the two compose cleanly.
- [contrastive-decoding.md](contrastive-decoding.md) — orthogonal reliability layer (structure vs factual content); compose both.
- [serving-and-throughput.md](serving-and-throughput.md) — XGrammar/llguidance run *inside* vLLM/SGLang/TensorRT-LLM as the default backend.
- [kv-cache-and-prompt-cache.md](kv-cache-and-prompt-cache.md) — the compiled grammar automaton is cached/reused like any hot prefix.
- [§10 function-calling & tools](../10_tool_use_and_agents/function-calling-and-tools.md) — schema-constrained decoding is what makes tool-call arguments reliably parseable.
- [§07 program-aided & solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) — emit valid SMT-LIB/Prolog/Python for a symbolic backend.
- [§07 type-checking-as-verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md) — a grammar *is* a type system for the output.
- [§09 DSPy](../09_prompt_program_optimization/dspy-and-compile.md) — structured "signatures" lean on constrained output for typed fields.
- **§14 compilers:** [compilers.md](../14_systems_software_lessons/compilers.md) — Earley/pushdown parsing theory, transplanted from front-ends to decoding.
- **§16 metaphor:** "rails on a bowling lane" — shape guaranteed, aim still the model's; see [§16 inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md).
- **§15 prior-art:** Cognos emits structured verdicts/ProbLog and benefits from guaranteed-valid output; see [§15 cognos](../15_prior_art_local_repos/cognos.md).
- [guardrails and safety filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
- [benchmarks and tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md)
- [regression harness](../18_evaluation_and_measurement/regression-harness.md)
## How to measure it

Central claim: *constrained decoding gives 100% structural validity at near-zero overhead, but can impose a small accuracy tax via over-constraining that the "think-then-constrain" pattern largely removes.* To prove **validity**: on a structured task (e.g. JSON-mode function calling, or the **BFCL** Berkeley Function-Calling Leaderboard / **JSON-mode** subsets) measure **parse-success rate** with vs without the grammar — constrained should be 100%, unconstrained materially below. To prove **near-zero cost**: measure **µs/token** masking overhead and end-to-end **tokens/s** with vs without the grammar (should be within noise with XGrammar). To quantify the **over-constraining tax**: compare *task accuracy* (not just validity) for (a) unconstrained, (b) fully constrained from token 0, and (c) think-free-form-then-constrain on a reasoning-plus-structured task (e.g. GSM8K answered into a constrained final field); pattern (c) should match or beat (b) and approach (a)'s reasoning quality while keeping (b)'s validity. ([§18 benchmarks](../18_evaluation_and_measurement/benchmarks-and-tasks.md), [§18 ab-testing](../18_evaluation_and_measurement/ab-testing-and-ablations.md).)

## Sources

- Dong et al., **"XGrammar: Flexible and Efficient Structured Generation Engine for Large Language Models,"** arXiv:2411.15100 (MLSys 2025). Pushdown automaton, context-independent/dependent token split, ~<40 µs/token; default backend in vLLM/SGLang/TensorRT-LLM.
- Willard & Louf, **"Efficient Guided Generation for Large Language Models" (Outlines),"** arXiv:2307.09702. FSM compilation with per-state precomputed allowed-token sets (O(1) masking).
- **llguidance** (Microsoft / guidance-ai) — Rust Earley-parser constrained decoding at ~50 µs/token for full CFGs. Repository: `github.com/guidance-ai/llguidance`.
- Geng et al., **"Grammar-Constrained Decoding for Structured NLP Tasks without Finetuning,"** EMNLP 2023 — grammar-constrained decoding raises structured-task accuracy with a frozen model.
- *Caveat (over-constraining):* that a too-tight grammar can force valid-but-wrong content and degrade reasoning, and that "think free-form then constrain the final span" mitigates it, is an established practitioner finding and the recommended default; it does **not** fix semantic correctness — only structural validity.
