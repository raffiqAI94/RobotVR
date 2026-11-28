#!/usr/bin/env python3
"""Weathering streak decal (V-045, training tower walls): original work generated locally (no third-party source).

RGBA 2048 x 512 (u along the wall, v downwards from a ledge: image row 0 = just under the ledge). Many thin vertical
rain/dust streaks of varying length and density hanging from the ledge line, plus a faint continuous drip band right
under it. Colour: dusty grey-brown. Used as a multiply model decal (GroundDecal shader, _UseQuad 0).
Run: python3 -I streak_decal.py <out_materials_dir>
"""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

out = Path(sys.argv[1]) / "streak_decal"; out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(20261130)
W, H = 2048, 512
alpha = np.zeros((H, W), np.float32)
v = np.arange(H, dtype=np.float32)[:, None] / H                     # 0 under the ledge, 1 at the bottom
for _ in range(260):                                                 # individual streaks
    x = rng.integers(0, W); w = rng.uniform(2, 14); length = rng.uniform(.15, 1.0); strength = rng.uniform(.25, .9)
    xs = np.arange(W, dtype=np.float32)[None, :]
    d = np.minimum(np.abs(xs - x), W - np.abs(xs - x))               # wraps in u (walls are tiled side by side)
    profile = np.exp(-(d / w) ** 2)
    fall = np.clip(1 - v / length, 0, 1) ** 1.4
    alpha = np.maximum(alpha, profile * fall * strength)
band = np.exp(-(v / .05) ** 2) * .55                                  # continuous drip line right under the ledge
alpha = np.maximum(alpha, np.broadcast_to(band, alpha.shape))
noise = gaussian_filter(rng.random((H, W)).astype(np.float32), (6, 1.5), mode="wrap")
alpha = np.clip(alpha * (.75 + .5 * (noise - noise.mean()) / (noise.std() + 1e-6) * .25), 0, 1)
col = np.empty((H, W, 3), np.float32); col[...] = (112, 102, 90)
col += (noise[..., None] - .5) * 20
img = np.dstack([np.clip(col, 0, 255), alpha * 200]).astype(np.uint8)
Image.fromarray(img, "RGBA").save(out / "streak_decal_BaseColor.png")
(out / "streak_decal.json").write_text(json.dumps({
    "id": "streak_decal", "tile_size_m": 1.0, "spec_material": False,
    "source": {"provider": "procedural (local recipe)", "recipe": "RemasterPipeline/materials/streak_decal.py", "seed": 20261130,
               "licence": "original work generated for this project"},
    "usage": "wall weathering below ledges and floor bands (multiply x2, GroundDecal shader without quad fade)"}, indent=1))
print("streak_decal written", img.shape, "alpha mean %.3f" % (alpha.mean() * 200 / 255))
