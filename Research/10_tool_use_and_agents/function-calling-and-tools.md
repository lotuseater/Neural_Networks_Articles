# Function Calling, Tools, and the Structured-Call Substrate

## What it is

Function (tool) calling is the substrate on which every other agentic technique is built: the frozen model, instead of *answering* a sub-problem it is bad at, emits a **structured call** — a tool name plus typed arguments — that an external runtime executes, returning a result the model folds back into its context. The governing metaphor for this whole research program is **tools-as-syscalls**: the model runs in a sandboxed *user space* doing fuzzy, probabilistic language reasoning, and when it needs something requiring *correctness*, *fresh state*, or *side effects* it traps into a trusted, deterministic *kernel* — a Python interpreter, a search engine, a SQL database, a calculator — that computes the thing the weights never could reliably produce. This matters enormously for a *frozen, small* local model because it relocates the locus of correctness: a quantized 7B–8B model with a calculator and a code interpreter beats a far larger model doing mental arithmetic, because the answer no longer has to be *memorized in weights* or *derived token-by-token* — it is *computed* by a process that is exactly right by construction. The model's job shrinks from "know and compute everything" to "decide *which* tool, with *what* arguments" — a much smaller, more tractable competence to extract from a fixed network.

The catch, and the reason this doc leads with discipline rather than autonomy: a *small* model's single biggest failure mode at the call site is **malformed output** — invalid JSON, a hallucinated tool name, an argument of the wrong type or a missing required field. The reliability of the whole agent therefore hinges not on the cleverness of the loop but on the **syntactic guarantee of the call**.

## How it works

Three layers compose into one reliable call. They map cleanly onto the syscall metaphor.

