#!/usr/bin/env python3
"""Build the canonical research/ document manifest + scaffold the directory tree.

Single source of truth: every authoring worker reads its group's slice of this
manifest; verify_research.py checks every listed doc exists & is non-empty.

GROUPS schema: (group_dir, doc_template_type, findings_result_index_or_None, [(filename, one_line_desc), ...])
  - doc_template_type: technique | metaphor | prior-art | overview | source
  - findings_result_index: index into the 11-element `result` list of the banked
    workflow findings that seeds this group (None = seeded from papers/repos/books/knowledge).
"""
import json, os

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
RESEARCH = os.path.join(ROOT, "research")

GROUPS = [
    ("00_overview", "overview", None, [
        ("executive-summary.md", "frozen core + augmentation stack; top recommendations"),
        ("the-thesis.md", "'intelligence as an outer loop'; why inference-time beats retraining for fast gains"),
        ("taxonomy-map.md", "the full flat technique-family tree/table (the map of everything)"),
        ("cost-quality-cheatsheet.md", "one-table ROI ranking for quick technique selection"),
        ("glossary.md", "terms & acronyms"),
    ]),
    ("01_inference_time_reasoning", "technique", None, [
        ("chain-tree-graph-of-thought.md", "CoT, Zero-shot-CoT, ToT, GoT, KGoT, MCTS/RAP, AlphaMath"),
        ("test-time-compute-scaling.md", "Snell compute-optimal, o1/R1 paradigm, difficulty-adaptive, latency-aware"),
        ("self-improvement-loops.md", "ReAct, Reflexion, Self-Refine + Huang caveat, SCoRe"),
        ("self-consistency-and-ensembles.md", "Self-Consistency, ReASC adaptive stop, Debate, Mixture-of-Agents"),
        ("decomposition-and-prompt-as-program.md", "Least-to-Most, PAL, Self-Ask, Plan-and-Solve"),
    ]),
    ("02_parameter_efficient_overlays", "technique", None, [
        ("peft-overview.md", "cheap swappable weight-deltas vs full retrain; the 'no full retrain' boundary"),
        ("lora-qlora.md", "LoRA, QLoRA (on-disk papers); low-rank subspace hypothesis"),
        ("adapters-prefix-llama-adapter.md", "Adapters, Prefix-Tuning, LLaMA-Adapter; unified PEFT view"),
        ("when-overlays-vs-pure-inference.md", "decision: when a tiny trained overlay beats staying inference-only"),
        ("model-knowledge-editing.md", "ROME, MEMIT, knowledge-neuron, MEND/SERAC; surgical weight edits (boundary case) + risks"),
    ]),
    ("03_activation_representation_engineering", "technique", 0, [
        ("steering-vectors.md", "CAA (on-disk), ITI, RepE, ActAdd; activation space as a programmable interface"),
        ("task-and-function-vectors.md", "task vectors, function vectors, in-context vectors"),
        ("sae-and-feature-steering.md", "sparse autoencoders, feature-level control"),
        ("representation-engineering-survey.md", "unifying view + risks (anti-steerability, brittleness, side-effects)"),
    ]),
    ("04_retrieval_augmentation", "technique", 1, [
        ("rag-foundations.md", "classic RAG, chunking, embeddings, rerankers"),
        ("advanced-rag.md", "HyDE, Self-RAG, CRAG, RAPTOR, GraphRAG, fusion/rerank"),
        ("rag-as-virtual-memory.md", "the OS-paging analogy (working set, prefetch, eviction)"),
        ("semantic-and-response-caching.md", "embedding-keyed whole-answer cache (GPTCache-style); page-cache-for-answers"),
    ]),
    ("05_memory_and_continual", "technique", 2, [
        ("long-term-memory-architectures.md", "MemGPT/Letta, Generative Agents, EM-LLM, episodic memory"),
        ("memory-as-knowledge-graph.md", "Wizard/Cognos: structured, linked, defeasible memory + spreading activation"),
        ("consolidation-and-decay.md", "experience replay, consolidation, Ebbinghaus decay, Hebbian edges"),
        ("continual-learning-without-retrain.md", "'learning' via memory writes & procedure compilation vs weight updates"),
        ("case-based-and-analogical-reasoning.md", "retrieve past reasoning traces/solved cases; Buffer-of-Thoughts; analogical transfer"),
    ]),
    ("06_decoding_and_speed", "technique", 3, [
        ("quantization-and-formats.md", "GGUF/GGML, llama.cpp, AWQ, GPTQ, bitsandbytes, EXL2, K-quants; quality<->VRAM<->speed"),
        ("serving-and-throughput.md", "vLLM/PagedAttention, SGLang, TGI, continuous batching, tensor/pipeline parallel, offload"),
        ("speculative-and-parallel-decoding.md", "speculative decoding, Medusa, EAGLE, lookahead"),
        ("guided-and-constrained-decoding.md", "grammar/JSON-constrained, logit biasing, structured outputs"),
        ("contrastive-decoding.md", "DoLa, contrastive decoding (factuality without retrain)"),
        ("kv-cache-and-prompt-cache.md", "KV cache, prompt caching (TLB/page-cache analogy), StreamingLLM"),
    ]),
    ("06b_long_context_without_retraining", "technique", 3, [
        ("position-interpolation-and-yarn.md", "RoPE scaling, Position Interpolation, NTK-aware, YaRN (tiny adapt step -- flag like PEFT)"),
        ("training-free-extension.md", "Self-Extend (grouped attention), LM-Infinite, attention-sinks/StreamingLLM, dynamic-NTK"),
        ("long-context-retrieval-and-recall.md", "lost-in-the-middle, needle-in-haystack eval, chunk-and-route vs native long-ctx"),
    ]),
    ("07_neurosymbolic_and_verification", "technique", 4, [
        ("program-aided-and-solvers.md", "PAL, Logic-LM, ProbLog bridge (Cognos), SAT/SMT/CAS offload"),
        ("self-verification.md", "CoVe, process reward models, verifier-reranking"),
        ("type-checking-as-verification.md", "compiler analogy: a 'type system'/grammar for reasoning"),
        ("argumentation-and-defeasible.md", "Wizard: defeaters, grounded extensions, AGM belief revision"),
    ]),
    ("08_probabilistic_bayesian_layer", "technique", 5, [
        ("jaynes-foundations.md", "plausible reasoning, product/sum rules, MaxEnt, decibels of evidence"),
        ("calibration-and-uncertainty.md", "calibration, semantic entropy, conformal prediction, selective prediction"),
        ("evidence-fusion.md", "Kalman/Bayesian fusion (Cognos FusionVerdict, Wizard evidence_fusion)"),
        ("confidence-in-decibels.md", "the dB scale as the model's know-what-you-don't-know signal + abstention"),
    ]),
    ("09_prompt_program_optimization", "technique", 6, [
        ("auto-prompting.md", "APE, OPRO, automatic prompt search"),
        ("dspy-and-compile.md", "DSPy (programs you compile), signatures/optimizers"),
        ("textgrad-and-gradient-of-text.md", "TextGrad, textual backprop; prompts as differentiable programs"),
    ]),
    ("10_tool_use_and_agents", "technique", 7, [
        ("function-calling-and-tools.md", "tool/function calling, code interpreter, JSON-schema returns"),
        ("agent-loops.md", "ReAct loops, planner-executor, the cognitive_pulse controller pattern"),
        ("agentic-rag-and-environments.md", "agents over retrieval/environments; safety & sandboxing"),
        ("guardrails-and-safety-filtering.md", "input/output validation, Llama-Guard/NeMo, jailbreak & prompt-injection defense, PII/tool gating"),
    ]),
    ("11_routing_cascades_ensembles", "technique", 8, [
        ("model-routing.md", "RouteLLM, metacognitive System-1/2 routing, difficulty-aware dispatch"),
        ("cascades-and-frugality.md", "FrugalGPT, cascades, escalate-on-low-confidence"),
        ("mixture-of-agents.md", "MoA layered ensembles; when ensembling pays"),
        ("skill-and-adapter-routing.md", "LoRA hot-swap routing, LoRAHub, S-LoRA, mixture-of-LoRA-experts; pick the skill not the model"),
    ]),
    ("12_context_management", "technique", 9, [
        ("prompt-compression.md", "LLMLingua, selective context, gist/ICAE compression"),
        ("context-reducer-lab-lessons.md", "Keep/Compact/Digest/Artifact/Omit, OperationIntent, prompt economics"),
        ("working-set-and-eviction.md", "register-allocation & paging analogy: context slots, eviction, prefetch"),
    ]),
    ("13_cognitive_science_framings", "metaphor", 10, [
        ("dual-process-system12.md", "Kahneman System 1/2 -> fast path vs deliberation"),
        ("global-workspace-and-blackboard.md", "GWT, blackboard, Society of Mind -> multi-agent orchestration"),
        ("predictive-processing-free-energy.md", "predictive coding, free-energy/active inference -> surprise-driven compute"),
        ("cognitive-architectures.md", "ACT-R, SOAR (procedures, impasses) -> the control layer"),
    ]),
    ("14_systems_software_lessons", "technique", None, [
        ("operating-systems.md", "paging<->RAG, scheduler/cgroups<->token budget, interrupts/syscalls<->tools, OOM<->eviction"),
        ("linux-kernel.md", "eBPF<->runtime verified skills, LKMs<->hot-plug skills, namespaces<->isolation, RCU, VFS"),
        ("compilers.md", "parse/reason/render, IR-SSA<->thought-IR, passes<->pruning, JIT+PGO<->memoized reasoning, regalloc, types"),
    ]),
    ("15_prior_art_local_repos", "prior-art", None, [
        ("cognos.md", "dual-role orchestration, FusionVerdict, dB belief engine, ontology, ProbLog, blackboard"),
        ("wizard-erasmus.md", "the full cognitive-tool inventory (with file paths) as a reference implementation"),
        ("context-reducer-lab.md", "context-pack, prompt-reduce strategies, prototype-first, workflow-batch"),
        ("what-is-already-built-vs-missing.md", "gap analysis: what these repos prove vs what's left to build"),
    ]),
    ("16_metaphors_and_analogies", "metaphor", None, [
        ("jaynes-robot-inference-engine.md", "the reasoning robot; consistency desiderata as design constraints"),
        ("physics-and-games.md", "Feynman path-integral over reasoning paths; von Neumann/Morgenstern verification-as-game"),
        ("time-and-mind.md", "Bergson duree<->latency-aware; Camus/Sisyphus<->bounded rationality & abstention"),
        ("myth-literature-and-magic.md", "Greek myth, Edda, Castaneda, Lem, Alice/Oz: framings for memory, agents, transformation"),
        ("inspiration-bank.md", "running list of cross-domain metaphors mapped to concrete mechanisms"),
    ]),
    ("17_synthesis_architecture", "overview", None, [
        ("proposed-architecture.md", "THE layered design: frozen core + augmentation stack (L0-L7); how every layer composes"),
        ("cheap-wins-first.md", "ROI-ordered roadmap (Zero-shot-CoT -> SC@N=4 -> CoVe -> memory -> routing -> steering)"),
        ("composition-and-control-loop.md", "the outer loop: admit->route->assemble->reason->verify->fuse->decide->write-memory->emit"),
        ("open-problems.md", "6 unresolved issues (self-correction limits, steering brittleness, eval-under-stacking, cost, staleness, interference)"),
    ]),
    ("18_evaluation_and_measurement", "technique", None, [
        ("benchmarks-and-tasks.md", "MMLU/GSM8K/BBH/GPQA/HumanEval/IFEval/LongBench; what each measures; contamination & saturation"),
        ("ab-testing-and-ablations.md", "per-layer ablations, paired A/B over a fixed query set, seed variance, 'gains aren't additive'"),
        ("calibration-and-selective-eval.md", "Brier/ECE, reliability diagrams, risk-coverage / accuracy-on-answered curves"),
        ("cost-quality-and-latency-eval.md", "tokens/$/latency accounting, Pareto front, the ROI-cheatsheet methodology made reproducible"),
        ("regression-harness.md", "golden-set + snapshot harness so an augmentation can't silently regress; LLM-as-judge caveats"),
    ]),
    ("_sources", "source", None, [
        ("reading-list.md", "curated best papers/articles with URLs (top-10 + extensions)"),
        ("book-acquisition.md", "the vetted free OS/kernel/compiler .txt sources downloaded into Books/"),
        ("bibliography.md", "full reference list across all docs"),
    ]),
]

