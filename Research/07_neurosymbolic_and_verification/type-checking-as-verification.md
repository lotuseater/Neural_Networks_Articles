# Type-Checking as Verification: A Type System and Grammar for Reasoning

## What it is

The cheapest verification tier borrows directly from the compiler front-end: **validate the model's output against a formal contract — a grammar, a JSON schema, a type system, or a compiler's semantic-analysis pass — and reject or repair anything that violates it.** Where [program-aided-and-solvers](program-aided-and-solvers.md) checks *semantics* by running a solver and [self-verification](self-verification.md) checks *content* with another inference pass, type-checking verifies **form**: it makes whole classes of malformed output *unrepresentable* rather than merely *unlikely*. The governing metaphor is "a type system for thoughts" — just as a compiler rejects `int x = "hello"` before it can ever run, a constrained decoder makes it *impossible* for the frozen model to emit a tool call with the wrong shape, and a semantic-analysis gate rejects an artifact that parses but is ill-typed. This is the second framing the inbox names: **the LLM is a flaky compiler front-end** — it parses messy natural language into an intermediate representation, and a trusted backend enforces well-formedness; so you guard the parser's *output type*, not the optimizer.

For a frozen local LLM this is the highest-ROI verification of all because it is **near-free**. Two distinct mechanisms, at two points in the pipeline:

