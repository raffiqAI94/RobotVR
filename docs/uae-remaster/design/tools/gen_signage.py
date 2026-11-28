#!/usr/bin/env python3
"""Rebuild signage.md sections 2-3 (glossary + all signs) from the sign tables in the three site documents.
Usage: gen_signage.py <head.md> <notes.md> <tail.md>  (head = section 1 + section 2 intro, notes = reviewer notes, tail = sections 4-5)."""
import re, sys, collections, os
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
SITES = [("adnoc", "ADNOC"), ("civildefence", "Civil Defence"), ("police", "Police")]
head, notes, tail = (open(p).read() for p in sys.argv[1:4])
rows = []
for f, label in SITES:
    s = open(D + f"{f}-zones.md").read()
    sec = s[s.index("## 5. Signage"):s.index("## 6.")]
    for line in sec.split("\n"):
        if re.match(r"\| S-[APC]\d+", line):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            rows.append((label,) + tuple(c[:6]))
gl = collections.OrderedDict()
for site, sid, loc, en, ar, size, status in rows:
    if ar.startswith("—"):
        continue
    en_c = re.sub(r"\s*\([^)]*\)", "", en).strip()
    en_parts = re.split(r" · | / ", en_c); ar_parts = re.split(r" · | / ", ar)
    if len(en_parts) != len(ar_parts):
        en_parts, ar_parts = [en_c], [ar]
    for e, a in zip(en_parts, ar_parts):
        key = (e.strip().upper(), a.strip())
        gl.setdefault(key, dict(en=e.strip(), ids=[]))
        if sid not in gl[key]["ids"]:
            gl[key]["ids"].append(sid)
out = [head, "| # | English | Arabic | Used by | Status |\n|---|---|---|---|---|"]
for i, ((k, a), v) in enumerate(gl.items(), 1):
    out.append(f"| G{i:02d} | {v['en']} | {a} | {', '.join(v['ids'])} | needs fluent reviewer |")
out.append(f"\nThe glossary holds {len(gl)} phrases.\n")
out.append(notes)
out.append("## 3. All signs\n")
cnt = collections.Counter(r[0] for r in rows)
out.append(f"There are {len(rows)} signs in total: {cnt['ADNOC']} at ADNOC, {cnt['Civil Defence']} at Civil Defence and {cnt['Police']} at Police. Locations are scene coordinates (x, z). Mounting follows the site docs: on an existing object, on unreachable ground, or outside the NavMesh volume. **No new sign post stands on reachable ground.**\n")
for idx, (f, label) in enumerate(SITES, 1):
    out.append(f"### 3.{idx} {label}\n")
    out.append("| Id | Location / mount | English | Arabic | Size m | Status |\n|---|---|---|---|---|---|")
    for site, sid, loc, en, ar, size, status in rows:
        if site == label:
            out.append(f"| {sid} | {loc} | {en} | {ar} | {size} | {status} |")
    out.append("")
out.append(tail)
open(D + "signage.md", "w").write("\n".join(out))
print(len(rows), "signs,", len(gl), "phrases")
