# Compilers as a Pattern Library for the Reasoning Outer Loop

## What it is

A compiler is a machine that takes an unstructured, human-facing input (source text) and, through a
disciplined **pipeline of transformations**, turns it into something a fixed engine can execute
efficiently and correctly — without ever changing the engine. That description is, almost word for
word, the brief of this whole corpus applied to a frozen LLM: take a messy natural-language query,
**normalize it, check it, optimize it, and lower it onto the fixed inference engine**, then *cache the
compiled path so the next equivalent query is near-free*. The CPU (the silicon) is frozen; all the
intelligence lives in the **compiler around it**. So is our LLM: the weights are frozen; all the
added intelligence lives in the outer loop around them.

Compiler construction is uniquely valuable as a source of patterns because it is the one branch of
systems software that has spent sixty years answering exactly our question — *how do you get more
useful behavior out of a fixed substrate by transforming what you feed it and remembering what you
already figured out?* Wirth dates the foundations to Algol 60 (1960) and the first Fortran compiler
(c. 1956, "about 18 man years of effort", *Compiler Construction*, Ch. 1); the phases it crystallized
— **scan → parse → analyze/type-check → optimize → generate** (Crafting Interpreters, *A Map of the
Territory*) — are still "virtually unchanged" today. Six decades of refinement have produced a
battle-tested vocabulary: intermediate representations, SSA, optimization passes, register allocation,
type systems, JIT, profile-guided optimization. Each maps onto a concrete extra layer we can wrap
around a frozen model. This doc is the mapping; siblings [operating-systems.md](operating-systems.md)
and [linux-kernel.md](linux-kernel.md) cover the OS/kernel halves of the same systems-software lesson.

## How it works

