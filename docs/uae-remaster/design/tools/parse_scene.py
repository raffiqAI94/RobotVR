#!/usr/bin/env python3
"""Read-only parser for the V8 Unity scenes: environment objects with world pose, size, mesh, material."""
import json, math, os, re, sys, glob

PROJ = "/data/Raffiq/TatweerXR_Remaster"
V8 = PROJ + "/Assets/TatweerXR/ShowcaseV8"

def guid_map():
    m = {}
    for meta in glob.glob(PROJ + "/Assets/**/*.meta", recursive=True):
        try:
            with open(meta) as f:
                for line in f:
                    if line.startswith("guid:"):
                        m[line.split()[1]] = meta[:-5]
                        break
        except Exception:
            pass
    return m

FLT = r"(-?[0-9.eE+-]+)"
def vec(s, key):
    mm = re.search(key + r": \{x: " + FLT + ", y: " + FLT + ", z: " + FLT + r"(?:, w: " + FLT + r")?\}", s)
    if not mm:
        return None
    return [float(g) for g in mm.groups() if g is not None]

def mesh_info(path, cache={}):
    if path in cache:
        return cache[path]
    info = {}
    with open(path) as f:
        s = f.read()
    mm = re.search(r"m_LocalAABB:\s*\n\s*m_Center: \{x: " + FLT + ", y: " + FLT + ", z: " + FLT + r"\}\s*\n\s*m_Extent: \{x: " + FLT + ", y: " + FLT + ", z: " + FLT + r"\}", s)
    if mm:
        g = [float(x) for x in mm.groups()]
        info["center"] = g[:3]; info["extent"] = g[3:]
    vc = re.search(r"m_VertexCount: (\d+)", s)
    info["verts"] = int(vc.group(1)) if vc else None
    info["submeshes"] = s.count("topology:")
    nm = re.search(r"m_Name: (.*)", s)
    info["name"] = nm.group(1).strip() if nm else os.path.basename(path)
    cache[path] = info
    return info

BUILTIN = {"10202": "Cube", "10206": "Cylinder", "10207": "Sphere", "10208": "Capsule", "10209": "Plane", "10210": "Quad"}

def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return [aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw,
            aw*bw - ax*bx - ay*by - az*bz]

