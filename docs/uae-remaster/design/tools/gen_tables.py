#!/usr/bin/env python3
"""Generate per-site replacement-map tables (markdown) and an instance census per new asset id."""
import json, math, re, sys, collections

SITES = {"adnoc": "ADNOC", "civildefence": "CivilDefence", "police": "Police"}

CATALOGUE = {
    "adnoc": ["VALVE-V107", "RACK-P203", "TANK-T101", "PUMP-P14", "HX-E08", "DOCK-D01", "MET-M01"],
    "civildefence": ["RESCUE-UNIT-01", "HYDRANT-H3", "GEN-G02", "SCBA-R2", "HOSE-H4", "ROVER-R2", "TOWER-T2"],
    "police": ["PATROL-UNIT-01", "VEHICLE-A01", "BARRIER-ZONE-02", "CHARGE-E3", "VAN-C1", "ROVER-P2", "MAST-S3"],
}

# zone rectangles (x0, z0, x1, z1), checked in order; first hit wins
ZONES = {
    "adnoc": [
        ("inspection", (-21.6, -38.8, 13.8, 3.3)),
        ("utilities", (12.0, -58.0, 50.0, -38.8)),
        ("entry", (-125.0, -75.0, 125.0, -32.0)),
        ("maintenance", (47.0, -28.5, 100.0, 8.5)),
        ("process", (-100.0, -28.5, 100.0, 112.0)),
        ("context", (-1e4, -1e4, 1e4, 1e4)),
    ],
    "civildefence": [
        ("entry", (-90.0, -32.0, 90.0, -8.5)),
        ("admin", (-53.5, -8.5, -30.0, 41.0)),
        ("garage", (-30.0, -8.5, 7.5, 41.0)),
        ("services", (8.0, -8.5, 47.7, 41.0)),
        ("building", (-60.0, 44.0, 60.0, 80.0)),
        ("context", (-1e4, -1e4, 1e4, 1e4)),
    ],
    "police": [
        ("checkpoint", (-35.5, -24.5, -16.5, 8.5)),
        ("streets", (-8.1, -97.0, 8.1, 97.0)),
        ("streets", (-97.5, 8.5, 97.5, 23.5)),
        ("public_realm", (-13.2, -97.0, -8.1, 97.0)),
        ("public_realm", (8.1, -97.0, 13.2, 97.0)),
        ("public_realm", (-97.5, 4.0, 97.5, 8.5)),
        ("public_realm", (-97.5, 23.5, 97.5, 28.2)),
        ("facades", (-100.0, -100.0, 100.0, 100.0)),
        ("landscape", (-1e4, -1e4, 1e4, 1e4)),
    ],
}

def zone_of(site, r, cat):
    if site == "adnoc" and r["name"] == "TANK-T101": return "inspection"
    if cat == "vegetation" and site == "police": return "landscape"
    if cat == "distant": return "context" if site != "police" else "landscape"
    if site == "police" and r["name"] in ("MarinaSpire", "CrescentTower"): return "landscape"
    if site == "police" and r["name"] == "Landscape": return "landscape"
    if r["name"] == "Landscape": return "context"
    if site == "police" and r["name"] == "MobilityPavilion": return "public_realm"
    x, z = r["wcenter"][0], r["wcenter"][2]
    for name, (x0, z0, x1, z1) in ZONES[site]:
        if x0 <= x <= x1 and z0 <= z <= z1:
            return name
    return "context"

def strip(n): return re.sub(r"\d+$", "", n)

# rule: name (or stripped name) -> (category, action, [asset ids], note)
R = {}
def rule(names, cat, action, assets, note=""):
    for n in names.split("|"):
        R[n] = (cat, action, assets, note)

