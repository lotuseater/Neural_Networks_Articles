# context-reducer-lab — An Empirical Bench for Context Economy and Prompt Reduction

## 1. What it is

**context-reducer-lab** (`C:/Users/Oleh/Documents/GitHub/context-reducer-lab`) is a fast Rust workspace for *measuring* token-saving and context-narrowing ideas before promoting them into a production agent (the sibling `open_ai/codex` checkout). It is the L2 (context-assembly) and L7 (routing/budget) bands of the synthesis spine, treated as an engineering discipline rather than a vibe: every candidate reducer is scored, compared, and either promoted, kept shadow-only, gated behind an artifact API, or discarded. For a frozen local LLM — where the only knobs are *what you feed it* and *how many times you run it* — this repo is the proof that context shaping is a first-class, falsifiable lever, and that its central risk (lossy reduction that drops the evidence the task actually needed) can be controlled by an explicit **operation-intent policy**.

Its governing rule (README): *"reduced output is only useful when it preserves the operation's intent ... it should not hide raw evidence when the original task needs exact command output, exact source, or full logs."* That single sentence is the §12 thesis, and the lab encodes it as code.

## 2. Capability inventory

| Capability | Exact file path (+ key symbol) | Research idea / group it realizes |
|---|---|---|
| **Operation-intent policy** — `OperationIntent{intent, replacement_policy, unsafe_to_replace_reason, useful_when, not_for}` + `operation_intent(op)` table; `direct_replacement_safe()` only when `replacement_policy == "direct_only_when_original_is_summary"` | `src/lib.rs:238-410` | §12 context-management; the §4 "admit/assemble" guardrail |
| **Prompt-packet reduction** — `reduce_prompt_packet`, `ReductionAction{Kept, Compacted, Digested, Omitted}`, `CandidateDisposition{ArtifactReplacement, OmitFromPrompt}`, per-item `ReductionDecision` + `PromptReduceReport` | `src/prompt_reduce.rs:204-548` | §12 prompt-compression (Keep/Compact/Digest/Artifact/Omit) |
| **Per-turn audit of real sessions** — `prompt_turn_audit_from_sessions`, `markdown_turn_audit_report` (Session/Turn/Item/Source/Reason/Action/Safety/Saved/Evidence/Artifact) | `src/prompt_reduce.rs:666-855` | §18 ab-testing-and-ablations; §12 economics |
| **Context-pack parser/renderer** — `context_pack.rs`: `graphify_scout_pack`, `gsd2_artifact_pack`, symbol packs; replay scorer | `src/context_pack.rs:1-1175` | §04 retrieval (scout pack); §12 context-management |
| **Prototype-first / canary policy** — `PrototypeFirstDecision{prototype_first_policy, scope, actions, reasons}` decides whether to prototype/canary before full work | `src/prototype_first.rs:1-349` | §18 measurement; §17 "canary before committing" discipline |
| **Workflow batching** — `workflow_batch.rs`: `StepRecord`/`WorkflowSummary` (id/status/elapsed/rc/`stdout_digest`/preview), multi-step state-machine runner with iteration support | `src/workflow_batch.rs:1-2353` | §10 agent-loops (batched tool exec); §12 economy |
| **Prompt-economics metrics** — `VariantFamily{BatchProgramming, ActionOptimization, Combined}`, `MetricSource::DeterministicProxy`, fixed live-manifest task set (`simple_direct_answer`, `one_off_search`, `long_build_wait`, `failing_test_repair`, …) | `src/prompt_economics.rs:1-1769` | §18 cost-quality-and-latency-eval; §12 economics |
| **Reducer suite harnesses** — `run_suite`, `op_compare`, `strategy_compare`, `serena_compare`, `context_pack_compare`, `search_text_lab`, `scout_lab`, `file_outline_lab`, `shadow_digest_lab` | `src/bin/*.rs` | §18 reproducible benchmarking; §12 strategy selection |
| **Token estimation** — `estimate_serialized_text_tokens`, `approx_tokens`, `truncate` | `src/prompt_reduce.rs:50`, `src/lib.rs` | §18 token accounting; §12 budget |
| **Deterministic case fixtures** — `cases/default_cases.json`, `prompt_reduce_fixtures.json`, `prototype_first_cases.json`, `workflow_batch_*` | `cases/*.json` | §18 golden-set / regression harness |
| **Committed evidence reports** — `reports/*.md/.json` (suite, op-compare, context-pack canary, serena benchmark, batch-programming r3) | `reports/*` | §18 evaluation; §00 ROI cheat-sheet methodology |

