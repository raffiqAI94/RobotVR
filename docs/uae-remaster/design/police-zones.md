# Abu Dhabi Police-inspired urban district: zones, replacement map, assets, signs, light (P1)

| | |
|---|---|
| Scene | `Assets/TatweerXR/ShowcaseV8/Scenes/Police_InspectionV8.unity` (parsed read-only: 254 GameObjects, 247 under `Police environment`) |
| Live Ops script | `Assets/TatweerXR/LiveOps/Resources/LiveOps/Police_InspectionV8.json` |
| Catalogue | `Assets/TatweerXR/ShowcaseV8/Missions/Police.json` (7 instruments) |
| Baseline | `Captures/baseline2/unity/police/` (nav SHA-256 `f40e63e3…2a948`, identical to `Captures/baseline/`) |
| Status | **Design only (P1).** No scene, asset, code or setting was changed. Coordinates are scene metres. |
| Companion files | `asset-catalog.md`, `signage.md`, `img/police-zones.png`, `img/police-map-corridor.png`, `img/police-walkable.png` |

## 0. Summary

- **Layout.** A connected street district:
  - a 16 m north–south boulevard, **Al Sahil Avenue** (x −8..8), crosses a 15 m east–west street (z 8.5..23.5);
  - 5 m paver sidewalks with palms in tree pits run on both sides;
  - 21 mid-rise residential and office blocks stand on the plots;
  - the civic headquarters (−24,−8) carries "Traffic Operations";
  - distant towers stand at 50–120 m.
- **Reachable ground** is only the carriageways and the sidewalks (sidewalk top +0.24).
  - The building plots are sand at −0.24, which is 0.48 m below the sidewalks, so they are unreachable.
  - The whole facade/plot layer can therefore be rebuilt freely: forecourts, hedges, service lanes, parking, a checkpoint compound.
- **Kit zones not in the scene:**
  - `operations`, the command-centre interior: no interior exists.
  - **It is not in the current scene: background and visible context only.** New traversable space needs your approval.
  - Representation: an ops-room dressing behind the HQ's boulevard glazing (P-03), plus the van interior through its window.
- **Regional fixes:**
  - The US-style double-yellow centre line becomes a UAE-style painted hatched median inside the NavMesh volume, and a raised planted median outside it (P-05).
  - Adds air-conditioned bus shelters, bilingual street signs, and contemporary facades with shading and screened rooftops in place of window-grid boxes.
  - "Generic towers" are replaced with a coherent skyline.
- **Quiz-critical facts that must survive:**
  - incident vehicle `VEHICLE-A01` stays **blue**;
  - the patrol unit's call sign is **P-12**;
  - the north cordon reference is **B-02**.
- **Real-name signs.** "ABU DHABI / … TRAFFIC OPERATIONS" (HQ board) and "ABU DHABI · عمليات المرور · Traffic operations 12" (atlas tile) need your decision (§5).

## 1. Site frame

- **Axes:** +x east, +z north.
- **Ground levels:** sand −0.24, road top ≈ +0.08, sidewalk and kerb top +0.24, tree pits +0.27.
- **Patrol.**
  - Dock: `ROVER-P2` (rover and catalogue id).
  - Route: → `VAN-C1` → `PATROL-UNIT-01` → `MAST-S3` → `CHARGE-E3` → `VEHICLE-A01` → `BARRIER-ZONE-02` → dock.
  - The incident is at `VEHICLE-A01`: vapour at aim + offset = (2.73, 0.92, 12.83), in the engine bay.
- **Route area:** x −9.79..9.83, z −27.92..22.66.
- **NavMesh volume** (±20 m): x −29.79..29.83, z −47.92..42.66.
- **Overview map:** span 80.58 m, x −40.27..40.31, z −42.92..37.66.
- **Haze:** exp² density 0.0026, so 50 % at ≈ 320 m and 10 % at ≈ 584 m. `SkyExposure` is 0.8 ("cooler broken cloud").
- **Detection baseline:** "14 things · 2 people · 5 vehicles · 125 colliders". The 5 vehicles are the `TouringSedan` objects.

![zones](img/police-zones.png)

## 2. Zone map

