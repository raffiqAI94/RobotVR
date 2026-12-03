# GITEX photoreal pass: gitex-09 Airport (worker `airport`)

Status 2026-12-03: 11 Blender assets built, checked and previewed, including the terminal curtain-wall bay
(item 4). The placement file is written: `docs/gitex/photoreal/placements/gitex-09.airport.json`, with 76 items in
Unity world coordinates.

Recipes are in `RemasterPipeline/blender/recipes/gitex/airport/`. The helpers are in `_aplib.py`: lofts with metric
UVs, airfoils, and skin-conformed patches and seams. They use the shared `recipes/gitex/_gxlib.py` for the Unity-only
material names (`airframe`, `painted_steel_ivory`, `painted_steel_charcoal`, `painted_steel_navy`).
Outputs are in `RemasterPipeline/out/gitex-blender/<asset>/`: FBX (LOD0/1/2), `.blend`, `manifest.json` and
Workbench previews. All builds pass `parts.finish()`: size and diagonal, triangles, library materials, no floating
groups. No colliders. Pivot = footprint centre on the ground, +Y = asset front.

Build, one at a time and low priority:
`nice -n 19 ionice -c 3 Tools/blender-4.5.17-linux-x64/blender --background --factory-startup -t 4 --python-exit-code 1 --python RemasterPipeline/blender/recipes/gitex/airport/<recipe>.py -- --out RemasterPipeline/out/gitex-blender`.
`apron_small_items.py` takes an extra `--variant a|b|c` for the chocks, cone and bollard.

## Assets

| Asset id | Size x/y/z (m) | Tris LOD0 / LOD1 / LOD2 | Materials |
|---|---|---|---|
| `gx.airport.airliner` | 35.85 x 37.57 x 11.77 | 60,764 / 27,343 / 10,936 | airframe, glass, black_plastic, aluminium_cladding, brushed_steel, painted_steel_grey, rubber, painted_steel_red/green (beacons, nav lights), emissive_white (taxi lights) |
| `gx.airport.boarding_bridge` | 15.81 x 6.96 x 7.55 | 31,922 / 14,363 / 5,744 | aluminium_cladding, painted_steel, painted_steel_grey, glass, black_plastic, rubber, galvanized_steel, brushed_steel, steel_grating, painted_steel_yellow, concrete, emissive_white |
| `gx.airport.flood_mast_28m` | 3.50 x 1.90 x 29.35 | 12,014 / 5,406 / 2,161 | galvanized_steel, painted_steel_grey, glass, brushed_steel, steel_grating, black_plastic, copper, painted_steel_red, concrete |
| `gx.airport.ground_power_unit` | 1.64 x 3.75 x 2.42 | 18,144 / 8,164 / 3,265 | painted_steel_ivory, painted_steel_charcoal, rubber, galvanized_steel, black_plastic, painted_steel_yellow/red/green, brushed_steel |
| `gx.airport.belt_loader` | 2.00 x 7.32 x 3.28 | 13,532 / 6,088 / 2,434 | painted_steel_yellow, painted_steel_grey, painted_steel_charcoal, black_plastic, rubber, galvanized_steel, brushed_steel, emissive_white, painted_steel_red |
| `gx.airport.baggage_cart` | 1.59 x 3.46 x 2.10 | 11,332 / 5,098 / 2,038 | galvanized_steel, painted_steel_charcoal, painted_steel_navy, rubber, black_plastic, painted_steel_red, painted_steel |
| `gx.airport.stand_guidance_sign` | 1.74 x 0.96 x 6.03 | 1,816 / 816 / 326 | painted_steel_charcoal, galvanized_steel, black_plastic, glass, painted_steel_yellow, emissive_white, concrete |
| `gx.airport.wheel_chock_pair` | 0.67 x 1.66 x 0.20 | 1,084 / 486 / 194 | painted_steel_yellow, rubber, black_plastic |
| `gx.airport.traffic_cone` | 0.38 x 0.38 x 0.75 | 508 / 228 / 91 | painted_steel_red (body), painted_steel (bands), rubber |
| `gx.airport.apron_bollard` | 0.50 x 0.50 x 1.17 | 2,492 / 1,120 / 448 | painted_steel_yellow, black_plastic (bands), concrete |
| `gx.airport.terminal_bay` | 4.35 x 6.88 x 14.40 | 744 / 334 / 132 | coastal_glazing, aluminium_cladding, coastal_roof, concrete, concrete_kerb, plaster_render, painted_steel_charcoal, emissive_white |

