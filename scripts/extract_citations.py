#!/usr/bin/env python3
"""Pull every doc's `## Sources` (or `## Source`) section into ONE file so the
bibliography worker reads a single aggregate instead of 75 docs through its context.
Also tallies arXiv IDs / URLs for a quick coverage signal.
"""
import json, os, re

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
RESEARCH = os.path.join(ROOT, "research")
MANIFEST = os.path.join(RESEARCH, "_brief", "DOC_MANIFEST.json")
OUT = os.path.join(RESEARCH, "_sources", "_raw_citations.txt")

HEAD = re.compile(r"^#{2,4}\s+sources?\b", re.I)
NEXT = re.compile(r"^#{1,4}\s+")
ARXIV = re.compile(r"arxiv[:\s/]*\d{4}\.\d{4,5}", re.I)
URL = re.compile(r"https?://\S+")

def section(text):
    lines = text.splitlines()
    out, grab = [], False
    for ln in lines:
        if HEAD.match(ln):
            grab = True
            continue
        if grab and NEXT.match(ln) and not HEAD.match(ln):
            grab = False
        if grab:
            out.append(ln)
    return "\n".join(out).strip()

def main():
    docs = json.load(open(MANIFEST, encoding="utf-8"))["docs"]
    blocks, n_arxiv, n_url, n_with = [], 0, 0, 0
    for d in docs:
        p = os.path.join(RESEARCH, d["group"], d["file"])
        if not os.path.exists(p):
            continue
        t = open(p, encoding="utf-8").read()
        sec = section(t)
        if sec:
            n_with += 1
            n_arxiv += len(ARXIV.findall(sec))
            n_url += len(URL.findall(sec))
            blocks.append("### %s/%s\n%s\n" % (d["group"], d["file"], sec))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("# Raw Sources sections (aggregated for bibliography.md)\n\n" + "\n".join(blocks))
    print("docs with Sources section : %d" % n_with)
    print("arXiv-id mentions          : %d" % n_arxiv)
    print("URL mentions               : %d" % n_url)
    print("written                    : %s (%d bytes)" % (OUT, os.path.getsize(OUT)))

if __name__ == "__main__":
    main()