| Zone | Kit intent | Scene rectangle x0..x1, z0..z1 | Main existing objects | Reachable now | Remaster intent |
|---|---|---|---|---|---|
| **streets** | Connected roads, intersections, service lanes, parking | boulevard −8.1..8.1, −97..97; cross street −97.5..97.5, 8.5..23.5 | `UnitTar` ×3 (boulevard, cross street, junction patch). Markings `PolicePaint*` (including the double-yellow centre line). `AsphaltArrow` ×3, `StreetManhole` ×3, `Signal` ×2. The incident scene: `PATROL-UNIT-01`, `VEHICLE-A01`, `VAN-C1`, `TouringSedan` (3.8,17.9) and 4 parked at x 6 (z −35, −43, −51, −59), cones ×10, barriers ×3, evidence markers ×4, `PortableLamp`, `TrafficOfficer` ×2, `KerbMarker` ×5. Consoles Station 1–3, Briefing/Overview console with relief map. | yes | UAE-style carriageway: aggregate, joints, patches, sand at kerbs, white lane lines, yellow median edge lines, hatched ghost-island median inside the volume, raised planted median outside (P-05). Zebra crossings and stop lines at the junction. Kerbside parking bays. |
| **public_realm** | Sidewalks, pavers, shade structures, crossings | sidewalks ±(8.1..13.2) along the boulevard; ±(4..8.5) and (23.5..28.2) along the cross street; plus `MobilityPavilion` | `UnitPave` ×8, `PoliceKerbs` ×12, `UnitEarth` ×16 + `DatePalm` ×16, `SolarMast` ×9 + `MAST-S3`, `Bench` ×8, `ClimatePlanter` ×4, `RapidCharger` ×2 + `CHARGE-E3`, `TrafficIDBoard`, `MobilityPavilion` (−14.8,−27.2) | sidewalks yes; pavilion no | Herringbone pavers with banding, tactile paving and **curb ramps** at the 4 crossings (kit hero), tree grates, twin-arm lights (kit hero "streetlight with base"). **AC bus shelters** outside the volume (P-04). Mobility pavilion as a shade structure (kit hero). |
| **facades** | Contemporary commercial / residential / government-style | all plots outside the sidewalks (x < −13.2 or x > 13.2; z beyond the cross-street sidewalks) | `Residences` ×11, `Offices` ×10, `OperationsWing` ×2 (z −52/−54) | no (plots are 0.48 m below the sidewalks) | 6 building designs from a modular facade kit (§4). Ground-floor retail on the boulevard. Forecourts raised visually to sidewalk level with a hedge or planter line at the NavMesh edge (P-01). Service lanes and shaded parking behind (P-07). |
| **checkpoint** | Generic fictional public safety facility, guard booth, barriers | HQ −35.5..−16.5, −24.5..8.5; compound −33..−18.5, −46..−25; driveway −18.5..−8.1, −44..−38 (south of `MobilityPavilion`, which ends at z −34.8) | `CivicHeadquarters` (18 × 32 × 10) | no | Civic HQ ("Public Safety Centre") with colonnade, fins and entrance canopy. **Vehicle compound south of the HQ with guard booth, boom gate and anti-ram bollards (P-02)**; the driveway crosses the west sidewalk at z −44..−38 as a flush dropped kerb. |
| **operations** | Existing in-scope command centre / operational interior | **not in current scene** | `VAN-C1` (mobile incident office, exterior only) | — | **Not in the current scene: background and visible context only. New traversable space needs user approval.** Representation: P-03 ops-room dressing (video wall, consoles, desks) behind the HQ east glazing x ≈ −15.3, z −20..4, seen from the boulevard; `VAN-C1` interior visible through its side window. |
| **landscape** | Regional palms/ghaf, medians, bus shelters, distant skyline | trees, impostors, towers, terrain | `GhafTree` ×55 (x ±39, ±119 columns and the z ≈ 92 row), `PoliceGreenbelt0-7` (z ≈ 109), `MarinaSpire` ×4, `CrescentTower` ×3, `Landscape` (green) | no | Desert-urban terrain (sand plots, gravel, irrigated beds). Planted medians (P-05). Ghaf rows kept and improved. **Skyline ring at 250–700 m** (P-08) replacing the generic towers. |

**Kit views and zones.**

| View | Kit label | Zone | Must show |
|---|---|---|---|
| V1-boulevard (0.5,1.75,−38) yaw 0 | boulevard approach | streets | Boulevard with ghost-island median, parked cars, palms, facades, skyline |
| V2-district (10,1.75,26) yaw −140 | district overview | streets / facades | Junction with crossings, signals, street-name plate, HQ and blocks |
| V3-curb (−11,1.2,−14) yaw 27 | curb/paver close-up | public_realm | Kerb, pavers, tree grate, curb ramp detail |
| V4-road (3,1.4,−2) yaw 0 | road surface and markings | streets | Asphalt aggregate, lane lines, hatched median, manhole |
| V5-office (−1,1.65,−1) yaw −105 | operational interior | operations (stand-in) | `VAN-C1` with its interior through the window, the HQ façade with the ops-room dressing behind the glass. **No traversable interior exists.** |
| V7-elevated (0,16,−42) yaw 0 | extra | all | Roofscape (screens, tanks), skyline, no plane edge |

### 2.1 Protected walking corridor

**The authority is the NavMesh fingerprint.** It must stay `f40e63e3…2a948` (2480 vertices, 1076 triangles, 6889.80 m²).

**A. Straight-line bands (2 m each side) and approximate paths.** All segments connect.

| Segment | From (x,z) | To (x,z) | Straight m | Approx. path m (waypoints) | Objects in or next to the band |
|---|---|---|---|---|---|
| DOCK → VAN-C1 | (−3.89,−5.21) | (−6.62,−8.29) | 4.1 | 4.6: (−5.9,−6.4) | `PATROL-UNIT-01`, `PatrolDoorGraphics` |
| VAN-C1 → PATROL-UNIT-01 | (−6.62,−8.29) | (−9.79,−10.87) | 4.1 | 4.1 | west kerb, `KerbMarker` (−8.6,−12.3), Station 1 |
| PATROL-UNIT-01 → MAST-S3 | (−9.79,−10.87) | (−5.22,−24.76) | 14.6 | 15.8: (−8.5,−13.8), (−8.5,−17.8) | `PoliceKerbs10`, `DatePalm` (−10.7,−15.8), `Bench` (−11.8,−11), Briefing console |
| MAST-S3 → CHARGE-E3 | (−5.22,−24.76) | (6.95,−23.01) | 12.3 | 12.9: (3.7,−24.2) | Overview console and relief map, `StreetManhole` (4.9,−21) |
| CHARGE-E3 → VEHICLE-A01 | (6.95,−23.01) | (7.08,10.59) | 33.6 | 33.7, straight along the east kerb | `PoliceKerbs16/17`, `DatePalm` (11.4,−16.1), (10.7,−0.8), `SolarMast` (9.2,0), `Signal` (6.7,7.7) |
| VEHICLE-A01 → BARRIER-ZONE-02 | (7.08,10.59) | (1.25,20.02) | 11.1 | 12.8: (5.1,12.6), (4.1,15.6), (1.1,17.8) | `VEHICLE-A01`, `TouringSedan` (3.8,17.9), evidence markers |
| BARRIER-ZONE-02 → DOCK | (1.25,20.02) | (−3.89,−5.21) | 25.7 | 27.4: (−0.7,17.0), (−1.1,13.0), (−3.5,10.0) | Station 2/3, `VehicleCard`, cones ×10, `TrafficOfficer` (−5.5,−2.9) |

