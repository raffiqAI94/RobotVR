#!/usr/bin/env python3
"""Soot streak decal (V-045, training tower): original work generated locally (no third-party source).

RGBA 512 x 1024 (u across the opening, v upwards from the lintel). Colour: warm black-brown soot. Alpha: darkest just
above the lintel, fading upwards with a noisy plume edge and a narrowing column, so fire-training windows read as used.
Run: python3 -I soot_decal.py <out_materials_dir>
"""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

out = Path(sys.argv[1]) / "soot_decal"; out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(20261128)
W, H = 512, 1024
u = (np.arange(W) + .5) / W; v = (np.arange(H) + .5) / H          # image row 0 = top; v here runs top -> bottom
U, V = np.meshgrid(u, v)
up = 1 - V                                                           # 0 at the lintel (bottom of the image), 1 at the top
def noise(scale, sigma):
    n = rng.random((H // scale + 2, W // scale + 2)).astype(np.float32)
    n = np.kron(n, np.ones((scale, scale), np.float32))[:H, :W]
    return gaussian_filter(n, sigma, mode="wrap")
n1, n2 = noise(16, 10), noise(4, 3)
plume = (n1 - n1.mean()) / (n1.std() + 1e-6) * .08 + (n2 - n2.mean()) / (n2.std() + 1e-6) * .03
width = .46 - .22 * up + plume                                       # half-width of the soot column, narrowing upwards
edge = np.clip((width - np.abs(U - .5 + plume * .5)) / .12, 0, 1)
fade = np.clip(1 - up, 0, 1) ** 1.6                                  # dense at the lintel, gone at the top
alpha = np.clip(edge * fade * (.85 + plume * 1.5), 0, 1)
alpha[-6:, :] *= np.linspace(0, 1, 6)[::-1, None] * 0 + 1            # keep full density at the lintel line
col = np.empty((H, W, 3), np.float32)
col[...] = (38, 33, 29)
col += (n2[..., None] - .5) * 18
img = np.dstack([np.clip(col, 0, 255), alpha * 255]).astype(np.uint8)
Image.fromarray(img, "RGBA").save(out / "soot_decal_BaseColor.png")
(out / "soot_decal.json").write_text(json.dumps({
    "id": "soot_decal", "tile_size_m": 1.0, "spec_material": False,
    "source": {"provider": "procedural (local recipe)", "recipe": "RemasterPipeline/materials/soot_decal.py", "seed": 20261128,
               "licence": "original work generated for this project"},
    "usage": "wall decal above fire-training openings (multiply x2, GroundDecal shader without quad fade)"}, indent=1))
print("soot_decal written", img.shape, "alpha mean %.2f" % alpha.mean())
