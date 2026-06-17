#!/usr/bin/env python3
"""Audit cross-link symmetry. Parse each doc's `## Connections` section for links
to other corpus docs, build the directed graph, and report ASYMMETRIC edges
(A links B but B does not link back A) so a reconciliation worker can add the
missing back-links mechanically — no prose-note parsing needed.

Writes research/_brief/crosslink_gaps.json: [{edit_doc, add_link_to, hint}], where
edit_doc should gain a Connections link to add_link_to.
"""
import json, os, re

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
RESEARCH = os.path.join(ROOT, "research")
MANIFEST = os.path.join(RESEARCH, "_brief", "DOC_MANIFEST.json")
OUT = os.path.join(RESEARCH, "_brief", "crosslink_gaps.json")

CONN = re.compile(r"^#{2,4}\s+connections?\b", re.I)
NEXT = re.compile(r"^#{1,4}\s+")
LINK = re.compile(r"\]\(([^)]+\.md)\)")

def conn_section(text):
    out, grab = [], False
    for ln in text.splitlines():
        if CONN.match(ln):
            grab = True; continue
        if grab and NEXT.match(ln) and not CONN.match(ln):
            grab = False
        if grab:
            out.append(ln)
    return "\n".join(out)

def norm(src_group, target):
    # resolve a relative .md link from a doc in src_group to canonical "group/file"
    target = target.split("#")[0].strip()
    parts = target.replace("\\", "/").split("/")
    parts = [p for p in parts if p not in ("", ".")]
    # strip leading ".." segments, keep the last two meaningful parts
    clean = [p for p in parts if p != ".."]
    if len(clean) >= 2:
        return clean[-2] + "/" + clean[-1]
    if len(clean) == 1:
        return src_group + "/" + clean[0]
    return None

def main():
    docs = json.load(open(MANIFEST, encoding="utf-8"))["docs"]
    valid = {d["group"] + "/" + d["file"] for d in docs}
    edges = {}   # key -> set(targets)
    titles = {}
    for d in docs:
        key = d["group"] + "/" + d["file"]
        titles[key] = d.get("desc", "")
        p = os.path.join(RESEARCH, d["group"], d["file"])
        if not os.path.exists(p):
            continue
        sec = conn_section(open(p, encoding="utf-8").read())
        tgts = set()
        for m in LINK.findall(sec):
            c = norm(d["group"], m)
            if c and c in valid and c != key:
                tgts.add(c)
        edges[key] = tgts

    gaps = []
    for a, tgts in edges.items():
        for b in tgts:
            if a not in edges.get(b, set()):   # b does not link back to a
                gaps.append({"edit_doc": b, "add_link_to": a, "hint": titles.get(a, "")[:80]})

    # group gaps by edit_doc for easier application
    gaps.sort(key=lambda g: g["edit_doc"])
    json.dump(gaps, open(OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    n_docs_present = sum(1 for d in docs if os.path.exists(os.path.join(RESEARCH, d["group"], d["file"])))
    total_edges = sum(len(t) for t in edges.values())
    print("docs parsed         : %d" % n_docs_present)
    print("outbound link edges : %d" % total_edges)
    print("asymmetric gaps     : %d  (-> %s)" % (len(gaps), OUT))
    # how many distinct docs need an edit
    print("docs needing a backlink edit : %d" % len({g["edit_doc"] for g in gaps}))

if __name__ == "__main__":
    main()