**B. Landing discs, radius 2.5 m.**

| Group | Points (x, z) |
|---|---|
| Instruments | PATROL-UNIT-01 (−9.79,−10.87); VEHICLE-A01 (7.08,10.59); BARRIER-ZONE-02 (1.25,20.02); CHARGE-E3 (6.95,−23.01); VAN-C1 (−6.62,−8.29); ROVER-P2 (−1.96,−7.97); MAST-S3 (−5.22,−24.76) |
| Mission nodes | Briefing console (−4.51,−24.18); Station 1 (−6.54,−15.23); Station 2 (−0.75,7.52); Station 3 (−3.59,18.02) |
| Map landing | (−1.30,−24.52) |

**C. Reachable ground (approximate).** See `img/police-walkable.png`. It is all carriageway and sidewalk inside the volume. Plots, building forecourts and the `MobilityPavilion` interior are not reachable.

**D. Placement rules.** The rules are as in `adnoc-zones.md` §2.1 D, with these site specifics:
- **Carriageways and sidewalks** take flush changes only: markings, pavers, tactile paving, grates, manholes, hatching.
  - **Curb ramps at crossings** are drawn as visual ramps over the original 0.16 m kerb step. The robot body may visually step by up to 0.16 m there, which is accepted.
  - **No new free-standing objects** on sidewalks inside the volume: no bins, bike racks or shelters.
- **Plots are free.** Forecourts, hedges, walls, compounds and parking may be built there. They stay below 1.0 m within 0.5 m of the sidewalk edge, so they never overhang it.
- **Outside the volume** (z < −47.92, z > 42.66, |x| > 29.8), content is free: medians, bus shelters, sign gantries.

## 3. Replacement map

The action legend and columns are as in `adnoc-zones.md` §3.

### 3.1 Every environment object, grouped

The ungrouped inventory has one row for each of the 247 environment GameObjects, with pose, world AABB, mesh, materials, layer, colliders, class, zone, corridor distances, action and asset ids. It is in `inventory/police-objects.csv`.

