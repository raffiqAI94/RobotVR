#!/usr/bin/env python3
"""Approximate ground-level walkability inside each site's runtime NavMesh volume (read-only; NOT the real NavMesh).
Rasterises every enabled layer-0 render mesh in the volume (rover excluded), marks cells with geometry between
ground+0.3 and ground+1.8 m as obstacles, erodes by the agent radius, and runs A* between the baseline stops."""
import json, math, re, sys, heapq, glob, os
import numpy as np

P = "/data/Raffiq/TatweerXR_Remaster"
CELL = 0.2
SITES = {"adnoc": "ADNOC", "civildefence": "CivilDefence", "police": "Police"}
ROVER = {"adnoc": "InspectionRover", "civildefence": "ROVER-R2", "police": "ROVER-P2"}

def guid_map():
    m = {}
    for meta in glob.glob(P + "/Assets/TatweerXR/ShowcaseV8/Meshes/*.asset.meta"):
        with open(meta) as f:
            for line in f:
                if line.startswith("guid:"):
                    m[line.split()[1]] = meta[:-5]; break
    return m

_mesh_cache = {}
def load_mesh(path):
    if path in _mesh_cache: return _mesh_cache[path]
    s = open(path).read()
    vc = int(re.search(r"m_VertexCount: (\d+)", s).group(1))
    chans = re.findall(r"- stream: (\d+)\s*\n\s*offset: (\d+)\s*\n\s*format: (\d+)\s*\n\s*dimension: (\d+)", s)
    stride = 0
    for st, off, fmt, dim in chans:
        st, off, fmt, dim = int(st), int(off), int(fmt), int(dim)
        if st == 0 and dim > 0:
            size = 4 if fmt == 0 else (2 if fmt == 1 else 1)
            stride = max(stride, off + dim * size)
    data = bytes.fromhex(re.search(r"_typelessdata: ([0-9a-f]*)", s).group(1))
    arr = np.frombuffer(data[:vc * stride], dtype=np.uint8).reshape(vc, stride)
    pos = arr[:, 0:12].copy().view(np.float32).reshape(vc, 3).astype(np.float64)
    ifmt = int(re.search(r"m_IndexFormat: (\d+)", s).group(1))
    ib = bytes.fromhex(re.search(r"m_IndexBuffer: ([0-9a-f]*)", s).group(1))
    idx = np.frombuffer(ib, dtype=np.uint16 if ifmt == 0 else np.uint32).astype(np.int64)
    subs = re.findall(r"firstByte: (\d+)\s*\n\s*indexCount: (\d+)\s*\n\s*topology: (\d+)\s*\n\s*baseVertex: (\d+)", s)
    tris = []
    isz = 2 if ifmt == 0 else 4
    for fb, ic, topo, bv in subs:
        fb, ic, bv = int(fb), int(ic), int(bv)
        if int(topo) != 0: continue
        sub = idx[fb // isz: fb // isz + ic] + bv
        tris.append(sub.reshape(-1, 3))
    tris = np.concatenate(tris) if tris else np.zeros((0, 3), np.int64)
    _mesh_cache[path] = (pos, tris)
    return pos, tris

def quat_matrix(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])

def world_matrix(scene_rows_by_path, row):
    # environment objects are direct children of an identity root
    R = quat_matrix(row["local_rot"]); S = np.diag(row["scale"])
    return R @ S, np.array(row["pos"])

