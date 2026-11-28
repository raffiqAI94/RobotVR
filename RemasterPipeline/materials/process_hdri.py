#!/usr/bin/env python3
"""Analyse and stage the CC0 HDRI skies: python3 -I process_hdri.py [name ...]

For each sources/hdri/<name>/<name>_4k.hdr writes RemasterPipeline/out/materials/hdri/:
  <name>.hdr               byte-identical copy of the download (equirectangular, linear Radiance RGBE)
  <name>_sunclamped.hdr    same sky with the sun disc clamped to the surrounding sky level (for skybox ambient /
                           reflections when a Directional Light supplies the sun; avoids double-counting the sun)
  <name>_preview.jpg       1024x512 tone-mapped LDR preview
  <name>.json              sun direction (measured brightest region), horizon line, exposure stats, Unity setup
Unity convention used for directions (built-in Skybox/Panoramic, ToRadialCoords): image column u = 0.5 - atan2(z, x) / 2pi,
image row 0 = zenith. With _Rotation = R the sky is rotated about +Y: world = (cosR*x - sinR*z, y, sinR*x + cosR*z).
"""
import json, shutil, sys, hashlib
from pathlib import Path
import numpy as np
import cv2
from scipy import ndimage

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources" / "hdri"
OUT = HERE.parent / "out" / "materials" / "hdri"
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dir_from_px(col, row, W, H):
    u, lat = (col + 0.5) / W, (row + 0.5) / H * np.pi
    lon = (0.5 - u) * 2 * np.pi
    return np.array([np.sin(lat) * np.cos(lon), np.cos(lat), np.sin(lat) * np.sin(lon)])


def tonemap(rgb, exposure):
    x = rgb * exposure
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14          # ACES fitted (Narkowicz)
    y = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)
    return np.where(y <= 0.0031308, y * 12.92, 1.055 * np.power(y, 1 / 2.4) - 0.055)


def horizon_report(name, rgb, H, hrow, per_bin, to_el):
    sil = [to_el(r) for r in per_bin]
    if "puresky" in name:
        rl = ndimage.gaussian_filter1d((rgb.mean(1) @ LUMA), 2)
        lo, hi = int(H * 0.45), int(H * 0.55)
        peak = lo + int(np.argmax(rl[lo:hi]))
        return {"type": "pure sky (no terrain; lower hemisphere is a synthetic sky continuation)",
                "method": "row of peak row-mean luminance of the horizon haze band (45-55% of height)",
                "row": peak, "elevation_deg": to_el(peak),
                "haze_band_lower_edge_elevation_deg": to_el(hrow),
                "note": "levelled at ~0 deg; the scene's own terrain / distant geometry must form the visible horizon. "
                        "Lower hemisphere is dark blue with a mirrored sun glow: ground bounce should come from scene geometry / probes"}
    return {"type": "photographed location with terrain",
            "method": "sky/ground edge = strongest change in row-mean blue-chroma and log luminance (whole image: 40-60% of height; per 22.5 deg azimuth bin: +/-7 deg band)",
            "row": hrow, "elevation_deg": to_el(hrow),
            "terrain_silhouette_elevation_deg_per_22_5deg_bin": sil,
            "far_horizon_elevation_deg": min(sil), "highest_terrain_elevation_deg": max(sil),
            "note": "camera is level; the silhouette varies because of near sand banks (up to the max value), the far flat horizon sits at the min value"}