# --- shared
rule("Landscape", "ground", "replace-visual", ["terr.desert.base_{site}"], "flush at y=-0.24 inside nav volume +5 m; relief and dunes only outside")
rule("UnitTar", "ground", "replace-visual", ["urb.road.carriageway_fit", "urb.marking.decal_set"], "same footprint and top height; aggregate, patches, sand drift, tyre wear")
rule("UnitPave", "ground", "replace-visual", ["urb.paving.sidewalk_fit", "urb.kerb.straight_1m", "urb.ramp.curb_ramp_tactile"], "same top height 0.24; interlock pavers, tactile at crossings")
rule("UnitEarth", "ground", "replace-visual", ["urb.treepit.grate_2m"], "flush grate + irrigation ring")
rule("TrenchDrain", "ground", "replace-visual", ["urb.drain.trench_grate_4m"], "flush")
rule("StreetManhole", "ground", "replace-visual", ["urb.manhole.cover_600"], "flush")
rule("AsphaltArrow", "ground", "replace-visual", ["urb.marking.arrow_set"], "decal")
rule("ApronWetPatch", "ground", "replace-visual", ["decal.ground.wet_patch"], "decal")
rule("ADNOCPaint|CivilDefencePaint|PolicePaint", "ground", "replace-visual", ["urb.marking.decal_set", "urb.kerb.straight_1m"], "merged markings + basalt kerb strips; kerbs keep height")
rule("PoliceKerbs", "ground", "replace-visual", ["urb.kerb.straight_1m", "urb.kerb.dropped_1m", "urb.ramp.curb_ramp_tactile"], "same line and 0.24 top")
rule("ProcessStencil|BayApronStencil|ApronClearStencil", "signage", "replace-visual", ["sign.stencil.floor_bilingual"], "flush decal; bilingual")
rule("ADNOCGreenbelt|CivilDefenceGreenbelt|PoliceGreenbelt", "distant", "replace-visual", ["veg.impostor.ghaf_cluster"], "thinner desert planting; fewer, lower cards")
rule("GhafTree", "vegetation", "replace-visual", ["veg.tree.ghaf_a", "veg.tree.ghaf_b", "veg.tree.ghaf_c"], "trunk at the original pivot")
rule("DatePalm", "vegetation", "replace-visual", ["veg.palm.date_a", "veg.palm.date_b", "veg.palm.date_c"], "trunk at the original pivot; irrigated base")
rule("ClimatePlanter", "vegetation", "replace-visual", ["urb.planter.raised_4m", "veg.shrub.desert_a"], "same box")
rule("OperationsWing", "building", "replace-visual", ["arch.bldg.ops_wing"], "same footprint 15.7x11.3, 2 storeys")
rule("SolarMast", "utility", "replace-visual", ["urb.light.pole_twin_7m"], "same base position")
rule("Louvers", "utility", "replace-visual", ["arch.hvac.condenser_bank_louvred"], "same box")
rule("Bench", "prop", "replace-visual", ["urb.bench.slat_2m"], "")
rule("KerbMarker", "prop", "replace-visual", ["urb.bollard.route_marker"], "same base")
rule("ServiceTote", "prop", "replace-visual", ["prop.case.service_tote"], "")
rule("PortableLamp", "prop", "replace-visual", ["prop.light.tripod_floodlight"], "")
rule("Emergency_Incident_Cone", "prop", "replace-visual", ["urb.cone.traffic_1m"], "")
rule("Traffic_Control_Barrier", "prop", "replace-visual", ["urb.barrier.barricade_3m"], "")
rule("InspectionRover|ROVER-R2|ROVER-P2", "rover", "keep", [], "never modified (rover contract)")
rule("Briefing console|Overview console|Station 1|Station 2|Station 3", "functional", "keep", [], "V8 contract name; mission node")
rule("GaugeReadout|SupportTag|TankTag|EngineTag|HydrantTag|GenLamp|CallSign|VehicleCard|CordonTag", "functional", "keep", [], "V8 contract plate; quiz text must stay legible")
rule("ADNOCReliefMap|CivilDefenceReliefMap|PoliceReliefMap", "functional", "keep", [], "overview table (with Overview console)")
rule("PlantIDBoard|StationIDBoard|TrafficIDBoard", "signage", "replace-visual", ["sign.monument.site_id"], "same 4.8x0.2 base; bilingual fictional text")
rule("RobotServiceCradle", "functional", "replace-visual", ["rob.dock.service_cradle"], "same envelope")
rule("UnitSlab", "ground", "replace-visual", ["ind.slab.plot_fit"], "same footprint and top")
# --- ADNOC
rule("PipeManifold", "process", "replace-visual", ["ind.manifold.header_station_11m"], "low pipes 0.45-1.5 m stay inside footprint")
rule("TransferGallery", "process", "replace-visual", ["ind.rack.gallery_16m"], "column bases at the original column positions")
rule("RACK-P203", "catalogue", "upgrade-in-place", ["ind.rack.gallery_16m#P203"], "bounds class 9-30 m (17.8)")
rule("Fractionator", "process", "replace-visual", ["ind.column.fractionator"], "height variant per instance (19-43 m)")
rule("CompressionModule", "process", "replace-visual", ["ind.compressor.package_14m"], "")
rule("ProcessDeck", "process", "replace-visual", ["ind.structure.process_deck_3lvl"], "")
rule("BulletVessel", "process", "replace-visual", ["ind.vessel.horizontal_drum_11m"], "saddles at original saddle positions")
rule("FloatingRoofTank", "process", "replace-visual", ["ind.tank.floating_roof_15m"], "")
rule("TANK-T101", "catalogue", "upgrade-in-place", ["ind.tank.floating_roof_15m#T101"], "bounds class 9-30 m (23.4)")
rule("FlareDerrick", "process", "replace-visual", ["ind.flare.derrick_50m"], "far background")
rule("VALVE-V107", "catalogue", "upgrade-in-place", ["ind.skid.valve_manifold#V107"], "bounds class 4.5-9 m (7.9)")
rule("PUMP-P14", "catalogue", "upgrade-in-place", ["ind.pump.package_oh2#P14"], "bounds class 4.5-9 m (8.1); vapour fx offset unchanged")
rule("Pump_Motor_Package", "process", "replace-visual", ["ind.pump.package_oh2"], "")
rule("ExchangerBank", "process", "replace-visual", ["ind.hx.shell_tube_pair_9m"], "")
rule("HX-E08", "catalogue", "upgrade-in-place", ["ind.hx.shell_tube_pair_9m#E08"], "bounds class 9-30 m (10.5): keep diagonal > 9")
rule("FinFanCooler", "process", "replace-visual", ["ind.cooler.air_fin_fan_11m"], "")
rule("HeatRecoveryFurnace", "process", "replace-visual", ["ind.heater.fired_box_14m"], "")
rule("SphericalAccumulator", "process", "replace-visual", ["ind.vessel.sphere_6m"], "")
rule("ControlGallery", "building", "replace-visual", ["arch.bldg.control_room", "arch.int.control_room_dressing"], "interior visible through glazing only")
rule("AccessGantry", "signage", "replace-visual", ["ind.gantry.road_sign_10m"], "legs at original leg positions")
rule("TelemetryCabinet", "utility", "replace-visual", ["ind.cabinet.rtu_sunshade"], "")
rule("DOCK-D01", "catalogue", "upgrade-in-place", ["rob.dock.service_cradle#D01"], "bounds class <4.5 m (2.6)")
rule("MET-M01", "catalogue", "upgrade-in-place", ["ind.instr.env_monitor_mast#M01"], "bounds class <4.5 m (2.7)")
rule("ProcessTechnician", "person", "upgrade-in-place", ["char.worker.process_tech"], "keyword 'Technician' -> person + heat; keep renderer")
rule("Workshop@adnoc", "building", "replace-visual", ["arch.bldg.workshop_shed"], "")
# --- Civil Defence
rule("ApplianceHall", "building", "replace-visual", ["arch.bldg.appliance_hall_4bay", "arch.door.roller_shutter_bay"], "4 bays; Bay1-4 numerals kept")
rule("HallRoofDetails", "building", "remove-visual", [], "absorbed into arch.bldg.appliance_hall_4bay roof")
rule("RescueHallCrest", "signage", "replace-visual", ["arch.canopy.apron_crest_39m", "sign.fascia.station_name"], "real-agency text: needs user decision")
rule("CoveredWalk", "building", "replace-visual", ["arch.canopy.covered_walk_10m"], "posts at original post positions")
rule("TOWER-T2", "catalogue", "upgrade-in-place", ["arch.bldg.drill_tower#T2"], "bounds class 9-30 m (22.3)")
rule("Fire_Engine_7m", "vehicle", "upgrade-in-place", ["veh.fire.pumper_7m"], "keyword 'Fire_Engine' -> vehicle + heat; keep renderer")
rule("RESCUE-UNIT-01", "catalogue", "upgrade-in-place", ["veh.fire.aerial_rescue_10m#R01"], "bounds class 9-30 m (12.3)")
rule("RescueCabGlazing|RescueApplianceMarkings", "vehicle", "remove-visual", [], "absorbed into the RESCUE-UNIT-01 hero mesh")
rule("Bollard", "prop", "replace-visual", ["urb.bollard.steel_fixed"], "")
rule("GEN-G02", "catalogue", "upgrade-in-place", ["cd.gen.trailer_genset#G02"], "bounds class <4.5 m (4.42!): keep within 3.25x2.28x1.95")
rule("HYDRANT-H3", "catalogue", "upgrade-in-place", ["urb.hydrant.pillar_cabinet#H3"], "bounds class <4.5 m (2.2)")
rule("Fire_Hose_Reel_Station", "services", "replace-visual", ["cd.fire.hose_reel_cabinet"], "")
rule("Workshop@civildefence", "building", "replace-visual", ["arch.bldg.commercial_block"], "adjacent commercial buildings")
rule("Incident_Inspection_Kiosk", "prop", "replace-visual", ["urb.kiosk.info_shaded"], "")
rule("EquipmentAnnex", "building", "replace-visual", ["arch.bldg.equipment_annex"], "")
rule("ReadinessRack", "prop", "replace-visual", ["cd.rack.scba_readiness_4m"], "")
rule("SCBA-R2", "catalogue", "upgrade-in-place", ["cd.rack.scba_readiness_4m#R2"], "bounds class 4.5-9 m (5.6)")
rule("HoseTrolley", "prop", "replace-visual", ["cd.fire.hose_trolley"], "")
rule("HOSE-H4", "catalogue", "upgrade-in-place", ["cd.fire.hose_trolley#H4"], "bounds class <4.5 m (2.5)")
rule("RescueSpecialist", "person", "upgrade-in-place", ["char.rescue.specialist"], "keyword 'Specialist' -> person + heat; keep renderer")
# --- Police
rule("CivicHeadquarters", "building", "replace-visual", ["arch.bldg.public_safety_hq", "arch.int.ops_room_dressing"], "interior visible through glazing only")
rule("Residences", "building", "replace-visual", ["arch.bldg.residential_mid"], "")
rule("Offices", "building", "replace-visual", ["arch.bldg.office_mid"], "")
rule("Signal", "utility", "replace-visual", ["urb.signal.mast_arm_5m"], "")
rule("PATROL-UNIT-01", "catalogue", "upgrade-in-place", ["veh.car.suv_patrol#P01"], "bounds class 4.5-9 m (6.5); keyword PATROL-UNIT -> heat")
rule("VEHICLE-A01", "catalogue", "upgrade-in-place", ["veh.car.sedan_a#A01"], "bounds class 4.5-9 m (7.4)")
rule("TouringSedan", "vehicle", "upgrade-in-place", ["veh.car.sedan_a"], "keyword 'Sedan' -> vehicle; keep renderer")
rule("PatrolDoorGraphics", "vehicle", "remove-visual", [], "absorbed into PATROL-UNIT-01 hero livery")
rule("MobilityPavilion", "building", "replace-visual", ["arch.shade.mobility_pavilion"], "zone: public_realm (shade structure)")
rule("VAN-C1", "catalogue", "upgrade-in-place", ["veh.van.mobile_incident_office#C1"], "bounds class 4.5-9 m (8.88!): keep diagonal < 9")
rule("TrafficOfficer", "person", "upgrade-in-place", ["char.civic.traffic_officer"], "keyword 'Officer' -> person + heat; keep renderer")
rule("RapidCharger", "prop", "replace-visual", ["urb.ev.rapid_charger"], "")
rule("CHARGE-E3", "catalogue", "upgrade-in-place", ["urb.ev.rapid_charger#E3"], "bounds class <4.5 m (2.7)")
rule("EvidenceMarker", "prop", "replace-visual", ["prop.marker.evidence_tent"], "")
rule("MarinaSpire", "distant", "replace-visual", ["arch.tower.highrise_a"], "")
rule("CrescentTower", "distant", "replace-visual", ["arch.tower.highrise_b"], "")
rule("BARRIER-ZONE-02", "catalogue", "upgrade-in-place", ["urb.barrier.barricade_3m#B02"], "bounds class <4.5 m (3.65)")
rule("MAST-S3", "catalogue", "upgrade-in-place", ["urb.light.pole_twin_7m#S3"], "bounds class 4.5-9 m (8.0)")