1. **At decode time — grammar-constrained decoding:** mask the logits so only tokens that continue a valid string under a context-free grammar / regex / JSON schema can be sampled. The output is **syntactically valid by construction** — there is no post-hoc rejection because invalid strings are never generated. Cost is a per-step logit mask, effectively free (llama.cpp GBNF, Outlines, LMQL, XGrammar).
2. **After decode — a semantic-analysis gate:** run a type-checker, compiler, or schema validator over the output as a fast local subprocess; on error, feed the error back for one repair round. This catches output that is *well-formed but ill-typed* (a syntactically valid program that won't compile, a schema-valid config with a type error).

## How it works

**Grammar-constrained decoding (GCD).** A decoder normally samples token *t* ∝ softmax(logits). GCD intersects this with a grammar *G*: at each step it computes the set of tokens that keep the partial output a *prefix of some string in L(G)*, sets the logits of all others to −∞, and samples only from the legal set.

```
state := G.start
for each step:
    allowed := { t : G.accepts_prefix(output + t, state) }   # incremental parser
    logits[t ∉ allowed] := -inf
    t := sample(softmax(logits)); output += t; state := G.advance(state, t)
# output is GUARANTEED ∈ L(G): valid JSON / valid call / valid SQL / matches CFG
```

llama.cpp's **GBNF** grammars do exactly this on local hardware; **Outlines** compiles a regex/JSON-schema into a finite-state machine and indexes allowed tokens so the overhead is near-zero per step; **XGrammar** pushes structured-output decoding to ~near-zero latency. The hard guarantee: the orchestrator *never has to handle a malformed tool call, a truncated JSON, or an out-of-vocabulary enum value* — those states are unreachable. This is the form-side complement of the solver layer: GCD is how you make the frozen model emit a **valid Z3 spec or a valid Prolog clause by construction** before the solver even runs.

**Type / schema / semantic checking after decode.** Syntactic validity is necessary but not sufficient — a well-formed program can be ill-typed, and a schema-valid object can have a logically wrong field. So a second gate runs an *actual checker*:

```
artifact := constrained_decode(model, grammar=target)   # syntactically valid
ok, err  := type_check(artifact)        # mypy / tsc / rustc --emit=metadata / pydantic / jsonschema
if not ok and rounds < MAX:
    artifact := model(prompt, repair=err)               # one semantic-repair round
    goto type_check
emit(artifact)                                          # well-formed AND well-typed
```

This is precisely a **compiler's semantic-analysis phase** (name resolution, type inference, scope checking) lifted onto LLM output. The error message is a high-signal repair prompt — far more actionable than "try again" — because it names the exact violated constraint. The combination (constrain the grammar, then type-check, then repair-once) gives a layered guarantee: **syntactic** validity from the grammar, **type** validity from the checker, and only *then* does semantic/behavioral checking (execution, solvers) become worthwhile.

**Why this is a "type system for thoughts."** A type system's power is that it rejects ill-typed programs *before* runtime, turning a class of dynamic errors into static, cheaply-caught ones. Applied to reasoning: if the orchestrator requires every "claim" to carry a typed structure — `{claim, evidence_ids[], confidence_dB, epistemic_status ∈ {fact, hypothesis, defeated}}` — then a claim missing evidence or with an out-of-range confidence is *unrepresentable* via constrained decoding, and a downstream consumer never has to defend against malformed beliefs. Whole categories of malformed reasoning become impossible to express, exactly as a strong type system eliminates whole categories of bugs.

## Cost / quality & when to use

| Mechanism | Cost | Guarantee | Catches | Misses |
|---|---|---|---|---|
| Grammar-constrained decoding (GBNF/Outlines/XGrammar) | ~free per-token mask | syntactic validity by construction | malformed JSON, bad enums, invalid call shape | semantics, types, logic |
| Schema validation (jsonschema/pydantic) | µs–ms subprocess | structural/field-type validity | wrong types, missing required fields | logical correctness |
| Type-check / compile (mypy/tsc/rustc) | fast local subprocess | well-typedness | ill-typed but parseable code | runtime/semantic bugs |
| Compiler semantic analysis | fast local subprocess | name/scope/type resolution | undefined refs, scope errors | behavioral correctness |

**When it wins:** any structured output — tool/function calls, configs, code, the formal specs that feed the solver layer — where "looks right" is not enough and a contract exists. It is the *first* gate to apply because it is the cheapest and it shrinks the input space the more-expensive verifiers (solvers, execution, CoVe) must handle. **When it does not:** type-checking validates **structure, not semantic correctness** — *a well-typed program can still be logically wrong*, a schema-valid plan can be a bad plan, a grammatically valid proof step can be invalid. This is the mandatory caveat: never mistake form-validity for truth. Hence the layering — pair GCD/type-checks with execution/tests ([self-verification](self-verification.md)) and solvers ([program-aided-and-solvers](program-aided-and-solvers.md)) for the semantic tier. A second subtlety: **over-constraining the grammar can hurt quality** — if the grammar is too tight, the model is forced down a token path it would not have chosen and content quality can drop; the grammar must constrain *form* while leaving *content* free.

## How it augments a FROZEN local LLM

This is the **boundary between L1 (decoding controller) and L4 (verification)**: grammar-constrained decoding lives in the **L1 decoding controller** (it shapes the token distribution at generation time, §06), while the post-decode type/schema/semantic gate is **L4 verification**. Together they form a single "well-formedness" guarantee around the frozen model. The extra layer reads the target contract (a grammar/schema/type spec the orchestrator owns) and writes a *guaranteed-valid* artifact; the model's weights never change. Because the guarantee is by-construction (GCD) or by-fast-subprocess (type-check), it adds essentially no GPU cost — it is the cheapest possible reliability win on a local stack, and it is what makes every *other* layer's job smaller and safer.

**Adjacent-layer interactions.** Downward into L0/L1: GCD is implemented in the serving runtime's sampler (llama.cpp/vLLM), so it composes with KV-cache and speculative decoding (see [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md), [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)). Upward into L4/L5: a *valid* tool call or formal spec is the precondition for the solver layer and for safe tool execution, and a *typed* belief record is what the probabilistic layer fuses (see [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md)). Sideways into L7: it is also a **safety gate** — schema/PII validation on outputs and tool arguments is a guardrail (see [guardrails-and-safety-filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md)). The deepest connection is to **§14 compilers**: this doc *is* the LLM-output instance of a compiler's parser (grammar enforcement) + semantic-analysis (type checking) phases — the type/grammar metaphor is defined once over there and cashed out here for reasoning artifacts (see [compilers](../14_systems_software_lessons/compilers.md)).

## How to measure it

Prove the central claim — *form-validation is a near-free reliability win that shrinks the downstream error budget* — concretely:
- **Validity rate:** fraction of outputs that are valid JSON / valid tool calls, *constrained vs unconstrained*, on a structured-output set (function-calling benchmarks, JSON-mode tasks). GCD should give **100% syntactic validity** vs a meaningfully lower unconstrained rate.
- **Latency overhead:** tokens/sec with vs without GCD (Outlines/XGrammar should show *near-zero* overhead; report it to confirm it's free).
- **Quality non-regression (the over-constraint guard):** task accuracy/quality constrained vs unconstrained — confirm the grammar constrains *form* without dropping content quality.
- **Type-gate yield:** fraction of syntactically-valid-but-ill-typed artifacts caught by the type-check pass, and the repair-success rate after one round — this is the marginal value of the second gate over GCD alone.
- **The honest negative:** show that form-valid output can still be semantically wrong (a well-typed program that fails its tests), motivating the solver/execution tier — measured on HumanEval (compiles ≠ passes).

See [benchmarks-and-tasks](../18_evaluation_and_measurement/benchmarks-and-tasks.md) (IFEval for instruction/format following) and [regression-harness](../18_evaluation_and_measurement/regression-harness.md) (schema-snapshot tests so a format regression can't slip through).

## Connections

- Sibling L4 docs: [program-aided-and-solvers](program-aided-and-solvers.md) (GCD emits valid formal specs *for* the solver — the form-gate feeds the semantic-solve), [self-verification](self-verification.md) (type-check is the cheapest verification tier; execution/tests are the semantic tier above it), [argumentation-and-defeasible](argumentation-and-defeasible.md) (typed, schema-constrained belief records make malformed claims unrepresentable).
- L1 decoding it lives in: [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) (the primary home of GBNF/Outlines/XGrammar mechanics), [kv-cache-and-prompt-cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md).
- L7 safety: [guardrails-and-safety-filtering](../10_tool_use_and_agents/guardrails-and-safety-filtering.md) (schema/PII output validation), [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md) (JSON-schema tool returns).
- L5 belief: [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md) (typed confidence fields).
- **§14 compilers — the metaphor's home:** [compilers](../14_systems_software_lessons/compilers.md) (parser/CFG enforcement = GCD; semantic-analysis/type-checking pass = the post-decode gate; this doc is the reasoning-artifact instance). Also [linux-kernel](../14_systems_software_lessons/linux-kernel.md) (eBPF *verifier* = static rejection of unsafe programs before they run — the same "make-it-unrepresentable" move).
- §16 metaphor: the "type system for thoughts" / "flaky compiler front-end" framing — see [inspiration-bank](../16_metaphors_and_analogies/inspiration-bank.md) and [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md).
- §15 prior-art: [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md) (typed memory records with epistemic status), [cognos](../15_prior_art_local_repos/cognos.md) (structured FusionVerdict outputs).

## Sources

- **Grammar-constrained decoding / GBNF**, llama.cpp grammars README: github.com/ggerganov/llama.cpp/blob/master/grammars/README.md — syntactic validity by construction on local hardware.
- Willard & Louf, **Efficient Guided Generation for Large Language Models** (Outlines), arXiv:2307.09702 (2023). Regex/JSON-schema → FSM with near-zero per-token overhead.
- **XGrammar: Flexible and Efficient Structured Generation**, arXiv:2411.15100 (2024) — near-zero-overhead structured decoding.
- Beurer-Kellner et al., **LMQL: Prompting Is Programming**, PLDI 2023 (arXiv:2212.06094) — constraints + types over LLM output.
- Geng et al., **Grammar-Constrained Decoding for Structured NLP Tasks** (EMNLP 2023, arXiv:2305.13971). *Caveat: over-tight grammars can reduce content quality — constrain form, not content.*
- Inbox note + compiler tie-in: **type/semantic checking validates form, not semantic correctness** — a well-typed program can be logically wrong; pair with execution/solvers (cross-link to [self-verification](self-verification.md), [program-aided-and-solvers](program-aided-and-solvers.md)).
- Repo: typed belief/memory records in `C:\Users\Oleh\Documents\GitHub\Wizard_Erasmus` (epistemic-status schema); structured outputs in Cognos.