| # | Object (name / mesh) | n | Position(s) x,z | World size x·y·z m | Existing materials | Class | Zone(s) | In nav vol. | Near route | Action | New asset id(s) | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BARRIER-ZONE-02 / Traffic_Control_Barrier | 1 | (-1.0, 23.0) | 3.2×1.5×0.95 | Slab, Ivory, Red, Zinc | catalogue | streets | 1/1 | 0 | upgrade-in-place | `urb.barrier.barricade_3m#B02` | bounds class <4.5 m (3.65) |
| 2 | CHARGE-E3 / RapidCharger | 1 | (10.0, -22.7) yaw -90 | 0.82×2.3×1.1 | Slab, Enamel, Midnight, NightGlass, Ice, Rubber | catalogue | public_realm | 1/1 | 0 | upgrade-in-place | `urb.ev.rapid_charger#E3` | bounds class <4.5 m (2.7) |
| 3 | MAST-S3 / SolarMast | 1 | (-9.2, -28.0) yaw 90 | 1.3×6.9×3.8 | Slab, Titanium, Midnight, WarmWhite, NightGlass | catalogue | public_realm | 1/1 | 0 | upgrade-in-place | `urb.light.pole_twin_7m#S3` | bounds class 4.5-9 m (8.0) |
| 4 | PATROL-UNIT-01 / ElectricPatrolSUV | 1 | (-4.8, -9.0) yaw -79 | 3.4×1.9×5.3 | Rubber, Enamel, Midnight, Charcoal, Zinc, Alloy +6 | catalogue | streets | 1/1 | 1 | upgrade-in-place | `veh.car.suv_patrol#P01` | bounds class 4.5-9 m (6.5); keyword PATROL-UNIT -> heat |
| 5 | VAN-C1 / MobileIncidentOffice | 1 | (-7.4, -1.9) yaw -85 | 4.9×3×6.8 | Midnight, Enamel, Visor, Lagoon, Rubber, Charcoal +8 | catalogue | streets | 1/1 | 1 | upgrade-in-place | `veh.van.mobile_incident_office#C1` | bounds class 4.5-9 m (8.88!): keep diagonal < 9 |
| 6 | VEHICLE-A01 / TouringSedan | 1 | (2.1, 13.4) yaw -55 | 4.8×1.6×5.4 | Rubber, Cobalt, Midnight, Charcoal, Zinc, Alloy +5 | catalogue | streets | 1/1 | 1 | upgrade-in-place | `veh.car.sedan_a#A01` | bounds class 4.5-9 m (7.4) |
| 7 | ROVER-P2 / InspectionRover | 1 | (-3.9, -5.2) yaw -70 | 1.2×1.1×1.4 | Midnight, Enamel, Lagoon, Titanium, Structure, Rubber +2 | rover+catalogue | streets | 1/1 | 1 | keep | — | never modified (rover contract) |
| 8 | Briefing console / TrafficConsole | 1 | (-4.8, -21.4) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | streets | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 9 | CallSign | 1 | (-4.7, -11.7) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | streets | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 10 | CordonTag | 1 | (-1.8, 21.8) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | streets | 1/1 | 0 | keep | — | V8 contract plate; quiz text must stay legible |
| 11 | Overview console / TrafficConsole | 1 | (-1.4, -21.2) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | streets | 1/1 | 0 | keep | — | V8 contract name; mission node |
| 12 | PoliceReliefMap | 1 | (-1.4, -22.7) | 2.9×1.2×2 | Slab, Titanium, Midnight, Sapphire, Structure, WarmWhite | functional | streets | 1/1 | 1 | keep | — | overview table (with Overview console) |
| 13 | Station 1 / TrafficConsole | 1 | (-7.2, -12.4) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | streets | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 14 | Station 2 / TrafficConsole | 1 | (-1.4, 10.3) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | streets | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 15 | Station 3 / TrafficConsole | 1 | (-4.2, 20.9) | 2.5×2.1×0.87 | Slab, Midnight, Titanium, Champagne, Visor, GraphicsAtlas +2 | functional | streets | 1/1 | 1 | keep | — | V8 contract name; mission node |
| 16 | VehicleCard | 1 | (1.1, 11.4) | 1.2×1.7×0.67 | Slab, Titanium, Midnight, GraphicsAtlas | functional | streets | 1/1 | 1 | keep | — | V8 contract plate; quiz text must stay legible |
| 17 | TrafficIDBoard | 1 | (15.5, 25.0) | 4.8×3.4×0.2 | Structure, TrafficID | signage | public_realm | 1/1 | 0 | replace-visual | `sign.monument.site_id` | same 4.8x0.2 base; bilingual fictional text |
| 18 | AsphaltArrow | 3 | (4.0, -30.2); (-3.0, 37.2) yaw 180; (3.0, -43.2) | 1×0×2.8 | Stripe | ground | streets 3 | 3/3 | 0 | replace-visual | `urb.marking.arrow_set` | decal |
| 19 | Landscape | 1 | (0.0, 0.0) | 1200×15×1200 | Greenbelt | ground | landscape | 1/1 | 1 | replace-visual | `terr.desert.base_police` | flush at y=-0.24 inside nav volume +5 m; relief and dunes only outside |
| 20 | PoliceKerbs / PoliceKerbsNN (unique meshes) | 12 | x -8..8, z -75..77 | 0.26×0.24×21 (+3 variants) | Ivory, Basalt | ground | public_realm 10, streets 2 | 8/12 | 3 | replace-visual | `urb.kerb.straight_1m`, `urb.kerb.dropped_1m`, `urb.ramp.curb_ramp_tactile` | same line and 0.24 top |
| 21 | PolicePaint / PolicePaintNN (unique meshes) | 16 | x -78..78, z -83..79 | 0.12×0.01×27 (+7 variants) | Stripe, Ocher, Ice | ground | streets 15, facades 1 | 8/16 | 6 | replace-visual | `urb.marking.decal_set`, `urb.kerb.straight_1m` | merged markings + basalt kerb strips; kerbs keep height |
| 22 | StreetManhole | 3 | (3.5, 1.5); (-6.4, 16.0); (4.9, -21.0) | 0.75×0.03×0.75 | Structure, Zinc | ground | streets 3 | 3/3 | 1 | replace-visual | `urb.manhole.cover_600` | flush |
| 23 | UnitEarth / UnitEarth_* (1 meshes) | 16 | x -11..11, z -70..71 | 2.2×0.03×2.2 | Earth | ground | public_realm 16 | 8/16 | 1 | replace-visual | `urb.treepit.grate_2m` | flush grate + irrigation ring |
| 24 | UnitPave / UnitPave_* (3 meshes) | 8 | x -50..50, z -38..57 | 5×0.24×67 (+2 variants) | Pave | ground | public_realm 8 | 8/8 | 3 | replace-visual | `urb.paving.sidewalk_fit`, `urb.kerb.straight_1m`, `urb.ramp.curb_ramp_tactile` | same top height 0.24; interlock pavers, tactile at crossings |
| 25 | UnitSlab (pad) / UnitSlab_* (1 meshes) | 1 | (-1.4, -21.3) | 2.5×0.18×0.91 | Slab | ground | streets | 1/1 | 0 | replace-visual | `ind.slab.pad_fit` | console/station pad: same footprint and top |
| 26 | UnitTar / UnitTar_* (3 meshes) | 3 | (0.0, 0.0); (0.0, 16.0); (0.0, 16.0) | 16×0.08×194 (+2 variants) | Tar | ground | streets 3 | 3/3 | 3 | replace-visual | `urb.road.carriageway_fit`, `urb.marking.decal_set` | same footprint and top height; aggregate, patches, sand drift, tyre wear |
| 27 | Signal | 2 | (6.7, 7.7) yaw 180; (-6.7, 24.3) | 4.9×6.1×0.45 | Structure, Charcoal, Tint, Red | utility | streets 2 | 2/2 | 1 | replace-visual | `urb.signal.mast_arm_5m` |  |
| 28 | SolarMast | 9 | x -9..9, z -60..69 | 1.3×6.9×3.8 | Slab, Titanium, Midnight, WarmWhite, NightGlass | utility | public_realm 9 | 5/9 | 1 | replace-visual | `urb.light.pole_twin_7m` | same base position |
| 29 | CivicHeadquarters | 1 | (-24.0, -8.0) yaw -90 | 18×10×32 | Stone, Structure, Glazing, Ivory, Tint, Slab +5 | building | checkpoint | 1/1 | 0 | replace-visual | `arch.bldg.public_safety_hq`, `arch.int.ops_room_dressing` | interior visible through glazing only |
| 30 | MobilityPavilion | 1 | (-14.8, -27.2) yaw -90 | 6.6×4.3×15 | Porphyry, Champagne, Enamel, Midnight, Ice, OakSlat +2 | building | public_realm | 1/1 | 0 | replace-visual | `arch.shade.mobility_pavilion` | zone: public_realm (shade structure) |
| 31 | Offices | 10 | x -64..68, z -47..74 | 15×23×18 (+8 variants) | Ivory, Structure, Glazing, Tint, Zinc | building | facades 10 | 1/10 | 0 | replace-visual | `arch.bldg.office_mid` |  |
| 32 | OperationsWing | 2 | (-27.7, -54.0) yaw -90; (22.7, -52.0) yaw 90 | 11×8.2×16 | Stone, Structure, Glazing, Ivory, Tint, Zinc | building | facades 2 | 2/2 | 0 | replace-visual | `arch.bldg.ops_wing` | same footprint 15.7x11.3, 2 storeys |
| 33 | Residences | 11 | x -64..68, z -47..69 | 14×17×22 (+8 variants) | Stone, Structure, Glazing, Ivory, Tint, Zinc | building | facades 11 | 2/11 | 0 | replace-visual | `arch.bldg.residential_mid` |  |
| 34 | PatrolDoorGraphics | 1 | (-4.8, -9.1) yaw -79 | 2.3×0.28×2.1 | GraphicsAtlas | vehicle | streets | 1/1 | 1 | remove-visual | — | absorbed into PATROL-UNIT-01 hero livery |
| 35 | TouringSedan | 5 | x 4..6, z -59..18 | 2.5×1.6×4.9 (+1 variants) | Rubber, Cobalt, Midnight, Charcoal, Zinc, Alloy +5 | vehicle | streets 5 | 3/5 | 1 | upgrade-in-place | `veh.car.sedan_a` | keyword 'Sedan' -> vehicle; keep renderer |
| 36 | TrafficOfficer | 2 | (-5.5, -2.9) yaw -135; (2.8, 8.2) yaw -37 | 0.76×1.8×0.76 (+1 variants) | NavyTextile, Rubber, Skin, Charcoal, Midnight, Zinc +2 | person | streets 2 | 2/2 | 1 | upgrade-in-place | `char.civic.traffic_officer` | keyword 'Officer' -> person + heat; keep renderer |
| 37 | ClimatePlanter | 4 | x -11..11, z -27..46 | 1.5×1.3×4.4 | Porphyry, Earth, Leaf, Sage | vegetation | landscape 4 | 3/4 | 0 | replace-visual | `urb.planter.raised_4m`, `veg.shrub.desert_a` | same box |
| 38 | DatePalm | 16 | x -11..11, z -70..71 | 8.6×7.9×9.7 (+15 variants) | Bark, Sage, Leaf, LeafDark | vegetation | landscape 16 | 10/16 | 4 | replace-visual | `veg.palm.date_a`, `veg.palm.date_b`, `veg.palm.date_c` | trunk at the original pivot; irrigated base |
| 39 | GhafTree | 55 | x -120..119, z -71..93 | 4.6×5.1×4.9 (+31 variants) | Bark, GhafLeaves | vegetation | landscape 55 | 0/55 | 0 | replace-visual | `veg.tree.ghaf_a`, `veg.tree.ghaf_b`, `veg.tree.ghaf_c` | trunk at the original pivot |
| 40 | Bench | 8 | x -12..12, z -23..62 | 0.56×1×2.2 | Bark, Structure | prop | public_realm 8 | 6/8 | 1 | replace-visual | `urb.bench.slat_2m` |  |
| 41 | Emergency_Incident_Cone | 10 | x -3..1, z -5..10 | 0.65×1.1×0.65 | Rubber, Red, Ivory | prop | streets 10 | 10/10 | 10 | replace-visual | `urb.cone.traffic_1m` |  |
| 42 | EvidenceMarker | 4 | x -5..3, z 6..20 | 0.28×0.25×0.28 | Ocher, Midnight | prop | streets 4 | 4/4 | 3 | replace-visual | `prop.marker.evidence_tent` |  |
| 43 | KerbMarker | 6 | x -9..0, z -12..21 | 0.18×0.58×0.18 | Midnight, Ice | prop | streets 5, public_realm 1 | 6/6 | 3 | replace-visual | `urb.bollard.route_marker` | same base |
| 44 | PortableLamp | 1 | (0.1, 17.4) yaw 57 | 1.3×2.6×1.4 | Titanium, Structure, Midnight, WarmWhite | prop | streets | 1/1 | 1 | replace-visual | `prop.light.tripod_floodlight` |  |
| 45 | RapidCharger | 2 | (9.9, -29.8) yaw -90; (-10.1, 41.6) yaw -90 | 0.82×2.3×1.1 | Slab, Enamel, Midnight, NightGlass, Ice, Rubber | prop | public_realm 2 | 2/2 | 0 | replace-visual | `urb.ev.rapid_charger` |  |
| 46 | Traffic_Control_Barrier | 2 | (-5.0, 23.0); (3.0, 23.0) | 3.2×1.5×0.95 | Slab, Ivory, Red, Zinc | prop | streets 2 | 2/2 | 0 | replace-visual | `urb.barrier.barricade_3m` |  |
| 47 | CrescentTower | 3 | (6.1, 119.1) yaw 7; (79.3, 94.1) yaw 7; (-80.7, -20.1) yaw -4 | 18×66×15 (+2 variants) | NightGlass, Champagne, Structure, WarmWhite, Glazing, Titanium +2 | distant | landscape 3 | 0/3 | 0 | replace-visual | `arch.tower.highrise_b` |  |
| 48 | MarinaSpire | 4 | x -87..81, z 26..113 | 15×47×12 (+3 variants) | NightGlass, Champagne, Structure, Glazing, Titanium, WarmWhite +2 | distant | landscape 4 | 0/4 | 0 | replace-visual | `arch.tower.highrise_a` |  |
| 49 | PoliceGreenbelt / PoliceGreenbeltNN (unique meshes) | 8 | x -112..109, z 108..110 | 21×6×6.5 (+7 variants) | GhafSilhouette | distant | landscape 8 | 0/8 | 0 | replace-visual | `veg.impostor.ghaf_cluster` | thinner desert planting; fewer, lower cards |

