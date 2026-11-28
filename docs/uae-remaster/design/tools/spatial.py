#!/usr/bin/env python3
import json, math, sys
P = "/data/Raffiq/TatweerXR_Remaster"
SITES = {"adnoc": ("ADNOC", "InspectionRover", "DOCK-D01"), "civildefence": ("CivilDefence", "ROVER-R2", "ROVER-R2"), "police": ("Police", "ROVER-P2", "ROVER-P2")}

def seg_rect_dist(a, b, rmin, rmax):
    # min distance in xz between segment ab and axis-aligned rectangle; sample the segment
    best = 1e9
    n = max(2, int(math.dist(a, b) / 0.25) + 1)
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        dx = max(rmin[0] - p[0], 0, p[0] - rmax[0]); dz = max(rmin[1] - p[1], 0, p[1] - rmax[1])
        best = min(best, math.hypot(dx, dz))
    return best

def analyse(site):
    scene, rover_name, dock_id = SITES[site]
    d = json.load(open(f"{scene}.json"))
    rows = [r for r in d["rows"] if r["path"].startswith(scene + " environment/")]
    mission = json.load(open(f"{P}/Assets/TatweerXR/ShowcaseV8/Missions/{scene}.json"))
    script = json.load(open(f"{P}/Assets/TatweerXR/LiveOps/Resources/LiveOps/{scene}_InspectionV8.json"))
    nav = json.load(open(f"{P}/Captures/baseline/unity/{site}/nav.json"))
    inst = {i["id"]: i for i in mission["instruments"]}
    dock_aim = inst[dock_id]["aim"]
    rovers = [r for r in rows if r["name"] == rover_name]
    rover = min(rovers, key=lambda r: (r["pos"][0] - dock_aim["x"]) ** 2 + (r["pos"][1] - dock_aim["y"]) ** 2 + (r["pos"][2] - dock_aim["z"]) ** 2)
    xs = [rover["pos"][0]]; zs = [rover["pos"][2]]
    for rid in script["route"]:
        for k in ("landing", "aim"):
            xs.append(inst[rid][k]["x"]); zs.append(inst[rid][k]["z"])
    area = (min(xs), min(zs), max(xs), max(zs))
    cx, cz = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
    sx, sz = area[2] - area[0], area[3] - area[1]
    navvol = (area[0] - 20, area[1] - 20, area[2] + 20, area[3] + 20)
    span = max(sx, sz) + 30
    mapx = (cx - span / 2, cz - span / 2, cx + span / 2, cz + span / 2)
    home = (nav["dock"][0], nav["dock"][2])
    pts = [home] + [(nav["stops"][rid][0], nav["stops"][rid][2]) for rid in script["route"]] + [home]
    segs = [(pts[i], pts[i + 1], (["DOCK"] + script["route"] + ["DOCK"])[i] + "->" + (["DOCK"] + script["route"] + ["DOCK"])[i + 1]) for i in range(len(pts) - 1)]
    landings = {}
    for i in mission["instruments"]:
        landings[i["id"]] = (i["landing"]["x"], i["landing"]["z"])
    for n in mission["nodes"]:
        landings[n["name"]] = (n["landing"]["x"], n["landing"]["z"])
    landings["mapLanding"] = (mission["mapLanding"]["x"], mission["mapLanding"]["z"])
    out = []
    for r in rows:
        if "wmin" not in r:
            continue
        rmin = (r["wmin"][0], r["wmin"][2]); rmax = (r["wmax"][0], r["wmax"][2])
        cd = min((seg_rect_dist(a, b, rmin, rmax), name) for a, b, name in segs)
        ld = min((seg_rect_dist(p, p, rmin, rmax), k) for k, p in landings.items())
        in_nav = not (rmax[0] < navvol[0] or rmin[0] > navvol[2] or rmax[1] < navvol[1] or rmin[1] > navvol[3]) and r["wmin"][1] < 12 and r["wmax"][1] > -2
        in_map = not (rmax[0] < mapx[0] or rmin[0] > mapx[2] or rmax[1] < mapx[1] or rmin[1] > mapx[3])
        r2 = dict(r); r2.update(corr=round(cd[0], 2), corr_seg=cd[1], land=round(ld[0], 2), land_id=ld[1], in_nav=in_nav, in_map=in_map,
                   dist_c=round(math.hypot((rmin[0] + rmax[0]) / 2 - cx, (rmin[1] + rmax[1]) / 2 - cz), 1))
        out.append(r2)
    info = dict(site=site, rover=rover["name"], rover_pos=rover["pos"], area=[round(v, 2) for v in area], center=[round(cx, 2), round(cz, 2)], size=[round(sx, 2), round(sz, 2)],
                navvol=[round(v, 2) for v in navvol], map=[round(v, 2) for v in mapx], span=round(span, 2), home=home, route=script["route"],
                segs=[(round(a[0], 2), round(a[1], 2), round(b[0], 2), round(b[1], 2), n, round(math.dist(a, b), 1)) for a, b, n in segs], landings=landings)
    json.dump(dict(info=info, rows=out), open(f"{site}_spatial.json", "w"), indent=1)
    return info, out

if __name__ == "__main__":
    for s in SITES:
        info, out = analyse(s)
        print(json.dumps({k: v for k, v in info.items() if k != "landings"}, indent=None))
        print("  in nav volume:", sum(1 for r in out if r["in_nav"]), " in map:", sum(1 for r in out if r["in_map"]), " within 2 m of corridor:", sum(1 for r in out if r["corr"] < 2), " total", len(out))
