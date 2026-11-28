#!/usr/bin/env python3
"""Texture sets for the people kit (skin_*, eye_*, fabric_*), Unity URP Lit conventions of RemasterPipeline/out/materials.

    python3 -I RemasterPipeline/blender/recipes/people/tools/make_textures.py [id ...]

Writes RemasterPipeline/out/materials/<id>/{<id>_BaseColor.png, <id>_Normal.png (optional), <id>_MetallicSmoothness.png, <id>.json}
  BaseColor  sRGB RGB.  Normal  linear, tangent space, OpenGL / Y+.  MetallicSmoothness  linear RGBA: R metallic,
  G restrained occlusion, B metallic copy, A smoothness (library convention, see out/materials/manifest.json).
Sources:
  * MakeHuman CC0 data (RemasterPipeline/people/src/...): skins and garments are re-coloured here (colour transfer /
    luminance detail on a new base colour), so no source colourway or print survives; areas outside the UV islands
    (where MakeHuman put its "makehuman.org" watermark) are filled with the base colour. 0..1 UVs (tile_size_m 1).
  * procedural sets (hi-vis knit, reflective tape, glove knit, cap twill): numpy, fixed seeds, metric UVs.
Deterministic: same inputs -> identical PNG bytes. Downloaded files are only read as image/text data.
"""
import sys, json, hashlib
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CORE = ROOT / "RemasterPipeline/people/src/makehuman_core_a8bc2d5/files"
SYSA = ROOT / "RemasterPipeline/people/src/makehuman_system_assets/extracted"
OUT = ROOT / "RemasterPipeline/out/materials"
TODAY = "2026-11-28"
MH_CORE = {"provider": "MakeHuman (makehumancommunity.org)", "licence": "CC0 1.0 Universal (public domain dedication)",
           "licence_evidence": "https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.md (section C: bundled assets are CC0) + LICENSE.ASSETS.md",
           "downloaded": TODAY}
MH_SYS = dict(MH_CORE, pack="MakeHuman system assets (CC0)",
              pack_url="https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip",
              pack_sha256="b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107",
              licence_evidence="https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html (every item listed CC0) + packs/makehuman_system_assets.json (license: CC0 per asset)")


# ---------------------------------------------------------------- helpers

