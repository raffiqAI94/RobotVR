# Worker `water`: gitex-12 wastewater and gitex-11 desalination

Built 2026-12-02/03 under `CONTRACT.md`. All recipes pass `parts.finish()`. Outputs are in
`RemasterPipeline/out/gitex-blender/<id>/`: FBX, .blend, manifest.json and Workbench previews. The previews are a
development aid only, not Unity evidence.

- Recipes are in `RemasterPipeline/blender/recipes/gitex/wastewater/` and `.../gitex/desal/`.
- Shared helpers:
  - `recipes/gitex/_gxlib.py` (new). It holds the Unity-only material names for gitex recipes and their preview colours.
  - `recipes/gitex/_waterlib.py` (mine). It provides ring geometry, victaulic couplings, light rails, ladders and
    joints, `hang_check`, and context previews.
- Placements:
  - `placements/gitex-12.water.json` (25 items)
  - `placements/gitex-11.water.json` (64 items)

Build one recipe:

```
nice -n 19 ionice -c 3 Tools/blender-4.5.17-linux-x64/blender --background --factory-startup -t 4 --python-exit-code 1 --python RemasterPipeline/blender/recipes/gitex/<sector>/<asset>.py -- --out RemasterPipeline/out/gitex-blender
```

Some recipes also render `<id>_ctx_*.png`. These views show the asset together with a ghost rebuild of the existing
Codex geometry, taken from `CoastalWaterworks.cs` / `CoastalEnvironments.cs`. That ghost is never exported. I used
these views to check fit and clearances.

## Assets

| Asset id | Size x/y/z (m) | Tris LOD0 / LOD1 / LOD2 | Frame / pivot |
|---|---|---|---|
| `gx.wastewater.clarifier_works` | 17.88 x 21.68 x 2.72 | 45,638 / 20,537 / 8,214 | Clarifier centre, Unity (10.035, 0, 16.7), yaw 0 |
| `gx.wastewater.bridge_dressing` | 8.69 x 1.78 x 1.72 | 6,148 / 2,766 / 1,106 | **Parented**: bridge local (X arm, Y = local Z, Z = local Y, z 0 = deck 0.825) |
| `gx.wastewater.utility_building_a` | 13.67 x 8.40 x 6.88 | 30,408 / 13,682 / 5,473 | Footprint centre (11.65 x 6.0 shell, coping 5.40), +Y front |
| `gx.wastewater.utility_building_b` | 11.44 x 8.70 x 5.69 | 23,128 / 10,406 / 4,163 | Footprint centre (10 x 7 shell, coping 4.56), +Y front |
| `gx.wastewater.utility_building_c` | 11.44 x 8.89 x 5.69 | 23,678 / 10,655 / 4,261 | Footprint centre (10 x 7 shell, coping 4.56), +Y front |
| `gx.wastewater.aeration_basin` | 14.52 x 18.72 x 2.44 | 21,132 / 9,508 / 3,802 | Codex basin centre; X/Y = backdrop local x/z |
| `gx.wastewater.light_pole` | 0.60 x 2.06 x 8.10 | 1,028 / 462 / 184 | Pole centre; bracket along +Y |
| `gx.wastewater.storage_tank` | 10.60 x 11.38 x 8.95 | 8,420 / 3,788 / 2,358 | Tank centre; ladder on +Y |
| `gx.desal.hall_dressing` | 8.21 x 5.45 x 1.51 | 5,288 / 2,379 / 951 | World x, z - bay start; hangs from 5.76 m |
| `gx.desal.wall_bay` | 5.20 x 0.24 x 5.89 | 2,676 / 1,204 / 480 | Module centre on the floor; +Y = hall interior |
| `gx.desal.trench_drain` | 5.80 x 0.60 x 0.04 | 492 / 220 / 88 | Section centre on datum y 0 (floor top 0.03) |
| `gx.desal.train_manifold` | 2.09 x 0.43 x 2.52 | 23,440 / 10,547 / 4,219 | Codex rack root (world x, z - root, height) |
| `gx.desal.bollard` | 0.23 x 0.23 x 1.08 | 1,726 / 776 / 310 | Bollard centre |
| `gx.desal.column_panel` | 0.60 x 0.38 x 3.17 | 900 / 404 / 162 | Column face, floor level; panel faces +Y |

**Pivot deviations from the contract.** Three assets use the Codex frame instead of the footprint centre, so they
align exactly with the existing geometry. Hanging items use the roof as their reference.

