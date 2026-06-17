# Case-Based & Analogical Reasoning

## What it is

The most powerful thing a memory can do for a frozen LLM is not recall a *fact* — it is recall a **solved problem** and let the model reuse its *reasoning*. **Case-based reasoning (CBR)** retrieves past problem→solution traces similar to the current query and adapts them; **analogical reasoning** maps the *structure* of a solved case in one domain onto a new problem in another. Both turn the memory store into a library of **worked examples and reasoning templates**, so the frozen model solves a new instance by *adapting a precedent* instead of re-deriving from scratch. This matters precisely because the model can't learn from its own successes via weights — but an external case library lets every solved problem make the *next* one easier. It is the L6 memory layer feeding the L3 reasoning layer, and it is the retrieval-side complement to the write-side procedure compilation of [[continual-learning-without-retrain.md]].

## How it works

**The classic CBR cycle** is *retrieve → reuse → revise → retain*: retrieve the nearest past case, reuse/adapt its solution to the new problem, revise if it doesn't fully fit, and retain the new solved case for the future. In an LLM wrapper every stage is inference-time: retrieval is embedding search over stored `(problem, reasoning_trace, outcome)` records; reuse/revise is the frozen model conditioned on the retrieved trace as a template; retain is a memory write (and, after enough successes, a compiled procedure).

**Buffer-of-Thoughts (BoT)** (Yang et al., NeurIPS 2024, arXiv:2406.04271) is the sharpest modern realization. Instead of storing raw traces, BoT maintains a **meta-buffer** of distilled, high-level **thought-templates** abstracted from previously solved problems. For a new query it (1) retrieves the most relevant template, (2) **instantiates** it for the specifics, and (3) on success **updates** the meta-buffer (dynamic buffer manager). Reported results are strong: substantial accuracy gains over multi-query methods on reasoning benchmarks (e.g. Game-of-24, geometry, checkmate) while using only **~12% of the cost of multi-query prompting** like ToT — because one template instantiation replaces an expensive from-scratch search. The pattern:

```
solve(query):
    template = retrieve(meta_buffer, query)        # nearest thought-template
    if template:
        reasoning = frozen_LLM(instantiate(template, query))   # reuse + adapt
    else:
        reasoning = frozen_LLM(reason_from_scratch(query))     # System-2 fallback
    answer = extract(reasoning)
    if verified(answer):
        meta_buffer = distill_and_update(meta_buffer, query, reasoning)  # retain
    return answer
```

**Analogical prompting** (Yasunaga et al., ICLR 2024, *Large Language Models as Analogical Reasoners*) is the zero-shot cousin: prompt the model to **self-generate** a few relevant solved exemplars *before* tackling the target, instead of retrieving fixed few-shot examples. It outperforms plain 0-shot CoT on GSM8K/MATH/code tasks by manufacturing *just-in-time* analogues — useful when the case library is empty (cold-start) but weaker than retrieving *real* verified cases when a library exists (self-generated analogues can be wrong).

**Structure mapping (Gentner)** is the cognitive theory underneath analogy: a good analogy preserves **relational structure**, not surface features ("the atom is like the solar system" maps *orbits*, not *yellowness*). For the memory subsystem this dictates that analogical edges link cases by **shared relational/abstract structure**, and that retrieval for analogy should weight structural similarity, not just embedding cosine — otherwise it surfaces superficially-similar but structurally-irrelevant cases. Wizard exposes this as an explicit reasoning operation: **`analogical_transfer`** (registered in `Wizard_Erasmus/src/mcp/wizard_mcp_server.py`) maps a known solved case onto a new problem, and the same toolkit includes `abductive_explain` (`wizard_mcp_reasoning_tools.py:458`) for inference-to-best-explanation over retrieved evidence — the reasoning operators that consume the case/memory graph.

**The ACT-R tie.** Retrieving and adapting a solved case is the *declarative* sibling of ACT-R chunk reuse: a "chunk" (a solved instance) is retrieved by similarity and *analogized* to the current goal. Repeatedly reusing the same template is exactly what then **compiles** into a procedure ([[continual-learning-without-retrain.md]]) — CBR is how a procedure is *born* before it is compiled.

## Cost / quality & when to use

CBR/analogical reuse is **cheap relative to search** and **accurate when a relevant precedent exists**. BoT's headline is the trade: template instantiation at **~12% of ToT-style multi-query cost** with *higher* accuracy on structured-reasoning tasks — the cache-hit economics of [[continual-learning-without-retrain.md]] applied to *reasoning shape* rather than a fixed procedure. The regime where it **wins**: task families with **recurring structure** (math word-problem types, common code patterns, repeated diagnostic workflows) and a populated library. Where it **doesn't**: (1) **cold start** — an empty buffer offers nothing to retrieve (mitigate with analogical *self*-generation, which is weaker); (2) **novel** problems with no structural precedent — forcing a template misleads more than it helps; (3) **brittle adaptation** — a retrieved trace that is *almost* right can anchor the model onto a wrong path (negative transfer), which is *more* dangerous than no example because it looks authoritative.

