#!/usr/bin/env python3
"""Mechanical verification of the research/ deliverable (script-first; one report).

Checks (from the plan's Verification section):
  1. Structure  -- every manifest doc exists and is non-empty (word counts).
  2. Grounding  -- each technique/prior-art doc has a Sources/citation section.
  3. Cross-links-- each content doc has a Connections section.
  4. Books      -- acquired OS/kernel/compiler .txt are present.
Judgment checks (grounding accuracy, synthesis quality) remain a human read-pass.
"""
import json, os, glob, re

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
RESEARCH = os.path.join(ROOT, "research")
MANIFEST = os.path.join(RESEARCH, "_brief", "DOC_MANIFEST.json")

def wc(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return len(fh.read().split())
    except OSError:
        return -1

def has(path, *patterns):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            t = fh.read().lower()
        return all(any(p.lower() in t for p in (pat if isinstance(pat, tuple) else (pat,))) for pat in patterns)
    except OSError:
        return False

def main():
    with open(MANIFEST, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)
    docs = manifest["docs"]

    missing, empty, thin, nosrc, nolinks = [], [], [], [], []
    total_words = 0
    present = 0
    for d in docs:
        p = os.path.join(RESEARCH, d["group"], d["file"])
        w = wc(p)
        if w < 0:
            missing.append(d["path"]); continue
        present += 1
        total_words += w
        if w == 0:
            empty.append(d["path"])
        elif w < 250:
            thin.append("%s (%d words)" % (d["path"], w))
        if d["type"] in ("technique", "prior-art", "metaphor"):
            if not has(p, ("source", "reference", "citation", "[", "http")):
                nosrc.append(d["path"])
            if not has(p, ("connection", "see also", "](../", "](..")):
                nolinks.append(d["path"])

    print("=== STRUCTURE ===")
    print("docs in manifest : %d" % len(docs))
    print("present          : %d" % present)
    print("missing          : %d" % len(missing))
    for m in missing: print("   MISSING", m)
    print("empty            : %d" % len(empty))
    for m in empty: print("   EMPTY", m)
    print("thin (<250w)     : %d" % len(thin))
    for m in thin: print("   THIN", m)
    print("total words      : %d  (avg %d/doc)" % (total_words, total_words // max(present, 1)))

    print("\n=== GROUNDING / CROSS-LINKS ===")
    print("docs w/o citation marker  : %d" % len(nosrc))
    for m in nosrc: print("   NO-SRC", m)
    print("docs w/o Connections block: %d" % len(nolinks))
    for m in nolinks: print("   NO-LINKS", m)

    print("\n=== BOOKS (group 14 inputs) ===")
    for sub in ["operating_systems", "linux_kernel", "compilers"]:
        d = os.path.join(ROOT, "Books", sub)
        txts = glob.glob(os.path.join(d, "*.txt")) if os.path.isdir(d) else []
        print("  %-20s %d .txt" % (sub, len(txts)))
    rep = os.path.join(ROOT, "Books", "_fetch_report.txt")
    print("  fetch report:", "present" if os.path.exists(rep) else "MISSING")

    print("\n=== README ===")
    readme = os.path.join(RESEARCH, "README.md")
    print("  README.md:", "present (%d words)" % wc(readme) if os.path.exists(readme) else "MISSING")

    verdict = "PASS" if not missing and not empty else "INCOMPLETE"
    print("\nVERDICT:", verdict)

if __name__ == "__main__":
    main()
