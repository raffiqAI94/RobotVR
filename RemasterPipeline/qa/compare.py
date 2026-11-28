#!/usr/bin/env python3
"""Compare two capture sets image by image: compare.py <setA/unity> <setB/unity> [--json out.json]
Prints PSNR (dB) and mean absolute difference per matching PNG. Identical images report inf."""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image

a, b = Path(sys.argv[1]), Path(sys.argv[2])
out = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
rows = []
for fa in sorted(a.rglob("*.png")):
    fb = b / fa.relative_to(a)
    if not fb.exists():
        rows.append({"file": str(fa.relative_to(a)), "missing": True}); continue
    x = np.asarray(Image.open(fa).convert("RGB"), dtype=np.float32)
    y = np.asarray(Image.open(fb).convert("RGB"), dtype=np.float32)
    if x.shape != y.shape:
        rows.append({"file": str(fa.relative_to(a)), "shape": [x.shape, y.shape]}); continue
    mse = float(np.mean((x - y) ** 2))
    psnr = math.inf if mse == 0 else 10 * math.log10(255 ** 2 / mse)
    changed = float(np.mean(np.any(np.abs(x - y) > 8, axis=2)))
    rows.append({"file": str(fa.relative_to(a)), "psnr": psnr, "mad": float(np.mean(np.abs(x - y))), "changedPx": changed})
for r in rows:
    if "psnr" in r:
        print("%-46s PSNR %6s dB  MAD %5.2f  changed>8: %5.2f%%" % (r["file"], "inf" if r["psnr"] == math.inf else "%.1f" % r["psnr"], r["mad"], r["changedPx"] * 100))
    else:
        print(r)
if out:
    Path(out).write_text(json.dumps(rows, indent=1, default=str))
