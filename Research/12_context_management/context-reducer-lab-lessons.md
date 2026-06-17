# context-reducer-lab Lessons: Keep / Compact / Digest / Artifact / Omit, OperationIntent, and Prompt Economics

## What it is

`context-reducer-lab` is a local Rust workspace (`C:\Users\Oleh\Documents\GitHub\context-reducer-lab`) whose whole purpose is to **test token-saving and context-narrowing ideas before promoting them into a production agent** (the sibling `open_ai/codex` checkout). It is not a paper — it is a *running prior-art reference implementation* of the context-management policy layer this corpus argues for, with measured promotion/rejection decisions. Its central thesis is stated in its README in one sentence: **"reduced output is only useful when it preserves the operation's intent."** That single rule is the load-bearing idea this doc extracts. Where [prompt-compression](prompt-compression.md) supplies the *mechanisms* for making a prompt smaller, the lab supplies the *governance*: a disciplined ladder of reduction dispositions, a per-operation intent classifier that decides whether a reduction is even *safe*, and an economics harness that forbids any reduction that lowers correctness. For a frozen local LLM this is exactly the missing "what to feed it" controller — the layer that turns ad-hoc prompt-trimming into a policy you can audit.

## How it works

### The reduction ladder (Keep → Compact → Digest → Artifact → Omit)

The lab's reducers each carry a **disposition** that determines how aggressively the original evidence may be replaced. In code these live in `src/prompt_reduce.rs` as two enums — the *outcome* of a reduction and the *replacement policy*:

```rust
// src/prompt_reduce.rs
pub enum ReductionAction { Preserved, Reduced, Omitted }   // what happened to the item
enum CandidateDisposition { ArtifactReplacement, OmitFromPrompt } // how a candidate may be swapped
```

The README's "Promotion State" section is the human-readable form of the same ladder, ranked by how much fidelity each rung sacrifices:

| Rung | Lab disposition / promotion tier | What it does | Example reducers (real names) |
|---|---|---|---|
| **Keep** | "Directly promoted" prompt modifier | Keep the item prompt-visible, exact; only *add* routing scaffolding | `graphify_scout_pack` (the **only** context-shaping prompt modifier currently promoted) |
| **Compact** | `*_compact` summaries | Lossy but human-shaped overview; raw still required for exact work | `rg_files_compact`, `directory_listing_compact`, `git_diffstat_compact`, `process_table_compact` |
| **Digest** | "Shadow-only or explicit-tool" | A routing *hint* run alongside (or instead of) the raw command, never the answer | `rg_file_set_digest`, `rg_count_digest`, `rg_json_digest`, `select_string_digest`, `file_outline`, `file_excerpt_digest`, `search_text` |
| **Artifact** | "Needs artifact support" (`ArtifactReplacement`) | Replace bulky evidence (logs/diffs/transcripts) with a durable **handle** you can re-open/search later | `gsd2_artifact_pack` / `artifact_handle_digest`, `run_check_digest`, `diff_hunk_summary`, `git_filtered_diff_digest`, `conversation_research_distillate` |
| **Omit** | `OmitFromPrompt` | Drop the item from the prompt entirely | self-review / stale-plan items in `prompt_reduce.rs` tests |

The discipline is the *ordering*: you Keep what the task needs verbatim, Compact for orientation, Digest as a routing signal, replace with an Artifact handle only when there is a durable read/search API behind it, and Omit only the genuinely dead weight. The README states the hard guardrail explicitly: **"For lossy reducers, require raw fallback or artifact reopen/search before any direct replacement."** A Digest never *answers* — it only decides which exact file to read next.

### OperationIntent — the safety gate that makes the ladder principled

The ladder would be reckless without knowing *what each operation is for*. `src/lib.rs` defines an `OperationIntent` classifier keyed on the operation name, with five fields that encode the intent and its replacement rules:

```rust
// src/lib.rs
pub struct OperationIntent {
    pub intent: &'static str,                 // e.g. "file_discovery", "diff_orientation"
    pub replacement_policy: &'static str,     // e.g. "shadow_only", "direct_only_when_original_is_summary"
    pub unsafe_to_replace_reason: &'static str,
    pub useful_when: &'static str,
    pub not_for: &'static str,
}
impl OperationIntent {
    pub fn direct_replacement_safe(self) -> bool {
        self.replacement_policy == "direct_only_when_original_is_summary"
    }
}
```

