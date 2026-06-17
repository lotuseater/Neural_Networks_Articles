# WAVE STATE — resume handoff (research corpus build)

_Last updated: 2026-06-17, during Wave 3 authoring run._

## Where we are

- **Wave 0 — DONE.** Tree scaffolded; `DOC_MANIFEST.json` (87 docs/21 groups), `AUTHORING_BRIEF.md`,
  12 `_inbox/*.json` slices, `README.md` skeleton all written. 22 free books fetched to
  `Books/{operating_systems,linux_kernel,compilers}/*.txt` (`Books/_fetch_report.txt`, ok=22).
  Memories banked (`feedback-max-effort-not-high`, `project-llm-augmentation-research`, `MEMORY.md`).
- **Wave 1+2 — DONE.** Workflow **woipuabb7 / wf_fb860769-f43**, 21 disjoint Opus `effort:'max'`
  workers authored **75 docs** (§01–§13, §15, §18 core + §14×3 + §16×2) + `book-acquisition.md`.
  Verify after: **76 present, 11 missing (= exactly the Wave-3 set), 0 empty/thin**, avg ~1749
  words/doc, ~132,959 words total. 0 workers failed.
- **Wave-3 PREP — DONE (script-first).**
  - `scripts/extract_citations.py` → `research/_sources/_raw_citations.txt` (110,197 bytes; 296
    arXiv mentions across 70 docs) — the bibliography worker reads this ONE aggregate, not 75 docs.
  - `scripts/crosslink_audit.py` → `research/_brief/crosslink_gaps.json` (836 outbound edges, **428
    asymmetric gaps**, 72 docs need a backlink) — the reconciliation worker applies these.
- **Wave 3 — RUNNING.** Workflow task **wmmqlrz0l** / run **wf_9e4f336c-b92**, 4 disjoint Opus
  `effort:'max'` workers. Script:
  `…/workflows/scripts/author-wave3-synthesis-wf_9e4f336c-b92.js`.
  - **W1 §17** `17_synthesis_architecture/` (4 docs): proposed-architecture, composition-and-control-loop,
    cheap-wins-first, open-problems — synthesizes brief §3–4 (L0–L7 stack, control loop, 6 open problems).
  - **W2 §00 + README** `00_overview/` (5 docs: executive-summary, the-thesis, taxonomy-map,
    cost-quality-cheatsheet, glossary) + FINALIZE `research/README.md` (doc-graph/dependency edges +
    §16-metaphor→technique index).
  - **W3 `_sources`** (2 docs): bibliography.md (dedup `_raw_citations.txt`) + reading-list.md (curated
    top reads). `book-acquisition.md` already exists — not overwritten.
  - **W4 crosslink reconciliation**: applies `crosslink_gaps.json` backlinks to existing §01–§16,§18
    docs' Connections (cross-group first). Edits ONLY 01–16,18 — disjoint from W1/W2/W3.

## When wmmqlrz0l (Wave 3) completes — do this, in order

1. **Read its structured return** — `{workers_ok, workers_total, total_files, failed[], per_worker[]}`.
   If `failed` is non-empty, re-run just those via
   `Workflow({scriptPath: "…/author-wave3-synthesis-wf_9e4f336c-b92.js", resumeFromRunId: "wf_9e4f336c-b92"})`
   (completed workers return cached; only failed/edited ones re-run).
2. **Final verify:** `python scripts/verify_research.py` → expect **VERDICT: PASS (87/87**, no
   empty/missing, citations + Connections present, books present, README present).
3. If verify flags any missing/empty/thin doc, author just that doc with a fresh Opus `effort:'max'`
   worker, then re-verify.
4. **Update** this file + `project-llm-augmentation-research` memory to mark Wave 3 DONE / project
   complete. Consider a `/compact` checkpoint at this boundary (native auto-compact is primary on
   WindowsTerminal — do NOT fire keystroke self-compact; just keep this handoff fresh).

## Invariants / constraints (do not violate)

- NO base-weight retraining; PEFT/editing only as flagged boundary cases. Research/writing only — NO
  runnable system code. Books are free/legal editions only.
- Single sources of truth: `research/_brief/DOC_MANIFEST.json` (doc spec) + `AUTHORING_BRIEF.md` (shared
  context). Approved plan: `C:\Users\Oleh\.claude\plans\please-study-the-articles-temporal-treehouse.md`.
- Orchestrator stays lean: script-first, delegate all authoring, never ingest doc prose (quota deep
  over budget). Every authoring worker = Opus `effort:'max'` (NOT `'high'`).