A compiler is a **pipeline where each stage reorganizes the program so the next stage is simpler**
(Crafting Interpreters: "you can think of the compiler as a pipeline where each stage's job is to
organize the data representing the user's code in a way that makes the next stage simpler"). Climb
the front end up to a peak of maximal understanding, then descend the back end toward something the
machine runs. The analogous **reasoning compiler** for a frozen LLM runs the same arc.

**The mapping table** (the spine of this doc; same TABLE structure as the OS/kernel siblings):

| Compiler concept | Concrete LLM-augmentation mechanism | L0–L7 band |
|---|---|---|
| **Source text → tokens (scanning/lexing)** | Query normalization: strip boilerplate, canonicalize entities, detect language/intent | L2 (context assembly) |
| **Parse → AST / syntax tree** | Decompose the request into a typed plan tree (sub-goals, dependencies) — Least-to-Most, Plan-and-Solve | L3 (reasoning) |
| **Binding / resolution / symbol table** | Bind each referenced entity to retrieved facts/memory before reasoning (resolve names → definitions) | L2↔L6 |
| **Intermediate representation (IR)** | A normalized **"thought-IR"**: a structured, model-agnostic plan/trace (steps, claims, evidence handles) decoupled from any one prompt phrasing | L3 |
| **Static Single Assignment (SSA)** | Each derived fact assigned **once** to an immutable slot with explicit provenance → enables dedup, dead-claim elimination, and clean verification | L3↔L4 |
| **Optimization passes** (constant folding, CSE, dead-code elimination, strength reduction) | **Reasoning pruning**: fold known sub-answers, dedup repeated sub-questions, drop unused branches, replace an expensive tool call with a cheaper equivalent | L3 |
| **Type system / type checking** | A "grammar/type system for reasoning" — structural + symbolic verification that each step is well-formed before it is trusted | L4 (verification) |
| **Register allocation** | **Context-slot budgeting**: a fixed, scarce set of context "registers"; decide what to keep resident vs. spill to retrieval | L2 |
| **Code generation** | Render the verified thought-IR into the final prompt(s)/answer for the frozen model | L1↔L2 |
| **JIT + profile-guided optimization (PGO)** | **Memoized / compiled reasoning paths**: after a task type is solved repeatedly, cache the procedure and route to it instead of re-reasoning | L6↔L7 |
| **Front end / back end split (m×n → m+n)** | Decouple *task understanding* from *model/backend*: one front end feeds many frozen models/quant levels; swap the engine without rewriting the loop | L0↔L7 |
| **Single-pass vs. multi-pass** | Fast cheap path (interleaved, one shot) vs. deliberate path (build the IR, run passes) — the System-1/System-2 decision | L7 (routing) |

**Front end — normalize and structure.** Scanning discards the insignificant (whitespace, comments)
and yields "a clean sequence of meaningful tokens." Our analogue strips the per-query noise — chat
boilerplate, redundant restatement — and canonicalizes references. Parsing then "builds a tree
structure that mirrors the nested nature of the grammar"; for reasoning, the tree is the **plan**: a
decomposition into sub-goals with dependency edges, exactly the structure that
[decomposition-and-prompt-as-program.md](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
(Least-to-Most, +40–70% on compositional tasks) produces. Crucially, the parser also *reports syntax
errors* — it refuses malformed input early, the cheapest possible failure (Crenshaw's compilers
"RECOGNIZE errors, and will not CRASH, but they will simply stop on the first error").

**The thought-IR (the central donation).** The most powerful compiler idea is the IR: "transform the
tree into an entirely new data structure that more directly expresses the semantics of the code."
The IR "isn't tightly tied to either the source or destination forms… it acts as an interface."
Established IR styles — "control flow graph, static single-assignment, continuation-passing style,
three-address code" — are all candidate structures for a **normalized reasoning trace**. The single
most useful borrowing is **SSA**: assign every derived intermediate result *exactly once* to an
immutable, named slot. In a reasoning loop this means every claim the model produces gets a unique
handle and an explicit list of which prior handles it depends on. That immutability + explicit
def-use graph is precisely what makes the downstream passes tractable: you can **dead-claim eliminate**
(drop any derived fact no later step uses), **common-subexpression eliminate** (compute "convert km→mi"
once and reuse the handle), and **verify locally** (check each assignment against its named inputs,
the basis of [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md)'s
Chain-of-Verification).

**Optimization passes → reasoning pruning.** Crafting Interpreters' worked example is constant folding:
`3.14159 * (0.75/2) * (0.75/2)` is evaluated at compile time and the code replaced with `0.4417860938`.
The reasoning analogue: any sub-question whose answer is already in memory or is a pure computation is
*folded* before the expensive model ever runs on it — and pure arithmetic is handed to an interpreter
rather than the LLM (PAL/Program-Aided LMs;
[program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)).
Ghuloum's incremental compiler names the other cheap-but-high-payoff passes — "copy propagation of
constants and immutable variables… constant-folding and strength-reduction… [which] allow us to write
simpler code without fear of inefficiencies" (*An Incremental Approach to Compiler Construction*,
§4.2). Strength reduction — replace an expensive operation with a cheaper equivalent — is the
controller swapping a 70B call for a 7B call or a cached lookup when the sub-task is easy. Dead-code
elimination is dropping reasoning branches that never feed the answer. These passes run over the
**thought-IR**, not the prose, which is what makes them safe and cheap.

**Register allocation → context budgeting.** A CPU has a tiny fixed bank of registers; the compiler's
hardest classic problem is deciding which values live in registers and which **spill** to memory
(Chaitin's graph-coloring formulation, SIGPLAN '82; Wirth, Ch. 16.4). An LLM has a fixed, scarce
context window — the exact same constraint. **Which facts stay resident in the prompt, and which spill
to retrieval and are paged back on demand?** This is the register-allocation/paging problem for
context, developed in full in
[working-set-and-eviction.md](../12_context_management/working-set-and-eviction.md): context slots are
registers, retrieval is the spill store, and a good allocator (keep the hot working set, evict the
cold) is what keeps a frozen model from drowning in its own context ("lost-in-the-middle").

**JIT + PGO → compiled reasoning paths (the highest-leverage borrowing).** The most sophisticated JITs
"insert profiling hooks into the generated code to see which regions are most performance critical…
then, over time, they will automatically recompile those **hot spots** with more advanced
optimizations" (Crafting Interpreters, §2.2.4; this is literally why the HotSpot JVM is named that).
Map this onto reasoning: **profile which task *types* recur, and after a procedure has solved one
3+ times, "compile" it** — cache the winning step sequence — and on the next instance **route straight
to the cached path** instead of re-deriving it. This is the compiler-flavored statement of the
**ACT-R procedural-compilation / System-1-vs-System-2** result the synthesis flags as a 10–100×
saving ([consolidation-and-decay.md](../05_memory_and_continual/consolidation-and-decay.md),
[cognitive-architectures.md](../13_cognitive_science_framings/cognitive-architectures.md)). The
profile-*guided* part matters: you don't optimize blindly, you optimize where the traffic is, just as
PGO recompiles the actually-hot loops.

**Front-end/back-end decoupling.** Wirth's central architectural lesson is the m×n → m+n collapse: to
implement *m* languages on *n* machines you'd naively write m×n compilers, but "m front ends and n
back ends suffice" because a shared IR interfaces them (Ch. 1, Fig. 1.2). For us: keep the *task
front end* (normalize → plan → verify the thought-IR) **independent of the frozen model behind it**, so
the same outer loop drives a 7B or a 70B, a Q4 or a Q8 quant, or a cloud escalation
([model-routing.md](../11_routing_cascades_ensembles/model-routing.md)) — swap the engine, reuse the
compiler. This is what makes the augmentation stack portable across the
[quantization-and-formats.md](../06_decoding_and_speed/quantization-and-formats.md) menu.

## Cost / quality & when to use

These are *organizing* patterns, so the cost/quality is the cost/quality of the mechanisms they map
onto — but the compiler framing earns its keep by telling you **which pass is cheap and which is
expensive, and in what order to run them** (compilers always run cheap analyses before expensive ones,
and prune before they generate).

- **Building a thought-IR + running pruning passes** is mostly orchestration overhead (a few hundred
  tokens of structure) and *saves* tokens downstream: dead-claim/CSE elimination removes redundant
  model calls. Net effect on a well-structured multi-step task is **fewer, cleaner LLM invocations**.
  Decomposition itself (the parse step) buys +40–70% on compositional problems (Least-to-Most, Zhou et
  al. 2022) at the cost of more calls — so gate it behind difficulty routing.
- **Compiled reasoning paths (JIT/PGO)** are the standout ROI: after the one-time cost of solving and
  caching a procedure, repeat instances are **10–100× cheaper** (System-1 cache hit vs. System-2
  re-reasoning; ACT-R production compilation). This only pays when task *types* recur — high-volume,
  low-variety workloads. For one-off queries there is nothing to amortize, and the cache is pure
  overhead (the same way a JIT loses to an interpreter on code that runs once).
- **Register-allocation/context-budgeting** wins exactly when context pressure is real (long docs,
  many retrieved chunks); see the LLMLingua-class numbers in
  [prompt-compression.md](../12_context_management/prompt-compression.md) (up to ~20× compression at
  near-parity on some tasks). On a short prompt there is no spilling to do.

**When it does *not* win — the honest caveats.** Three are sharp:

1. **The "produce → compile too eagerly" trap.** Crenshaw's repeated warning — *"FIRST make it run,
   THEN make it run fast"* (Kernighan, quoted *Let's Build a Compiler!*, Part I) — is a caution against
   building the heavy multi-pass machinery before the simple loop works. Most successful languages
   "have surprisingly few compile-time optimizations… Lua and CPython generate relatively unoptimized
   code" (Crafting Interpreters). The reasoning analogue: a Zero-shot-CoT one-liner often beats an
   elaborate compiled plan, and over-engineering the IR/passes can cost more than it saves. Build the
   single-pass path first; add passes only where a measured hot spot justifies them.
2. **The frozen LLM is not a deterministic CPU.** A real compiler can fold constants because `x*y` is
   *guaranteed* to give the same value; an LLM "pass" that rewrites a reasoning step is a *stochastic*
   transformation that may silently change meaning. This is the boundary where the compiler analogy is
   weakest (see Honest limits below) and where **external** verification, not a self-pass, must close
   the loop — the Huang et al. (2310.01798) result that *unaided* self-correction can **worsen**
   reasoning is the precise statement of why an LLM cannot be trusted to be its own optimizer.
3. **Cache staleness / invalidation.** A compiled reasoning path baked from yesterday's facts is a
   stale cache; if the underlying memory changed, the JIT-routed answer is wrong. PGO assumes the
   profile still reflects reality; ours must invalidate compiled procedures when their evidence
   changes — the cross-request analogue of cache invalidation discussed in
   [semantic-and-response-caching.md](../04_retrieval_augmentation/semantic-and-response-caching.md).

## How it augments a FROZEN local LLM

The concrete extra layer is a **reasoning compiler that sits in front of the frozen inference engine**
and never touches its weights. It **reads** the raw user query plus retrieval/memory; it **writes** a
normalized thought-IR, a verified plan, the final rendered prompt(s), and — on success — a *compiled
procedure entry* in memory. Band placement: it spans **L2 (context assembly)** for the
scan/normalize/register-allocate stages, **L3 (reasoning)** for the parse-into-plan and the
optimization passes over the thought-IR, hands off to **L4 (verification)** for the type-check stage,
and writes back to **L6 (memory)** / **L7 (routing)** for the JIT/PGO compiled-path cache. It is the
structural glue that makes the other layers a *pipeline* rather than a pile.

Adjacent-layer interactions are direct: the parse step *is* the decomposition layer (L3, §01); the
type-check step *is* the verification layer (L4, §07); the register-allocation step *is* the
context-management layer (L2, §12); the JIT/PGO step *is* memory + routing (L6/L7, §05/§11). The
compiler view's unique contribution is **ordering and economy** — run the cheap analyses and prunes
*before* the expensive generation, build an immutable IR so verification is local, and amortize via a
profile-guided cache — which is exactly the discipline the control loop in
[composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md)
commits to.

Ghuloum's *incremental* methodology is itself a borrowing for *how to build* this layer: grow it in
"many small incremental steps" where "every step yields a fully working compiler for a progressively
expanding subset," each guarded by tests written first (§2.6). Build the augmentation stack the same
way — a working thin loop at every step, regression-gated (see
[regression-harness.md](../18_evaluation_and_measurement/regression-harness.md)) — rather than a big
multi-pass design you can't validate until the end.

## Connections

- Siblings in this group: [operating-systems.md](operating-systems.md) (paging/scheduler/syscalls —
  the canonical OS-paging↔RAG metaphor is defined there; register allocation and paging are two faces
  of the same scarce-resource problem) and [linux-kernel.md](linux-kernel.md) (eBPF↔verified skills,
  LKMs↔hot-plug skills).
- Verification: [type-checking-as-verification.md](../07_neurosymbolic_and_verification/type-checking-as-verification.md)
  (the "type system for reasoning" — the compiler's type-check phase, expanded) and
  [self-verification.md](../07_neurosymbolic_and_verification/self-verification.md) (CoVe / PRMs as the
  local def-use check on each SSA assignment).
- Context: [working-set-and-eviction.md](../12_context_management/working-set-and-eviction.md)
  (register allocation ↔ context-slot budgeting, spilling to retrieval) and
  [prompt-compression.md](../12_context_management/prompt-compression.md).
- Reasoning: [decomposition-and-prompt-as-program.md](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
  (parse → plan tree) and [program-aided-and-solvers.md](../07_neurosymbolic_and_verification/program-aided-and-solvers.md)
  (offload pure computation, like a compiler folding constants to an interpreter).
- Memory/routing (the JIT/PGO cash-out): [consolidation-and-decay.md](../05_memory_and_continual/consolidation-and-decay.md),
  [continual-learning-without-retrain.md](../05_memory_and_continual/continual-learning-without-retrain.md),
  [cognitive-architectures.md](../13_cognitive_science_framings/cognitive-architectures.md) (ACT-R
  production compilation), [model-routing.md](../11_routing_cascades_ensembles/model-routing.md) and
  [cascades-and-frugality.md](../11_routing_cascades_ensembles/cascades-and-frugality.md).
- The JIT/PGO "compile the hot path" idea taken into the **weights** (AOT binary, not external cache):
  [workflow-distillation-into-weights.md](../02_parameter_efficient_overlays/workflow-distillation-into-weights.md)
  — compiling a hot agentic workflow into a small model by full fine-tuning (boundary case: it retrains;
  inference scaffold = interpreter, compiled model = AOT-compiled binary).
- Self-correction boundary: [self-improvement-loops.md](../01_inference_time_reasoning/self-improvement-loops.md)
  (why an LLM cannot be its own optimizer — the Huang caveat).
- §16 metaphor: [physics-and-games.md](../16_metaphors_and_analogies/physics-and-games.md) (Feynman
  path-integral ↔ summing over reasoning paths; a compiled hot path is the dominant trajectory) and
  [inspiration-bank.md](../16_metaphors_and_analogies/inspiration-bank.md) (compiler-pipeline entry).
- §15 prior-art that realizes the JIT/PGO-of-reasoning idea:
  [wizard-erasmus.md](../15_prior_art_local_repos/wizard-erasmus.md) and
  [cognos.md](../15_prior_art_local_repos/cognos.md) (compiled-procedure / `record_procedure` +
  System-1/2 routing already implemented).
- Synthesis: [proposed-architecture.md](../17_synthesis_architecture/proposed-architecture.md),
  [composition-and-control-loop.md](../17_synthesis_architecture/composition-and-control-loop.md),
  [cheap-wins-first.md](../17_synthesis_architecture/cheap-wins-first.md) ("make it run, then make it
  run fast").
- [chain tree graph of thought](../01_inference_time_reasoning/chain-tree-graph-of-thought.md)
- [task and function vectors](../03_activation_representation_engineering/task-and-function-vectors.md)
- [speculative and parallel decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md)
- [guided and constrained decoding](../06_decoding_and_speed/guided-and-constrained-decoding.md)
- [context reducer lab lessons](../12_context_management/context-reducer-lab-lessons.md)
## How to measure it

The central claim is: *imposing a compiler-style pipeline (normalize → IR → prune → verify → render),
plus a profile-guided compiled-path cache, raises quality-per-token versus running the frozen model
end-to-end on the raw query.* Prove it with three ablations on a fixed query set (methodology per
[ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md)):

1. **Pipeline vs. raw, quality at equal budget.** On GSM8K / BBH / a multi-hop QA set, compare
   raw-prompt baseline against the full pipeline (decompose → thought-IR → pruning passes → verify →
   render). Report accuracy *and* tokens/$ per solved item; the win condition is **higher accuracy at
   equal-or-lower token cost** (the pruning passes should remove redundant calls). Pair-test with fixed
   seeds; report seed variance — "gains aren't additive," so measure the stack, not the parts in
   isolation.
2. **Compiled-path (JIT/PGO) cache hit-rate and speedup.** On a workload with recurring task *types*,
   measure cache hit-rate after warm-up and the **latency/token ratio of cache-hit vs. cold
   re-reasoning**; the synthesis target to validate is the 10–100× per-hit saving. Critically, also
   measure **accuracy on cache hits vs. cold** to confirm the compiled path didn't degrade quality
   (the staleness risk).
3. **Register-allocation/context-budgeting ablation.** On long-context tasks (LongBench /
   needle-in-haystack), compare naive "stuff everything" against the budgeted keep-hot/spill-cold
   allocator; metric is accuracy vs. context tokens used — a Pareto improvement is the claim
   ([cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md)).

A null/negative result is informative: if the pipeline costs more tokens for no accuracy gain on a
given workload, that workload is in the "single-pass beats multi-pass" regime — report it (per the
brief's honesty bar), and fall back to the cheap path.

## Sources

- Niklaus Wirth, *Compiler Construction* (Addison-Wesley 1996; revised 2017 ETH edition), on disk at
  `Books/compilers/wirth_compiler_construction_1.txt` and `..._2.txt`. Drawn on: the five-phase
  pipeline and type-checking as the 4th duty (Ch. 1); multipass (up to "70 [passes]… for PL/I") vs.
  single-pass with "increases in speed by factors of several thousands" (Ch. 1); the **front-end/
  back-end m×n→m+n** decoupling (Ch. 1, Fig. 1.2); Fortran "about 18 man years" / Algol 60 1960
  foundations (Ch. 1); recursive-descent, lookahead-1, LL/LR (Ch. 4); attributed grammars / type rules
  (Ch. 5); **register allocation and the optimization/front-back chapter** (Ch. 16); activation
  records and the stack discipline (Ch. 12). Caveat carried in-text: Wirth's worked compiler
  *renounces* sophisticated optimization (Preface) — the analogy borrows the *structure*, not a claim
  that heavy passes always pay.
- Robert Nystrom, *Crafting Interpreters*, "A Map of the Territory",
  `Books/compilers/crafting_interpreters_map.txt`. Drawn on: pipeline-as-successive-representations;
  scanning/parsing/binding/resolution/type-checking; **IR styles (CFG, SSA, CPS, three-address code)**
  and the m×n→m+n IR argument (GIMPLE/RTL); **constant folding** worked example and the optimization
  keyword list (constant propagation, CSE, dead-code elimination, strength reduction); single-pass vs.
  tree-walk vs. transpile; **JIT + profiling hot-spots** (HotSpot). Caveat carried in-text: "many
  successful languages have surprisingly few compile-time optimizations (Lua, CPython)."
- Jack Crenshaw, *Let's Build a Compiler!* (1988), `Books/compilers/crenshaw_01_intro.txt`,
  `..._02_expr.txt`, `..._05_control.txt`. Drawn on: the "cradle" minimal scaffold; single-character
  tokens for early design ("if I can get a parser to recognize I-T-L, I can get it to do IF-THEN-ELSE");
  recognize-errors-and-stop; and the **"FIRST make it run, THEN make it run fast"** discipline
  (Kernighan, quoted Part I) — the build-the-simple-loop-first caveat.
- Abdulaziz Ghuloum, *An Incremental Approach to Compiler Construction* (Scheme Workshop 2006),
  `Books/compilers/ghuloum_incremental.txt`. Drawn on: the **incremental, test-first methodology**
  ("every step yields a fully working compiler for a progressively expanding subset", §2.5–2.6);
  free-variable / closure analysis as a resolution pass (§3.9); and the **"easy high-payoff" passes** —
  copy propagation, constant folding, strength reduction, open-coding (§4.2). Also the framing that
  compilers are wrongly "perceived to be magical artifacts… wizard-talk" — i.e., the pattern library is
  more accessible than it looks. Register-allocation references therein: Chaitin, "Register allocation
  & spilling via graph coloring," SIGPLAN '82.
- Cross-corpus claims (cited where they appear above, with their caveats): Huang et al., *Large Language
  Models Cannot Self-Correct Reasoning Yet*, arXiv:2310.01798 (unaided self-correction can worsen
  reasoning — bounds the "passes as self-optimizer" idea); Zhou et al., *Least-to-Most Prompting*,
  arXiv:2205.10625 (decomposition / parse-to-plan, +40–70% compositional); Gao et al., *PAL:
  Program-Aided Language Models*, arXiv:2211.10435 (offload pure computation, like folding constants to
  an interpreter); ACT-R production compilation (Anderson) as the cognitive basis for the JIT/PGO
  compiled-reasoning-path 10–100× claim — see [cognitive-architectures.md](../13_cognitive_science_framings/cognitive-architectures.md).
  The repo realizations (`record_procedure`, System-1/2 routing) are documented in §15.