def s2l(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def l2s(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def load(p):
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.float64) / 255.0


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def uv_mask(obj_path, size, group=None, dilate=6):
    """Coverage of the OBJ's UV faces (optionally only faces of OBJ group `group`), rasterised at size x size."""
    vt, faces, g = [], [], None
    for line in open(obj_path, encoding="utf-8", errors="replace"):
        if line.startswith("vt "):
            p = line.split(); vt.append((float(p[1]), float(p[2])))
        elif line.startswith("g "):
            g = line.split()[1] if len(line.split()) > 1 else None
        elif line.startswith("f ") and (group is None or g == group):
            idx = []
            for t in line.split()[1:]:
                q = t.split("/")
                if len(q) > 1 and q[1]:
                    idx.append(int(q[1]) - 1)
            if len(idx) >= 3:
                faces.append(idx)
    im = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(im)
    for f in faces:
        d.polygon([(vt[i][0] * size, (1 - vt[i][1]) * size) for i in f], fill=255)
    m = np.asarray(im) > 0
    if dilate:
        m = ndimage.binary_dilation(m, iterations=dilate)
    return m


def masked_blur(x, m, sigma):
    mm = m.astype(np.float64)
    num = ndimage.gaussian_filter(x * mm, sigma)
    den = ndimage.gaussian_filter(mm, sigma)
    return num / np.maximum(den, 1e-6)


def normal_from_height(h, strength):
    """Tangent-space normal (OpenGL Y+: green up = +v) from a height map in [0, 1]; strength in texels per unit."""
    gy, gx = np.gradient(h * strength)          # rows go down the image = -v
    n = np.dstack([-gx, gy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n


def pack_normal(n):
    return np.clip((n * .5 + .5) * 255 + .5, 0, 255).astype(np.uint8)


def write_set(mid, base_srgb, ms, normal=None, meta=None):
    d = OUT / mid
    d.mkdir(parents=True, exist_ok=True)
    files = {}

    def save(kind, arr, mode):
        p = d / ("%s_%s.png" % (mid, kind))
        Image.fromarray(arr, mode).save(p, optimize=False, compress_level=6)
        files[kind] = {"file": p.name, "sha256": sha(p), "bytes": p.stat().st_size,
                       "colour_space": "sRGB" if kind == "BaseColor" else "linear"}
    save("BaseColor", np.clip(base_srgb * 255 + .5, 0, 255).astype(np.uint8), "RGB")
    save("MetallicSmoothness", np.clip(ms * 255 + .5, 0, 255).astype(np.uint8), "RGBA")
    if normal is not None:
        save("Normal", pack_normal(normal), "RGB")
    lin = s2l(base_srgb).reshape(-1, 3).mean(0)
    j = {"id": mid, "spec_material": False, "kit": "people (RemasterPipeline/blender/recipes/people)",
         "resolution": list(base_srgb.shape[1::-1]), "power_of_two": True,
         "colour_spaces": {k: v["colour_space"] for k, v in files.items()},
         "conventions": "BaseColor sRGB; Normal linear tangent space OpenGL/Y+ (Unity: import as Normal map, no flip); "
                        "MetallicSmoothness linear RGBA: R metallic, G restrained occlusion, B metallic copy, A smoothness "
                        "(URP Lit Smoothness Source = Metallic Alpha)",
         "mean_base_colour_srgb": [round(float(x), 3) for x in l2s(lin)],
         "files": files, "generator": "RemasterPipeline/blender/recipes/people/tools/make_textures.py", "generated": TODAY}
    j.update(meta or {})
    (d / (mid + ".json")).write_text(json.dumps(j, indent=1))
    print("%-26s %s %s" % (mid, j["resolution"], j["mean_base_colour_srgb"]))


# ---------------------------------------------------------------- skins (colour transfer of MakeHuman skins)

SKINS = {
    # id: (source skin folder/file, target mean colour sRGB 0-255, contrast factor)
    "skin_medium_a": ("young_caucasian_male/young_lightskinned_male_diffuse.png", (172, 122, 92), 1.05),
    "skin_tan_a": ("middleage_caucasian_male/middleage_lightskinned_male_diffuse.png", (186, 140, 108), 1.0),
    "skin_brown_a": ("young_african_male/young_darkskinned_male_diffuse.png", (132, 90, 66), .95),
}


def make_skin(mid):
    rel, target, contrast = SKINS[mid]
    src = SYSA / "skins" / rel
    rgb = load(src)
    size = rgb.shape[0]
    m = uv_mask(CORE / "3dobjs" / "base.obj", size, group="body", dilate=10)
    lab = cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2LAB).astype(np.float64)
    tl = cv2.cvtColor((np.array([[target]], np.float32) / 255), cv2.COLOR_RGB2LAB)[0, 0].astype(np.float64)
    out = np.empty_like(lab)
    for c in range(3):
        v = lab[..., c][m]
        mu = v.mean()
        if c == 0:
            dev = (lab[..., 0] - mu) * (tl[0] / max(mu, 1)) * contrast
            out[..., 0] = tl[0] + np.where(dev > 0, 18 * np.tanh(dev / 18), 32 * np.tanh(dev / 32))   # soft-clip palms/highlights
        else:
            out[..., c] = tl[c] + (lab[..., c] - mu) * .9
    out[~m] = tl
    base = np.clip(cv2.cvtColor(out.astype(np.float32), cv2.COLOR_LAB2RGB).astype(np.float64), 0, 1)
    lum = s2l(base) @ np.array([.2126, .7152, .0722])
    # smoothness: skin .36-.44 (slightly glossier where darker/redder: lips, creases are darker); no metal
    a = out[..., 1]
    sm = np.clip(.36 + .04 * np.clip((a - tl[1]) / 10, -1, 1) + .02 * np.clip((tl[0] - out[..., 0]) / 20, -1, 1), .3, .5)
    hp = ndimage.gaussian_filter(lum, 1.0) - ndimage.gaussian_filter(lum, 6.0)
    ao = np.clip(1 + 4 * np.minimum(hp, 0), .75, 1)                 # restrained cavity occlusion from the albedo detail
    ms = np.dstack([np.zeros_like(sm), ao, np.zeros_like(sm), sm])
    h = ndimage.gaussian_filter(lum, 1.2)
    h = (h - ndimage.gaussian_filter(h, 8)) * 6 + .5                 # fine pores/wrinkles only
    nrm = normal_from_height(np.clip(h, 0, 1), 6.0)
    nrm[~m] = (0, 0, 1)
    write_set(mid, base, ms, nrm, {
        "tile_size_m": 1, "tile_size_basis": "0..1 UVs of the MakeHuman hm08 base mesh (UV0 of the body faces); tiling 1",
        "source": dict(MH_SYS, asset="skins/" + rel, asset_sha256=sha(src)),
        "adjustments": "Lab colour transfer to mean sRGB %s (L contrast x%.2f, deviations soft-clipped +18/-32 L*, a/b x0.9); outside the body UV islands "
                       "(incl. the source watermark strip) filled with the mean colour; smoothness .30-.50 from redness/"
                       "darkness; restrained cavity AO and fine normal from albedo high-pass" % (list(target), contrast)})


# ---------------------------------------------------------------- garments (luminance detail on a new base colour)

GARMENTS = {
    # id: (garment folder, target sRGB 0-255, detail contrast, pre-blur sigma (px, removes prints/stripes), smoothness)
    "fabric_coverall_blue": ("male_casualsuit03", (46, 78, 128), .75, 9.0, .22),
    "fabric_police_khaki": ("male_casualsuit03", (176, 158, 118), .7, 9.0, .2),
    "fabric_navy_rescue": ("male_casualsuit05", (30, 40, 60), .8, 2.0, .24),
    "fabric_police_navy": ("male_casualsuit03", (36, 44, 60), .75, 9.0, .22),
}


def make_garment(mid):
    folder, target, contrast, pre, smooth = GARMENTS[mid]
    d = SYSA / "clothes" / folder
    src = d / (folder + "_diffuse.png")
    rgb = load(src)
    size = rgb.shape[0]
    m = uv_mask(d / (folder + ".obj"), size, dilate=8)
    lum = s2l(rgb) @ np.array([.2126, .7152, .0722])
    if pre:
        lum = masked_blur(lum, m, pre)
    local = masked_blur(lum, m, 40)
    det = np.clip((lum + .01) / (local + .01), .45, 1.7) ** contrast
    tgt = s2l(np.array(target) / 255.0)
    base = l2s(tgt[None, None, :] * det[..., None])
    base[~m] = l2s(tgt)
    aop = d / (folder + "_ao.png")
    ao = np.asarray(Image.open(aop).convert("L").resize((size, size), Image.BILINEAR), dtype=np.float64) / 255 if aop.exists() else np.ones((size, size))
    ao_r = 1 - .5 * (1 - ao)
    ao_r[~m] = 1
    sm = np.clip(smooth + .05 * (det - 1), .1, .4)
    ms = np.dstack([np.zeros_like(sm), ao_r, np.zeros_like(sm), sm])
    npth = d / (folder + "_normal.png")
    meta_n = "none"
    nrm = None
    if npth.exists():
        n = load(npth) * 2 - 1
        n = cv2.resize(n, (size, size), interpolation=cv2.INTER_LINEAR) if n.shape[0] != size else n
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
        n[~m] = (0, 0, 1)
        nrm = n
        # MakeHuman garments are authored/baked in Blender (OpenGL, Y+); a height-vs-AO correlation test was inconclusive
        # (|r| < .03 for casualsuit03/05, +.1 for Y+ on casualsuit01), so the source convention is kept as is.
        meta_n = "source normal map kept as OpenGL/Y+ (MakeHuman/Blender authoring convention)"
    write_set(mid, base, ms, nrm, {
        "tile_size_m": 1, "tile_size_basis": "0..1 UVs of the MakeHuman garment %s (UV0); tiling 1" % folder,
        "source": dict(MH_SYS, asset="clothes/%s (diffuse, normal, ao)" % folder, asset_sha256={p.name: sha(p) for p in (src, npth, aop) if p.exists()}),
        "adjustments": "new base colour sRGB %s x luminance detail (source luminance pre-blurred %.1f px to drop prints/stripes, "
                       "divided by its 40 px local mean, clamped .45-1.7, ^%.2f); no source colours or prints kept; outside the "
                       "UV islands (incl. watermark) = base colour; occlusion G = 1 - .5 (1 - source AO); smoothness %.2f +- detail; "
                       "normal: %s" % (list(target), pre, contrast, smooth, meta_n)})


# ---------------------------------------------------------------- eyes

def make_eye(mid="eye_brown"):
    src = SYSA / "eyes" / "materials" / "brown_eye.png"
    im = Image.open(src).convert("RGBA")
    a = np.asarray(im, dtype=np.float64) / 255
    rgb = a[..., :3] * a[..., 3:] + (1 - a[..., 3:]) * np.array([.85, .82, .8])   # transparent rim -> sclera tone
    base = np.clip(rgb * .92, 0, 1)                                                  # sclera never pure white
    sm = np.full(base.shape[:2], .88)
    ms = np.dstack([np.zeros_like(sm), np.ones_like(sm), np.zeros_like(sm), sm])
    write_set(mid, base, ms, None, {
        "tile_size_m": 1, "tile_size_basis": "0..1 UVs of the MakeHuman low-poly eye proxy; tiling 1",
        "source": dict(MH_SYS, asset="eyes/materials/brown_eye.png", asset_sha256=sha(src)),
        "adjustments": "alpha flattened onto a sclera tone, x0.92; smoothness .88 (wet cornea)"})


# ---------------------------------------------------------------- procedural fabrics (metric UVs)

def tile_noise(size, sigma, seed):
    r = np.random.default_rng(seed)
    n = r.standard_normal((size, size))
    n = ndimage.gaussian_filter(n, sigma, mode="wrap")
    return (n - n.mean()) / (n.std() + 1e-9)


def knit(size, period, seed):
    """Tileable knit / mesh height field: rows of interlocking loops (period in texels, must divide size)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    u = 2 * np.pi * x / period; v = 2 * np.pi * y / period
    loops = np.abs(np.sin(u + .5 * np.sin(v))) * (.6 + .4 * np.cos(v) ** 2)
    return np.clip(loops + .08 * tile_noise(size, 1.2, seed), 0, 1.2) / 1.2


def make_proc(mid):
    if mid == "fabric_hivis_yellow":
        size, tile = 1024, .3
        h = knit(size, 16, 11)
        holes = (h < .18).astype(float)
        col = np.array([.80, .88, .16])                        # fluorescent yellow-green (albedo-limited)
        n = tile_noise(size, 24, 12)
        base = col[None, None] * (1 - .06 * holes[..., None]) * (1 + .01 * n[..., None])
        sm = .34 - .06 * holes
        note = "fluorescent yellow-green polyester mesh knit (period 4.7 mm), dirt-free"
    elif mid == "fabric_reflective_silver":
        size, tile = 512, .2
        bead = tile_noise(size, .7, 21)
        seg = (np.mgrid[0:size, 0:size][1] % 128 < 3).astype(float)   # segmented tape: 3-texel gaps every 5 cm
        h = .5 + .05 * bead - .3 * seg
        col = np.array([.62, .63, .64])
        base = col[None, None] * (1 + .02 * bead[..., None]) * (1 - .4 * seg[..., None])
        sm = .62 - .25 * seg
        note = "retro-reflective glass-bead tape look (grey, fine bead noise, segment gaps every 50 mm); Unity Lit is not retro-reflective"
    elif mid == "fabric_glove_grey":
        size, tile = 512, .16
        h = knit(size, 8, 31)
        n = tile_noise(size, 10, 32)
        col = np.array([.36, .37, .38])
        base = col[None, None] * (.9 + .18 * h[..., None]) * (1 + .015 * n[..., None])
        sm = .18 + .05 * h
        note = "knitted work glove, grey, fine knit (period 2.5 mm)"
    elif mid == "fabric_cap_white":
        size, tile = 512, .25
        y, x = np.mgrid[0:size, 0:size].astype(np.float64)
        tw = .5 + .5 * np.sin(2 * np.pi * (x + y) / 8)           # 2/1 twill diagonal
        n = tile_noise(size, 16, 41)
        h = tw * .7 + .3 * tile_noise(size, 1, 42) * .2 + .15
        col = np.array([.86, .86, .84])
        base = col[None, None] * (.95 + .05 * tw[..., None]) * (1 + .008 * n[..., None])
        sm = .24 + .03 * tw
        note = "white cotton twill cap cover"
    else:
        raise KeyError(mid)
    h = np.clip(h, 0, 1)
    nrm = normal_from_height(h, 2.0)
    ms = np.dstack([np.zeros_like(sm), np.ones_like(sm), np.zeros_like(sm), sm])
    write_set(mid, np.clip(base, 0, 1), ms, nrm, {
        "tile_size_m": tile, "tile_size_basis": "procedural; metric UV0 (box projection, 1 UV unit = 1 m): material tiling = 1 / tile_size_m",
        "source": {"provider": "procedural (original project work)", "licence": "original project work",
                   "generator": "make_textures.py::make_proc('%s'), fixed numpy seeds" % mid},
        "adjustments": note})


ALL = list(SKINS) + list(GARMENTS) + ["eye_brown", "fabric_hivis_yellow", "fabric_reflective_silver", "fabric_glove_grey", "fabric_cap_white"]


def main(ids):
    for mid in ids or ALL:
        if mid in SKINS:
            make_skin(mid)
        elif mid in GARMENTS:
            make_garment(mid)
        elif mid.startswith("eye_"):
            make_eye(mid)
        else:
            make_proc(mid)


if __name__ == "__main__":
    main(sys.argv[1:])