The classifier (`operation_intent(op)`) returns, for example, that `rg_count_digest` has `intent: "distribution_counting"`, `replacement_policy: "shadow_only"`, and is unsafe to replace because *"match text and line numbers are intentionally omitted"* — `useful_when` estimating where a pattern concentrates, `not_for` proving exact occurrences. Crucially, `direct_replacement_safe()` returns **true for almost nothing**: only when `replacement_policy == "direct_only_when_original_is_summary"` (e.g. `git_diffstat_compact`, which is safe *only* for an already-stat-shaped `git diff --stat` command). Everything else is shadow-or-explicit-tool. This is the operational form of the README's intent rule: a packet "should not hide raw evidence when the original task needs exact command output, exact source, or full logs."

### Prompt economics — never trade correctness for tokens

`src/prompt_economics.rs` is a deterministic-proxy harness that scores reduction/prompt variants and gates promotion on **correctness first**. The committed report `reports/prompt-economics-compare-2026-06-11.md` shows the gate set every candidate must pass:

- `no_correctness_drop` — the best candidate's correctness must beat baseline (in that run, **0.704 vs. 0.377** baseline).
- `simple_tasks_stay_simple` — zero candidates may add overhead to simple tasks (the `ActionSignal::KeepSimpleTasksSimple` rule in code).
- `long_task_efficiency` — at least one candidate keeps long-build efficiency ≥ 0.600.
- `zero_schema_regression`, `destructive_boundary_split` — no structured-output or destructive-action regressions.

The harness scores correctness, efficiency, safety, ergonomics, and tokens *jointly*; a variant that saves tokens but drops correctness is rejected outright. The README reinforces this as a working rule: *"Treat lab reports as evidence only after parser/scoring tests are green"* and *"Keep oracle variants out of runtime promotion decisions"* (the `required_path_overlay` reducer is an oracle upper bound using answer labels — useful for judging headroom, never for runtime).

## Cost / quality & when to use

The lab's *measured* verdicts are the most useful product. **What actually got promoted:** only `graphify_scout_pack` — a prompt-visible pack with exact candidate paths, freshness text, and an explicit instruction to *read the exact files before editing*. Everything lossier stayed shadow-only or was rejected: weak `git_status_compact` and `git_worktree_summary` reducers were **removed from active promotion because they did not improve enough over the raw commands**. This is the cost/quality lesson in one line: **most reductions don't clear the bar** once you require raw fallback and zero correctness drop — the win comes from a *small* number of well-targeted routing packs, not from compressing everything. The economics report's `action_route_selection` variant (score 0.757, correctness 0.704, 88 tokens) shows the regime where reduction pays: cheap routing prompts that improve *which action the agent picks*, not prompts that hide evidence. Use this layer whenever an agent does repeated search/read/git/process work over a repo; do **not** use it for tasks needing exact line evidence, JSON consumers, or copyable diagnostics — the `not_for` field names exactly those exclusions per operation.

## How it augments a FROZEN local LLM

This is the **L2 context-assembly policy controller** plus part of the **L7 routing** band: it does not change the frozen model, it changes *what enters the prompt and how*. Concretely, for a frozen local LLM the lab donates three pluggable layers: (1) an **OperationIntent table** the assembler consults before substituting any tool output, so a Digest is never silently passed off as exact evidence; (2) the **disposition ladder** as the assembler's decision policy (Keep/Compact/Digest/Artifact/Omit), with the invariant that lossy rungs must have a raw-fallback or artifact-reopen path; (3) a **prompt-economics gate** that A/B-tests any new reduction against a frozen task suite and refuses correctness regressions. The artifact rung is the bridge to long-horizon memory: bulky logs/diffs/transcripts become durable handles (`artifact_read`/`artifact_search`) the model pages back in on demand — the same page-in/evict pattern as the context MMU in [working-set-and-eviction](working-set-and-eviction.md). It composes *above* the mechanism layer: [prompt-compression](prompt-compression.md) decides *how* to shrink a chunk; this layer decides *whether that chunk may be shrunk at all* given its intent.

