"""Generate the `vehicle_taillight_red` texture set (original work, procedural, deterministic) for the vehicle recipes.

    python3 RemasterPipeline/blender/recipes/vehicles/_make_taillight_material.py [out_root]

Writes <out_root>/vehicle_taillight_red/ (default out_root: RemasterPipeline/out/materials):
  vehicle_taillight_red_BaseColor.png         sRGB, deep red lens with pillow-optic cells
  vehicle_taillight_red_Normal.png            linear, OpenGL (Y+) tangent normal of the optic cells
  vehicle_taillight_red_MetallicSmoothness.png  R metallic 0, G occlusion 1, B metallic copy, A smoothness
  vehicle_taillight_red.json                  metadata (licence: original work)
The material builder (RemasterMaterials.BuildAll) picks up any <id>/<id>_BaseColor.png set; tile_size_m from the JSON.
"""
import hashlib, json, math, os, sys
import numpy as np
from PIL import Image

ID = "vehicle_taillight_red"
N = 512                 # pixels
TILE = 0.06             # metres per tile
CELLS = 8               # optic cells per tile edge (7.5 mm pitch)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "out", "materials")
    out = os.path.join(os.path.abspath(root), ID)
    os.makedirs(out, exist_ok=True)
    y, x = np.mgrid[0:N, 0:N].astype(np.float64) / N
    # offset-row (brick) pillow cells: rounded domes with a soft rim
    cy = y * CELLS
    row = np.floor(cy)
    cx = x * CELLS + 0.5 * (row % 2)
    fx, fy = cx - np.floor(cx) - .5, cy - row - .5
    r = np.sqrt((fx / .5) ** 2 + (fy / .5) ** 2)
    h = np.clip(1 - r ** 2, 0, 1) ** .7                       # dome height 0..1
    # normal map from the height field (strength tuned for a 1.5 mm dome on a 7.5 mm cell)
    s = 3.2
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * N / 2 / N * s
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * N / 2 / N * s
    nx, ny, nz = -gx * CELLS, gy * CELLS, np.ones_like(h)
    ln = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    nrm = np.stack([nx / ln, ny / ln, nz / ln], -1)
    nrm_png = ((nrm * .5 + .5) * 255 + .5).astype(np.uint8)
    # base colour: deep red, dome centres slightly brighter/more saturated, rims darker (sRGB)
    base = np.array([138, 14, 16], np.float64)
    hi = np.array([176, 22, 20], np.float64)
    lo = np.array([92, 8, 10], np.float64)
    t = h[..., None]
    col = lo + (base - lo) * np.clip(t * 2, 0, 1) + (hi - base) * np.clip(t * 2 - 1, 0, 1)
    col_png = np.clip(col + .5, 0, 255).astype(np.uint8)
    ms = np.zeros((N, N, 4), np.uint8)
    ms[..., 1] = 255
    ms[..., 3] = np.clip(255 * (.86 + .06 * h), 0, 255).astype(np.uint8)    # smoothness .86-.92
    files = {}
    for suffix, arr, space, chans in (("BaseColor", col_png, "sRGB", "RGB"), ("Normal", nrm_png, "linear", "RGB tangent-space normal, OpenGL / Y+ (green up)"),
                                      ("MetallicSmoothness", ms, "linear", "R metallic, G occlusion, B metallic copy, A smoothness = 1 - roughness")):
        fn = "%s_%s.png" % (ID, suffix)
        p = os.path.join(out, fn)
        Image.fromarray(arr).save(p, optimize=False)
        data = open(p, "rb").read()
        files[suffix] = {"file": fn, "colour_space": space, "channels": chans, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    meta = {"id": ID, "spec_material": False,
            "source": {"provider": "original work (procedural, RemasterPipeline/blender/recipes/vehicles/_make_taillight_material.py)",
                       "licence": "original work, owned by the project (no third-party content)", "generated": "2026-11-28"},
            "why_selected": "red rear-lamp lens with pillow optics for the vehicle recipes (veh.sedan_a, veh.patrol_suv_p12, veh.incident_van_c1)",
            "tile_size_m": TILE, "tile_size_basis": "design: 7.5 mm optic cells", "resolution": [N, N], "power_of_two": True,
            "colour_spaces": {k: v["colour_space"] for k, v in files.items()}, "files": files,
            "unity_note": "URP Lit opaque, metallic 0; smoothness from the MetallicSmoothness alpha; lamps are unlit (daytime), no emission"}
    with open(os.path.join(out, ID + ".json"), "w") as f:
        json.dump(meta, f, indent=1)
    print(out, {k: v["sha256"][:12] for k, v in files.items()})


if __name__ == "__main__":
    main()