- `clarifier_works` uses the clarifier centre (this is also its footprint centre).
- `bridge_dressing` uses the bridge transform.
- `train_manifold` uses the rack root.
- `hall_dressing` uses the bay start, and its parts hang from the roof.

**Materials.**

- Library slots: concrete, concrete_kerb, galvanized_steel, brushed_steel, painted_steel(_grey/_yellow/_blue/_red/_green),
  steel_grating, aluminium_cladding, glass, black_plastic, rubber, emissive_white.
- Unity-only names: plaster_render_sand, coastal_glazing, painted_steel_ivory, painted_steel_charcoal.
- `glass` (transparent) is used only for the RO hall windows and a spindle cover.
- Building windows use the opaque `coastal_glazing`, because the buildings have no interiors.

**Dimensions and sources.**

- Plant practice for 17 m peripheral-drive secondary clarifiers (WEF MOP 8 / Metcalf & Eddy):
  - 90 deg V-notch weir at 250 mm pitch;
  - scum baffle 0.5 m deep;
  - feedwell diameter about 23 % of the tank diameter.
- Pipes and flanges follow ASME B36.10 / B16.5 via `parts`.
- Rails and stairs follow `parts` conventions.
- Doors are 1.0 x 2.2 m.
- Walls are 250 mm blockwork.
- The lighting column is EN 40-style, 8 m.
- The tank follows API 650 practice (1 m courses, 10 deg cone roof).
- Reference photos used: `wastewater_secondary_clarifier.jpg`, `scenes/12_*`, `seawater_ro_membrane_hall.jpg`, `scenes/11_*`.

## gitex-12 wastewater

### What each asset adds

- **clarifier_works.**
  - Launder: a 160 mm concrete launder wall and a stainless V-notch weir. Notch bottoms are at 0.05 and the water is at
    0.06, so it reads as overflowing.
  - Sloped aluminium launder covers.
  - Scum baffle on brackets, and a scum box with a beach plate at 50 deg.
  - Centre: a concrete column drum (it covers the Codex pier), a turntable guard cage, and a feedwell (r 1.95, top 0.30)
    with stiffeners and radial supports.
  - A grated walkway ring between the wall and the existing yellow ring. The ring itself is not duplicated.
  - Formwork joints and tie-hole plugs on both wall faces. These sit on the Codex wall, so the recipe allows only them
    as "floating" and checks that they are within 12 mm of the wall faces.
  - Outlet at 93.6 deg:
    - DN400 through-wall pipe with a puddle flange;
    - concrete outlet chamber with grating covers, a blue penstock headstock and a yellow handwheel;
    - yellow guard rails in the ring's style, and a 4-riser stair;
    - DN500 outlet into a grade collar;
    - DN150 drain with a gate valve.
  - A lifebuoy station (135 deg) and the bridge LCS (115 deg).
- **bridge_dressing** (rides on the rotating bridge):
  - grating walkway with toe boards;
  - C460 side girders with stiffeners and cross beams (none at the scraper drop arm);
  - X-bracing in every handrail panel, so the sides read as a 1.3 m truss like the reference;
  - a closing rail at the centre end;
  - door, lamps and stop button on the existing drive cabinet;
  - a blue gear motor on the end carriage;
  - a cable ladder along the trailing girder;
  - a surface scum skimmer on the leading side (-local Z). It runs from r 2.44 to 6.23, from world 0.025 to 0.265, and
    dips into the water.
- **Three plant buildings**, each with parapet, coping, string course, control joints, steel doors with canopies and
  lights, louvres, windows with sills, AC condensers, downpipes, roof vents and fans, a roof hatch with rail, and a
  caged ladder.
  - **A** (blower house): three 2.0 x 2.8 m intake louvres. It also has two DN400 air mains with butterfly valves
    dropping into grade sleeves.
  - **B** (MCC): three split-AC units and electrical signs.
  - **C** (workshop): a roller shutter and bollards.
- **aeration_basin** (3 instances):
  - precast coping on the long sides and the far end (top 0.70; the water is at 0.62);
  - a DN300 air header on supports, rising from a grade sleeve;
  - six DN150 inverted-U drop legs over the Codex rail into the water, each with a lever butterfly valve and a grooved
    coupling.
- **light_pole**: 11 instances. Five stand on the old Codex pole positions, four are distant, and two are at the
  clarifier, clear of the robot's view of the CL-02 marker.
- **storage_tank**: 2 instances behind the building row, visible above the roofs.

### Renderers hidden (each one checked to draw only parts that my items replace)

