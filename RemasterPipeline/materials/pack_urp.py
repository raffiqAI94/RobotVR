#!/usr/bin/env python3
"""Pack CC0 / procedural sources into Unity 6 URP Lit texture sets.

Usage:  python3 -I pack_urp.py [id ...]          (default: every material in recipes.json)

Reads   RemasterPipeline/materials/recipes.json and sources/<id>/
Writes  RemasterPipeline/out/materials/<id>/
          <id>_BaseColor.png          sRGB 8-bit RGB (RGBA when the material has an alpha cut-out / decal alpha)
          <id>_Normal.png             linear, tangent space, OpenGL / Y+ (Unity convention), 8-bit RGB
          <id>_MetallicSmoothness.png linear RGBA: R metallic, G occlusion (restrained), B metallic copy, A smoothness
          <id>_Occlusion.png          linear, restrained AO in all channels
          <id>_Height.png             linear 16-bit grey (optional, when the source has displacement)
          <id>.json                   provenance, statistics, adjustments, Unity import + URP material settings
URP Lit (installed URP 17.3) samples metallic from .r, smoothness from .a (Source = Metallic Alpha) and
occlusion from .g, so MetallicSmoothness can also be assigned as the Occlusion Map (saves one texture).
"""
import json, sys, hashlib
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
SRC = HERE / "sources"
OUT = PIPE / "out" / "materials"
SPEC = PIPE.parent / "TatweerXR_UAE_Remaster_Kit" / "specs" / "materials.json"
AO_STRENGTH = 0.5          # restrained: ao_out = 1 - 0.5 * (1 - ao_src)
LOW_KNEE, FLOOR = 40.0, 30.0    # dielectric albedo soft limits (sRGB 0-255, luminance)
HIGH_KNEE, CEIL = 232.0, 240.0


