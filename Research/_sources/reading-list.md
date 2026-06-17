# Reading List — The Curated Starter Set

If you read nothing else, read these. This is the ~14-paper on-ramp to the corpus: the highest-value,
highest-leverage sources to start with, each with a one-line **why read this** and its **arXiv-id /
URL**, organized by the **L0–L7 layer** of the synthesis stack it informs (see the brief's §4 spine:
L0 weights/serving · L1 decoding controller · L2 context assembly · L3 reasoning · L4 verification ·
L5 probabilistic belief/abstain · L6 memory · L7 routing/escalation). The full deduplicated reference
set is in [`bibliography.md`](bibliography.md); the systems-software texts are in
[`book-acquisition.md`](book-acquisition.md).

The selection criterion is **ROI for a frozen local model**: each paper either (a) defines a whole
layer, (b) is the cheapest high-yield lever in its layer, or (c) is the *negative result* that keeps
you honest about that layer's limits. Two of the fourteen are caveat anchors, included deliberately —
knowing where a technique fails is as load-bearing as knowing it works.

---

## Read this FIRST — the two bounds that govern everything

These are not technique papers; they are the guardrails. Read them before the rest so every other
result lands with its caveat already attached.

1. **Huang et al. — *Large Language Models Cannot Self-Correct Reasoning Yet* — arXiv:2310.01798**
   (ICLR 2024). *Why:* the single most-cited bound in the corpus — *unaided* self-correction
   **degrades** reasoning (prior "gains" leaked oracle labels). It is the reason verification (L4)
   must use an *independent* signal and the reason the decide-step is an *external* controller, not an
   in-prompt self-judge. Spans L3/L4/L7.

2. **Liu et al. — *Lost in the Middle: How Language Models Use Long Contexts* — arXiv:2307.03172**
   (TACL 2024). *Why:* the U-shaped recall curve (~20-point edge-vs-middle gap) that makes
   "stuff more context" actively harmful; it justifies retrieve-and-trim, chunk reordering, and
   eviction across L2. The empirical backbone of the whole context-assembly layer.

## L3 — Reasoning (the cheapest, highest-ROI lever)

3. **Wang et al. — *Self-Consistency Improves Chain of Thought Reasoning* — arXiv:2203.11171**
   (ICLR 2023). *Why:* the single biggest no-retrain quality lever for reasoning — sample-and-vote
   for +12–20% — and the source of the **N≈8 plateau** that bounds it. Doubles as the
   "agreement-as-confidence" signal feeding L5 and the escalation trigger feeding L7.

4. **Snell et al. — *Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model
   Parameters* — arXiv:2408.03314**. *Why:* the thesis of the whole project in one paper — a small
   model, given compute-optimal inference, beats a ~14× larger one. Read it for *how to budget*
   test-time compute (and for the boundary note: the o1/R1 long-thinking variant needs training).

5. **Zhou et al. — *Least-to-Most Prompting* — arXiv:2205.10625** (ICLR 2023). *Why:* the largest
   single-technique reasoning gain in the set (**+40–70%** compositional) and the cleanest
   decompose-then-solve pattern, which is also the L3 entry to PAL/tool offload (L7).

## L4 — Verification (external checks beat self-checks)

6. **Lightman et al. — *Let's Verify Step by Step* — arXiv:2305.20050** (ICLR 2024; PRM800K).
   *Why:* establishes process-supervision > outcome-supervision (~78% MATH subset) and the
   verify-then-select paradigm — the conceptual core of L4. (Boundary: trains a *small auxiliary*
   verifier around the frozen generator, not the generator.)

7. **Gao et al. — *PAL: Program-aided Language Models* — arXiv:2211.10435** (ICML 2023). *Why:* the
   easiest, highest-ROI "extra layer" to ship first — offload the *solve* step to a Python
   interpreter (a syscall) and arithmetic/logic errors vanish (+8% GSM8K). The bridge from L3
   reasoning to L4/L7 tool use.

8. **Dhuliawala et al. — *Chain-of-Verification (CoVe)* — arXiv:2309.11495** (ACL Findings 2024).
   *Why:* the factual-hallucination verification layer — independent, unbiased re-checking that
   complements the solver layers for knowledge-heavy tasks. *(Caveat: fixes self-consistency errors,
   not knowledge gaps — pair with retrieval.)* The L4 method that directly answers the Huang bound.

