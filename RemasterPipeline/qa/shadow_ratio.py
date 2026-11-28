#!/usr/bin/env python3
"""Sun/shadow contrast of the ground in fixed views (V-021 check).

For each fixed-view PNG, the bottom third of the frame (ground band) is converted to linear luminance and split into
two clusters (1-D k-means, initialised at the 15th and 85th percentile); the report is shadow_mean / sun_mean.
Lower = more contrast. Compare the same view across captures; the absolute value depends on the materials in view.

  shadow_ratio.py Captures/<labelA> [Captures/<labelB> ...] [--site adnoc]
"""
import sys, json, pathlib
import numpy as np
from PIL import Image

def lin(c):
    c = c / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)

def ratio(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    h = a.shape[0]
    g = a[2 * h // 3:, :, :]
    L = lin(g) @ np.array([.2126, .7152, .0722])
    L = L.ravel()
    lo, hi = np.percentile(L, 15), np.percentile(L, 85)
    for _ in range(30):
        m = L < (lo + hi) / 2
        if m.all() or (~m).all():
            break
        lo, hi = L[m].mean(), L[~m].mean()
    sh_rgb = lin(g).reshape(-1, 3)[L < (lo + hi) / 2].mean(0)
    warm = sh_rgb[0] / max(sh_rgb[2], 1e-6)      # shadow R/B: >1 warm, <1 cool/lavender
    return lo / hi, warm

site = sys.argv[sys.argv.index("--site") + 1] if "--site" in sys.argv else None
args = [x for i, x in enumerate(sys.argv[1:], 1) if not x.startswith("--") and sys.argv[i - 1] != "--site"]
rows = {}
for cap in args:
    root = pathlib.Path(cap) / "unity"
    for p in sorted(root.glob("*/*.png")):
        if "_atlas" in p.name or "_ptz" in p.name or (site and p.parent.name != site):
            continue
        r, w = ratio(p)
        rows.setdefault(p.parent.name + "/" + p.stem, {})[pathlib.Path(cap).name] = (round(r, 3), round(w, 3))
names = [pathlib.Path(c).name for c in args]
print("%-32s " % "view (shadow/sun, shadow R/B)" + " ".join("%-18s" % n for n in names))
for v, d in rows.items():
    print("%-32s " % v + " ".join("%-18s" % ("%.3f  %.2f" % d[n] if n in d else "-") for n in names))