Non-environment roots are kept: `Late morning sun` (§6), `VR field operator` (15,16,−37), `Adaptive geometry and environment lighting`, `Ceiling fixture 1` (−14,3.5,−27, inside `MobilityPavilion`) and `Ceiling fixture 2` (−8,2.4,−1, at the `VAN-C1` awning).

### 3.2 Catalogue and detection objects: design briefs

| Id | Envelope (world x·y·z m), class | New asset | Must keep | Detail targets |
|---|---|---|---|---|
| `PATROL-UNIT-01` | 3.36·1.90·5.27, yaw −79°, 4.5–9 (6.53) | `veh.car.suv_patrol#P01` | Call sign **P-12** on the rear quarter and roof, matching `CallSign`. Heat keyword `PATROL-UNIT`. Absorbs `PatrolDoorGraphics` (remove-visual). | Generic electric SUV: body panels, glazing, LED light bar, push bar, alloy wheels with tyre sidewalls. Fictional livery: white with a teal band, "TRAFFIC PATROL 12 / الدورية المرورية ١٢". No real crest. |
| `VEHICLE-A01` | 4.83·1.65·5.42, yaw −55°, 4.5–9 (7.44) | `veh.car.sedan_a#A01` | **Body colour BLUE** (quiz). Bonnet and engine bay at the existing front (FX at (2.73, 0.92, 12.83)). | Mid-size sedan with damage-free bodywork, glazing, wheels, blank fictional plates |
| `VAN-C1` | 4.91·3.00·6.76, yaw −85°, 4.5–9 (**8.88**: keep < 9) | `veh.van.mobile_incident_office#C1` | Awning and mast **inside** the envelope. Side panel "Mobile incident office". | High-roof van, roof antenna mast lowered, side awning on 2 legs, interior desk and screens visible through the side window |
| `CHARGE-E3` | 0.82·2.28·1.15, < 4.5 (2.68) | `urb.ev.rapid_charger#E3` | footprint | DC charger cabinet, screen, holstered CCS connector and cable, bollard-protected base |
| `MAST-S3` | 1.26·6.90·3.81, 4.5–9 (7.98) | `urb.light.pole_twin_7m#S3` | footprint ("Roadside lighting mast", battery metric) | Twin-arm LED pole with sensor/CCTV pod and battery box, base plate and anchor cover |
| `BARRIER-ZONE-02` | 3.20·1.48·0.95, < 4.5 (3.65) | `urb.barrier.barricade_3m#B02` | `CordonTag` (B-02) stays separate and legible | Steel barricade with reflective red/white panel, rubber feet, warning lamp |
| `ROVER-P2` | — | — | **never modified** | — |
| `TouringSedan` ×5 | 2.5–5.5·1.65·4.4–4.9 | `veh.car.sedan_a` (white, silver, sand, black, grey variants) | Name (vehicle detection), renderer, bounds ±10 % | as A01, other colours. **None blue**, to avoid confusing the quiz. |
| `TrafficOfficer` ×2 | 0.76·1.82·0.76 | `char.civic.traffic_officer` | Name (person detection and heat) | Generic navy uniform, cap, reflective vest, no insignia |

