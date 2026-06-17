# Predictive Processing & the Free-Energy Principle as a Surprise-Driven Compute Gate

## 1. The source idea

**Predictive processing** (Andy Clark's *Surfing Uncertainty*; Rao & Ballard's predictive-coding model of cortex; Jakob Hohwy's *The Predictive Mind*) reframes perception and cognition as **prediction, not reception**. The brain is a hierarchical generative model that constantly predicts its own incoming signals top-down; what flows *upward* is only the **prediction error** — the mismatch between prediction and input. Cognition is the continual minimization of that error. There are exactly **two ways** to reduce a prediction error: **(1) perceptual inference** — update your internal model/beliefs so the prediction matches the input ("I was wrong, revise"); or **(2) active inference** — *act on the world* to change the input so it matches the prediction ("go look, sample, intervene until the surprise resolves").

Karl Friston's **Free-Energy Principle (FEP)** gives this a single quantity. Any self-organizing system that persists must minimize **variational free energy**, an upper bound on **surprise** (the negative log-probability of its sensory states under its model). Free energy ≈ prediction error + complexity; minimizing it is equivalent to *approximate Bayesian inference*. **Precision** (the inverse variance of a prediction error) acts as a **gain term** that weights how much a given error is allowed to drive updating or action — high-precision errors command attention and compute; low-precision errors are ignored. The whole framework is a **closed-loop controller**: sense surprise → reduce it by belief-update or by action, weighted by precision.

The repo has no Friston/Clark text in `Books/`; this draws on predictive processing / FEP as canonical theoretical neuroscience and on the inbox's LLM mappings (*Free Energy Principle and Active Inference in Neural Language Models*, CEUR Vol-3923 Paper 3; *Free Energy Heuristics*, arXiv:2606.15877; *Predictive Processing* review, Wiley *Topics in Cognitive Science* 12704).

The metaphor's force: a frozen autoregressive LLM is *already a prediction machine* — each step it predicts a distribution over the next token, and its **logits encode an immediate, free prediction-error signal**. High **surprisal** (−log p of the realized/needed token) or high **variance across samples** is precisely "this feels wrong." That signal is the trigger to **think again** (re-deliberate — perceptual inference) or **go look something up / call a tool** (retrieve — active inference). You get a surprise-driven compute controller for nearly zero cost, because the model hands you the error signal on every token.

## 2. The mapping

| Predictive-processing / FEP concept | Concrete LLM-augmentation mechanism |
|---|---|
| Prediction error (mismatch driving cognition) | **Token surprisal / entropy** from the frozen model's logits, or **answer-variance** across K cheap samples |
| Surprise = −log p(sensory state) | Sequence/step negative-log-likelihood; spikes flag out-of-distribution or low-confidence regions |
| Minimize free energy (≈ approximate Bayesian inference) | The §17 control loop driving the model toward a low-surprise, evidence-consistent answer |
| **Perceptual inference** (update beliefs to fit input) | **Re-deliberate**: loop back to reason (CoT / self-consistency) when error is high — revise the internal answer |
| **Active inference** (act to change the input) | **Retrieve / call a tool**: fire RAG or a solver to *gather evidence that reduces surprise* |
| **Precision** (gain on prediction error) | A **threshold/weight** on the surprise signal — only high-precision (reliable, high-magnitude) errors trigger expensive compute |
| Hierarchical generative model | The layered stack (L0–L7): higher bands set expectations the lower bands' errors propagate against |
| Homeostasis / staying within viable bounds | A **budget** + satisficing stop: act to reduce surprise *until good enough*, not to zero |

## 3. What it donates

The reusable design move is a **free-energy gate**: a cheap, always-available controller that reads the model's own uncertainty and *spends compute precisely where surprise is high*. Mechanically, per step or per draft, compute surprisal/entropy from logits (free) or variance across a few samples (K× tokens); compare to a precision-weighted threshold; and **branch**:
- **low surprise** → emit (System-1 answer stands);
- **high surprise, model-internal** → *perceptual inference*: re-deliberate (more reasoning / more samples);
- **high surprise, evidence-gap** → *active inference*: retrieve / call a tool to import the missing evidence.

This is the cognitive-science answer to **WHEN to retrieve and WHEN to think harder** — the trigger half of the §17 outer loop, feeding both **route** (escalate) and the L4/L2 actions. It pairs naturally with the dual-process router (it supplies the difficulty signal) and with the Bayesian layer (surprise *is* a likelihood/evidence signal; reducing free energy *is* belief updating in disguise). Its great virtue: the signal is **already inside the frozen model**, so the controller adds essentially nothing at inference time beyond reading logits.

## 4. Where it cashes out

- **[[calibration-and-uncertainty]]** (§08) — **semantic entropy** (Kuhn et al., *Nature* 2024) is the rigorous version of "answer-variance as prediction error": cluster samples by meaning, measure entropy over meanings; it detects confabulation far better than raw token entropy. This is the free-energy gate done right.
- **[[advanced-rag]]** and **[[rag-foundations]]** (§04) — **CRAG** (Corrective RAG) and **Self-RAG** *are* active inference: a confidence/retrieval-quality signal triggers fetching (more) evidence to reduce surprise. The PP lens motivates the *trigger*, not just the retriever.
- **[[function-calling-and-tools]]** / **[[agentic-rag-and-environments]]** (§10) — "sample the environment to reduce uncertainty" is exactly uncertainty-triggered tool-calling.
- **[[test-time-compute-scaling]]** (§01) — surprisal is a per-input difficulty estimate, so the free-energy gate is a concrete allocator for compute-optimal scaling.
- **[[jaynes-foundations]]** / **[[evidence-fusion]]** (§08) — minimizing free energy ≈ Bayesian updating; surprise feeds the dB/Kalman evidence-fusion engine.
- **[[dual-process-system12]]** (sibling) — supplies the trigger that decides System-1-vs-System-2; **[[cognitive-architectures]]** (sibling) — high surprise is one concrete *impasse* signal.

## 5. Honest limits

- **The fatal asymmetry: confident hallucinations have LOW surprisal.** This is the central negative result and it strikes at the heart of the metaphor. The model is most dangerous exactly when it is fluent and *unsurprised* by its own fabrication — a made-up citation can have *lower* perplexity than a hedged true statement. So a free-energy gate catches **uncertainty, not falsehood**: it flags *known unknowns*, and is *blind* to confident errors. It must be paired with a **complementary grounding signal** — cross-source/retrieval consistency, an external verifier (L4), semantic entropy over *meanings* rather than tokens — that catches errors the surprise gate misses. Never ship "low surprisal ⇒ correct."
- **Surprisal/entropy are noisy proxies.** Tokenization artifacts, length, formatting, and temperature all move the signal; thresholds rarely transfer across task families (the inbox's open question). Each domain may need its own calibrated precision threshold, undermining a single universal gate.
- **Active inference costs real tokens.** Variance-based error needs K samples (K× cost) and retrieval/tool-calls add latency; the savings only materialize if high-surprise inputs are a *minority* and the gate amortizes the cost across many cheap low-surprise inputs.
- **The FEP is, by its critics' account, unfalsifiable / overly general.** Friston's principle is so broad it "explains" almost any adaptive system, which makes it a *generative metaphor* here, not a derivation. We borrow its *engineering skeleton* (sense surprise → update-or-act, gated by precision); we do not claim a frozen LLM literally minimizes variational free energy.
- **No genuine top-down generative model.** Real predictive processing has a hierarchical *generative* model issuing predictions downward; a frozen LLM's "prediction" is just next-token likelihood, not a structured world-model emitting precision-weighted expectations across levels. The hierarchy mapping (L0–L7 as cortical levels) is suggestive, not mechanistic.

## 6. Source

- A. Clark, *Surfing Uncertainty* (2016); R. Rao & D. Ballard, "Predictive Coding in the Visual Cortex," *Nature Neuroscience* (1999); J. Hohwy, *The Predictive Mind* (2013) — predictive processing. *Not in `Books/`*; foundational theoretical neuroscience.
- K. Friston, "The Free-Energy Principle: A Unified Brain Theory?" *Nature Reviews Neuroscience* (2010); Friston et al., active-inference corpus — FEP & active inference. (**caveat**: criticized as overly general / hard to falsify.)
- *Free Energy Principle and Active Inference in Neural Language Models* — CEUR-WS Vol-3923, Paper 3.
- *Free Energy Heuristics: Fast-and-Frugal Cognition as Active Inference* — arXiv:2606.15877.
- *An Introduction to Predictive Processing Models of Perception and Decision-Making* — Wiley, *Topics in Cognitive Science*, doi:10.1111/tops.12704.
- L. Kuhn, Y. Gal, S. Farquhar, "Semantic Entropy: Detecting Hallucinations..." *Nature* (2024) — variance-over-meanings as the rigorous error signal (**the fix for the low-surprisal-hallucination caveat**).
- CRAG (*Corrective Retrieval-Augmented Generation*, arXiv:2401.15884) and Self-RAG (arXiv:2310.11511) — uncertainty-triggered retrieval = active inference.

## Connections

- Sibling cog-sci docs: [dual-process-system12](dual-process-system12.md) (this supplies its trigger signal), [cognitive-architectures](cognitive-architectures.md) (surprise as an impasse), [global-workspace-and-blackboard](global-workspace-and-blackboard.md) (surprise decides when to convene specialists).
- Technique docs this informs: [calibration-and-uncertainty](../08_probabilistic_bayesian_layer/calibration-and-uncertainty.md) (semantic entropy), [advanced-rag](../04_retrieval_augmentation/advanced-rag.md) (CRAG/Self-RAG = active inference), [rag-foundations](../04_retrieval_augmentation/rag-foundations.md), [function-calling-and-tools](../10_tool_use_and_agents/function-calling-and-tools.md), [agentic-rag-and-environments](../10_tool_use_and_agents/agentic-rag-and-environments.md), [test-time-compute-scaling](../01_inference_time_reasoning/test-time-compute-scaling.md).
- Bayesian link: [jaynes-foundations](../08_probabilistic_bayesian_layer/jaynes-foundations.md), [evidence-fusion](../08_probabilistic_bayesian_layer/evidence-fusion.md), [confidence-in-decibels](../08_probabilistic_bayesian_layer/confidence-in-decibels.md).
- §16 metaphor: [jaynes-robot-inference-engine](../16_metaphors_and_analogies/jaynes-robot-inference-engine.md) (free-energy minimization ≈ Bayesian plausible reasoning; surprise as evidence).
- §14 systems: [operating-systems](../14_systems_software_lessons/operating-systems.md) (surprise-triggered retrieval ↔ page-fault → fetch from backing store).
- Realized in §17: the surprise-gated **route**/**verify**/**retrieve** branches of [composition-and-control-loop](../17_synthesis_architecture/composition-and-control-loop.md).
- [inspiration bank](../16_metaphors_and_analogies/inspiration-bank.md)