## 3. What it PROVES

- **Context reduction must be intent-typed, not blanket.** The `operation_intent` table assigns every reducer a `replacement_policy` from a safety ladder — `shadow_only` (compute it, log it, but never replace the raw output), `explicit_tool_or_shadow_only`, and `direct_only_when_original_is_summary` (the *only* tier safe to substitute directly). E.g. `rg_count_digest` is `shadow_only` because "match text and line numbers are intentionally omitted"; `git_diffstat_compact` is direct-safe only for stat-shaped diffs. This operationalizes the §12 rule that lossy reducers need a raw fallback — and it's why only **one** strategy (`graphify_scout_pack`) was promoted to direct prompt-visibility, with the rest held shadow-only or behind an artifact API.
- **Reduction decisions are auditable per item.** `reduce_prompt_packet` emits a `ReductionDecision` per packet item recording the `ReductionAction` (Kept/Compacted/Digested/Omitted), bytes saved, a safety flag, and whether an artifact handle backs it. `prompt_turn_audit_from_sessions` replays *real* sanitized Codex sessions and tabulates exactly what would have been dropped — the §18 "paired A/B over a fixed query set" discipline applied to context, not accuracy.
- **A scout context-pack is a cheap, high-value retrieval primitive.** `graphify_scout_pack` ranks candidate repo paths against prompt terms and emits exact paths + freshness + "read these before editing." The canary report (`reports/codex-context-pack-canary-results-2026-05-08.md`) is what justified promoting it — i.e. the gain was *measured*, not assumed. This is §04 retrieval narrowed to "the right files," and it is the same `<context_pack>` primitive Cognos later borrowed (see the cross-pollination doc).
- **Prototype/canary-before-commit is encodable as a policy.** `prototype_first.rs` turns "should I prototype first?" into a decision with scope + actions + reasons over prompt signals — the §17 "prototype or canary first" altitude rule, made deterministic and testable.
- **Prompt economics can be compared on a fixed, deterministic proxy before spending live tokens.** `prompt_economics.rs` pins a 6-task live manifest and a `DeterministicProxy` metric source so batch-programming vs action-optimization vs combined prompt variants are ranked formula-first; live runs only replace the simulated elapsed/token fields. This is the §18 methodology for "don't pay for a benchmark you can pre-screen."

## 4. Gap vs this research

- **It measures context economy, not model intelligence.** The lab's metrics are tokens, elapsed-proxy, and "evidence preserved" — not task accuracy on GSM8K/BBH. It proves you can *cut context safely*; it does not by itself prove the cut *raises* answer quality (the §18 caution that gains aren't additive applies — a reducer that saves tokens at equal quality is the win, and the lab is honest that quality is "saturated" in these comparisons).
- **Deterministic proxies, not live model runs (mostly).** By design, `batch_programming_metrics` and `prompt_economics` use formula-driven simulated costs; the README repeatedly flags these as canary *shapes* for paired live runs, not live benchmarks. The live-manifest exists but the bulk of committed evidence is proxy.
- **Single-agent, search/read/git focus.** The reducers target shell/grep/git/process/read outputs and repo orientation. It does not cover §05 long-term memory, §08 belief, or §07 verification — it is deliberately the L2/L7 slice, complementary to (not overlapping) [cognos.md](cognos.md) and [wizard-erasmus.md](wizard-erasmus.md).
- **No semantic compression of free text.** The reductions are structural (digest/compact/omit/artifact-handle over tool outputs), not learned token-dropping like LLMLingua ([../12_context_management/prompt-compression.md](../12_context_management/prompt-compression.md)); for prose it relies on truncation + artifact handles rather than a trained compressor.

## 5. Lessons to port

1. **Give every context reducer an explicit replacement policy.** Adopt the `OperationIntent` schema (intent / replacement_policy / unsafe_to_replace_reason / useful_when / not_for) so the §12 layer never silently substitutes a summary where the task needed raw evidence. The three-tier ladder (shadow-only → explicit-tool → direct-when-already-summary) is the reusable safety contract.
2. **Default lossy reducers to shadow-only; require a raw fallback or artifact handle to promote.** This is the discipline that kept all but one candidate out of direct promotion — the right bias for a frozen-model context pipeline where a dropped log is silent and expensive.
3. **Audit reductions on replayed real sessions, with bytes-saved + a safety flag per item.** `prompt_turn_audit` is the template for proving a context change can't regress evidence before it ships (§18 regression-harness).
4. **Promote a scout context-pack first.** Exact candidate paths + freshness + "read these before editing" is the cheapest retrieval win and composes with everything downstream (§04). Pre-screen its value with a canary report.
5. **Pre-screen prompt-economy variants on a deterministic proxy.** Pin a small fixed task manifest and a proxy metric so you rank variants formula-first and spend live tokens only on the finalists (§18 cost-quality-and-latency-eval).