### 3.3 Add-new content

| Id | What | Rectangle x0..x1, z0..z1 | In the volume / reachable? | Priority |
|---|---|---|---|---|
| P-01 | Building forecourts at sidewalk level (pavers, entrance steps, planters). A 0.6–1.0 m clipped hedge or planter line at each plot edge marks the NavMesh boundary. | all plot frontages | plots: unreachable | P4-P |
| P-02 | HQ vehicle compound: paving, 8 bays with shade canopies, guard booth 2.4 × 2.4 × 3.0 at (−17.8..−15.4, −47..−44.6), boom gate pivot (−15,−44) with a 6 m arm to z −38, anti-ram bollards on the plot edge, sliding gate. Driveway z −44..−38 crosses the sidewalk as a flush dropped kerb. | −33..−18.5, −46..−25; driveway −18.5..−8.1, −44..−38 | plot unreachable; driveway flush | P4-P |
| P-03 | Ops-room dressing behind the HQ east glazing: video wall, 2 rows of consoles, ceiling lights, blinds half-down | −16..−15, −20..4 | inside the obstacle | P4-P |
| P-04 | Air-conditioned bus shelters 4 × 1.6 × 3.0: glazed box, roof AC unit, door, route panel | (11.2..12.8, 56..60) and (−12.8..−11.2, −58.5..−54.5) | outside the volume | P4-P |
| P-05 | Raised planted medians 1.8 m wide (kerbed, gravel and shrubs, a date palm every 12 m); the painted hatch inside the volume tapers into the nose | (−0.9..0.9, 46..95) and (−0.9..0.9, −95..−50) | outside | P4-P |
| P-06 | Overhead direction-sign gantry across the boulevard | (−8.5..8.5, 69.5..70.5) | outside | P4-P |
| P-07 | Service lanes, refuse and utility enclosures, shaded surface parking behind the blocks | plots x beyond ±40 and behind frontages | unreachable or outside | P4-P |
| P-08 | Skyline ring: 12–20 towers at 60–180 m, 250–700 m away, mostly N, NE and NW (city centre), low-rise S. LOD and impostors. | ring | outside | P4-P |
| P-09 | Street-name plates and pedestrian signal heads on the `Signal` poles, which already exist | (6.7,7.7), (−6.7,24.3) | on an existing obstacle | P4-P |

### 3.4 Needs approval

1. **Real-agency names.**
   - "ABU DHABI / TRAINING DISTRICT / TRAFFIC OPERATIONS" on the HQ (`PoliceID.jpg`).
   - The atlas tiles "ABU DHABI · عمليات المرور · Traffic operations 12" and "AL SAHIL AVENUE · مركز التنقل · Mobility point M4".
   - The proposed fictional replacements are in §5.