**1. The schema (the syscall signature).** Each tool is declared as a JSON-Schema object: a name, a natural-language description (what it does, *when* to call it), and a typed parameter object with `required` fields. This schema is the contract. It is injected into the prompt (or the model's native tool-calling channel) so the model knows the available "syscalls" and their calling convention.

**2. Constrained / grammar-guided decoding (the ABI enforcer).** This is the cheapest, highest-ROI extra layer for a local model. Rather than *hoping* the model emits valid JSON, you compile the target schema into a **token-level grammar** and mask the logits at every decoding step so only tokens that keep the output on a valid path are sampleable. Concretely:

```
schema  ──compile──▶  grammar (GBNF / regex / FSM)
decode step t:
    logits ← model(context)
    mask   ← grammar.allowed_tokens(state)      # tokens that keep JSON well-formed
    token  ← sample(logits + mask)              # illegal tokens → −∞
    grammar.advance(token)
```

llama.cpp's **GBNF** grammars, **Outlines**, **XGrammar**, and **lm-format-enforcer** all implement this. The output is *syntactically guaranteed* to parse and to match the schema's structure: the "kernel" never receives garbage arguments. Per-token overhead is negligible (XGrammar reports near-zero, sometimes net speedups from a smaller effective vocabulary at each step), and it eliminates the #1 small-model failure with **no weight change**. This is the single best price-to-value "layer" in the entire stack.

**3. Execution + observation (the trap-and-return).** The runtime parses the now-guaranteed-valid call, *validates semantics* the grammar can't (e.g. the file path exists, the argument is in range), dispatches to the tool, and feeds the result back as an `Observation`. Semantic validation matters: a grammar guarantees *well-formed*, not *correct* — `divide(1, 0)` is well-formed nonsense. A typed wrapper that rejects out-of-domain arguments before execution closes that gap.

**Code as the universal syscall (PAL).** The most powerful single tool is a sandboxed code interpreter. In Program-Aided Language Models (Gao et al., PAL), the model writes a Python program *as its reasoning trace* and a real interpreter — not the model's forward pass — produces the answer. This is the canonical syscall: exact computation moves entirely out of the weights into a deterministic runtime. One generation plus one sandboxed run; the most favorable cost/quality ratio of any technique here for quantitative work (PAL roughly doubled GSM8K solve rates over chain-of-thought in the original paper because the bottleneck was *execution*, not *decomposition*). See [program-aided-and-solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) for the full treatment.

## Cost / quality & when to use

- **Latency / tokens.** One extra forward pass per call plus the tool round-trip. Near-zero added token cost if arguments are short. Grammar-constrained decoding adds negligible per-token overhead and *saves* tokens by preventing re-tries on malformed output.
- **Quality delta.** Large when the alternative is the model hallucinating a fact or a number — the failure goes from "confidently wrong" to "exactly right." The dominant **open question** for local models is the measured *malformed-call-rate delta*: an unconstrained 7B model emits invalid tool JSON at materially high rates on hard schemas; grammar constraint drives that to ~0 by construction. The residual error is then *semantic* (wrong tool, wrong arguments), which retrieval (§ below) and verification attack.
- **When it wins.** Any task needing fresh facts, exact computation, structured returns, or side effects. It is the backbone every other pattern builds on — there is essentially no regime where you'd *omit* the structured-call substrate if the task touches tools at all.
- **When it doesn't.** Pure logic-light generation (summarize this paragraph) needs no tool; forcing a call there only adds latency. And constrained decoding cannot *create* a capability the model lacks — if the model picks the wrong tool, a perfectly-formed call to the wrong syscall still fails. Constraint fixes *syntax*, not *judgment*.

## How it augments a FROZEN local LLM

The concrete extra layer is a **structured-call adapter** wrapped around the frozen model, sitting primarily at **L7 (routing/tool-dispatch)** but reaching down to **L1 (the decoding controller)** for the grammar enforcement. It **reads**: the user query, the tool registry (schemas). It **writes**: a validated tool call, then the tool's observation back into the L2 context. Adjacent-layer interactions: it *depends on* [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) at L1 for the syntactic guarantee; it *feeds* [agent-loops](agent-loops.md) at L7 (a loop is just repeated calls with state); it *hands quantitative work* to L4 verification via [program-aided-and-solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md); and the tool registry it reads can be too large to fit in context, which is why [agentic-rag-and-environments](agentic-rag-and-environments.md) retrieves the top-k relevant schemas instead of listing all. No base weights move; the entire capability gain is an outer wrapper plus a logits mask.

## Connections

- Sibling: [agent-loops](agent-loops.md) — a loop is repeated structured calls carrying state; [agentic-rag-and-environments](agentic-rag-and-environments.md) — retrieving tool schemas at scale; [guardrails-and-safety-filtering](guardrails-and-safety-filtering.md) — schema enforcement *as* a safety boundary, plus argument/PII validation before a call executes.
- Cross-group: [guided-and-constrained-decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md) (the L1 grammar machinery this reuses); [program-aided-and-solvers](../07_neurosymbolic_and_verification/program-aided-and-solvers.md) (code as the universal syscall); [self-verification](../07_neurosymbolic_and_verification/self-verification.md) (verify the call's result).
- §16 metaphor: tools-as-syscalls / constrained-decoding-as-ABI — see [operating-systems](../14_systems_software_lessons/operating-systems.md) (interrupts/syscalls ↔ tool calls) and [physics-and-games](../16_metaphors_and_analogies/physics-and-games.md).
- §15 prior-art: the Wizard/Cognos MCP tool surface — `Wizard_Erasmus/src/mcp/wizard_mcp_server.py` exposes dozens of typed tools the model calls as syscalls; see [wizard-erasmus](../15_prior_art_local_repos/wizard-erasmus.md).
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [type checking as verification](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
- [predictive processing free energy](../13_cognitive_science_framings/predictive-processing-free-energy.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## How to measure it

Central claim: **grammar-constrained decoding eliminates malformed tool calls at near-zero cost.** Measure on a fixed set of tool-use prompts (e.g. Berkeley Function-Calling Leaderboard, or a hand-built local-tool suite): (1) **malformed-call rate** (fraction of outputs that fail JSON-Schema validation) *with* vs *without* the grammar — the headline ablation; (2) **executable-call rate** and **end-task accuracy** (semantic correctness, which constraint does *not* fix); (3) **per-token latency overhead** of the masked decode vs free decode. Report the same on a 7B/8B quantized local model specifically — the population where the delta is largest. For PAL, the comparison is GSM8K solve rate, code-interpreter path vs chain-of-thought.

## Sources

- Gao et al., *PAL: Program-aided Language Models*, arXiv:2211.10435 — offloading the solve step to an interpreter beats in-weights computation.
- Schick et al., *Toolformer: Language Models Can Teach Themselves to Use Tools*, arXiv:2302.04761 — when/which-tool framing (transfer the *selection signal*, not the fine-tuning, to a frozen-model router).
- *Outlines: structured/grammar-constrained generation*, https://github.com/dottxt-ai/outlines.
- *llama.cpp GBNF grammars*, https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md.
- *XGrammar* (efficient grammar-constrained decoding) and *lm-format-enforcer* — token-level masking with near-zero overhead. **Caveat:** grammar guarantees *well-formed*, not *semantically correct*, calls — argument-domain validation must run on top.
- Berkeley Function-Calling Leaderboard (BFCL) — standard for measuring tool-call validity and accuracy across models.