def run(site):
    scene = SITES[site]
    sp = json.load(open(f"{site}_spatial.json"))
    info = sp["info"]
    x0, z0, x1, z1 = info["navvol"]
    nx, nz = int(math.ceil((x1 - x0) / CELL)), int(math.ceil((z1 - z0) / CELL))
    gm = guid_map()
    rows = json.load(open(f"{scene}.json"))["rows"]
    sources = []
    for r in rows:
        if not r["path"].startswith(scene + " environment/") or r["layer"] != 0 or not r["active"] or not r.get("r_enabled", 0): continue
        if "wmin" not in r or r["name"] == ROVER[site] and abs(r["pos"][0] - info["rover_pos"][0]) < 0.01 and abs(r["pos"][2] - info["rover_pos"][2]) < 0.01: continue
        if r["wmax"][0] < x0 or r["wmin"][0] > x1 or r["wmax"][2] < z0 or r["wmin"][2] > z1 or r["wmin"][1] > 12 or r["wmax"][1] < -2: continue
        mesh = r.get("mesh", "")
        path = P + "/Assets/TatweerXR/ShowcaseV8/Meshes/" + mesh
        if not mesh.endswith(".asset") or not os.path.exists(path): print("skip", r["name"], mesh); continue
        sources.append((r, path))
    walk_top = np.full((nx, nz), -np.inf)   # highest walkable surface <= 0.6 m
    pts_all = []
    for r, path in sources:
        pos, tris = load_mesh(path)
        M, t = world_matrix(None, r)
        wp = pos @ M.T + t
        A, B, C = wp[tris[:, 0]], wp[tris[:, 1]], wp[tris[:, 2]]
        n = np.cross(B - A, C - A); ln = np.linalg.norm(n, axis=1); ok = ln > 1e-9
        A, B, C, n, ln = A[ok], B[ok], C[ok], n[ok], ln[ok]
        ny = n[:, 1] / ln
        walkable = ny > math.cos(math.radians(28))
        # clip to volume
        mnx = np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]); mxx = np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])
        mnz = np.minimum(np.minimum(A[:, 2], B[:, 2]), C[:, 2]); mxz = np.maximum(np.maximum(A[:, 2], B[:, 2]), C[:, 2])
        mny = np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])
        keep = (mxx >= x0) & (mnx <= x1) & (mxz >= z0) & (mnz <= z1) & (mny < 12)
        A, B, C, walkable = A[keep], B[keep], C[keep], walkable[keep]
        edge = np.maximum(np.maximum(np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1)), np.linalg.norm(A - C, axis=1))
        steps = np.clip(np.ceil(edge / (CELL * 0.5)).astype(int), 1, 2000)
        for k in np.unique(steps):
            sel = steps == k
            i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
            m = (i + j) <= k
            u = (i[m] / k)[None, :, None]; v = (j[m] / k)[None, :, None]
            a, b, c = A[sel][:, None, :], B[sel][:, None, :], C[sel][:, None, :]
            p = a + (b - a) * u + (c - a) * v           # (T, S, 3)
            wflag = np.broadcast_to(walkable[sel][:, None], p.shape[:2])
            p = p.reshape(-1, 3); wflag = wflag.reshape(-1)
            inside = (p[:, 0] >= x0) & (p[:, 0] < x1) & (p[:, 2] >= z0) & (p[:, 2] < z1)
            p, wflag = p[inside], wflag[inside]
            ci = ((p[:, 0] - x0) / CELL).astype(int); cj = ((p[:, 2] - z0) / CELL).astype(int)
            g = wflag & (p[:, 1] <= 0.6) & (p[:, 1] >= -1.0)
            np.maximum.at(walk_top, (ci[g], cj[g]), p[g, 1])
            # keep obstacle candidates only (y between -0.5 and 3)
            o = (p[:, 1] > -0.5) & (p[:, 1] < 3.0)
            pts_all.append(np.stack([ci[o], cj[o], p[o, 1]], axis=1))
    pts = np.concatenate(pts_all)
    ground = walk_top
    has_ground = np.isfinite(ground)
    gy = np.where(has_ground, ground, 0.0)
    ci = pts[:, 0].astype(int); cj = pts[:, 1].astype(int); y = pts[:, 2]
    obst = (y > gy[ci, cj] + 0.35) & (y < gy[ci, cj] + 1.8)
    blocked = np.zeros((nx, nz), bool)
    blocked[ci[obst], cj[obst]] = True
    blocked |= ~has_ground
    # erode walkable by agent radius
    rad = int(math.ceil(0.42 / CELL))
    bl = blocked.copy()
    for di in range(-rad, rad + 1):
        for dj in range(-rad, rad + 1):
            if di * di + dj * dj > (0.42 / CELL) ** 2 + 0.5: continue
            bl |= np.roll(np.roll(blocked, di, 0), dj, 1)
    walk = ~bl
    def cell(x, z): return int((x - x0) / CELL), int((z - z0) / CELL)
    def nearest_walk(c):
        best = None
        for rr in range(0, 40):
            for di in range(-rr, rr + 1):
                for dj in range(-rr, rr + 1):
                    a, b = c[0] + di, c[1] + dj
                    if 0 <= a < nx and 0 <= b < nz and walk[a, b]:
                        d = di * di + dj * dj
                        if best is None or d < best[0]: best = (d, (a, b))
            if best: return best[1]
        return c
    def astar(s, t):
        s, t = nearest_walk(s), nearest_walk(t)
        openh = [(0, s)]; came = {s: None}; g = {s: 0}
        while openh:
            _, c = heapq.heappop(openh)
            if c == t: break
            for di, dj, w in ((1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,1.414),(1,-1,1.414),(-1,1,1.414),(-1,-1,1.414)):
                a, b = c[0] + di, c[1] + dj
                if not (0 <= a < nx and 0 <= b < nz) or not walk[a, b]: continue
                if abs(gy[a, b] - gy[c]) > 0.35: continue
                ng = g[c] + w
                if ng < g.get((a, b), 1e18):
                    g[(a, b)] = ng; came[(a, b)] = c
                    heapq.heappush(openh, (ng + math.hypot(t[0] - a, t[1] - b), (a, b)))
        if t not in came: return None
        path = []; c = t
        while c: path.append(c); c = came[c]
        return [(x0 + (a + .5) * CELL, z0 + (b + .5) * CELL) for a, b in reversed(path)]
    nav = json.load(open(f"{P}/Captures/baseline/unity/{site}/nav.json"))
    stops = [("DOCK", nav["dock"])] + [(k, nav["stops"][k]) for k in info["route"]] + [("DOCK", nav["dock"])]
    paths = []
    for (na, a), (nb, b) in zip(stops, stops[1:]):
        p = astar(cell(a[0], a[2]), cell(b[0], b[2]))
        L = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)) if p else None
        paths.append(dict(seg=f"{na}->{nb}", length=round(L, 1) if L else None, straight=round(math.dist((a[0], a[2]), (b[0], b[2])), 1), pts=p[::5] + [p[-1]] if p else None))
        print(site, na, "->", nb, "path", round(L, 1) if L else None, "straight", round(math.dist((a[0], a[2]), (b[0], b[2])), 1))
    # ground-level walkable area connected to dock
    from collections import deque
    sc = nearest_walk(cell(nav["dock"][0], nav["dock"][2]))
    seen = np.zeros_like(walk); dq = deque([sc]); seen[sc] = True
    while dq:
        c = dq.popleft()
        for di, dj in ((1,0),(-1,0),(0,1),(0,-1)):
            a, b = c[0] + di, c[1] + dj
            if 0 <= a < nx and 0 <= b < nz and walk[a, b] and not seen[a, b] and abs(gy[a, b] - gy[c]) <= 0.35:
                seen[a, b] = True; dq.append((a, b))
    area = seen.sum() * CELL * CELL
    print(site, "approx ground walkable connected m2", round(area, 1), "nav.json", nav["areaM2"], "sources", len(sources))
    np.save(f"{site}_walk.npy", seen); np.save(f"{site}_ground.npy", gy); np.save(f"{site}_hasg.npy", has_ground); np.save(f"{site}_blocked.npy", blocked)
    json.dump(dict(cell=CELL, origin=[x0, z0], shape=[nx, nz], paths=paths, area=float(area)), open(f"{site}_paths.json", "w"))

if __name__ == "__main__":
    for s in (sys.argv[1:] or SITES):
        run(s)

def debug_line(site, x, za, zb):
    pass