## Connections

- [prompt-compression](prompt-compression.md) — mechanisms (LLMLingua/Selective Context/ICAE) that this policy layer governs; the lab is the *when/whether*, compression is the *how*.
- [working-set-and-eviction](working-set-and-eviction.md) — the Artifact rung = page-out-to-handle; the disposition ladder is an eviction-tier policy in software terms.
- [context-reducer-lab](../15_prior_art_local_repos/context-reducer-lab.md) — **§15 prior-art** sibling doc: the repo's full capability inventory and gap analysis.
- [agent-loops](../10_tool_use_and_agents/agent-loops.md) and [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md) — the reducers wrap tool *outputs* in an agent loop; OperationIntent classifies tool calls.
- [model-routing](../11_routing_cascades_ensembles/model-routing.md) and [skill-and-adapter-routing](../11_routing_cascades_ensembles/skill-and-adapter-routing.md) — `KeepSimpleTasksSimple` and route-selection are the same difficulty-aware dispatch idea at the prompt level.
- [compilers](../14_systems_software_lessons/compilers.md) — **§16 metaphor**: the Artifact/distillate rung = compiling a hot reused prompt into a durable handle so it no longer pays runtime interpreter (context) cost; `conversation_research_distillate` is an AOT pass over a transcript.
- [ab-testing-and-ablations](../18_evaluation_and_measurement/ab-testing-and-ablations.md) and [regression-harness](../18_evaluation_and_measurement/regression-harness.md) — `prompt_economics.rs`'s gate set is a concrete golden-set regression harness ("no correctness drop").

## How to measure it

The lab itself names the metric: run a **paired comparison of (variant × task) over a frozen prompt/task manifest** and promote only on the gate set in `prompt_economics.rs` — primarily **`no_correctness_drop`** (best-candidate correctness must exceed baseline; 0.704 vs 0.377 in the committed run) joined with token count, so the deliverable is a *correctness-vs-tokens Pareto point*, not a token saving in isolation. The decisive ablation is **raw-fallback necessity**: for each Digest/Compact reducer, measure how often the agent had to fall back to the raw command to finish the task; a reducer whose fallback rate is high (like the removed `git_status_compact`) fails. The harness is explicitly a *canary shape*: its README directs replacing the simulated elapsed/token fields with **observed wall time, model turns, tool calls, and token accounting from real sessions** before changing any default — i.e. validate the deterministic proxy against live runs (the LLM-as-judge / live-accounting caveat in [regression-harness](../18_evaluation_and_measurement/regression-harness.md)).

## Sources

- Repo `context-reducer-lab` (`C:\Users\Oleh\Documents\GitHub\context-reducer-lab`), `README.md` — the "intent" rule, Promotion State ladder, working rules, Codex integration map.
- `src/prompt_reduce.rs` — `enum ReductionAction { Preserved, Reduced, Omitted }`, `enum CandidateDisposition { ArtifactReplacement, OmitFromPrompt }`, candidate thresholds, decision/report rendering.
- `src/lib.rs` — `struct OperationIntent { intent, replacement_policy, unsafe_to_replace_reason, useful_when, not_for }`, `direct_replacement_safe()`, `operation_intent(op)` classifier (file_discovery, distribution_counting, diff_orientation, …).
- `src/prompt_economics.rs` — `ActionSignal::KeepSimpleTasksSimple`, variant scoring, promotion gates.
- `reports/prompt-economics-compare-2026-06-11.md` — gate results (correctness 0.704 vs 0.377 baseline; `action_route_selection` 0.757). **Caveat:** the report states it is *deterministic proxy scoring over frozen prompts*, nominating variants for live-model execution — it does **not** promote runtime defaults by itself.
- `reports/context-reducer-suite-2026-05-08.md`, `reports/codex-context-pack-canary-results-2026-05-08.md` (named in README) — the canary evidence that justified promoting `graphify_scout_pack` and rejecting weak status/worktree reducers.
