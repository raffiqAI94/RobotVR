#!/usr/bin/env python3
"""Summarise benchmark runs under Captures/<label>/perf-*/perf/bench.json into markdown tables (means over runs).
   perf_summary.py <label> [<label> ...]
Groups by site and by the run folder's role (perf-<site>-<baseline|candidate>-<n> from evidence-all.sh,
perf-<low|ultra>-<n> from p5-profiles.sh). Production columns come from production.csv (read-only watch)."""
import csv, json, pathlib, statistics, sys
DEV = pathlib.Path(__file__).resolve().parents[2]
rows = {}
for label in sys.argv[1:]:
    for b in sorted((DEV / "Captures" / label).glob("perf-*/perf/bench.json")):
        name = b.parent.parent.name.split("-")[1:]          # [site, who, n] or [quality, n]
        d = json.loads(b.read_text())
        prod = list(csv.DictReader(open(b.parent / "production.csv"))) if (b.parent / "production.csv").is_file() else []
        pf = [int(r["prod_measured_fps"]) for r in prod if r["prod_measured_fps"].isdigit()]
        heads = max([int(r["prod_headsets"] or 0) for r in prod if r.get("prod_headsets", "").isdigit()] or [0])
        for s in d["sites"]:
            role = name[1] if len(name) == 3 else name[0]
            key = (s["site"], role, s.get("quality", "std"))
            rows.setdefault(key, []).append({"fps": s["fps"], "work95": s["workMs"]["p95"], "work50": s["workMs"]["p50"],
                "cpu50": s["cpuMainThreadMs"]["p50"], "draws": s["drawCalls"]["p50"], "tris": s["triangles"]["p50"],
                "over25": s["framesOver25ms"], "mb": s["reservedMB"], "throttled": s["throttled"],
                "prodmin": min(pf) if pf else None, "prodmean": statistics.mean(pf) if pf else None, "heads": heads, "commit": d["commit"][:7]})
m = lambda v: statistics.mean(v) if v else float("nan")
print("| site | build | preset | runs | fps | work p50 / p95 ms | CPU main p50 ms | draw calls | triangles | frames > 25 ms | reserved MB | production fps mean / min | headsets |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
order = {"adnoc": 0, "civildefence": 1, "police": 2}
for key in sorted(rows, key=lambda k: (order.get(k[0], 9), k[1] != "baseline", k[2])):
    r = rows[key]
    pm = [x["prodmean"] for x in r if x["prodmean"] is not None]; pn = [x["prodmin"] for x in r if x["prodmin"] is not None]
    print("| %s | %s (%s) | %s | %d | %.2f | %.2f / %.2f | %.2f | %.0f | %.2fM | %.0f | %.0f | %s | %d |" % (
        key[0], "original" if key[1] == "baseline" else "remaster", ",".join(sorted({x["commit"] for x in r})), key[2], len(r),
        m([x["fps"] for x in r]), m([x["work50"] for x in r]), m([x["work95"] for x in r]), m([x["cpu50"] for x in r]),
        m([x["draws"] for x in r]), m([x["tris"] for x in r]) / 1e6, m([x["over25"] for x in r]), m([x["mb"] for x in r]),
        ("%.1f / %d" % (m(pm), min(pn))) if pn else "—", max(x["heads"] for x in r)))
