#!/usr/bin/env python3
"""Contact sheet of the packed URP sets: python3 -I contact_sheet.py [out.jpg] [id ...]

Per material: BaseColor (alpha over grey checker), Normal, Roughness (1 - MetallicSmoothness.A),
and a 2x2-tiled lit swatch (GGX, sun 35 deg elevation from top-left, sky ambient, view from above)
that shows normal strength, roughness response and tiling seams.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "out" / "materials"
T = 200


def s2l(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def l2s(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def load(p, size):
    im = Image.open(p)
    w, h = im.size
    s = size / max(w, h)
    return np.asarray(im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)).astype(np.float32) / 255


def checker(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return np.where(((yy // 16) + (xx // 16)) % 2 == 0, 0.45, 0.55)[..., None] * np.ones(3)


def lit(base, nrm, ms, alpha):
    alb = s2l(base[..., :3])
    n = nrm[..., :3] * 2 - 1
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-6
    met, ao, sm = ms[..., 0], ms[..., 1], ms[..., 3]
    r = np.clip(1 - sm, 0.04, 1)
    el, az = np.radians(35), np.radians(135)
    L = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])   # +y = up in image (GL)
    V = np.array([0.0, 0.0, 1.0])
    H = (L + V) / np.linalg.norm(L + V)
    ndl = np.clip(n @ L, 0, 1)
    ndv = np.clip(n @ V, 1e-3, 1)
    ndh = np.clip(n @ H, 0, 1)
    a2 = (r * r) ** 2
    D = a2 / (np.pi * (ndh ** 2 * (a2 - 1) + 1) ** 2)
    k = (r + 1) ** 2 / 8
    G = ndl / (ndl * (1 - k) + k) * ndv / (ndv * (1 - k) + k)
    F0 = 0.04 * (1 - met[..., None]) + alb * met[..., None]
    F = F0 + (1 - F0) * (1 - float(V @ H)) ** 5
    spec = (D * G)[..., None] * F / (4 * np.maximum(ndl * ndv, 1e-3))[..., None]
    sun = 3.0
    diff = alb * (1 - met[..., None])
    col = (diff + spec * np.pi) * (ndl * sun)[..., None] + (diff * 0.55 + F0 * 0.45 * (1 - r[..., None] * 0.6)) * ao[..., None]
    col = col / (1 + col) * 1.25
    out = l2s(col)
    if alpha is not None:
        out = out * alpha[..., None] + checker(*out.shape[:2]) * (1 - alpha[..., None])
    return out


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith(".jpg") else OUT / "contact_sheet.jpg"
    ids = [a for a in sys.argv[1:] if not a.endswith(".jpg")]
    mats = []
    for j in sorted(OUT.glob("*/*.json")):
        d = json.loads(j.read_text())
        if "files" in d and "roughness" in d and (not ids or d["id"] in ids):
            mats.append((j.parent, d))
    order = ["asphalt", "concrete", "sandstone", "pavers", "galvanized_steel", "brushed_steel", "painted_steel", "rubber",
             "desert_sand", "road_paint", "gravel", "rusty_steel", "steel_grating", "concrete_kerb", "plaster_render",
             "epoxy_floor", "aluminium_cladding", "cracked_asphalt_patch", "dirt_decal", "oil_stain", "palm_bark"]
    mats.sort(key=lambda x: order.index(x[1]["id"]) if x[1]["id"] in order else 99)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    per_row, gap, lab = 2, 16, 20
    cell_w = 4 * T + 3 * 2
    rows = (len(mats) + per_row - 1) // per_row
    sheet = Image.new("RGB", (per_row * cell_w + (per_row - 1) * gap, rows * (T + lab + 8) + 24), (24, 26, 30))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 4), "TatweerXR UAE remaster - URP material sets   columns: BaseColor | Normal (GL) | Roughness | lit 2x2 tile (sun 35deg)",
            fill=(235, 235, 235), font=font)
    for i, (d, j) in enumerate(mats):
        x0 = (i % per_row) * (cell_w + gap)
        y0 = 24 + (i // per_row) * (T + lab + 8)
        f = j["files"]
        base = load(d / f["BaseColor"]["file"], T)
        nrm = load(d / f["Normal"]["file"], T)
        ms = load(d / f["MetallicSmoothness"]["file"], T)
        alpha = base[..., 3] if base.shape[2] == 4 else None
        b = base[..., :3] if alpha is None else base[..., :3] * alpha[..., None] + checker(*base.shape[:2]) * (1 - alpha[..., None])
        rough = np.repeat((1 - ms[..., 3])[..., None], 3, 2)
        tiles = [b, nrm[..., :3], rough]
        if j["resolution"][0] == j["resolution"][1]:
            half = T // 2
            sb, sn, sm = (load(d / f[k]["file"], half) for k in ("BaseColor", "Normal", "MetallicSmoothness"))
            sa = sb[..., 3] if sb.shape[2] == 4 else None
            l = lit(sb, sn, sm, sa)
            tiles.append(np.tile(l, (2, 2, 1)))
        else:
            tiles.append(lit(base, nrm, ms, alpha))
        for c, t in enumerate(tiles):
            im = Image.fromarray((np.clip(t, 0, 1) * 255).astype(np.uint8))
            canvas = Image.new("RGB", (T, T), (40, 42, 46))
            canvas.paste(im, ((T - im.width) // 2, (T - im.height) // 2))
            sheet.paste(canvas, (x0 + c * (T + 2), y0 + lab))
        src = j["source"].get("asset") or j["source"].get("recipe", "procedural")
        tile = j["tile_size_m"]
        tile_s = f"{tile[0]}x{tile[1]} m" if isinstance(tile, list) else f"{tile} m"
        dr.text((x0 + 2, y0 + 3), f"{j['id']}", fill=(255, 220, 120), font=font)
        dr.text((x0 + 170, y0 + 4), f"{src} | tile {tile_s} | {j['resolution'][0]}x{j['resolution'][1]} | "
                f"R {j['roughness']['output_stats']['p5']:.2f}-{j['roughness']['output_stats']['p95']:.2f}",
                fill=(210, 210, 210), font=small)
    sheet.save(out, quality=90)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