def analyse(name):
    src_dir = SRC / name
    srcj = json.loads((src_dir / "source.json").read_text())
    f = src_dir / srcj["files"][0]["file"]
    bgr = cv2.imread(str(f), cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)
    rgb = bgr[..., ::-1].astype(np.float32)
    H, W = rgb.shape[:2]
    Y = rgb @ LUMA
    # ---- sun: connected region of the brightest texels in the upper hemisphere
    up = Y[: H // 2]
    thr = max(np.percentile(up, 99.995), up.max() * 0.25)
    lab, n = ndimage.label(up >= thr)
    sizes = ndimage.sum(up, lab, index=np.arange(1, n + 1))
    sun_lab = 1 + int(np.argmax(sizes))
    rr, cc = np.nonzero(lab == sun_lab)
    w = up[rr, cc]
    ang = (cc + 0.5) / W * 2 * np.pi                     # circular mean for the wrap-around column
    col = (np.arctan2((np.sin(ang) * w).sum(), (np.cos(ang) * w).sum()) % (2 * np.pi)) / (2 * np.pi) * W - 0.5
    row = float((rr * w).sum() / w.sum())
    d = dir_from_px(col, row, W, H)
    elev = float(np.degrees(np.arcsin(d[1])))
    # sun energy: solid-angle weighted luminance inside a 3 deg cap vs whole sky
    rows = np.arange(H)
    dw = (2 * np.pi / W) * (np.pi / H) * np.sin((rows + 0.5) / H * np.pi)
    cols = np.arange(W)
    dirs_r = (rows + 0.5) / H * np.pi
    lon = (0.5 - (cols + 0.5) / W) * 2 * np.pi
    cosang = (np.sin(dirs_r)[:, None] * (np.cos(lon)[None, :] * d[0] + np.sin(lon)[None, :] * d[2]) + np.cos(dirs_r)[:, None] * d[1])
    cap = cosang > np.cos(np.radians(3.0))
    E_total_up = float((Y[: H // 2] * dw[: H // 2, None]).sum())
    E_sun = float((Y * dw[:, None])[cap].sum())
    # ---- sun-clamped copy: replace the cap with the 97th percentile luminance of a 3-8 deg ring, keep chroma
    ring = (cosang > np.cos(np.radians(8.0))) & ~cap
    ring_rgb = np.median(rgb[ring], axis=0)
    ring_Y = float(np.percentile(Y[ring], 97))
    clamped = rgb.copy()
    soft = np.clip((cosang - np.cos(np.radians(3.0))) / (np.cos(np.radians(2.0)) - np.cos(np.radians(3.0))), 0, 1)
    over = Y > ring_Y
    scale = np.where(over, ring_Y / np.maximum(Y, 1e-6), 1.0)
    fac = 1 - (cosang > np.cos(np.radians(4.0))) * (1 - scale)
    clamped = clamped * fac[..., None]
    # ---- horizon: row with strongest change in row-mean luminance/chroma between 40% and 60% of the height
    rm = rgb.mean(1)
    chroma = rm[:, 2] / (rm.sum(1) + 1e-6)
    lum = np.log(rm @ LUMA + 1e-6)
    lo, hi = int(H * 0.40), int(H * 0.60)
    g = np.abs(np.gradient(ndimage.gaussian_filter1d(chroma, 3))) * 4 + np.abs(np.gradient(ndimage.gaussian_filter1d(lum, 3)))
    hrow = lo + int(np.argmax(g[lo:hi]))
    per_bin = []
    lo, hi = int(H * 0.46), int(H * 0.54)        # +/-7 deg: terrain silhouette band, excludes low clouds
    for b in range(16):
        sl = rgb[lo:hi, b * W // 16:(b + 1) * W // 16].mean(1)
        cb = sl[:, 2] / (sl.sum(1) + 1e-6)
        lb = np.log(sl @ LUMA + 1e-6)
        gb = np.abs(np.gradient(ndimage.gaussian_filter1d(cb, 3))) * 4 + np.abs(np.gradient(ndimage.gaussian_filter1d(lb, 3)))
        per_bin.append(lo + int(np.argmax(gb)))
    to_el = lambda r: round(90 - (r + 0.5) / H * 180, 2)
    # ---- outputs
    OUT.mkdir(parents=True, exist_ok=True)
    out_hdr = OUT / f"{name}.hdr"
    shutil.copyfile(f, out_hdr)
    cl_hdr = OUT / f"{name}_sunclamped.hdr"
    cv2.imwrite(str(cl_hdr), clamped[..., ::-1].astype(np.float32))
    sky_med = float(np.median(Y[: H // 2]))
    exposure = 0.18 / max(sky_med, 1e-6) * 0.9
    small = cv2.resize(rgb, (1024, 512), interpolation=cv2.INTER_AREA)
    prev = (tonemap(small, exposure) * 255 + 0.5).astype(np.uint8)
    pj = OUT / f"{name}_preview.jpg"
    cv2.imwrite(str(pj), prev[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    yaw0 = float(np.degrees(np.arctan2(-d[0], -d[2])))
    rep = {
        "name": name, "source": {"provider": srcj["provider"], "asset": name, "page_url": srcj["page_url"],
                                 "licence": srcj["licence"], "authors": srcj.get("authors"),
                                 "source_json": f"RemasterPipeline/materials/sources/hdri/{name}/source.json",
                                 "coords_latlon": srcj.get("coords"), "date_taken_unix": srcj.get("date_taken_unix"),
                                 "description": srcj.get("description")},
        "role": None, "resolution": [W, H], "format": "Radiance RGBE (.hdr), equirectangular, linear",
        "files": {k: {"file": p.name, "bytes": p.stat().st_size, "sha256": sha(p)} for k, p in
                  (("hdr", out_hdr), ("hdr_sunclamped", cl_hdr), ("preview", pj))},
        "sun": {"method": "solid connected region of the brightest upper-hemisphere texels (>= max(p99.995, 25% of peak)); luminance-weighted centroid",
                "pixel": [round(float(col), 1), round(row, 1)], "elevation_deg": round(elev, 2),
                "image_azimuth_deg_from_u0": round(float((col + 0.5) / W * 360), 2),
                "direction_unity_world_rotation0": [round(float(x), 4) for x in d],
                "directional_light_euler_rotation0": [round(elev, 2), round(yaw0, 2), 0.0],
                "peak_luminance": round(float(up.max()), 1), "region_px": int(len(rr)),
                "sun_fraction_of_upper_hemisphere_irradiance_3deg_cap": round(E_sun / max(E_total_up, 1e-9), 3)},
        "horizon": horizon_report(name, rgb, H, hrow, per_bin, to_el),
        "exposure": {"upper_hemisphere_median_luminance": round(sky_med, 4),
                     "upper_hemisphere_mean_luminance": round(float(Y[: H // 2].mean()), 4),
                     "preview_exposure_multiplier": round(exposure, 4), "max_luminance": round(float(Y.max()), 1)},
        "sunclamped_variant": {"cap_deg": 3.0, "clamp_luminance": round(ring_Y, 3), "ring_median_rgb": [round(float(x), 3) for x in ring_rgb],
                               "use": "Skybox/environment lighting + reflection probes while a Directional Light provides the sun"},
        "unity": {
            "import": {"textureShape": "Cube", "mapping": "Latitude-Longitude Layout (Cylindrical)", "sRGB": False,
                       "compression": "BC6H (HDR)", "maxSize": 4096, "mipmaps": True, "convolution": "None"},
            "skybox_material": {"shader": "Skybox/Cubemap (or Skybox/Panoramic with the 2D import)", "tint": [0.5, 0.5, 0.5], "exposure": 1.0, "rotation": 0},
            "directional_light": {"euler_xyz_deg_for_skybox_rotation0": [round(elev, 2), round(yaw0, 2), 0.0],
                                  "for_skybox_rotation_R": "sun_world = (cosR*x - sinR*z, y, sinR*x + cosR*z); light euler = (elevation, atan2(-sun_world.x, -sun_world.z) deg, 0)",
                                  "colour_temperature_K": 5600, "note": "pick intensity so a grey card matches the sky exposure; verify the shadow direction against the skybox sun in an Editor capture (convention derived from the built-in Skybox/Panoramic source, not yet verified in this project)"},
            "lighting": "Environment Lighting Source = Skybox (use the _sunclamped variant), Reflection = Skybox; bake on CPU per CLAUDE.md"},
        "notes": [],
    }
    return rep


def main():
    rec = json.loads((HERE / "recipes.json").read_text())
    only = sys.argv[1:]
    for h in rec["hdris"]:
        if only and h["name"] not in only:
            continue
        r = analyse(h["name"])
        r["role"] = h["role"]
        r["why_selected"] = h["why"]
        (OUT / f"{h['name']}.json").write_text(json.dumps(r, indent=1))
        print(f"{h['name']:40s} sun el={r['sun']['elevation_deg']} az(u)={r['sun']['image_azimuth_deg_from_u0']} "
              f"light euler={r['sun']['directional_light_euler_rotation0']} sunfrac={r['sun']['sun_fraction_of_upper_hemisphere_irradiance_3deg_cap']} "
              f"horizon el={r['horizon']['elevation_deg']} far/high={r['horizon'].get('far_horizon_elevation_deg')}/{r['horizon'].get('highest_terrain_elevation_deg')}")


if __name__ == "__main__":
    main()