2. **A traversable operational interior** (the HQ ground floor or the van). The default is non-traversable dressing (P-03).
3. **Street furniture on reachable sidewalks inside the volume**: bins, bike racks, extra shelters, a median inside the volume. These would be obstacles and change the fingerprint. The default is none; equivalents are placed outside the volume.
4. **People sources** for `TrafficOfficer`, and a CC0 vehicle intake if procedural vehicles fail review.

## 4. Asset list for this site

Full specifications are in `asset-catalog.md`. Backgrounds come first.

| Order | Asset id | Count | Zone |
|---|---|---|---|
| 1 | `terr.desert.base_police` (urban sand plots, gravel), `sky.pano.police` | 1 / 1 | landscape |
| 2 | `arch.tower.highrise_a/b/c` + `ctx.bldg.skyline_ring` (P-08) | 7 replaced + 12–20 ring | landscape |
| 3 | `veg.impostor.ghaf_cluster` | 8 | landscape |
| 4 | `veg.tree.ghaf_a/b/c` | 55 | landscape |
| 5 | `arch.bldg.residential_mid` (variants a/b/c) | 11 | facades |
| 6 | `arch.bldg.office_mid` (variants a/b/c) | 10 | facades |
| 7 | `arch.bldg.ops_wing` (civic variant) | 2 | facades |
| 8 | Facade, roof and entrance modules: `arch.facade.*`, `arch.roof.*`, `arch.entrance.canopy_cantilever` | kit | facades |
| 9 | `veg.hedge.clipped_conocarpus`, `veg.bed.irrigated`, forecourt paving (P-01) | ≈ 600 m hedge | facades |
| 10 | `arch.bldg.public_safety_hq` + `arch.int.ops_room_dressing` (P-03) | 1 | checkpoint / operations |
| 11 | `urb.booth.guard`, `urb.barrier.boom_gate_6m`, `urb.bollard.anti_ram`, `urb.gate.sliding_8m`, `urb.shade.parking_canopy` (P-02) | 1 / 1 / 12 / 1 / 2 | checkpoint |
| 12 | `urb.road.carriageway_fit`, `urb.road.junction_fit`, `urb.marking.decal_set` (ghost-island hatch, zebra, stop lines, bays), `urb.marking.arrow_set` | 3 / 1 / set / 3 | streets |
| 13 | `urb.median.planted` + `veg.palm.date_b` (P-05) | ≈ 95 m + 8 palms | streets |
| 14 | `urb.paving.sidewalk_fit`, `urb.paving.tactile_400`, `urb.kerb.straight_1m`, `urb.kerb.dropped_1m`, `urb.ramp.curb_ramp_tactile` (8, at 4 crossings) | 8 / set / ≈ 350 m / ≈ 40 m / 8 | public_realm |
| 15 | `urb.treepit.grate_2m` + `veg.palm.date_a/b/c` | 16 + 16 | public_realm |
| 16 | `urb.light.pole_twin_7m` (+ `#S3`) | 9 + 1 | public_realm |
| 17 | `urb.signal.mast_arm_5m` + `sign.street.name_plate` | 2 | streets |
| 18 | `urb.shelter.bus_ac` (P-04), `sign.street.gantry_overhead` (P-06) | 2 / 1 | landscape / streets |
| 19 | `arch.shade.mobility_pavilion` | 1 | public_realm |
| 20 | `urb.ev.rapid_charger` (+ `#E3`), `urb.bench.slat_2m`, `urb.planter.raised_4m` | 2 + 1 / 8 / 4 | public_realm |
| 21 | `veh.car.suv_patrol#P01`, `veh.car.sedan_a#A01` + 5 sedans, `veh.van.mobile_incident_office#C1` | 1 / 6 / 1 | streets |
| 22 | `urb.barrier.barricade_3m` (+ `#B02`), `urb.cone.traffic_1m`, `prop.marker.evidence_tent`, `prop.light.tripod_floodlight`, `urb.bollard.route_marker`, `urb.manhole.cover_600` | 2 + 1 / 10 / 4 / 1 / 6 / 3 | streets |
| 23 | `sign.monument.site_id` (TrafficIDBoard), `sign.*` S-P01..S-P20 | §5 | all |
| 24 | `char.civic.traffic_officer` | 2 | streets (if a source is approved) |

## 5. Signage (Police district)

All texts are fictional. **Every Arabic string: needs fluent reviewer.**