def qrot(q, v):
    x, y, z, w = q
    # rotation matrix
    m = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
         [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
         [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
    return [sum(m[i][j]*v[j] for j in range(3)) for i in range(3)], m

def yaw_deg(q):
    # forward (+z) projected yaw
    f, _ = qrot(q, [0, 0, 1])
    return math.degrees(math.atan2(f[0], f[2]))

def parse(scene):
    with open(scene) as f:
        text = f.read()
    docs = re.split(r"^--- !u!(\d+) &(-?\d+)[^\n]*\n", text, flags=re.M)
    objs = {}
    for i in range(1, len(docs), 3):
        t, fid, body = docs[i], docs[i+1], docs[i+2]
        objs[fid] = (int(t), body)
    return objs

def main(site_scene, out_json):
    gm = guid_map()
    objs = parse(site_scene)
    go = {}; tr = {}; mf = {}; mr = {}; col = {}; mono = {}
    for fid, (t, b) in objs.items():
        if t == 1:
            name = re.search(r"m_Name: (.*)", b).group(1).strip()
            layer = int(re.search(r"m_Layer: (\d+)", b).group(1))
            active = int(re.search(r"m_IsActive: (\d+)", b).group(1))
            comps = re.findall(r"component: \{fileID: (-?\d+)\}", b)
            go[fid] = dict(name=name, layer=layer, active=active, comps=comps)
        elif t == 4:
            g = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", b).group(1)
            par = re.search(r"m_Father: \{fileID: (-?\d+)\}", b).group(1)
            tr[fid] = dict(go=g, parent=par, pos=vec(b, "m_LocalPosition"), rot=vec(b, "m_LocalRotation"), scale=vec(b, "m_LocalScale"),
                           children=re.findall(r"- \{fileID: (-?\d+)\}", b.split("m_Children:")[1].split("m_Father")[0]) if "m_Children:" in b else [])
        elif t == 33:
            g = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", b).group(1)
            mm = re.search(r"m_Mesh: \{fileID: (-?\d+)(?:, guid: ([0-9a-f]+))?", b)
            mf[g] = (mm.group(1), mm.group(2))
        elif t == 23:
            g = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", b).group(1)
            en = int(re.search(r"m_Enabled: (\d+)", b).group(1))
            mats = re.findall(r"- \{fileID: (-?\d+), guid: ([0-9a-f]+)", b.split("m_Materials:")[1].split("m_StaticBatchInfo")[0]) if "m_Materials:" in b else []
            cast = re.search(r"m_CastShadows: (\d+)", b)
            mr[g] = dict(enabled=en, mats=[os.path.splitext(os.path.basename(gm.get(x[1], x[1])))[0] for x in mats], cast=int(cast.group(1)) if cast else None)
        elif t in (64, 65):
            g = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", b).group(1)
            col.setdefault(g, []).append("mesh" if t == 64 else "box")
        elif t == 114:
            g = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", b)
            sc = re.search(r"m_Script: \{fileID: (-?\d+), guid: ([0-9a-f]+)", b)
            if g and sc:
                mono.setdefault(g.group(1), []).append(os.path.basename(gm.get(sc.group(2), sc.group(2))))
    go_tr = {v["go"]: k for k, v in tr.items()}
    # world transforms
    def world(tfid):
        t = tr[tfid]
        if t["parent"] in ("0",) or t["parent"] not in tr:
            return t["pos"], t["rot"], t["scale"]
        ppos, prot, pscale = world(t["parent"])
        lp = [t["pos"][i]*pscale[i] for i in range(3)]
        rp, _ = qrot(prot, lp)
        return [ppos[i]+rp[i] for i in range(3)], qmul(prot, t["rot"]), [pscale[i]*t["scale"][i] for i in range(3)]
    def path(tfid):
        names = []
        while tfid in tr:
            names.append(go[tr[tfid]["go"]]["name"])
            tfid = tr[tfid]["parent"]
        return "/".join(reversed(names))
    rows = []
    roots = []
    for gfid, g in go.items():
        t = go_tr.get(gfid)
        if t is None: continue
        p = path(t)
        if tr[t]["parent"] == "0": roots.append(g["name"])
        pos, rot, scale = world(t)
        row = dict(name=g["name"], path=p, layer=g["layer"], active=g["active"], pos=[round(x, 3) for x in pos],
                   yaw=round(yaw_deg(rot), 1), scale=[round(x, 3) for x in scale], local_rot=tr[t]["rot"],
                   parent=go[tr[tr[t]["parent"]]["go"]]["name"] if tr[t]["parent"] in tr else None,
                   nchildren=len(tr[t]["children"]))
        if gfid in mf:
            fid, guid = mf[gfid]
            if guid and guid.startswith("0000000000000000"):
                row["mesh"] = "builtin:" + BUILTIN.get(fid, fid)
                ext = [0.5, 0.5, 0.5]; ctr = [0, 0, 0]
                if BUILTIN.get(fid) == "Plane": ext = [5, 0, 5]
                if BUILTIN.get(fid) == "Quad": ext = [0.5, 0.5, 0]
                if BUILTIN.get(fid) == "Cylinder": ext = [0.5, 1, 0.5]
                if BUILTIN.get(fid) == "Capsule": ext = [0.5, 1, 0.5]
                mi = dict(center=ctr, extent=ext, verts=None)
            elif guid:
                mp = gm.get(guid)
                row["mesh"] = os.path.basename(mp) if mp else guid
                mi = mesh_info(mp) if mp and mp.endswith(".asset") else {}
            else:
                mi = {}
            if "extent" in mi:
                e = mi["extent"]; c = mi["center"]
                # world AABB of rotated scaled box
                _, m = qrot(rot, [0, 0, 0])
                se = [e[i]*abs(scale[i]) for i in range(3)]
                we = [sum(abs(m[i][j])*se[j] for j in range(3)) for i in range(3)]
                wc, _ = qrot(rot, [c[i]*scale[i] for i in range(3)])
                wc = [pos[i]+wc[i] for i in range(3)]
                row["local_size"] = [round(2*x, 2) for x in se]
                row["wsize"] = [round(2*x, 2) for x in we]
                row["wcenter"] = [round(x, 2) for x in wc]
                row["wmin"] = [round(wc[i]-we[i], 2) for i in range(3)]
                row["wmax"] = [round(wc[i]+we[i], 2) for i in range(3)]
                row["verts"] = mi.get("verts")
        if gfid in mr:
            row["mats"] = mr[gfid]["mats"]; row["r_enabled"] = mr[gfid]["enabled"]; row["cast"] = mr[gfid]["cast"]
        if gfid in col: row["colliders"] = col[gfid]
        if gfid in mono: row["scripts"] = mono[gfid]
        rows.append(row)
    json.dump(dict(roots=roots, rows=rows), open(out_json, "w"), indent=1)
    print(len(rows), "objects; roots:", roots)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