The UV-stretch fraction is at most 4.5 % (airliner LOD0, from the lofted nose and tail tips). It is under 2.5 % on
LOD0 of everything else.

### Notes per asset (sources and design)

- **Airliner.** Generic A320-class twin-jet, unbranded white. There is no livery, text or registration.
  - Dimensions are A320ceo public data: length 37.57 m, span 35.84 m with blended sharklets, height 11.76 m,
    fuselage 3.95 x 4.14 m, wheelbase 12.64 m, track 7.59 m.
  - Tyres: main 1.17 m (46x17R20), nose 0.76 m.
  - Wing: LE sweep 27.5 deg, dihedral 5.1 deg, t/c 15 to 10.5 %, washout 3 deg.
  - Engine: CFM56-type nacelle, centre line ±5.75 m, 0.59 m ground clearance.
  - Fuselage: an analytic loft (72 segments) with a blunt nose and an upswept tail cone. The belly and wing-root
    fairing is an inflated offset of the lower skin, so it has no seams.
  - Glazing: six cockpit windows (black surround plus glass, conformed to the skin) and 2 x 47 cabin windows at
    0.533 m pitch.
  - Seams: door, overwing-exit, cargo-door and service-panel seams. The L1 door is open (dark doorway) for the
    bridge.
  - Nacelle: aluminium intake lip, dark fan face with 24 blades and a spinner, fan cowl with seam lines, separate
    core cowl, nozzle and plug. Pylons have aft fairings, and there are 4 flap-track fairings per side.
  - Gear: main gear with oleo, torque links, side stay, leg door and twin tyres; nose gear with twin tyres, drag
    brace, taxi lights and aft doors.
  - Small details: APU exhaust, beacons, antennas, pitot probes, nav lights.
  - Positions are a compromise between A320 data and the sector reference anchors. The nose gear is 6.5 m aft of the
    nose (real ~5.1-5.9), the intake is at 15.4 m and the main gear at 19.1 m. This keeps the "Nose gear contact" and
    "engine intake" comparator anchors within ~10 px of the Codex positions that matched the reference.
  - Manifest `anchors`: `door_L1_sill` (-1.94, 13.535, 3.42), nose tip, gear.
- **Boarding bridge.** Modelled after `zayed_airport_jet_bridge.jpg` (cab, canopy, bogie, stair) and the glazed
  X-braced tunnel of `09_airport.png`. No branding.
  - Rotunda on a column with a cone head and a short fixed link into the facade.
  - Tunnel A (4.70 m, 2.62 x 2.90 m) and tunnel B (4.55 m, 2.32 x 2.62 m), telescoped 0.95 m. Both have glazed
    sides, posts, chords, X bracing in front of the glass, a ribbed roof and floor beams.
  - Drive column: two square lift columns, a cross beam, slewing ring, twin solid wheels, drive motors, a control
    box and bumper bars.
  - Cab: clad box with side windows, roof floodlight, amber beacon and AC unit. The canopy bellows lean in at the top
    to follow the fuselage curve, with a padded rubber edge, a floor bumper and a levelling wheel.
  - Service door, grated landing and a 45 deg service stair to the apron. Floodlight under tunnel A.
  - Built in a door frame and then recentred. `manifest.anchors.door_contact` = the door sill in the asset frame;
    `pivot_world_for_yaw180` = its world pivot for this stand.
- **Flood mast 28 m.** Typical apron high mast (25-35 m).
  - 16-sided tapered galvanized shaft (0.80 to 0.30 m) in 3 slip-jointed sections, on a flanged base with gussets,
    12 anchor bolts and a pile cap. Hand-hole and earth strap at the base.
  - Head frame at 27.4 m with a guard rail and grating, carrying 10 LED floods (8 aim +Y, 2 aim back), plus an
    obstruction light and an air terminal.
  - Mid-height crossarm at 14.65 m with 2 dome cameras and a junction box. It deliberately encloses the leftover
    Codex pole head; see the placement notes.