**Honest failure modes.** **Negative analogical transfer** is the central risk: surface-similar but structurally-different cases mislead, so retrieval must score **relational** structure and a **verifier must gate** adaptation (does the instantiated solution actually satisfy the new problem's constraints? — [[../07_neurosymbolic_and_verification/self-verification.md]]). **Buffer pollution**: retaining unverified or low-quality traces degrades future retrieval — only retain **verified** cases, and decay/prune stale templates ([[consolidation-and-decay.md]]). On **small local models**, faithfully *instantiating* an abstract template (vs copying it verbatim) is itself a reasoning task they can fumble — a constrained, step-checked instantiation helps.

## How it augments a FROZEN local LLM

The extra layer is a **case/template library at L6 that feeds reasoning at L3**. It **reads** the query and **writes** verified `(problem, trace, outcome)` cases and distilled thought-templates; at solve time it retrieves the best precedent (by structural + semantic similarity, optionally via spreading activation over analogical edges in [[memory-as-knowledge-graph.md]]) and injects it as a **reasoning template** the frozen model adapts. Adjacent layers: a **verifier (L4)** gates whether an adapted solution is retained and whether to fall back to from-scratch reasoning; the **router (L7)** chooses template-reuse (fast) vs full search (slow) — the System-1/2 split again ([[../11_routing_cascades_ensembles/model-routing.md]]); a **calibrated confidence (L5)** decides when a retrieved case is "close enough" to trust ([[../08_probabilistic_bayesian_layer/confidence-in-decibels.md]]). On repeated reuse the template **compiles** into a procedure ([[continual-learning-without-retrain.md]]). The whole mechanism is realized today in Wizard's `analogical_transfer` + the procedure/memory stores ([[../15_prior_art_local_repos/wizard-erasmus.md]]) — no weights touched.

## How to measure it

The claim is *retrieving and adapting solved cases beats from-scratch reasoning on recurring-structure tasks at a fraction of the cost, and verification prevents negative transfer from hurting*. Reproduce BoT's comparison: on **Game-of-24, MATH/geometry, and a code suite**, report **accuracy and tokens/$ for CBR/BoT vs 0-shot-CoT vs Self-Consistency vs ToT** — the target is *higher accuracy at ~10–15% of ToT cost*. Run a **transfer-quality ablation**: retrieval by **embedding-only vs structure-weighted**, to show structure mapping reduces negative transfer (measure the rate at which a retrieved case *lowers* accuracy vs no-case). Add a **library-growth curve** (accuracy/cost vs number of retained verified cases) to demonstrate the model gets cheaper-and-better with experience under frozen weights. See [[../18_evaluation_and_measurement/ab-testing-and-ablations.md]] and [[../18_evaluation_and_measurement/cost-quality-and-latency-eval.md]].

## Connections

- Sibling docs: [[continual-learning-without-retrain.md]] (reused templates compile into procedures; CBR is where a procedure is born), [[memory-as-knowledge-graph.md]] (analogical edges; structure-weighted retrieval; spreading activation to related cases), [[long-term-memory-architectures.md]] (cases live in episodic/semantic tiers), [[consolidation-and-decay.md]] (retain only verified cases; prune stale templates).
- Cross-group: [[../01_inference_time_reasoning/chain-tree-graph-of-thought.md]] (BoT vs ToT/CoT cost-accuracy), [[../01_inference_time_reasoning/decomposition-and-prompt-as-program.md]] (templates as reusable decompositions), [[../07_neurosymbolic_and_verification/self-verification.md]] (gate adaptation to block negative transfer), [[../13_cognitive_science_framings/cognitive-architectures.md]] (ACT-R chunk reuse), [[../11_routing_cascades_ensembles/model-routing.md]] (template-reuse fast path).
- §16 metaphor: analogy as **structure mapping** (reuse the *relations*, not the surface) and the **"library of precedents"** the reasoning engine consults — see [[../16_metaphors_and_analogies/inspiration-bank.md]].
- §15 prior-art that realizes it: [[../15_prior_art_local_repos/wizard-erasmus.md]] (`analogical_transfer` MCP tool, `abductive_explain`, procedure store).
- [decomposition and prompt as program](../01_inference_time_reasoning/decomposition-and-prompt-as-program.md)
- [cognitive architectures](../13_cognitive_science_framings/cognitive-architectures.md)
- [wizard erasmus](../15_prior_art_local_repos/wizard-erasmus.md)
- [myth literature and magic](../16_metaphors_and_analogies/myth-literature-and-magic.md)
## Sources

- L. Yang et al., **"Buffer of Thoughts: Thought-Augmented Reasoning with Large Language Models,"** NeurIPS 2024, arXiv:2406.04271 — meta-buffer of distilled thought-templates; retrieve→instantiate→update; reported accuracy gains at **~12% of multi-query (ToT) cost**. *Caveat: cold-start (empty buffer); retaining unverified templates pollutes retrieval.*
- M. Yasunaga et al., **"Large Language Models as Analogical Reasoners,"** ICLR 2024, arXiv:2310.01714 — self-generate exemplars before solving; beats 0-shot-CoT zero-shot. *Caveat: self-generated analogues can be wrong; weaker than retrieving real verified cases.*
- D. Gentner, **"Structure-Mapping: A Theoretical Framework for Analogy,"** *Cognitive Science* 1983 — analogy preserves relational structure, not surface features (the basis for structure-weighted case retrieval).
- A. Aamodt & E. Plaza, **"Case-Based Reasoning: Foundational Issues,"** *AICom* 1994 — the retrieve→reuse→revise→retain cycle.
- Repo paths: `Wizard_Erasmus/src/mcp/wizard_mcp_server.py` (registers the `analogical_transfer` MCP tool); `Wizard_Erasmus/src/mcp/wizard_mcp_reasoning_tools.py` (`abductive_explain` L458). *These demonstrate analogical/case operators wired to a frozen model's memory; they are mechanisms, not benchmark numbers.*