## Connections

- **Sibling prior-art:** [cognos.md](cognos.md), [wizard-erasmus.md](wizard-erasmus.md), [what-is-already-built-vs-missing.md](what-is-already-built-vs-missing.md).
- **Realizes / informs technique docs:** [../12_context_management/context-reducer-lab-lessons.md](../12_context_management/context-reducer-lab-lessons.md) (its dedicated technique doc — Keep/Compact/Digest/Artifact/Omit + OperationIntent), [../12_context_management/prompt-compression.md](../12_context_management/prompt-compression.md), [../12_context_management/working-set-and-eviction.md](../12_context_management/working-set-and-eviction.md), [../04_retrieval_augmentation/rag-foundations.md](../04_retrieval_augmentation/rag-foundations.md), [../18_evaluation_and_measurement/cost-quality-and-latency-eval.md](../18_evaluation_and_measurement/cost-quality-and-latency-eval.md), [../18_evaluation_and_measurement/ab-testing-and-ablations.md](../18_evaluation_and_measurement/ab-testing-and-ablations.md), [../18_evaluation_and_measurement/regression-harness.md](../18_evaluation_and_measurement/regression-harness.md), [../10_tool_use_and_agents/agent-loops.md](../10_tool_use_and_agents/agent-loops.md).
- **§16 metaphor:** [../16_metaphors_and_analogies/time-and-mind.md](../16_metaphors_and_analogies/time-and-mind.md) — context budgeting as bounded rationality (Camus/Sisyphus: do the most with a finite window, omit gracefully).
- [quantization and formats](../06_decoding_and_speed/quantization-and-formats.md)
- [serving and throughput](../06_decoding_and_speed/serving-and-throughput.md)
- [speculative and parallel decoding](../06_decoding_and_speed/speculative-and-parallel-decoding.md)
- [kv cache and prompt cache](../06_decoding_and_speed/kv-cache-and-prompt-cache.md)
- [position interpolation and yarn](../06b_long_context_without_retraining/position-interpolation-and-yarn.md)
- [training free extension](../06b_long_context_without_retraining/training-free-extension.md)
- [long context retrieval and recall](../06b_long_context_without_retraining/long-context-retrieval-and-recall.md)
## Sources

- Repo: `C:/Users/Oleh/Documents/GitHub/context-reducer-lab` (Rust workspace; `README.md` states the operation-intent rule and promotion state). All paths/symbols verified on disk.
- `src/lib.rs:238-410` — `OperationIntent` struct + `operation_intent()` policy table + `direct_replacement_safe()`.
- `src/prompt_reduce.rs` — `reduce_prompt_packet` (L252), `ReductionAction` (L204), `CandidateDisposition` (L224), `prompt_turn_audit_from_sessions` (L666), `markdown_turn_audit_report` (L798), `estimate_serialized_text_tokens` (L50).
- `src/context_pack.rs` — context-pack parser/renderer/replay scorer (`graphify_scout_pack`, `gsd2_artifact_pack`).
- `src/prototype_first.rs` — `PrototypeFirstDecision`; `src/workflow_batch.rs` — `StepRecord`/`WorkflowSummary`; `src/prompt_economics.rs` — `VariantFamily`, `MetricSource::DeterministicProxy`, live-manifest task ids.
- `cases/default_cases.json`, `cases/prompt_reduce_fixtures.json`, `cases/prototype_first_cases.json`; `reports/codex-context-pack-canary-results-2026-05-08.md` (the canary that justified promoting `graphify_scout_pack`), `reports/batch-programming-metrics-r3-2026-06-16.md`.
- README "Promotion State" + "Codex Integration Map" — records which reducers were promoted into `codex-rs/context-pack`, `context-ops-impl`, `replacement-shadow`, `repo-context-scout`, `first-moves`. **Caveat:** the committed batch-programming/prompt-economics numbers are *deterministic proxies*, explicitly flagged in the README as canary shapes for paired live runs, not live model benchmarks; treat them as relative pre-screens, and note quality is saturated in these comparisons (the lab buys efficiency at equal quality, not higher quality).