- **GSE.** Fictional and unbranded.
  - GPU: towable 90 kVA class, ivory body, louvred doors, rear control panel, coiled output cable and plug, exhaust
    stack.
  - Belt loader: yellow chassis, operator station with a roof, 7.6 m boom raised to 2.55 m, black belt with cleats,
    fold-down rails, lift cylinders, stabiliser.
  - Baggage cart: static covered cart with a navy roof and curtains (one side closed, one rolled up), drawbar and
    hitch.
- **Terminal bay.** A repeatable facade bay 4.352 m wide: the Codex bay pitch measured along its 8.85 deg sloped
  facade line.
  - Ground floor: plinth and kerb, glazing with sill and door-head transoms.
  - Spandrel band at the departures slab (4.0-4.75 m), with shadow gaps.
  - Upper curtain wall to 12.4 m: 1.088 m mullions with deep caps, transoms every 1.53 m, tinted
    `coastal_glazing`.
  - Cantilevered roof canopy, 3.4 m deep: rounded fascia, crown rising behind, slatted aluminium soffit (the curved
    roof edge of the reference).
  - Behind the glass: slab edge, ceiling with light strips and back wall, so the glass has depth.
  - It is a 3 m deep shell; the back is never seen from the apron. Bays abut without coincident faces: each bay owns
    only its -X mullion.
- **Small items.** Wheel chocks (1.22 m gap for the 1.17 m main tyre, rope and handles), a 0.75 m cone, a 1.10 m
  yellow/black bollard, and a stand guidance display on a 5 m post. The display is blank: abstract LED rows, no
  characters.

## Placement (`placements/gitex-09.airport.json`)

| Item | Position (Unity world), yaw | Fit |
|---|---|---|
| airliner | (4.874, 0.044, 68.244), 90 | Same root, fuselage line and nose (x 23.659) as the Codex aircraft. L1 door sill at world (18.409, 3.464, 70.184) on the port (+Z, far-from-camera) side. |
| boarding_bridge | (23.664, 0.044, 72.866), 180 | The door contact maps exactly to the airliner L1 sill; the canopy is 0.08 m off the skin at the sill. Rotunda centre (29.151, 73.76), 0.08 m clear of the terminal_bay facade line (x = 35.559 - 0.1558 (z - 43.244)) and under the canopy. It also fits the old Codex stepped facade (0.17 m in front of bay j=7). Tunnel axis is slewed 12 deg off +X. Drive wheels at (21.42, 72.12), ≥1.1 m clear of the nose. |
| boarding_bridge (optional, vacant stand) | (20.984, -0.065, 90.066), 180 | Where the Codex second bridge was. Same relation to bay j=11. |
| flood_mast_28m ×4 | (-45/-30/-15/0, 0.044, 52), 0 | At the Codex pole positions. Replaces the pole renderer. |
| flood_mast_28m ×4 (background) | (17.0, 97.72), (13.0, 128.55), (7.41, 164.05), (-10.1, 178.97), y -0.065, yaw 180 | The row of masts behind the aircraft seen in the reference (u 0.18-0.43); each is ≥ 8 m in front of the terminal canopy line. |
| stand_guidance_sign | (30.0, 0.044, 68.244), -90 | On the stand centre line, facing the aircraft. |
| ground_power_unit | (21.5, 0.044, 63.8), 90 | Under the starboard nose, camera side. |
| belt_loader | (14.11, 0.044, 62.89), 0 | At the starboard forward cargo door. The boom bumper is 0.1 m off the skin. |
| baggage_cart ×2 | (11.6 / 8.0, 0.044, 58.6), 90 | Coupled train, 2 m clear of the nacelle. |
| wheel_chock_pair ×2 | (4.519, 0.044, 63.989 / 72.499), 90 | Fore and aft of the outer main tyres. |
| traffic_cone ×5 | wingtips, engine intakes, tail | |
| terminal_bay ×37 | (35.559 - 0.67 j, y, 43.244 + 4.3 j), yaw -98.853, j = 0..36 | The pivot is the outer face of the curtain wall, on the line through the Codex bay faces. Bays 0-14 replace the Codex terminal; 15-36 extend it to z ≈ 198, so its far end is at u ≈ 0.32 as in the reference. Item 0 lists the 9 `Passenger terminal and docked bridge/*` renderers. |
| apron_bollard ×16 | rotunda column guards, plus a kerb line 1.2 m in front of the facade (bays 2-5, 8-10, 12-13) | |