def main():
    docs = []
    groups_meta = {}
    for gdir, gtype, inbox_idx, files in GROUPS:
        os.makedirs(os.path.join(RESEARCH, gdir), exist_ok=True)
        groups_meta[gdir] = {
            "type": gtype,
            "inbox_index": inbox_idx,
            "inbox_file": ("_inbox/%s.json" % gdir) if inbox_idx is not None else None,
            "doc_count": len(files),
        }
        for fname, desc in files:
            docs.append({
                "group": gdir,
                "file": fname,
                "path": "%s/%s" % (gdir, fname),
                "type": gtype,
                "desc": desc,
                "inbox_index": inbox_idx,
            })
    # extra scaffold dirs
    for d in ["_brief", "_inbox", "_sources"]:
        os.makedirs(os.path.join(RESEARCH, d), exist_ok=True)
    for sub in ["operating_systems", "linux_kernel", "compilers"]:
        os.makedirs(os.path.join(ROOT, "Books", sub), exist_ok=True)

    manifest = {
        "total_docs": len(docs),
        "group_count": len(GROUPS),
        "groups": groups_meta,
        "docs": docs,
    }
    os.makedirs(os.path.join(RESEARCH, "_brief"), exist_ok=True)
    out = os.path.join(RESEARCH, "_brief", "DOC_MANIFEST.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    print("wrote %s" % out)
    print("total docs: %d across %d groups" % (len(docs), len(GROUPS)))
    findings_groups = [g for g, m in groups_meta.items() if m["inbox_index"] is not None]
    print("findings-backed groups (%d): %s" % (len(findings_groups), ", ".join(findings_groups)))

if __name__ == "__main__":
    main()