# ---------------------------------------------------------------- colour helpers
def s2l(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def l2s(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def luma_lin(rgb_s):
    return s2l(rgb_s) @ LUMA


def pct(a, ps=(1, 5, 50, 95, 99)):
    a = np.asarray(a, np.float64).ravel()
    return {f"p{p}": round(float(np.percentile(a, p)), 4) for p in ps} | {"mean": round(float(a.mean()), 4)}


# ---------------------------------------------------------------- io
def read(path):
    a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if a is None:
        raise RuntimeError(f"cannot read {path}")
    a = a.astype(np.float32) / (65535.0 if a.dtype == np.uint16 else 255.0)
    if a.ndim == 3 and a.shape[2] == 3:
        a = a[..., ::-1]
    elif a.ndim == 3 and a.shape[2] == 4:
        a = a[..., [2, 1, 0, 3]]
    return np.ascontiguousarray(a)


def gray(a):
    return a if a.ndim == 2 else a[..., 0]


def resize(a, w, h):
    if a.shape[1] == w and a.shape[0] == h:
        return a
    sx, sy = w / a.shape[1], h / a.shape[0]
    if sx < 1 and sy < 1 and abs(1 / sx - round(1 / sx)) < 1e-6:
        return cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)  # integer box downscale: no border effect
    pad = 8  # wrap-pad so resampling stays seamless
    p = np.pad(a, ((pad, pad), (pad, pad)) + ((0, 0),) * (a.ndim - 2), mode="wrap")
    r = cv2.resize(p, (round(p.shape[1] * sx), round(p.shape[0] * sy)), interpolation=cv2.INTER_LANCZOS4)
    px, py = round(pad * sx), round(pad * sy)
    return np.ascontiguousarray(r[py:py + h, px:px + w])


def png8(path, a, mode):
    u = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(u, mode).save(path, compress_level=6)


def png16(path, a):
    cv2.imwrite(str(path), (np.clip(a, 0, 1) * 65535 + 0.5).astype(np.uint16))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- map helpers
def n_from_rgb(a):
    v = a[..., :3] * 2 - 1
    return v / (np.linalg.norm(v, axis=2, keepdims=True) + 1e-8)


def n_to_rgb(v):
    v = v / (np.linalg.norm(v, axis=2, keepdims=True) + 1e-8)
    return v * 0.5 + 0.5


def n_from_height(h, strength):
    """OpenGL / Y+ tangent normal from a height field (row 0 = top of image = v 1)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    v = np.dstack([-dx, dy, np.ones_like(h)])
    return v / np.linalg.norm(v, axis=2, keepdims=True)


def seam_ratio(g):
    g = g.astype(np.float64)
    inner_u = np.abs(g[:, 1:] - g[:, :-1]).mean() + 1e-9
    inner_v = np.abs(g[1:, :] - g[:-1, :]).mean() + 1e-9
    return round(float(np.abs(g[:, 0] - g[:, -1]).mean() / inner_u), 3), \
        round(float(np.abs(g[0, :] - g[-1, :]).mean() / inner_v), 3)


def dilate_colour(rgb, alpha, it=64):
    """Fill transparent texels with nearby opaque colour (avoids dark fringes in mips / alpha clip)."""
    w = (alpha > 0.5).astype(np.float32)
    out = rgb.copy()
    acc_c, acc_w = rgb * w[..., None], w.copy()
    for s in (1, 2, 4, 8, 16, 32, 64):
        c = ndimage.gaussian_filter(acc_c, (s, s, 0), mode="wrap")
        ww = ndimage.gaussian_filter(acc_w, s, mode="wrap")
        fill = (out.sum(2) >= 0) & (w < 0.5) & (ww > 1e-4)
        est = c / np.maximum(ww, 1e-6)[..., None]
        take = fill & (acc_w < 0.5)
        out[take] = est[take]
        acc_c[take] = est[take]
        acc_w[take] = 1
        if acc_w.min() > 0.5:
            break
    return out


def remap_roughness(r, lo, hi, mask=None):
    sel = r[mask] if mask is not None and mask.any() else r.ravel()
    p5, p95 = np.percentile(sel, 5), np.percentile(sel, 95)
    if p5 >= lo - 1e-3 and p95 <= hi + 1e-3:
        return r, None
    spread = min(p95 - p5, hi - lo)
    centre = float(np.clip((p5 + p95) / 2, lo + spread / 2, hi - spread / 2))
    a, b = centre - spread / 2, centre + spread / 2
    out = a + (r - p5) * (b - a) / max(p95 - p5, 1e-6)
    return np.clip(out, 0.02, 1.0), f"roughness remapped p5..p95 {p5:.3f}..{p95:.3f} -> {a:.3f}..{b:.3f} (spec {lo}..{hi})"


def albedo_stats(rgb_s, mask=None):
    Y = l2s(luma_lin(rgb_s)) * 255
    sel = Y[mask] if mask is not None and mask.any() else Y.ravel()
    mean_rgb = (l2s(s2l(rgb_s[mask] if mask is not None and mask.any() else rgb_s.reshape(-1, 3)).mean(0)) * 255)
    return {"luma_srgb": pct(sel), "mean_rgb_srgb": [round(float(x), 1) for x in mean_rgb],
            "frac_luma_50_240": round(float(((sel >= 50) & (sel <= 240)).mean()), 4)}


def scale_albedo_to(rgb_s, target_srgb, mask=None):
    lin = s2l(rgb_s)
    Y = lin @ LUMA
    cur = float(l2s(np.array(Y[mask].mean() if mask is not None else Y.mean())) * 255)
    k = float(s2l(np.array(target_srgb / 255.0))) / float(s2l(np.array(cur / 255.0)))
    k = float(np.clip(k, 0.45, 2.2))
    return l2s(lin * k), f"albedo scaled x{k:.3f} in linear (mean luma sRGB {cur:.1f} -> ~{target_srgb})"


def soft_limit_albedo(rgb_s, mask=None):
    lin = s2l(rgb_s)
    Y = lin @ LUMA
    Ys = l2s(Y) * 255
    new = Ys.copy()
    lo = Ys < LOW_KNEE
    new[lo] = FLOOR + (Ys[lo] / LOW_KNEE) * (LOW_KNEE - FLOOR)
    hi = Ys > HIGH_KNEE
    new[hi] = HIGH_KNEE + (CEIL - HIGH_KNEE) * (1 - np.exp(-(Ys[hi] - HIGH_KNEE) / (CEIL - HIGH_KNEE)))
    if mask is not None:
        new = np.where(mask, new, Ys)
    changed = float((np.abs(new - Ys) > 0.5).mean())
    k = s2l(new / 255.0) / np.maximum(Y, 1e-6)
    return l2s(lin * k[..., None]), changed


# ---------------------------------------------------------------- sources
def find_maps(m):
    d = SRC / m["id"]
    if m["provider"] == "ambientcg":
        e, pre = d / "extracted", f"{m['asset']}_{m['dl']}_"
        f = lambda s: (e / f"{pre}{s}.png") if (e / f"{pre}{s}.png").exists() else None
        return {"color": f("Color"), "normal": f("NormalGL"), "rough": f("Roughness"), "ao": f("AmbientOcclusion"),
                "height": f("Displacement"), "metal": f("Metalness"), "opacity": f("Opacity")}
    if m["provider"] == "polyhaven":
        g = lambda key: (d / f"{m['asset']}_{key}_{m['dl']}.png") if (d / f"{m['asset']}_{key}_{m['dl']}.png").exists() else None
        return {"color": g("diff"), "normal": g("nor_gl"), "rough": g("rough"), "ao": g("ao"), "height": g("disp"),
                "metal": g("metal"), "arm": g("arm"), "opacity": None}
    return {}


# ---------------------------------------------------------------- procedural noise (periodic => tileable)
def fbm(n, beta, seed, kmin=1.0, kmax=None):
    rng = np.random.default_rng(seed)
    k = np.sqrt(np.fft.fftfreq(n)[None, :] ** 2 + np.fft.fftfreq(n)[:, None] ** 2) * n
    amp = np.where(k < kmin, 0, np.power(np.maximum(k, 1e-6), -beta / 2))
    if kmax:
        amp = amp * np.exp(-(k / kmax) ** 2)
    f = np.real(np.fft.ifft2(amp * (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n)))))
    return ((f - f.mean()) / (f.std() + 1e-9)).astype(np.float32)


def scratches(n, count, lmin, lmax, seed, dirs=None, spread=np.pi):
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n), np.float32)
    for _ in range(count):
        x0, y0 = rng.uniform(0, n, 2)
        ang = (rng.choice(dirs) + rng.normal(0, 0.15)) if dirs is not None else rng.uniform(0, spread)
        L = rng.uniform(lmin, lmax)
        bend = rng.normal(0, 0.15)
        t = np.linspace(0, 1, int(L * 2) + 2)
        a = ang + bend * (t - 0.5)
        xs = (x0 + np.cumsum(np.cos(a)) * L / len(t)) % n
        ys = (y0 + np.cumsum(np.sin(a)) * L / len(t)) % n
        np.add.at(img, (ys.astype(int), xs.astype(int)), rng.uniform(0.3, 1.0) * np.sin(np.pi * t) ** 0.5)
    return np.clip(ndimage.gaussian_filter(img, 0.6, mode="wrap") * 3, 0, 1)


def gen_epoxy(n, seed=7101):
    """Self-levelling epoxy garage floor: neutral light grey, satin, with mottling, scuffs, fine scratches."""
    s = n / 2048
    mott = fbm(n, 3.2, seed, kmin=2)                    # large soft colour mottling
    fine = fbm(n, 1.2, seed + 1, kmin=300 * s)          # micro speckle
    peel = fbm(n, 2.0, seed + 2, kmin=250 * s, kmax=650 * s)  # subtle orange-peel, wavelength ~3-8 mm at 2 m tile
    scuff = np.clip(fbm(n, 3.0, seed + 3, kmin=3) - 1.0, 0, None)  # sparse scuff clouds (tyre traffic)
    scuff = scuff / (scuff.max() + 1e-6)
    scr = scratches(n, int(160 * s * s + 40), 15 * s, 90 * s, seed + 4) * 0.6   # few short fine scratches
    base = 168 / 255.0                                   # neutral light grey epoxy, tint per building in Unity
    lin = s2l(np.array(base)) * (1 + 0.025 * mott + 0.008 * fine - 0.05 * scuff - 0.012 * scr)
    rgb = l2s(np.repeat(lin[..., None], 3, 2))
    rough = np.clip(0.27 + 0.025 * mott + 0.08 * scuff + 0.10 * scr + 0.01 * fine, 0.2, 0.45)
    h = 0.5 + 0.02 * peel - 0.04 * scr
    nrm = n_from_height(h, 8.0)
    return rgb, nrm, rough, np.ones((n, n), np.float32), np.clip(h, 0, 1), None


def gen_oil(n, seed=7202):
    """Oil / fluid drip stain decal (1 m): dark core, diffuse halo, glossier than asphalt."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    blob = np.zeros((n, n), np.float32)
    for (cx, cy, r) in [(0.5, 0.52, 0.22)] + [(0.5 + rng.normal(0, 0.12), 0.5 + rng.normal(0, 0.12), rng.uniform(0.04, 0.1)) for _ in range(6)]:
        blob = np.maximum(blob, np.clip(1 - np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r, 0, 1))
    warp = fbm(n, 2.6, seed, kmin=2)
    dens = np.clip(blob * 1.6 + 0.35 * warp - 0.45, 0, 1)
    edge_fade = np.clip(np.minimum.reduce([xx, yy, 1 - xx, 1 - yy]) / 0.08, 0, 1)
    alpha = np.clip(ndimage.gaussian_filter(dens, 3 * n / 1024) ** 0.8 * edge_fade, 0, 1)
    core = np.clip((alpha - 0.55) / 0.45, 0, 1)
    tex = fbm(n, 1.5, seed + 1, kmin=30)
    col = np.array([56, 50, 44], np.float32) / 255 * (1 + 0.08 * tex[..., None]) * (1 - 0.18 * core[..., None])
    rgb = np.clip(col, 0, 1)
    rough = np.clip(0.55 - 0.22 * core - 0.03 * tex, 0.3, 0.6)
    nrm = np.dstack([np.zeros((n, n)), np.zeros((n, n)), np.ones((n, n))]).astype(np.float32)
    return rgb, nrm, rough, np.ones((n, n), np.float32), None, alpha


def derive_sand_drift(m, n, adj):
    """Wind-blown sand accumulation decal along kerbs / wall bases, built from the packed desert_sand set.
    U tiles (repeat along the edge), V = distance from the edge (v = 0 at the edge, clamp)."""
    base = OUT / m["from"]
    bj = json.loads((base / f"{m['from']}.json").read_text())
    rd = lambda k: np.asarray(Image.open(base / bj["files"][k]["file"])).astype(np.float32) / 255
    col, nm, ms = rd("BaseColor"), rd("Normal"), rd("MetallicSmoothness")
    hh = cv2.imread(str(base / bj["files"]["Height"]["file"]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
    src_n = col.shape[0]
    rs = lambda a: resize(a, n, n)
    rgb, nrm, msr, height = rs(col[..., :3]), rs(nm[..., :3]), rs(ms), rs(hh)
    nrm = n_from_rgb(nrm)
    yy = np.mgrid[0:n, 0:n][0].astype(np.float32) / n            # 0 at top row
    v = 1.0 - yy                                                  # image bottom = v 0 = the edge
    lowf = fbm(n, 3.0, 9301, kmin=1, kmax=12)
    midf = fbm(n, 2.0, 9302, kmin=6, kmax=60)
    reach = 0.42 + 0.12 * lowf                                     # drift reaches 0.3-0.55 of the decal height
    dens = np.clip(1 - v / np.maximum(reach, 0.1) + 0.18 * midf, 0, 1)
    alpha = np.clip(dens ** 1.4 * 1.15, 0, 1)
    alpha *= np.clip((1 - v) / 0.06, 0, 1)                         # fade before the far border
    rough = 1.0 - msr[..., 3]
    adj.append(f"derived from packed {m['from']} ({src_n}px, {bj['tile_size_m']} m) resampled to {n}px; alpha = edge "
               "gradient (reach 0.30-0.55 of height) broken up by seeded periodic fBm; U tiles, V clamps")
    meta = {"provider": "derived (local recipe) from CC0 source", "recipe": "pack_urp.py::derive_sand_drift",
            "derived_from_material": m["from"], "derived_from_asset": bj["source"].get("asset"),
            "licence": "CC0 1.0 (source) + original procedural mask", "source_json": bj["source"].get("source_json")}
    return {"rgb": rgb, "nrm": nrm, "rough": rough, "metal": np.zeros((n, n), np.float32), "ao": np.ones((n, n), np.float32),
            "height": height, "alpha": alpha}, meta


# ---------------------------------------------------------------- material-specific steps
def remove_centre_joints(F, adj):
    """Concrete: the source has sawn joints at the tile edges AND through the centre (1 m spacing at 2 m tile).
    Replace the centre cross with joint-free bands copied from a quarter-tile offset (feathered), so joints are
    only on the tile edges (2 m spacing). Vertical band copies the same rows, so the horizontal broom grooves continue."""
    n = F["rgb"].shape[0]
    nx = np.abs(F["nrm"][..., 0]).mean(0)
    ny = np.abs(F["nrm"][..., 1]).mean(1)
    win = slice(n // 2 - n // 16, n // 2 + n // 16)
    cx = win.start + int(np.argmax(nx[win]))
    cy = win.start + int(np.argmax(ny[win]))
    hw, fe = max(8, n // 128), max(4, n // 256)
    shift = n // 4
    idx = np.arange(n)
    for axis, c in ((1, cx), (0, cy)):
        d = np.abs(idx - c).astype(np.float32)
        w1 = np.clip((hw + fe - d) / fe, 0, 1)
        w = w1[None, :] if axis == 1 else w1[:, None]
        for k in ("rgb", "nrm", "rough", "metal", "ao", "height"):
            if F.get(k) is None:
                continue
            src = np.roll(F[k], -shift, axis)
            ww = w if F[k].ndim == 2 else w[..., None]
            F[k] = F[k] * (1 - ww) + src * ww
    F["nrm"] = F["nrm"] / np.linalg.norm(F["nrm"], axis=2, keepdims=True)
    adj.append(f"centre control-joint cross removed (column {cx}, row {cy}, band +/-{hw}px feathered {fe}px, copied from a "
               f"{shift}px offset); remaining sawn joints lie on the tile edges -> 2 m joint spacing")


def painted_steel_fix(m, F, adj):
    """Keep small chips, fill large chips/rust runs with nearby paint, then neutralise the paint colour."""
    rgb, metal, n = F["rgb"], F["metal"], F["rgb"].shape[0]
    hsv = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    rust = (hsv[..., 1] > 50) & (hsv[..., 0] < 30) & (hsv[..., 2] < 210)
    wear = ndimage.binary_dilation((metal > 0.5) | rust, iterations=2)
    before = float(wear.mean())
    lab, num = ndimage.label(wear)
    areas = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, num + 1))
    keep_px = 0.0006 * n * n
    big = [i + 1 for i, a in enumerate(areas) if a > keep_px]
    rng = np.random.default_rng(1234)
    filled = 0
    for c in sorted(big, key=lambda i: -areas[i - 1]):
        reg = ndimage.binary_dilation(lab == c, iterations=4)
        best, best_cov = None, 1e9
        for _ in range(300):
            dy, dx = rng.integers(0, n, 2)
            cov = np.roll(wear, (dy, dx), (0, 1))[reg].mean()
            if cov < best_cov:
                best, best_cov = (dy, dx), cov
            if cov == 0:
                break
        w = np.clip(ndimage.gaussian_filter(reg.astype(np.float32), 2.0, mode="wrap") * 1.6, 0, 1)
        for k in ("rgb", "nrm", "rough", "metal", "ao", "height"):
            if F.get(k) is None:
                continue
            src = np.roll(F[k], best, (0, 1))
            ww = w if F[k].ndim == 2 else w[..., None]
            F[k] = F[k] * (1 - ww) + src * ww
        wear = np.where(reg, np.roll(wear, best, (0, 1)), wear)
        filled += 1
    F["metal"] = np.clip(F["metal"], 0, 1)
    F["metal"] = np.where(F["metal"] > 0.5, F["metal"], 0.0)
    adj.append(f"wear reduced: {filled} chip/rust regions larger than {keep_px:.0f} px replaced with paint texture "
               f"copied from a chip-free offset of the same map (feathered); wear coverage {before:.3f} -> {float(wear.mean()):.3f}")
    # neutralise paint colour (dielectric, low saturation, bright)
    rgb = F["rgb"]
    hsv = cv2.cvtColor((np.clip(rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    paint = (F["metal"] < 0.5) & ~((hsv[..., 1] > 50) & (hsv[..., 0] < 30) & (hsv[..., 2] < 210))
    lin = s2l(rgb)
    Y = lin @ LUMA
    tgt = float(s2l(np.array(m["paint_neutral_srgb"] / 255.0)))
    # calm the low-frequency mottling of the coating (keeps chips' halos and fine texture, removes cloudy stains)
    Yp = np.where(paint, Y, Y[paint].mean())
    low = ndimage.gaussian_filter(Yp, 24, mode="wrap")
    Y = np.where(paint, Y - 0.6 * (low - Y[paint].mean()), Y)
    adj.append("paint low-frequency mottling (gaussian sigma 24 px) reduced by 60% for a maintained coating")
    k = tgt / float(Y[paint].mean())
    neutral = np.repeat((Y * k)[..., None], 3, 2)
    F["rgb"] = np.where(paint[..., None], l2s(neutral), rgb)
    F["paint_mask"] = paint.astype(np.float32)
    adj.append(f"paint desaturated to neutral grey and scaled to mean sRGB {m['paint_neutral_srgb']} (x{k:.3f} linear) "
               "so a Unity Base Color tint sets the coating colour; exposed metal and residual rust keep their colour")


def road_paint_strip(m, F, adj, info):
    """Extract one marking stripe (V = along the line) as a 256 x 2048 strip; paint neutral white."""
    a = F["alpha"]
    prof = a.mean(0)
    on = prof > 0.5
    runs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            runs.append((i, j))
            i = j
        else:
            i += 1
    info["stripes_found_px"] = runs
    # pick the stripe whose coverage along V is most continuous (well-maintained line)
    best = max(runs, key=lambda r: (a[:, r[0]:r[1]].mean(), r[1] - r[0]))
    w = best[1] - best[0]
    W = 256 if w <= 232 else 512
    c = (best[0] + best[1]) // 2
    cols = np.arange(c - W // 2, c + W // 2) % a.shape[1]
    for k in ("rgb", "nrm", "rough", "metal", "ao", "height", "alpha"):
        if F.get(k) is not None:
            F[k] = np.ascontiguousarray(F[k][:, cols])
    # keep only the chosen stripe (neighbours may intrude into the crop)
    lab, num = ndimage.label(F["alpha"] > 0.05)
    mid = lab[:, W // 2 - 4: W // 2 + 4]
    ids = [x for x in np.unique(mid) if x > 0]
    keep = np.isin(lab, ids)
    F["alpha"] = F["alpha"] * ndimage.binary_dilation(keep, iterations=3)
    info["stripe_width_px"] = int(w)
    info["strip_px"] = [W, a.shape[0]]
    adj.append(f"one stripe ({w}px wide, columns {best[0]}-{best[1]}) cropped to a {W}x{a.shape[0]} strip: "
               "U across the line incl. ragged edges, V along the line (tiles in V)")
    paint = F["alpha"] > 0.5
    lin = s2l(F["rgb"])
    Y = lin @ LUMA
    k = float(s2l(np.array(m.get("paint_neutral_srgb", 226) / 255.0))) / float(Y[paint].mean())
    F["rgb"] = l2s(np.repeat((Y * k)[..., None], 3, 2))
    adj.append(f"paint desaturated to neutral white, mean sRGB {m.get('paint_neutral_srgb', 226)} (x{k:.3f}); yellow via Unity tint")


# ---------------------------------------------------------------- main per material
def process(m, spec_ranges):
    mid, prov = m["id"], m["provider"]
    od = OUT / mid
    od.mkdir(parents=True, exist_ok=True)
    adj, info = [], {}
    N = m["out_res"]
    if prov == "derived":
        F, src_meta = derive_sand_drift(m, N, adj)
        src_rough = F["rough"].copy()
        normal_check = None
    elif prov == "procedural":
        rgb, nrm, rough, ao, height, alpha = (gen_epoxy if mid == "epoxy_floor" else gen_oil)(N)
        metal = np.full((N, N), float(m["metallic"]), np.float32)
        src_rough = rough.copy()
        src_meta = {"provider": "procedural (local recipe)", "recipe": f"pack_urp.py::{'gen_epoxy' if mid == 'epoxy_floor' else 'gen_oil'}",
                    "licence": "original work generated for this project", "seed": 7101 if mid == "epoxy_floor" else 7202}
        F = {"rgb": rgb, "nrm": nrm, "rough": rough, "metal": metal, "ao": ao, "height": height, "alpha": alpha}
        normal_check = None
    else:
        mp = find_maps(m)
        srcj = json.loads((SRC / mid / "source.json").read_text())
        src_meta = {"provider": srcj["provider"], "asset": srcj["asset"], "asset_name": srcj.get("asset_name"),
                    "page_url": srcj["page_url"], "licence": srcj["licence"], "licence_evidence": srcj["licence_evidence"],
                    "downloaded": srcj["downloaded"], "source_json": f"RemasterPipeline/materials/sources/{mid}/source.json",
                    "authors": srcj.get("authors")}
        col = read(mp["color"])
        H0, W0 = col.shape[:2]
        info["source_resolution"] = [W0, H0]
        rgb = col[..., :3]
        alpha = gray(read(mp["opacity"])) if mp.get("opacity") else (col[..., 3] if col.shape[2] == 4 else None)
        nrm = n_from_rgb(read(mp["normal"]))
        if mp.get("rough"):
            rough = gray(read(mp["rough"]))
        else:
            rough = read(mp["arm"])[..., 1]
        if mp.get("ao"):
            ao = gray(read(mp["ao"]))
        elif mp.get("arm"):
            ao = read(mp["arm"])[..., 0]
        else:
            ao = np.ones((H0, W0), np.float32)
        metal = gray(read(mp["metal"])) if mp.get("metal") else np.full((H0, W0), float(m["metallic"]), np.float32)
        height = gray(read(mp["height"])) if mp.get("height") else None
        F = {"rgb": rgb, "nrm": nrm, "rough": rough, "metal": metal, "ao": ao, "height": height, "alpha": alpha}
        if mid != "road_paint":
            for k, v in list(F.items()):
                if v is not None and (v.shape[0] != N or v.shape[1] != N):
                    F[k] = resize(v, N, N)
            if (H0, W0) != (N, N):
                adj.append(f"resampled {W0}x{H0} -> {N}x{N}")
            F["nrm"] = F["nrm"] / np.linalg.norm(F["nrm"], axis=2, keepdims=True)
        # normal convention test: compare with a normal derived from the height map (GL formula)
        normal_check = None
        if F["height"] is not None:
            hn = n_from_height(ndimage.gaussian_filter(F["height"], 1.0, mode="wrap"), 50.0)
            cg = float(np.corrcoef(hn[..., 1].ravel(), F["nrm"][..., 1].ravel())[0, 1])
            cr = float(np.corrcoef(hn[..., 0].ravel(), F["nrm"][..., 0].ravel())[0, 1])
            normal_check = {"corr_green_vs_height_derived_GL": round(cg, 3), "corr_red_vs_height_derived": round(cr, 3),
                            "verdict": "OpenGL Y+ confirmed" if cg > 0.2 else ("DirectX Y- suspected" if cg < -0.2 else "inconclusive")}
        if m.get("remove_centre_joints"):
            remove_centre_joints(F, adj)
        src_rough = F["rough"].copy()
        if mid == "painted_steel":
            painted_steel_fix(m, F, adj)
        if mid == "road_paint":
            road_paint_strip(m, F, adj, info)

    rgb, nrm, rough, metal, ao, height, alpha = (F[k] for k in ("rgb", "nrm", "rough", "metal", "ao", "height", "alpha"))
    Hh, Ww = rgb.shape[:2]
    mask = (alpha > 0.5) if alpha is not None else None
    diel = (metal < 0.5) if mask is None else ((metal < 0.5) & mask)
    metm = (metal >= 0.5) if mask is None else ((metal >= 0.5) & mask)

    albedo_src = albedo_stats(rgb, mask)
    if m.get("saturation") is not None:
        lin = s2l(rgb)
        Y = (lin @ LUMA)[..., None]
        rgb = l2s(Y + (lin - Y) * float(m["saturation"]))
        adj.append(f"saturation scaled x{m['saturation']} in linear (luminance preserved) towards a neutral regional palette")
    if m.get("albedo_target_mean_srgb"):
        rgb, note = scale_albedo_to(rgb, m["albedo_target_mean_srgb"], diel if diel.any() else None)
        adj.append(note)
    if m.get("metal_albedo_target_srgb") and metm.any():
        scaled, note = scale_albedo_to(rgb, m["metal_albedo_target_srgb"], metm)
        w = np.clip((metal - 0.3) / 0.4, 0, 1)[..., None]   # only metallic texels, smooth transition at mask edges
        rgb = rgb * (1 - w) + scaled * w
        adj.append("metal F0 raised to a physically plausible bare-metal reflectance in metallic texels only: " + note)
    if diel.mean() > 0.02 and prov != "procedural":
        rgb2, changed = soft_limit_albedo(rgb, diel)
        if changed > 0.0005:
            adj.append(f"dielectric albedo soft-limited to sRGB luminance {FLOOR:.0f}-{CEIL:.0f} "
                       f"(knees {LOW_KNEE:.0f}/{HIGH_KNEE:.0f}); {changed*100:.2f}% of texels changed")
            rgb = rgb2
    if alpha is not None:
        rgb = dilate_colour(rgb, alpha)
        adj.append("colour dilated into transparent texels (prevents dark fringes in mips / alpha clip)")

    lo, hi = m["roughness_range"]
    spec_r = spec_ranges.get(mid)
    rsel = mask if mask is not None else None
    rough_src_stats = pct(src_rough[rsel] if rsel is not None and src_rough.shape == rsel.shape else src_rough)
    fits_src = rough_src_stats["p5"] >= lo - 0.005 and rough_src_stats["p95"] <= hi + 0.005
    rough, note = remap_roughness(rough, lo, hi, rsel)
    if note:
        adj.append(note)
    smooth = 1.0 - rough
    ao_r = 1.0 - AO_STRENGTH * (1.0 - np.clip(ao, 0, 1))

    # ---- write
    files = {}
    base = np.dstack([rgb, alpha]) if alpha is not None else rgb
    p = od / f"{mid}_BaseColor.png"
    png8(p, base, "RGBA" if alpha is not None else "RGB")
    files["BaseColor"] = {"file": p.name, "colour_space": "sRGB", "channels": "RGBA (A = cut-out / decal alpha)" if alpha is not None else "RGB"}
    p = od / f"{mid}_Normal.png"
    png8(p, n_to_rgb(nrm), "RGB")
    files["Normal"] = {"file": p.name, "colour_space": "linear", "channels": "RGB tangent-space normal, OpenGL / Y+ (green up)"}
    p = od / f"{mid}_MetallicSmoothness.png"
    png8(p, np.dstack([metal, ao_r, metal, smooth]), "RGBA")
    files["MetallicSmoothness"] = {"file": p.name, "colour_space": "linear",
                                   "channels": "R metallic, G occlusion (restrained, same as _Occlusion), B metallic copy, A smoothness = 1 - roughness"}
    p = od / f"{mid}_Occlusion.png"
    png8(p, np.repeat(ao_r[..., None], 3, 2), "RGB")
    files["Occlusion"] = {"file": p.name, "colour_space": "linear", "channels": "RGB = restrained AO"}
    hinfo = None
    if height is not None:
        lo_h, hi_h = np.percentile(height, 0.5), np.percentile(height, 99.5)
        hh = np.clip((height - lo_h) / max(hi_h - lo_h, 1e-6), 0, 1)
        p = od / f"{mid}_Height.png"
        png16(p, hh)
        files["Height"] = {"file": p.name, "colour_space": "linear", "channels": "16-bit grey, 0.5-99.5 percentile normalised"}
        hinfo = {"normalised_from_source_p0.5_p99.5": [round(float(lo_h), 4), round(float(hi_h), 4)]}
    if F.get("paint_mask") is not None:
        p = od / f"{mid}_PaintMask.png"
        png8(p, F["paint_mask"], "L")
        files["PaintMask"] = {"file": p.name, "colour_space": "linear",
                              "channels": "L: 1 = coating (tint here only in a custom Shader Graph), 0 = exposed metal / rust"}
    for k, v in files.items():
        v["sha256"] = sha(od / v["file"])
        v["bytes"] = (od / v["file"]).stat().st_size

    gl = l2s(luma_lin(rgb))
    su, sv = seam_ratio(gl)
    albedo_out = albedo_stats(rgb, mask)
    rough_out = pct(rough[rsel] if rsel is not None else rough)
    met_stats = pct(metal[mask] if mask is not None else metal)
    metal_albedo = albedo_stats(rgb, metm) if metm.any() else None
    is_decal = bool(m.get("decal"))
    tile = m.get("tile_size_m")
    if mid == "road_paint" and info.get("stripe_width_px"):
        mpp = 0.15 / info["stripe_width_px"]
        tile = [round(Ww * mpp, 4), round(Hh * mpp, 4)]
    per_m = ([round(1 / tile[0], 4), round(1 / tile[1], 4)] if isinstance(tile, list)
             else ([round(1 / tile, 4)] * 2 if tile else None))
    frac = albedo_out["frac_luma_50_240"]
    urp = {
        "shader": "Universal Render Pipeline/Lit", "workflow_mode": "Metallic", "surface_type": "Opaque",
        "base_map": files["BaseColor"]["file"], "base_color_tint_srgb": [255, 255, 255],
        "metallic_map": files["MetallicSmoothness"]["file"], "smoothness_source": "Metallic Alpha", "smoothness_scale": 1.0,
        "normal_map": files["Normal"]["file"], "normal_scale": 1.0,
        "occlusion_map": files["MetallicSmoothness"]["file"] + " (G) or " + files["Occlusion"]["file"], "occlusion_strength": 1.0,
        "tiling_if_uv_in_metres": per_m,
    }
    imp = {
        "BaseColor": {"textureType": "Default", "sRGB": True, "alphaSource": "Input Texture Alpha" if alpha is not None else "None",
                      "alphaIsTransparency": alpha is not None, "mipmaps": True, "wrapMode": "Clamp" if is_decal else "Repeat",
                      "maxSize": max(Ww, Hh), "compression": "BC7 (High Quality)", "anisoLevel": 4 if not is_decal else 1},
        "Normal": {"textureType": "NormalMap", "sRGB": False, "mipmaps": True, "maxSize": max(Ww, Hh),
                   "compression": "BC5 (Normal Quality High)", "flipGreen": False},
        "MetallicSmoothness": {"textureType": "Default", "sRGB": False, "mipmaps": True, "maxSize": max(Ww, Hh), "compression": "BC7"},
        "Occlusion": {"textureType": "Default", "sRGB": False, "textureShape": "2D", "singleChannel": "Red", "compression": "BC4",
                      "note": "only needed if MetallicSmoothness.G is not used as the occlusion map"},
    }
    if "Height" in files:
        imp["Height"] = {"textureType": "SingleChannel", "channel": "Red", "sRGB": False, "compression": "BC4",
                         "note": "optional: URP Lit Height Map (parallax) scale 0.005-0.02, or terrain/height blending"}
    if alpha is not None and not is_decal:
        urp.update({"alpha_clipping": True, "alpha_threshold": 0.5, "render_face": "Both"})
        imp["BaseColor"]["mipMapsPreserveCoverage"] = True
        imp["BaseColor"]["alphaTestReferenceValue"] = 0.5
    if is_decal:
        urp = {"component": "URP Decal Projector (enable 'Decal' renderer feature, technique Automatic/DBuffer)",
               "shader": "Shader Graphs/Decal", "base_map": files["BaseColor"]["file"] + " (alpha = coverage)",
               "normal_map": files["Normal"]["file"], "normal_blend": 0.5 if mid != "oil_stain" else 0.0,
               "projector_size_m": [tile, tile, 0.3] if tile else None,
               "mask_map_note": "default decal graph uses Base Map + Normal; MetallicSmoothness (A smoothness) is for a custom decal Shader Graph with MAOS output",
               "draw_distance_m": 30}
        if mid == "sand_drift_decal":
            urp["placement"] = ("align the projector's bottom edge (v = 0) with the kerb / wall base; repeat along the edge "
                                "by placing several projectors or use the map on a thin strip mesh with U tiling")
            imp["BaseColor"]["wrapMode"] = "U Repeat, V Clamp"
    if mid == "road_paint":
        urp.update({"alpha_clipping": True, "alpha_threshold": 0.4, "uv": "U across the line width (0-1 = strip incl. ragged edges), V along the line, tile V",
                    "base_color_tint_srgb_white": [255, 255, 255], "note": "use on thin line meshes 2-5 mm above asphalt or as a decal; raise render queue/offset to avoid z-fighting"})
        imp["BaseColor"]["wrapMode"] = "U Clamp, V Repeat"
    paint_lin = None
    if mid in ("painted_steel", "road_paint"):
        Yp = float((s2l(rgb) @ LUMA)[(F.get("paint_mask") > 0.5) if F.get("paint_mask") is not None else mask].mean())
        def tint(target_srgb):
            t = s2l(np.array(target_srgb, np.float32) / 255.0) / Yp
            return [int(round(float(x))) for x in np.clip(l2s(np.clip(t, 0, 1)) * 255, 0, 255)]
        paint_lin = round(Yp, 4)
        if mid == "painted_steel":
            urp["tint_presets_srgb"] = {"light_grey_RAL7035_like_target_215_217_213": tint([215, 217, 213]),
                                        "safety_yellow_RAL1003_like_target_249_168_0": tint([249, 168, 0]),
                                        "note": "Base Color tint multiplies the whole map incl. exposed-metal chips; PaintMask allows a paint-only tint in Shader Graph"}
        else:
            urp["tint_presets_srgb"] = {"white": [255, 255, 255], "yellow_marking_target_235_180_25": tint([235, 180, 25])}

    out = {
        "id": mid, "spec_material": mid in spec_ranges, "source": src_meta, "why_selected": m.get("why"),
        "tile_size_m": tile, "tile_size_basis": m.get("tile_src"), "tile_note": m.get("tile_note"),
        "resolution": [Ww, Hh], "power_of_two": all((x & (x - 1)) == 0 for x in (Ww, Hh)),
        "colour_spaces": {k: v["colour_space"] for k, v in files.items()},
        "files": files,
        "metallic": {"spec_value": m["metallic"], "stats": met_stats},
        "roughness": {"spec_range": [lo, hi], "range_defined_in": "specs/materials.json" if spec_r else "recipes.json (extra)",
                      "source_stats": rough_src_stats, "source_fits_range": bool(fits_src),
                      "output_stats": rough_out, "output_fits_range": bool(rough_out["p5"] >= lo - 0.005 and rough_out["p95"] <= hi + 0.005),
                      "smoothness_output_mean": round(1 - rough_out["mean"], 4)},
        "albedo": {"source": albedo_src, "output": albedo_out,
                   "dielectric_check": {"rule": "dielectric luma mostly within sRGB 50-240", "frac_within": frac,
                                         "pass": bool(frac >= 0.9) if m["metallic"] == 0 else None,
                                         "accepted_exception": m.get("albedo_exception")},
                   "metal_regions": metal_albedo,
                   "metal_check": ({"rule": "bare-metal F0 luma sRGB 180-250 (linear ~0.45-0.95)",
                                    "pass": bool(180 <= metal_albedo["luma_srgb"]["mean"] <= 250)} if metal_albedo else None)},
        "ao": {"strength_applied": AO_STRENGTH, "output_stats": pct(ao_r)},
        "height": hinfo, "normal_convention_check": normal_check,
        "tileability": {"seam_ratio_u": su, "seam_ratio_v": sv,
                        "note": "edge-pair difference / mean neighbour difference of base-colour luma; ~1 = seamless, >2 suspicious"},
        "adjustments": adj or ["none"], "info": info, "paint_mean_linear": paint_lin,
        "unity_import": imp, "urp_material": urp,
    }
    (od / f"{mid}.json").write_text(json.dumps(out, indent=1))
    return out


def glass(m):
    od = OUT / "glass"
    od.mkdir(parents=True, exist_ok=True)
    g = {
        "id": "glass", "spec_material": True, "textures": "none (uniform material; dirt/streaks optional via decal)",
        "spec_roughness_range": m["roughness_range"], "metallic": 0,
        "variants": {
            "facade_glazing_exterior": {
                "use": "curtain walls / windows seen from outside (no interior behind)", "shader": "Universal Render Pipeline/Lit",
                "surface_type": "Opaque", "base_color_srgb": [38, 48, 52], "metallic": 0.0, "smoothness": 0.92,
                "roughness_equivalent": 0.08, "specular_highlights": True, "environment_reflections": True,
                "notes": "dark blue-grey/green low-reflectivity tint; relies on a reflection probe per facade group (box projection on) for believable reflections; cheapest and sort-free"},
            "clear_glass_transparent": {
                "use": "glazing with visible interior (control room, reception, vehicle windows)", "shader": "Universal Render Pipeline/Lit",
                "surface_type": "Transparent", "blending_mode": "Premultiply", "preserve_specular_lighting": True,
                "base_color_srgb_alpha": [200, 214, 214, 40], "metallic": 0.0, "smoothness": 0.93, "roughness_equivalent": 0.07,
                "render_face": "Front", "cast_shadows": False, "receive_shadows": True,
                "notes": "alpha ~0.15 with Premultiply keeps Fresnel reflections; keep panes single-sided, avoid stacked transparent layers; tint slightly green for float glass edges"},
            "tinted_vehicle_or_privacy": {"surface_type": "Transparent", "blending_mode": "Premultiply",
                                          "base_color_srgb_alpha": [40, 46, 48, 150], "metallic": 0.0, "smoothness": 0.9}},
        "performance": "transparent glass adds overdraw on the 2880x1800 stream; prefer the opaque facade variant wherever interiors are not visible",
        "fits_spec_range": True,
    }
    (od / "glass.json").write_text(json.dumps(g, indent=1))
    return g


def main():
    rec = json.loads((HERE / "recipes.json").read_text())
    spec = json.loads(SPEC.read_text())
    spec_ranges = {x["id"]: x["roughness_range"] for x in spec["materials"]}
    only = sys.argv[1:]
    for m in rec["materials"]:
        if only and m["id"] not in only:
            continue
        if m["provider"] == "skipped":
            continue
        if m["provider"] == "none":
            glass(m)
            print("glass: recommendations written")
            continue
        o = process(m, spec_ranges)
        r = o["roughness"]
        print(f"{o['id']:22s} {o['resolution']} tile={o['tile_size_m']} rough_out p5-p95={r['output_stats']['p5']:.2f}-{r['output_stats']['p95']:.2f} "
              f"albedo luma mean={o['albedo']['output']['luma_srgb']['mean']:.0f} in50-240={o['albedo']['output']['frac_luma_50_240']:.2f} "
              f"seam={o['tileability']['seam_ratio_u']}/{o['tileability']['seam_ratio_v']} normal={o['normal_convention_check'] and o['normal_convention_check']['verdict']}")


if __name__ == "__main__":
    main()
