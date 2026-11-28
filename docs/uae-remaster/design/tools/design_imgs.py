import json, math, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.patches as patches
from PIL import Image
from addnew import ADD, ZONE_RECTS
OUT = "/data/Raffiq/TatweerXR_Remaster/docs/uae-remaster/design/img"
COL = {"inspection": "#e6194b", "utilities": "#f58231", "entry": "#4363d8", "maintenance": "#911eb4", "process": "#3cb44b",
       "admin": "#4363d8", "garage": "#e6194b", "services": "#f58231", "building": "#911eb4", "parking*": "#808080",
       "checkpoint": "#e6194b", "streets": "#4363d8", "public_realm": "#3cb44b"}
def dp(pts, eps=0.6):
    if len(pts) < 3: return pts
    a, b = np.array(pts[0]), np.array(pts[-1]); best, idx = 0, 0
    for i in range(1, len(pts) - 1):
        p = np.array(pts[i]); d = abs(np.cross(b - a, p - a)) / (np.linalg.norm(b - a) + 1e-9)
        if d > best: best, idx = d, i
    if best > eps: return dp(pts[:idx + 1], eps)[:-1] + dp(pts[idx:], eps)
    return [pts[0], pts[-1]]
simple = {}
for site in ("adnoc", "civildefence", "police"):
    sp = json.load(open(f"{site}_spatial.json")); info = sp["info"]; rows = sp["rows"]
    pj = json.load(open(f"{site}_paths.json"))
    simple[site] = []
    for p in pj["paths"]:
        pts = None
        if p["pts"]:
            pts = [tuple(round(v, 1) for v in q) for q in dp([tuple(q) for q in p["pts"]])]
        simple[site].append(dict(seg=p["seg"], straight=p["straight"], length=p["length"], pts=pts))
    # ---- wide zone plan
    fig, ax = plt.subplots(figsize=(13, 11), dpi=90)
    for r in rows:
        n = r["name"]
        if n == "Landscape" or "Greenbelt" in n: continue
        if n.startswith("UnitTar"): fc = "0.35"
        elif n.startswith(("UnitSlab", "UnitPave", "UnitEarth")): fc = "#d8c9a8"
        elif "Paint" in n or "Kerbs" in n: continue
        elif n in ("GhafTree", "DatePalm"): fc = "#6a9955"
        else: fc = "0.75"
        ax.add_patch(patches.Rectangle((r["wmin"][0], r["wmin"][2]), r["wsize"][0], r["wsize"][2], fc=fc, ec="k", lw=0.2, alpha=0.8))
    for zn, (x0, z0, x1, z1) in ZONE_RECTS[site]:
        ax.add_patch(patches.Rectangle((x0, z0), x1 - x0, z1 - z0, fill=False, ec=COL.get(zn, "k"), lw=2, ls="-"))
        ax.text(x0 + 1, z1 - 4, zn, color=COL.get(zn, "k"), fontsize=9, weight="bold")
    nx0, nz0, nx1, nz1 = info["navvol"]
    ax.add_patch(patches.Rectangle((nx0, nz0), nx1 - nx0, nz1 - nz0, fill=False, ec="b", lw=1.2, ls="--"))
    ax.text(nx0, nz0 - 4, "runtime NavMesh volume", color="b", fontsize=8)
    for (a0, b0, a1, b1, n, L) in info["segs"]: ax.plot([a0, a1], [b0, b1], "c-", lw=1.2)
    for it in ADD[site]:
        i, label, (x0, z0, x1, z1), pr = it
        ax.add_patch(patches.Rectangle((x0, z0), x1 - x0, z1 - z0, fc="#ffe119", ec="k", lw=0.6, alpha=0.6))
        ax.text(x1 + 0.5, z1, i, fontsize=7)
    ax.set_aspect("equal"); ax.grid(True, lw=0.3)
    lim = {"adnoc": (-135, 135, -80, 150), "civildefence": (-90, 90, -45, 90), "police": (-100, 100, -100, 100)}[site]
    ax.set_xlim(lim[0], lim[1]); ax.set_ylim(lim[2], lim[3])
    ax.set_xlabel("x (m, east)"); ax.set_ylabel("z (m, north)")
    ax.set_title(f"{site}: kit zones (coloured), NavMesh volume (blue dashed), route (cyan), add-new (yellow)")
    fig.tight_layout(); fig.savefig(f"{OUT}/{site}-zones.png"); plt.close(fig)
    # ---- walkable close-up
    b = np.load(f"{site}_blocked.npy"); w = np.load(f"{site}_walk.npy")
    x0, z0 = pj["origin"]; nx, nz = pj["shape"]; c = pj["cell"]
    img = np.ones((nz, nx, 3)) * 0.18; img[b.T] = [0.78, 0.2, 0.2]; img[w.T] = [0.35, 0.68, 0.38]
    fig, ax = plt.subplots(figsize=(12, 12 * nz / nx + 0.8), dpi=80)
    ax.imshow(img, origin="lower", extent=[x0, x0 + nx * c, z0, z0 + nz * c])
    for (a0, b0, a1, b1, n, L) in info["segs"]:
        dx, dz = a1 - a0, b1 - b0; Ln = math.hypot(dx, dz) or 1; ox, oz = -dz / Ln * 2, dx / Ln * 2
        ax.add_patch(patches.Polygon([(a0 + ox, b0 + oz), (a1 + ox, b1 + oz), (a1 - ox, b1 - oz), (a0 - ox, b0 - oz)], closed=True, fc="cyan", alpha=0.18, ec="cyan", lw=0.5))
    for p in simple[site]:
        if p["pts"]:
            xs, zs = zip(*p["pts"]); ax.plot(xs, zs, "-", color="yellow", lw=1.6)
    for k, (lx, lz) in info["landings"].items():
        ax.add_patch(patches.Circle((lx, lz), 2.5, fill=False, ec="w", lw=0.8)); ax.text(lx + 0.4, lz + 0.4, k, color="w", fontsize=7)
    for it in ADD[site]:
        i, label, (ax0, az0, ax1, az1), pr = it
        ax.add_patch(patches.Rectangle((ax0, az0), ax1 - ax0, az1 - az0, fc="#ffe119", ec="k", lw=0.6, alpha=0.5)); ax.text(ax1 + 0.3, az1, i, fontsize=7, color="#ffe119")
    for r in rows:
        if r["in_nav"] and r["wsize"][1] > 0.3 and r["wsize"][0] < 40 and r["wsize"][2] < 40 and "Paint" not in r["name"]:
            ax.text(r["wcenter"][0], r["wcenter"][2], r["name"][:14], color="#ffd8b1", fontsize=5, ha="center")
    ax.set_xlim(x0, x0 + nx * c); ax.set_ylim(z0, z0 + nz * c); ax.grid(True, lw=0.3, color="w", alpha=0.35)
    ax.set_title(f"{site}: approx. ground walkability (green = reachable from dock, red = blocked, dark = not reachable)\ncyan = 2 m straight-line corridor, yellow = approx. path, circles = 2.5 m landing discs (approximation, not the NavMesh)", fontsize=9)
    fig.tight_layout(); fig.savefig(f"{OUT}/{site}-walkable.png"); plt.close(fig)
    # ---- map crop with corridor
    sx0, sz0, sx1, sz1 = info["map"]
    im = Image.open(f"/home/raffiq/.local/share/TatweerXR/LiveOps/maps/{site}.jpg")
    fig, ax = plt.subplots(figsize=(11, 11), dpi=80)
    ax.imshow(im, extent=[sx0, sx1, sz0, sz1])
    for zn, (zx0, zz0, zx1, zz1) in ZONE_RECTS[site]:
        if zx1 < sx0 or zx0 > sx1 or zz1 < sz0 or zz0 > sz1: continue
        ax.add_patch(patches.Rectangle((zx0, zz0), zx1 - zx0, zz1 - zz0, fill=False, ec=COL.get(zn, "k"), lw=2))
        ax.text(max(zx0, sx0) + 0.5, min(zz1, sz1) - 1.5, zn, color=COL.get(zn, "k"), fontsize=9, weight="bold", bbox=dict(fc="w", alpha=0.6, lw=0), clip_on=True)
    for (a0, b0, a1, b1, n, L) in info["segs"]:
        dx, dz = a1 - a0, b1 - b0; Ln = math.hypot(dx, dz) or 1; ox, oz = -dz / Ln * 2, dx / Ln * 2
        ax.add_patch(patches.Polygon([(a0 + ox, b0 + oz), (a1 + ox, b1 + oz), (a1 - ox, b1 - oz), (a0 - ox, b0 - oz)], closed=True, fc="cyan", alpha=0.22, ec="c", lw=0.6))
    for k, (lx, lz) in info["landings"].items():
        ax.add_patch(patches.Circle((lx, lz), 2.5, fill=False, ec="m", lw=1)); ax.text(lx + 0.4, lz + 0.4, k, color="m", fontsize=7, bbox=dict(fc="w", alpha=0.5, lw=0))
    for it in ADD[site]:
        i, label, (ax0, az0, ax1, az1), pr = it
        ax.add_patch(patches.Rectangle((ax0, az0), ax1 - ax0, az1 - az0, fc="#ffe119", ec="k", lw=0.6, alpha=0.55))
    ax.set_xlim(sx0, sx1); ax.set_ylim(sz0, sz1)
    ax.set_xticks(range(int(sx0 // 10 * 10 + 10), int(sx1) + 1, 10)); ax.set_yticks(range(int(sz0 // 10 * 10 + 10), int(sz1) + 1, 10)); ax.grid(True, lw=0.4, alpha=0.5)
    ax.set_title(f"{site}: production overview map (x {sx0:.1f}..{sx1:.1f}, z {sz0:.1f}..{sz1:.1f}), zones, 2 m corridors (cyan), landing discs", fontsize=9)
    fig.tight_layout(); fig.savefig(f"{OUT}/{site}-map-corridor.png"); plt.close(fig)
json.dump(simple, open("simple_paths.json", "w"), indent=1)
print("ok")