## L5 — Probabilistic belief + abstention (the most distinctive layer)

9. **Jaynes — *Probability Theory: The Logic of Science* — Cambridge University Press, 2003**
   (on disk `Books/JaynesProbabilityTheory.txt`). *Why:* the foundation of the calibrated-belief
   layer — plausible reasoning, the product/sum rules, and **evidence in decibels** (a linear,
   reason-able confidence axis: +10 dB = 10× belief). This is the "extra layer" the local repos
   (Cognos, Wizard_Erasmus) already implement and the corpus's most distinctive contribution.

10. **Farquhar, Kossen, Kuhn, Gal — *Detecting hallucinations in LLMs using semantic entropy* —
    *Nature* 630 (2024)** (with the cheap single-pass approximation, **Semantic Entropy Probes**,
    arXiv:2406.15927). *Why:* the flagship hallucination-risk signal that feeds the abstain gate — and
    SEP is directly actionable on a local model where you own the activations. *(Caveat: detects
    confabulation, not consistent falsehoods.)*

## L6 — Memory (how a frozen model "learns" without weight updates)

11. **Packer et al. — *MemGPT: Towards LLMs as Operating Systems* — arXiv:2310.08560**. *Why:* the
    explicit OS/virtual-memory framing for the whole memory + context-management story (core/recall/
    archival tiers, self-paging) — it is simultaneously the L6 memory blueprint and the "MMU for the
    context window" (L2) lens. *(Caveat: self-paging needs strong function-calling; small local models
    are flakier.)*

## L7 — Routing / escalation (make a small model punch above its weight)

12. **Chen, Zaharia & Zou — *FrugalGPT* — arXiv:2305.05176**. *Why:* the canonical cascade — cheap
    model first, escalate on low confidence, up to 98% cost cut at equal-or-better quality. The
    blueprint for the local two-tier router. *(Caveat: gains are dataset-specific and hinge entirely
    on a calibrated answer-scorer — which is why L5 must come first.)*

## L0 / L1 — Serving & decoding controller (the speed floor)

13. **Kwon et al. — *Efficient Memory Management for LLM Serving with PagedAttention (vLLM)* —
    arXiv:2309.06180** (SOSP 2023). *Why:* the serving substrate that makes everything above
    affordable — ~24× throughput via KV paging + prefix sharing; the L0 layer the whole stack runs on.
    *(Caveat: ~24× is throughput vs naive HF, not single-stream latency.)*

14. **Leviathan, Kalman, Matias — *Fast Inference from Transformers via Speculative Decoding* —
    arXiv:2211.17192** (ICML 2023). *Why:* the canonical **lossless** 2–3× decode speedup (L1) — same
    output distribution, free latency. *(Caveat: the speedup assumes low/single-stream batch; it
    collapses to ≤1× at large batch.)*

---

## How to read these as a stack

Walk the list bottom-up the way a request flows top-down. **L0/L1 (13, 14)** set the speed floor;
**L2 (2, and MemGPT's paging view of 11)** assembles the working set without thrashing the
lost-in-the-middle curve; **L3 (3, 4, 5)** is where the cheap accuracy lives; **L4 (6, 7, 8)** checks
the output with an *independent* signal (the Huang bound, paper 1, is why "independent" is
non-negotiable); **L5 (9, 10)** turns the checked output into a calibrated belief with an abstain
option; **L6 (11)** writes the episode and the compiled procedure so the next identical task is cheap;
and **L7 (12)** decides answer / escalate / abstain and budgets compute by difficulty across all
bands. The two guardrails (1, 2) are what stop each layer from being oversold.

## Connections

- Drawn from and superset-indexed by [`bibliography.md`](bibliography.md) (the full deduplicated
  reference aggregate across all 70 docs).
- Systems-software starter texts (OS / kernel / compilers, for the §14 pattern-library docs) are
  listed separately in [`book-acquisition.md`](book-acquisition.md).
- Each paper's home technique doc carries its full per-doc *Sources* and the mechanism detail; this
  list is the prioritized entry point, not a replacement for those docs.