Items with z > 77 (beyond the apron concrete) sit on the distant-ground plane (y -0.065).

**Replaced renderers** (hidden; the integrator keeps any colliders):
- The six `Airport environment/Coastal works/Parked narrow-body • 37.57 m/{airframe, brushed_steel, coastal_glazing,
  galvanized_steel, painted_steel_charcoal, rubber}` renderers.
- `Airport environment/Coastal works/AP-B04 apron and terminal/galvanized_steel`, which holds only the 4 pole shafts.
- All 9 `Airport environment/Coastal works/Passenger terminal and docked bridge/{aluminium_cladding,
  coastal_glazing, coastal_roof, concrete_formed, galvanized_steel, painted_steel_charcoal, ro_galvanized,
  ro_satin_inox, rubber}` renderers. They hold the old fin facade and both Codex bridges, which are merged per
  material.

Never touched: AP-B04, the loose and stored chocks, Released bay, the tractors and dollies, QA markers, the rover,
the Travel surface.

**Placement check.** `recipes/gitex/airport/_compose_check.py` loads every placed LOD0 with the Unity-to-Blender
transform and adds proxies of the Codex terminal and apron. It renders the locked reference camera, a plan view and
a docking view. The output files are `RemasterPipeline/out/gitex-blender/gx.airport.airliner/gx.airport.airliner_stand_compose_{refcam,plan,dock}.png`.
In these renders the bridge cab meets the open L1 door and the rotunda stands at the facade. They are Workbench
renders, a development aid only and not Unity evidence.

## Open problems / integrator actions

1. **The Codex bridges have no renderer of their own.** In `CoastalAirfield.cs` the bridge loop in `Airfield()`
   merges them per material with the terminal facade. The placement therefore replaces the whole terminal group and
   rebuilds it from `gx.airport.terminal_bay` ×37. To keep the Codex terminal instead, drop the terminal_bay items and
   remove the bridge loop in the builder. Otherwise the Codex tunnel (x 19.6 to 34.4, z 66.3 to 68.8) runs through
   the new airliner's nose. The new bridge fits both facades.
2. **The Codex pole heads stay.** They are 1.8 x 0.12 x 0.43 m boxes at y 14.65, merged into
   `AP-B04 apron and terminal/painted_steel_charcoal` with the apron joint lines. The new masts' crossarms enclose
   them with ≥7.5 cm margin on every side. If the builder is edited anyway, drop them (lines 77-78) and the crossarm
   becomes ordinary detail.
3. Terminal bays beyond z 77 stand on the distant-ground plane (y -0.065), 0.109 m lower than the apron. That leaves
   an 11 cm step in the roof line at the apron edge, only noticeable up close. The bay is a facade shell, not a full
   building: there is no roof surface beyond 3.4 m, no end walls and no side view.
4. The airliner is tuned for the reference view at about 70 m. Fine seams (door outlines, 18 mm) are sub-pixel there
   and may shimmer without TAA. Cockpit windows are a simplified A320 pattern.
5. The bridge stands still at one extension. The cab's front is a fixed shape (canopy fitted to this airliner type's
   section at L1). The second-stand bridge has no aircraft, so its cab hangs in its parked position.
6. The GSE colours are an editorial choice (ivory GPU, yellow belt loader, navy cart roofs). There is no amber
   emissive in the library, so the beacons are painted yellow. The cone uses `painted_steel_red`, because the
   library has no orange.
7. Workbench previews show `glass` and `coastal_glazing` as opaque. The window and cockpit panes have a
   `black_plastic` backing, so they read dark even if Unity's glass is transparent. The terminal glass has a lit
   interior shell behind it.