def lookup(site, name):
    for key in (name + "@" + site, name, strip(name) + "@" + site, strip(name)):
        if key in R: return R[key]
    return None

def fmt_pos(rs):
    if len(rs) <= 3:
        return "; ".join("(%.1f, %.1f)%s" % (r["wcenter"][0], r["wcenter"][2], (" yaw %d" % round(r["yaw"])) if abs(r["yaw"]) > 0.5 else "") for r in rs)
    xs = [r["wcenter"][0] for r in rs]; zs = [r["wcenter"][2] for r in rs]
    return "x %.0f..%.0f, z %.0f..%.0f" % (min(xs), max(xs), min(zs), max(zs))

def seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az; L = dx * dx + dz * dz
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))

def rect_poly_dist(rmin, rmax, pts):
    best = 1e9
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        n = max(2, int(math.dist(a, b) / 0.25))
        for k in range(n + 1):
            t = k / n; p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            dx = max(rmin[0] - p[0], 0, p[0] - rmax[0]); dz = max(rmin[1] - p[1], 0, p[1] - rmax[1])
            best = min(best, math.hypot(dx, dz))
    return best

def run(site):
    sp = json.load(open(f"{site}_spatial.json"))
    paths = json.load(open(f"{site}_paths.json"))
    rows = sp["rows"]
    census = collections.Counter()
    groups = collections.OrderedDict()
    missing = set()
    for r in rows:
        name = r["name"]
        if name in CATALOGUE[site] and name not in ("ROVER-R2", "ROVER-P2"):
            rr = lookup(site, name)
        else:
            rr = lookup(site, name)
        if rr is None:
            missing.add(name); continue
        cat, action, assets, note = rr
        if name in CATALOGUE[site]:
            cat = "catalogue" if name not in ("ROVER-R2", "ROVER-P2") else "rover+catalogue"
        if name == "UnitSlab" and r["wsize"][0] < 10:
            assets = ["ind.slab.pad_fit"]; note = "console/station pad: same footprint and top"
            key = ("UnitSlab (pad)", r.get("mesh"), None)
        elif name == "UnitSlab":
            key = ("UnitSlab (plot slab)", "", None)
        else:
            key = (strip(name) if (strip(name) != name and ("Paint" in name or "Greenbelt" in name or "Kerbs" in name)) else name, r.get("mesh") if "Paint" not in name and "Greenbelt" not in name and "Kerbs" not in name and not name.startswith("UnitTar") and not name.startswith("UnitPave") else "", None)
        zone = zone_of(site, r, cat)
        r["zone"] = zone
        # approx path distance
        pd = 1e9
        for p in paths["paths"]:
            if p["pts"] and len(p["pts"]) > 1:
                pd = min(pd, rect_poly_dist((r["wmin"][0], r["wmin"][2]), (r["wmax"][0], r["wmax"][2]), p["pts"]))
        r["pathd"] = pd
        g = groups.setdefault(key, dict(rows=[], cat=cat, action=action, assets=assets, note=note))
        g["rows"].append(r)
        for a in assets:
            census[(a.replace("{site}", site).split("#")[0], zone)] += 1
    out = []
    out.append("| # | Object (name / mesh) | n | Position(s) x,z | World size x·y·z m | Existing materials | Class | Zone(s) | In nav vol. | Near route | Action | New asset id(s) | Notes |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    order = ["catalogue", "rover+catalogue", "rover", "functional", "signage", "ground", "process", "services", "utility", "building", "vehicle", "person", "vegetation", "prop", "distant"]
    i = 0
    for key, g in sorted(groups.items(), key=lambda kv: (order.index(kv[1]["cat"]) if kv[1]["cat"] in order else 99, kv[0][0])):
        rs = g["rows"]; i += 1
        zones = collections.Counter(r["zone"] for r in rs)
        zs = ", ".join(f"{z} {c}" if len(zones) > 1 or c > 1 else z for z, c in zones.most_common())
        innav = sum(1 for r in rs if r["in_nav"])
        near = sum(1 for r in rs if r["corr"] < 2 or r["land"] < 2.5 or r["pathd"] < 2)
        sizes = sorted(set(tuple(r["wsize"]) for r in rs))
        size = "×".join("%.2g" % v if v < 10 else "%.0f" % v for v in sizes[0]) + (" (+%d variants)" % (len(sizes) - 1) if len(sizes) > 1 else "")
        mesh = rs[0].get("mesh", "").replace(".asset", "")
        if "Paint" in key[0] or "Greenbelt" in key[0] or "Kerbs" in key[0]:
            mesh = f"{key[0]}NN (unique meshes)"
        elif key[0].startswith("Unit"):
            mesh = f"{key[0].split(' ')[0]}_* ({len(set(r.get('mesh') for r in rs))} meshes)"
        nm = key[0] if key[0] == mesh else f"{key[0]} / {mesh}"
        assets = ", ".join("`%s`" % a.replace("{site}", site) for a in g["assets"]) or "—"
        mats=[]
        for r in rs:
            for m in r.get("mats", []):
                if m not in mats: mats.append(m)
        mtxt=", ".join(mats[:6]) + (f" +{len(mats)-6}" if len(mats) > 6 else "")
        out.append(f"| {i} | {nm} | {len(rs)} | {fmt_pos(rs)} | {size} | {mtxt} | {g['cat']} | {zs} | {innav}/{len(rs)} | {near} | {g['action']} | {assets} | {g['note']} |")
    import csv
    csvp = f"/data/Raffiq/TatweerXR_Remaster/docs/uae-remaster/design/inventory/{site}-objects.csv"
    with open(csvp, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "pos_x", "pos_y", "pos_z", "yaw_deg", "scale", "world_size_x", "world_size_y", "world_size_z", "aabb_min_x", "aabb_min_z", "aabb_max_x", "aabb_max_z", "mesh", "materials", "layer", "colliders", "class", "zone", "in_nav_volume", "dist_corridor_m", "dist_landing_m", "dist_approx_path_m", "action", "new_asset_ids"])
        for key, g in groups.items():
            for r in g["rows"]:
                w.writerow([r["name"], r["pos"][0], r["pos"][1], r["pos"][2], r["yaw"], "x".join(str(v) for v in r["scale"]), r["wsize"][0], r["wsize"][1], r["wsize"][2], r["wmin"][0], r["wmin"][2], r["wmax"][0], r["wmax"][2], r.get("mesh", ""), ";".join(r.get("mats", [])), r["layer"], ";".join(r.get("colliders") or []), g["cat"], r["zone"], int(r["in_nav"]), r["corr"], r["land"], round(r["pathd"], 2) if r["pathd"] < 1e8 else "", g["action"], ";".join(a.replace("{site}", site) for a in g["assets"])])
    return "\n".join(out), census, missing, groups

if __name__ == "__main__":
    allc = {}
    for s in SITES:
        table, census, missing, groups = run(s)
        open(f"{s}_replacement_table.md", "w").write(table + "\n")
        allc[s] = {f"{a}|{z}": c for (a, z), c in census.items()}
        print(s, "groups", len(groups), "missing rules:", sorted(missing))
    json.dump(allc, open("census.json", "w"), indent=1)
