#!/usr/bin/env python3
"""Split the banked 11-area workflow findings into one _inbox/<group>.json per
findings-backed group, so each authoring worker reads ONLY its slice (never the
240 KB blob through anyone's context).

Reads the group->result-index map from DOC_MANIFEST.json (single source of truth).
"""
import json, os, glob

ROOT = r"C:\Users\Oleh\Documents\GitHub\Neural_Networks_Articles"
RESEARCH = os.path.join(ROOT, "research")
INBOX = os.path.join(RESEARCH, "_inbox")
MANIFEST = os.path.join(RESEARCH, "_brief", "DOC_MANIFEST.json")

def find_findings():
    pat = os.path.join(r"C:\Users\Oleh\AppData\Local\Temp\claude",
                       "C--Users-Oleh-Documents-GitHub-Neural-Networks-Articles",
                       "**", "w3sph7jtk.output")
    hits = glob.glob(pat, recursive=True)
    hits = [h for h in hits if os.path.getsize(h) > 1000]
    return sorted(hits)[-1] if hits else None

def main():
    os.makedirs(INBOX, exist_ok=True)
    with open(MANIFEST, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    src = find_findings()
    if not src:
        print("ERROR: findings file w3sph7jtk.output not found")
        return
    print("findings source:", src)
    with open(src, "r", encoding="utf-8") as fh:
        env = json.load(fh)
    result = env.get("result")
    if not isinstance(result, list):
        print("ERROR: envelope.result is not a list:", type(result).__name__)
        return
    print("areas in result:", len(result))

    index_md = ["# _inbox index (findings-backed groups)\n",
                "Each authoring worker reads ONLY its group's file below.\n"]
    written = 0
    for gdir, meta in manifest["groups"].items():
        idx = meta.get("inbox_index")
        if idx is None:
            continue
        if idx >= len(result):
            print("WARN: group %s wants result[%d] but only %d areas" % (gdir, idx, len(result)))
            continue
        area = result[idx]
        outp = os.path.join(INBOX, gdir + ".json")
        with open(outp, "w", encoding="utf-8") as fh:
            json.dump(area, fh, indent=2, ensure_ascii=False)
        title = area.get("area") or area.get("title") or area.get("key") or "?"
        size = os.path.getsize(outp)
        print("  wrote %-44s <- result[%d]  (%d bytes)  %s" % (gdir + ".json", idx, size, title[:60]))
        index_md.append("- **%s** <- result[%d]  (%d bytes) — %s" % (gdir, idx, size, title))
        written += 1

    with open(os.path.join(INBOX, "_INDEX.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(index_md) + "\n")
    print("done: %d inbox files written to %s" % (written, INBOX))

if __name__ == "__main__":
    main()