| Renderer | What it draws | Replaced by |
|---|---|---|
| `Aeration banks…/plaster_render_sand` | The 6 wall boxes (72 tris) | Six back-row buildings |
| `Aeration banks…/galvanized_steel` | The 6 roof slabs | Six back-row buildings |
| `Aeration banks…/ro_galvanized` | The old cross headers, laterals and the 5 lamp columns | `aeration_basin` and `light_pole` |
| `Aeration banks…/coastal_light` | The 5 lamp heads | `light_pole` |
| All four renderers of `Coastal works • auxiliary building` | That building only | Building A |

Building A sits on the auxiliary building's exact footprint. The QA mark "Right building upper left" stays on the
coping corner.

These are kept:

- water (`coastal_basin`, tank and basins);
- `coastal_salt` foam and the localized foam;
- the plinths (`concrete_formed`) and the yellow basin rails;
- every clarifier tank renderer, including the staff gauge, plate and handrail ring;
- the bridge and the wheel;
- the travel surface and QA markers.

### Clearances

- Inside the bridge sweep (r < 8.6), nothing fixed rises above world 0.40. The bridge's lowest member, the bottom
  chord, is at 0.411.
- The feedwell rim (0.30) and the scum-box beach (r >= 6.40) clear the new girders (0.415) and the skimmer (r <= 6.23).
- The traction wheel (x 8.28-8.49, r 0.24) is untouched. The gear motor sits inboard at x 8.15-8.27.
- Nothing is placed on the travel surface (x <= 0.98). Nothing is placed in the south-west line of sight to the
  CL-02 staff and plate.

## gitex-11 desalination

### What each asset adds

- **hall_dressing** (10 bays):
  - 4 LED high-bay lamps per bay, in two rows (x -0.8 and x 6.9, lens at 4.62);
  - a 450 mm ladder cable tray at x 5.2 / 4.30 m;
  - trapeze hangers and cables for the existing Codex cable ladder.
  - Everything hangs on rods from 5.76. `hang_check` confirms every part reaches the roof, except cables lying on the
    Codex ladder.
- **wall_bay** (10 east + 10 west):
  - 0.9 m upstand;
  - transparent glazing from 1.0 to 2.65 m;
  - 40 deg aluminium louvres from 2.75 to 5.6 m, like the reference;
  - a fascia up to the roof.
- **trench_drain** (10 x 5.8 m): lies on the existing trench line at x -1.12.
- **train_manifold** (RO-02..RO-06): stainless DN150 concentrate manifolds at the outlet ends, with DN80 stubs and blue
  victaulic couplings. The ctx preview shows they clear the next train's motor skid and riser.
- **bollard** (10): at the aisle-side corners of the RO-01 and RO-03..06 skids.
- **column_panel** (9): on the column flange faces.

### Renderers hidden

| Renderer | What it draws | Replaced by |
|---|---|---|
| `Roof sheeting…/coastal_light` | 19 lamp discs | Lamps in `hall_dressing` |
| `Membrane train gallery/painted_steel_ivory` | 11 lamp cones | Lamps in `hall_dressing` |
| `Membrane train gallery/painted_steel_charcoal` | The trench strip and 11 lamp drop rods | `trench_drain`; the rods are no longer needed |
| `Membrane train gallery/aluminium_cladding` | 15 high slats at x 9.2 | East `wall_bay` modules |

The following are not touched: the plates, gauge, needle, coupling C-02, droplet, wet edge, dial glare, QA markers, the
racks and motors.

## Open problems / for the integrator

1. **Codex layout conflict (gitex-12).** Aeration basin 3 (backdrop x 7) and its water overlap the far apron and the
   handrail ring of CL-02 by about 0.5-1 m. I did not move anything. Its new coping starts 1 m back so nothing new
   enters the ring.
2. **The CL-02 staff gauge is mostly inside the Codex wall.** Only about 0.18 m shows above the coping. I left it as it
   is.
3. **The trench drain grating is 4 cm above the polished floor**, so that it covers the Codex cross bars, which stay in
   the hall's `galvanized_steel` renderer. It lies on the travel surface but outside the rover's wheel track (x 0.2).
4. **The west wall bays enclose the hall**, which is open on that side in Codex. They are optional if the light bake
   needs that side open.
5. **The two point lights of the RO hall** could be moved under the new lamps.
6. **Not verified in Unity.** The aeration basin and the building row were checked only in isolated previews, not
   against the reference camera. Unity captures are still needed (Workbench is not evidence).
