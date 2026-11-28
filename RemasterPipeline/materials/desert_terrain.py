#!/usr/bin/env python3
"""Desert terrain material for large ground (the 1200 m landscape), deterministic and local.

Base map: a seamless 2048 macro texture covering 120 m (sand tone variation, darker gravel patches, faint wind streaks)
so a kilometre of ground does not show a repeating tile. Detail maps: the CC0 desert_sand set (1.5 m) converted to a
URP detail albedo (grey, mean 0.5 sRGB) and its normal map. Output: RemasterPipeline/out/materials/desert_terrain/.
Run: python3 -I desert_terrain.py <out_materials_dir>
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

out_root = Path(sys.argv[1])
src = out_root / "desert_sand"
out = out_root / "desert_terrain"
out.mkdir(parents=True, exist_ok=True)
N = 2048
rng = np.random.default_rng(20261128)


def periodic_noise(n, cells, rng):
    """Seamless value noise by bicubic upsampling of a periodic random grid (wraps at the edges)."""
    g = rng.random((cells, cells)).astype(np.float32)
    g = np.pad(g, 2, mode="wrap")
    img = Image.fromarray(g).resize(((cells + 4) * n // cells, (cells + 4) * n // cells), Image.BICUBIC)
    a = np.asarray(img, dtype=np.float32)
    o = 2 * n // cells
    return a[o:o + n, o:o + n]


def fbm(n, base, octaves, rng):
    acc = np.zeros((n, n), np.float32); amp = 1.0; total = 0
    for k in range(octaves):
        acc += amp * periodic_noise(n, base * 2 ** k, rng); total += amp; amp *= .5
    acc /= total
    return (acc - acc.min()) / (acc.max() - acc.min())


tone = fbm(N, 4, 3, rng)          # broad tone only: features of 7.5 m and up (finer octaves read as dirt blotches up close)
patch = fbm(N, 8, 4, rng)         # gravel / compacted patches
streak = periodic_noise(N, 128, rng)
streak = sum(np.roll(streak, k * 6, axis=1) for k in range(24)) / 24          # wind streaks: smeared along x, seamless
streak = (streak - streak.min()) / (streak.max() - streak.min())

light_sand = np.array([222, 203, 166], np.float32)
warm_sand = np.array([202, 174, 132], np.float32)   # V-053: a little warmer/darker than 208,184,142 (read uniform from V7)
gravel = np.array([186, 170, 146], np.float32)
t = tone[..., None]
col = light_sand * (1 - t) + warm_sand * t
g = np.clip((patch - .66) * 4, 0, 1)[..., None] * .3
col = col * (1 - g) + gravel * g
col *= (0.985 + 0.03 * streak[..., None])
# V-053: very broad brightness variation (~60 m features, +-4 %) so elevated views do not read as one flat carpet
broad = periodic_noise(N, 2, np.random.default_rng(20261129))
broad = (broad - broad.min()) / (broad.max() - broad.min())
col *= (0.96 + 0.08 * broad[..., None])
base = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")
base.save(out / "desert_terrain_BaseColor.png")

# Flat-ish macro normal and rough, non-metal mask (R metallic 0, A smoothness ~0.08)
Image.fromarray(np.full((256, 256, 3), (128, 128, 255), np.uint8)).save(out / "desert_terrain_Normal.png")
ms = np.zeros((256, 256, 4), np.uint8); ms[..., 1] = 255; ms[..., 3] = 20
Image.fromarray(ms, "RGBA").save(out / "desert_terrain_MetallicSmoothness.png")

# Detail albedo from the CC0 sand: luminance, mean moved to 128 (URP detail x2 in linear expects sRGB 0.5 = neutral)
sand = np.asarray(Image.open(src / "desert_sand_BaseColor.png").convert("RGB"), np.float32)
lum = sand @ np.array([.2126, .7152, .0722], np.float32)
# High-pass: keep the grain (features under ~10 cm), drop the source's darker metre-scale patches (they read as dirt).
from scipy.ndimage import gaussian_filter
# V-004 (re-review all-step5): the 48 px / x1.8 version had a standard deviation of 6 grey levels and read as a blur at
# 100 %: keep only the fine grain (sigma 16 px = ~1.2 cm at the 1.5 m tile) and lift its contrast.
low = gaussian_filter(lum.astype(np.float32), sigma=16, mode="wrap")   # wrap keeps the tile seamless
lum = np.clip(128 + (lum - low) * 3.4, 0, 255).astype(np.uint8)
Image.fromarray(np.stack([lum] * 3, -1), "RGB").save(out / "desert_terrain_DetailAlbedo.png")
Image.open(src / "desert_sand_Normal.png").save(out / "desert_terrain_DetailNormal.png")

meta = {"id": "desert_terrain", "tile_size_m": 120.0, "detail_tile_m": 1.5, "source": "local procedural macro (seed 20261128) + CC0 desert_sand detail (see desert_sand.json)",
        "maps": {"base": "macro 2048 over 120 m", "detail_albedo": "desert_sand luminance, mean 128", "detail_normal": "desert_sand normal"},
        "notes": "URP Lit with _DETAIL_MULX2; base and detail both on metric UV0"}
(out / "desert_terrain.json").write_text(json.dumps(meta, indent=1))
print("desert_terrain written", base.size)
