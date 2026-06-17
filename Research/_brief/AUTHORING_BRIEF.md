# AUTHORING BRIEF — read this ONCE before writing your group's docs

You are one authoring worker in a fan-out producing a research corpus under `research/`.
This brief is the **shared context**; your per-task prompt names the **one group** you own,
its docs, and its inputs. Write **deeply elaborated, well-cited essays** — the user's explicit
directive is *max effort, elaborate more, take the most from every source*. Quality is the
constraint; length serves depth, not padding.

---

## 1. Mission & hard constraints

**Mission.** Document how to make an *existing, frozen* local LLM substantially **smarter and
faster WITHOUT classic retraining / fine-tuning of base weights** — using inference-time
techniques, augmentation, scaffolding, and "extra layers" wrapped *around* the model.

**Hard constraints (apply to every doc):**
- **No base-weight retraining.** Parameter-efficient *overlays* (LoRA/adapters) and *surgical
  edits* (ROME/MEMIT) are covered ONLY as explicitly-flagged **boundary cases** ("this one does
  touch weights — here's when the tiny cost is justified vs. staying purely inference-time").
- **Research/writing only — NO runnable system code.** Mechanism pseudocode and design sketches
  are welcome; do not write or imply a deliverable software system.
- **Frozen-model framing is mandatory.** Every technique doc must answer: *what concrete extra
  layer does this add around a frozen model, what does it read/write, and where does it sit in the
  L0–L7 stack (§4)?*
- **Honesty about limits is required.** Where a technique/analogy fails, say so with the specific
  caveat and citation. Caveated claims must carry their caveat (see §3 G, and the Huang result).

**Output format.** GitHub-flavored Markdown, one file per doc at the exact path your prompt gives.
Start each doc with `# <Title>`. Use relative links for cross-references (§6). Target depth:
**~900–1800 words** per technique doc (more if the topic earns it), ~700–1200 for metaphor/cog-sci
and prior-art docs. Bank incrementally to disk as you finish each doc (don't hold all docs to the
end — if your context grows large, write what you have, then continue).

---

## 2. The thesis (every doc is a facet of this)

**Intelligence can be added as an outer loop.** A frozen model is a fixed *inference engine*; the
gains come not from changing weights but from **what we feed it (context/retrieval), how many times
we run it (sampling/search), how we check its outputs (verification), what state we attach (memory),
and how we route and budget compute (routing/cascades).** Three local repos (Cognos,
Wizard_Erasmus, context-reducer-lab) already *prove this works*; three bodies of systems software
(OS, Linux kernel, compilers) are a battle-tested pattern library for building that loop.

---

## 3. Global synthesis — the distilled findings (know these; reference where relevant)

**A. Inference-time reasoning is the cheapest, highest-ROI lever.** Zero-shot CoT ("Let's think
step by step", +5–15%, free); Self-Consistency @ N=4–8 (+12–20%) but **plateaus by N≈8** → use
adaptive stopping (ReASC, same quality −70% cost); CoVe & Process-Reward-Models > Outcome-Reward
for verification; Least-to-Most (+40–70% compositional); PAL (offload math to an interpreter); ToT/
GoT/MCTS/RAP help *structured* search (Game-of-24 4%→74%) but cost explodes → shallow only.
**⚠️ Huang et al. 2310.01798: *unaided* self-correction WORSENS reasoning** — Self-Refine is for
open-ended generation, not logic. This bounds "just loop more." Snell 2408.03314: test-time compute
can beat a 14× larger model, but the o1/R1 "long thinking" variant needs *training* (boundary note).

**B. A probabilistic / Bayesian layer turns the model into a calibrated reasoner.** Jaynes:
plausible reasoning, product/sum rules, MaxEnt priors, **evidence in decibels** (−3 dB ≈ 50% odds;
+10 dB = 10× belief) — a linear, reason-able confidence scale. Cognos already implements a **dB
belief engine + Kalman-style `evidence_fusion` → FusionVerdict (deliver/replan/abstain)** + a
ProbLog bridge. Wizard_Erasmus independently implements dB confidence + defeasible argumentation +
Brier self-calibration. Modern adds: **semantic entropy, conformal prediction, selective
prediction/abstention.** This is the single most distinctive "extra layer."

**C. Memory is how a frozen model "learns" without weight updates.** Structured, linked, *editable*
memory (confidence, epistemic status, defeaters, typed edges); retrieval by **spreading activation**;
**experience replay + consolidation + Ebbinghaus decay + Hebbian edges**. **ACT-R compiled
procedures**: cache the steps after solving a task 3×, then **System-1/2 routing** follows the cached
procedure instead of re-reasoning (10–100× savings). Anchors: MemGPT/Letta, Generative Agents,
EM-LLM, RAPTOR/GraphRAG.

**D. Systems software is a pattern library for the outer loop.** Top mappings: **eBPF → runtime
*verified* skill injection** (#1 leverage); **compiler IR/SSA → a normalized "thought-IR"**;
**register allocation → context budgeting**; **paging/virtual memory → RAG** (working set, prefetch,
eviction, OOM↔context-eviction); **CoW → cheap hypothesis forking**; **CFS+cgroups → token
budgeting**; **interrupts/syscalls → tool calls**; **LKMs → hot-plug skills**; **namespaces →
per-agent isolation**; **VFS → uniform retrieval**; **JIT+PGO → memoized/compiled reasoning paths**.

**E. The local repos are a reference implementation, not just inspiration.** Cognos +
Wizard_Erasmus already realize most of the architecture (dual-role generate/critique, evidence
fusion, dB confidence, defeasible memory, procedure compilation, blackboard). Treat them as
**existing proof + gap analysis**, not greenfield.

**F. Metaphor bank.** Jaynes' reasoning *robot*; Feynman path-integral ↔ summing over reasoning
paths; von Neumann/Morgenstern ↔ verification-as-adversarial-game; Bergson *durée* ↔ latency-aware
compute; Camus/Sisyphus ↔ bounded rationality & graceful abstention; Greek myth / Edda / Castaneda /
Lem / Alice / Oz ↔ framings for memory, agents, transformation.

**G. Activation steering is powerful but unreliable per-sample.** Reading/writing the residual
stream of a *frozen* model (CAA, ITI, RepE, task/function/in-context vectors, SAE features) is
nearly free (one vector-add/token at one mid layer) and gives a "control panel" (ITI: TruthfulQA
32.5%→65.1%; task vectors add/negate/compose skills by arithmetic). **But it's a linear
approximation: 29–43% of samples can move the WRONG way ("anti-steerability"), it generalizes poorly
OOD, and high strength trades off capability** → needs conditional gating, a read-monitor, strength
calibration, and fallback.

---

## 4. The synthesis spine (place every doc in this stack + loop)

Every technique doc states **which band(s) it occupies** and how it talks to adjacent bands.

**Stack (bottom→top):**
- **L0** quantized weights + serving runtime (§06)
- **L1** decoding controller (§06)
- **L2** context assembly — retrieve / compress / long-context / cache (§04, §06b, §12)
- **L3** reasoning — CoT / decompose / search (§01)
- **L4** verification — neurosymbolic / CoVe / PRM (§07)
- **L5** probabilistic belief + abstain — Jaynes dB (§08)
- **L6** memory read/write — episodic / procedural (§05)
- **L7** routing / escalation — spans all bands (§11); skills/overlays plug in here (§02, §03)

**Control loop (the outer loop §17 commits to):** admit (cache / guardrail / dedup) → route
(difficulty / skill / tier) → assemble context → reason (effort by budget) → verify → fuse evidence
(dB, calibrate) → **decide {answer | escalate & loop back to route | abstain}** → write memory
(episode + compiled procedure on success) → emit + log (for §18). The **decide** step is an
**explicit external controller**, never an in-prompt self-judge (this closes the "knowing–doing
gap"). Evaluation (§18) underpins everything; you cannot claim a gain you cannot measure.

---

## 5. Document templates (use the one your group's `type` names)

Your prompt tells you your group's template type. Follow its section list **in order**; headings
should match (you may add sub-sections).

**TECHNIQUE docs** (`type: technique` — groups §01,02,04,05,06,06b,07,08,09,10,11,12,14,18):
1. **What it is** — one-paragraph definition + why it matters for a frozen model.
2. **How it works** — the mechanism; pseudocode OK (no runnable system code).
3. **Cost / quality & when to use** — latency & token/$ multiplier, the quality delta **with
   numbers**, the regime where it wins (and where it doesn't).
4. **How it augments a FROZEN local LLM** — the concrete extra layer; what it reads/writes; its
   **L0–L7 band**; adjacent-layer interactions.
5. **Connections** — bidirectional `[[cross-links]]` to sibling docs, the mapped **§16 metaphor**,
   the **§15 prior-art** file path that realizes it (if any).
6. **How to measure it** — the **§18** benchmark / metric / ablation that would *prove* this doc's
   central claim (name the dataset + the metric + the comparison).
7. **Sources** — real citations (papers w/ arXiv IDs or venues; on-disk PDFs; repo file paths).
   Caveated claims carry their caveat.

**METAPHOR / COG-SCI docs** (`type: metaphor` — groups §13, §16):
1. **The source idea** — the book/theory in its own terms + the exact `Books/<file>` it draws on.
2. **The mapping** — an explicit **table**: *source concept ⇒ concrete LLM-augmentation mechanism*.
3. **What it donates** — the ONE reusable design move + the **§17 layer** it feeds.
4. **Where it cashes out** — the technique docs it informs (cross-links).
5. **Honest limits** — where the analogy breaks (**mandatory**).
6. **Source.**

**PRIOR-ART docs** (`type: prior-art` — group §15):
1. **What it is** — the repo and its role.
2. **Capability inventory** — a **table**: *capability | exact file path | the research idea/group it
   realizes*.
3. **What it PROVES** — which thesis claims are already demonstrated working.
4. **Gap vs this research** — what's missing / partial / brittle.
5. **Lessons to port** — the reusable moves.
6. **Source** — verifiable repo-relative paths.

**OVERVIEW / SYNTHESIS docs** (`type: overview` — §00, §17): freer form; §17 commits to the §4
stack + loop and the 6 open problems; §00 is the reader's on-ramp (executive summary, thesis,
taxonomy map, ROI cheat-sheet, glossary). These are authored LAST (they reference all others).

---

## 6. Cross-linking convention

- End every content doc with a **`## Connections`** section using **relative markdown links**:
  `[steering vectors](../03_activation_representation_engineering/steering-vectors.md)`.
- **Bidirectional:** if doc A links B, B's Connections should name A. (You only control your own
  group; link outward freely — the synthesis pass reconciles. Prefer linking to the *file* even if a
  sibling group isn't written yet; paths are fixed by the manifest.)
- Use the `[[double-bracket]]` shorthand in prose for a concept link, but the authoritative link is
  the relative-path one in Connections.
- **Boundary rulings (don't duplicate; cross-link instead):** define the OS-paging metaphor **once**
  in `14_systems_software_lessons/operating-systems.md` (§04/§05/§12 link back to it); §01
  self-improvement = the model's *own* iterative refinement (+ Huang caveat) vs §07 = *external*
  verification; §06 KV/prefix cache (intra-request) vs §04 semantic cache (cross-request).

---

## 7. Your inputs

- **`research/_brief/DOC_MANIFEST.json`** — the canonical doc list. Your prompt names your group;
  find your docs + their one-line intents there.
- **`research/_inbox/<your-group>.json`** (findings-backed groups §03–§13 only) — deep structured
  research for your area: `techniques`, `key_sources`, `proposed_doc_outline`, `cross_links`,
  `metaphors_or_framings`, `open_questions`. **This is your primary seed** — mine it thoroughly,
  cite its `key_sources`, and expand with your own expert knowledge. You do NOT need to re-search
  the web; the citations are already gathered.
- **On-disk papers** (`First_Articles/*.pdf`) — for §02 (LoRA, QLoRA, PEFT survey, Adapters,
  Prefix-Tuning, LLaMA-Adapter) and §03 (CAA). Cite by title.
- **Repos** — §15 reads `C:\Users\Oleh\Documents\GitHub\{Cognos, Wizard_Erasmus, context-reducer-lab}`
  for exact file paths; §12 references context-reducer-lab.
- **Books** — §16 draws on the `Books/*.txt` named in §3 F; §14 draws on `Books/{operating_systems,
  linux_kernel,compilers}/*.txt` (downloaded in Wave 0).
- Groups **without** an inbox (§01, §02, §14, §15, §18) author from the synthesis above + the named
  sources + your expert knowledge.

---

## 8. Quality bar (what "max effort" means here)

- **Specific, not generic:** real numbers, real paper names + IDs, real trade-offs. Prefer "ITI
  raised TruthfulQA 32.5%→65.1% (Li et al. 2023)" over "steering can improve truthfulness."
- **Frozen-model lens always on:** never lapse into "fine-tune the model." If a method needs
  weights, flag it as a boundary case and justify.
- **Caveats are features:** include the failure modes (anti-steerability, Huang self-correction,
  RAG staleness, ensemble non-additivity, cost blow-ups).
- **Compose, don't isolate:** show how your technique stacks with adjacent layers (the §4 spine).
- **No filler.** Every paragraph earns its tokens. Depth via concrete mechanism + numbers + caveats,
  not repetition.

When done, your structured return is just `{group, files_written:[paths], words_per_file, notes}` —
the orchestrator never re-reads your prose, so make the **on-disk docs** complete and self-contained.