| Id | Location (x, z, mount) | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-P01 | HQ fascia, boulevard side (x −15, z −8, h 7) | PUBLIC SAFETY CENTRE | مركز السلامة العامة | 6.0 × 1.0 | needs fluent reviewer; **replaces a real-place prefix, needs your decision** |
| S-P02 | HQ entrance canopy | TRAFFIC OPERATIONS · PUBLIC ENTRANCE | عمليات المرور · مدخل الجمهور | 3.0 × 0.6 | needs fluent reviewer |
| S-P03 | `TrafficIDBoard` replacement (15.5, 25), street-name monument facing the east–west street | AL WAHA STREET · CIVIC CENTRE | شارع الواحة · المركز المدني | 4.8 × 3.35 | needs fluent reviewer |
| S-P04 | street-name plates on the `Signal` poles (6.7,7.7), (−6.7,24.3) | AL SAHIL AVENUE / AL WAHA STREET | شارع الساحل / شارع الواحة | 1.2 × 0.3 each | needs fluent reviewer |
| S-P05 | overhead gantry P-06 (z 70), northbound | CITY CENTRE ↑ · AL WAHA STREET ← → | وسط المدينة ↑ · شارع الواحة ← → | 6.0 × 2.0 | needs fluent reviewer |
| S-P06 | checkpoint booth P-02 | VISITORS – REPORT HERE | الزوار – يرجى المراجعة هنا | 1.2 × 0.4 | needs fluent reviewer |
| S-P07 | boom gate P-02 | STOP | قف | Ø0.75 octagon | needs fluent reviewer |
| S-P08 | compound gate P-02 | AUTHORISED VEHICLES ONLY | للمركبات المصرح لها فقط | 0.9 × 0.6 | needs fluent reviewer |
| S-P09 | compound exit P-02 | NO ENTRY | ممنوع الدخول | Ø0.75 (regulatory) + plate | needs fluent reviewer |
| S-P10 | bus shelters P-04 | BUS STOP | موقف الحافلات | 1.2 × 0.3 | needs fluent reviewer |
| S-P11 | EV chargers (CHARGE-E3, 2 others) | EV CHARGING | شحن المركبات الكهربائية | 0.6 × 0.2 | needs fluent reviewer |
| S-P12 | `MobilityPavilion` fascia | MOBILITY POINT M4 | نقطة التنقل M4 | 3.0 × 0.5 | needs fluent reviewer (the existing tile uses "مركز التنقل"; choose one) |
| S-P13 | `VAN-C1` side | MOBILE INCIDENT OFFICE | مكتب الحوادث المتنقل | 2.0 × 0.4 | needs fluent reviewer |
| S-P14 | `PATROL-UNIT-01` livery | TRAFFIC PATROL 12 | الدورية المرورية ١٢ | doors 1.4 × 0.3 | needs fluent reviewer; **P-12 must match the quiz** |
| S-P15 | barricades and barrier boards (incident) | INCIDENT AREA – DO NOT CROSS | منطقة حادث – ممنوع العبور | 1.2 × 0.3 | needs fluent reviewer |
| S-P16 | building entrances (each block) | BUILDING 14 (numbers vary) | مبنى ١٤ | 0.6 × 0.3 | needs fluent reviewer |
| S-P17 | retail fascias (ground-floor frontage) | PHARMACY · CAFÉ · SUPERMARKET · OPTICIAN (generic, no brands) | صيدلية · مقهى · سوبرماركت · بصريات | 3.0 × 0.6 each | needs fluent reviewer |
| S-P18 | parking behind blocks (P-07) | PARKING | مواقف السيارات | 0.6 × 0.6 (P symbol + text) | needs fluent reviewer |
| S-P19 | crossings | pedestrian-crossing symbol signs (no text) | — | 0.6 × 0.6 | symbol only |
| S-P20 | junction approaches | GIVE WAY (inverted triangle) | أفسح الطريق | 0.9 triangle | needs fluent reviewer |

**Functional plates stay unchanged:**
- `CallSign` (P-12);
- `VehicleCard` (BLUE);
- `CordonTag` (B-02).

## 6. Lighting, sky and horizon

**Sun.**
- **As authored:** elevation 27.2° and azimuth 125.0°, which is compass **125° (south-east, morning)**.
- **At runtime:** `SiteLook` **fixes elevation at 40°** ("at the authored angle the street lies in shadow") and keeps the azimuth. Rotation Euler(40, 305, 0).
- **The bake must use 40°, not the authored 27.2°.** Set the scene light to SiteLook's value before baking (plan §2 lighting).
- **Light:** intensity 1.9, colour (1.00, 0.95, 0.88).
- **Ambient:** trilight sky (0.44, 0.52, 0.66), equator (0.48, 0.49, 0.51), ground (0.32, 0.31, 0.30).
- **Haze:** (0.70, 0.76, 0.84), density 0.0026, band 0.07, sky exposure 0.8, deepen 0.7.
- **Date/time approximation (documented):**
  - **1 March, 09:58 GST**: elevation 40.1°, azimuth 124.9°.
  - Alternative: 15 October, 09:28 GST (39.2° / 125.6°).
- **Shadows:** they fall to the north-west (bearing 305°) at 1.19 × height.
  - East-side blocks (17.4–23.4 m) throw shadows about 17 m west, so the east half of the boulevard is partly shaded in the morning. That is a natural look; keep it.

**Sky panorama.**
- At least 4096 × 2048, no sun disc.
- Content: "cooler broken cloud": scattered to broken cumulus (40–60 %), with the sun's quadrant left clear.
- The sun sits at **u ≈ 0.403, v ≈ 0.722**.
- Source: the P2 HDRI `quarry_03` (sun ≈ 41°, scattered cumulus), rotated, with the sun removed (`asset-catalog.md` §14).

**Horizon.**
- The skyline ring (P-08) to the N, NE and NW at 250–700 m: 60–180 m towers with set-backs, fins and screened crowns.
- Low-rise residential to the S.
- Hazed by fog (50 % at 320 m).
- The terrain is sand and gravel urban fringe; extend it to ≥ 950 m.
- Avoid a uniform tower height: vary in 3 bands.

**Interiors behind glass.**
- The ops room (P-03) is lit by its own baked area lights, balanced to read through tinted glass at about −1 EV against the façade.
- The `MobilityPavilion` light (`Ceiling fixture 1`) is kept.

## 7. Open items

- **P2 test:** `CalculatePath` status for all 7 stops; vision counts 14 / 2 / 5 at the fixed poses.
- **`VAN-C1` bounds:** 8.88 against the 9 m threshold, so the margin is tight.
- **Colour checks:** keep `VEHICLE-A01` blue, and keep all other sedans non-blue.

## 8. Method

This uses the same read-only method and scripts as `adnoc-zones.md` §8 (`tools/run_all.sh`). The walkability image is an approximation for placement guidance; the NavMesh fingerprint is the acceptance test.
