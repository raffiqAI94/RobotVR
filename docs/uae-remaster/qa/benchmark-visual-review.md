P3 ADNOC benchmark, independent visual review: RECOMMEND FIXES FIRST (not ready for user approval)

# Independent visual review of the ADNOC benchmark (P3, capture `adnoc-step4`)

- **Reviewer:** visual-reviewer. This reviewer is independent of the asset generator and the integrator. Reviewed 2026-11-28.
- **Method:** read-only.
  - No Unity, Blender, player or staging process was run, and nothing in the scene or production was touched.
  - This file is the only project file written. Scratch crops are in the session scratchpad (§9).
- **Result:**
  - **Blockers:** none confirmed. One major item (V-008) becomes a blocker if verification confirms it.
  - **Major:** 10.
  - **Minor:** 10.
- **In one sentence:** the direction is right. The candidate is clearly more regional (the green hills became desert), and the hero equipment is far more believable at robot height. But the candidate has new lighting, UV and ground-texture defects on the showcase route, and one interaction regression (V-008). These should be fixed and re-captured before the user is asked to approve.

## 1. Inputs and provenance

| What | Path | Note |
|---|---|---|
| Baseline Unity | `Captures/baseline2/unity/adnoc/*.png` | `BUILD_INFO`: commit `602a3b5`, dirty 1 file. Views are 1920×1080. Atlases are 2880×1800. PTZ is 1280×720. |
| Candidate Unity | `Captures/adnoc-step4/unity/adnoc/*.png` | `BUILD_INFO`: commit `cbffa0f`, **dirty 15 files** under Assets/ProjectSettings/Packages. Same sizes and FOVs. Robot poses are identical (see the `manifest.json` of each capture). |
| Baseline browser | `Captures/baseline/browser/adnoc_{wall,headset,decoded_atlas}.png` | 1920×1080 / 2880×1800 |
| Candidate browser | `Captures/adnoc-step4/browser/adnoc_{wall,headset,decoded_atlas}.png` | Same sizes. Captured 13:20. |
| Briefs | `docs/uae-remaster/design/adnoc-zones.md` §2, §3.2, §6; kit `docs/UAE_ART_DIRECTION.md`, `docs/QA_AND_RELEASE.md` | |

**Provenance notes (for the evidence ledger):**
- The candidate was built from a tree with 15 uncommitted files, so the captures cannot be reproduced from `cbffa0f` alone. Commit (or record a patch hash) before these images are used as gate evidence.
- **The PTZ auto-gain differs between captures** (`ptzGain` in `manifest.json`):

  | Robot view | Baseline | Candidate |
  |---|---|---|
  | R0 | 0.923 | 0.923 |
  | R1 | 1.749 | 0.923 |
  | R2 | 1.148 | 0.923 |

  The R1 and R2 PTZ tiles are therefore not exposure-matched. I judged them relatively.
- `nav.json`: all fingerprint fields are identical. The candidate only adds a `paths` key.
- Registered detection counts are unchanged in `Staging/logs/capture-adnoc-step4.log`: "10 things it can recognise · 2 people · 0 vehicles · 202 colliders".

## 2. Tests performed

1. **Full-frame comparison.** For all 13 image ids, baseline was stacked over candidate at presentation size (1400 px wide), and each pair was viewed.
2. **Crops.**
   - 100 % crops of every hero asset (P-14, V-107, M-01, E-08, P-203, D-01), the ground (sand, asphalt, concrete), the horizon and the sky.
   - Enlarged crops (2–4×, nearest neighbour) of junctions, tags, seams and the dock.
3. **Pixel statistics** (Python, numpy/Pillow). These are measurements of named regions, not quality scores:
   - mean RGB and standard deviation per region;
   - luminance percentiles (p2/p50/p98) per frame;
   - the share of clipped (≥ 250) and crushed (≤ 12) pixels.
4. **Browser comparison.**
   - The wall, headset and decoded atlas were compared side by side.
   - The candidate's decoded surround strip was compared with the Unity R0 source surround (same dock pose) as PSNR, for baseline and candidate alike.
   - The sky was contrast-stretched to look for banding.
5. **Code read.** I read `Assets/TatweerXR/LiveOps/Runtime/RobotSite.Vision.cs`, read-only, to understand a missing detection label (V-008).

## 3. Verdict per view (candidate against baseline)

| View | Verdict | Why |
|---|---|---|
| **V1-entry** (entry road) | **Better, modestly** | **Better:**<br>• Rack P-203 now reads as a real multi-line rack with base plates and a cable ladder.<br>• D-01 is a credible charging bay: galvanised cabinet, yellow bollard and guide rails.<br>• At presentation size the sand reads as ground, not a flat fill.<br>• The road ends in desert, not green.<br>**Worse or new:**<br>• The foreground sand (bottom ≈ 30 %) is blurry at 100 % (V-004).<br>• The asphalt is a uniform plane (V-009).<br>• The P-203 pipes stop at the junction with the neighbouring rack (V-005).<br>• The painted clouds are gone, and the sky is a plain gradient (V-012). |
| **V2-process** (process overview) | **Better at presentation size; worse at 100 % on the nearest object** | **Better:**<br>• Many more lines, insulation, a cable ladder, anchor nuts and earthing straps.<br>• V-107 and E-08 add believable detail in the mid-ground.<br>**Worse:**<br>• The centre column and its pedestal, the closest objects in the frame, have stretched UVs (V-003).<br>• Every rack line is the same bright aluminium (V-019).<br>• The frame is visibly lower in contrast than the baseline. |
| **V3-pump** (hero close-up) | **Mixed: the subject is better, the frame is not clearly better** | **Better:**<br>• P-14 is now a real end-suction pump assembly: volute, finned motor, flanged valves, gauge and drain tundish. The baseline was a toy cylinder with a sphere.<br>**Worse:**<br>• The top ≈ 18 % of the frame is the fin-fan deck underside, now bright blue with a spangle pattern (V-001).<br>• The pump is near-black, so the seal area does not read (V-007).<br>• The discharge line dead-ends, and one valve stem is coaxial with its pipe (V-006).<br>• The verge sand is blotchy (V-004).<br>• The cooler legs read as concrete (V-017). |
| **V3b-valve** (valve manifold) | **Clearly better** | **Better:**<br>• The orange box with steel hemispheres became a plausible manifold: rising-stem gate valves with red handwheels, a control valve, gauges, a blind-flanged header and pipe supports.<br>• M-01 is a convincing instrument mast.<br>• The desert horizon is now visible through the skid.<br>**Worse:**<br>• Plinths and footings are near-black with streaks, and the footings read as stacked tyres (V-002, V-003).<br>• The low-poly worker now stands beside detailed equipment (V-010). |
| **V4-foundation** (ground and foundations) | **Roughly equal: better equipment, worse foundations, which are this view's subject** | **Better:**<br>• The E-08 shell, nozzles, bolted flanges, gauges and earthing straps.<br>• The broom-finished slab holds up at 100 %.<br>**Worse:**<br>• The saddle piers render as black, streaked blocks.<br>• The original drum piers darkened from mid-grey to dark (V-002).<br>• The anchor bolts and grout this view should show do not read.<br>• No gravel verge is in frame.<br>• The E-08 plate is not readable (V-018). |
| **V5-maintenance** (control room façade) | **Slightly better** | **Better:**<br>• The green rolling hills became a desert plain with dunes. This is the biggest regional fix in the set.<br>• The glazing looks glassier.<br>**Worse or unchanged:**<br>• The subject, the control-room façade, is unchanged (P4).<br>• The road is a uniform grey plane with a hard edge onto the sand (V-009).<br>• The dunes repeat (V-013). |
| **V7-elevated** (extra) | **Better** | **Better:**<br>• The horizon is desert all round, with no visible plane edge.<br>• The new assets sit plausibly in the plant.<br>**Worse:**<br>• A band of lush green trees remains behind the process area (V-014).<br>• The fractionator columns and tank roof have a blue-violet sheen (V-011).<br>• Blotchy sand, a uniform road, and ripple tiling on the dunes. |
| **R0-dock** (atlas and PTZ) | **Slightly better** | **Better:**<br>• A desert horizon instead of a green hill at the end of the road.<br>• The dock is replaced.<br>**Worse:**<br>• About half of the PTZ frame is a featureless road (V-009).<br>• The lower half of the surround strip is blurry sand (V-004). |
| **R1-valve** (atlas and PTZ) | **Clearly better** | **Better:**<br>• At robot height, V-107 and M-01 hold up at 100 %: bolts, handwheels, actuator, gauges, junction box, PV panel, and a small grated stair platform with yellow handrails.<br>**Worse:**<br>• The plinths and footings (V-002, V-003).<br>• The rack column is stretched (V-003).<br>• The V-107 detection box extends into empty sky (V-016). |
| **R2-pump** (atlas and PTZ) | **Mixed: better subject, worse surroundings** | **Better:**<br>• A real pump assembly.<br>• The thermal hotspot is still on the pump.<br>**Worse:**<br>• The deck underside, ≈ 25 % of the surround strip and the top of the PTZ, is bright blue with a spangle pattern (V-001).<br>• In the inspection framing, the pump is near-black and partly hidden behind a galvanised post (V-007).<br>• The PTZ gain also fell (1.148 → 0.923), which darkens the hero further. |
| **Browser** (wall, headset, decoded) | **Equal for stream quality; worse for interaction** | **Equal:** stream fidelity is unchanged (§6), and hero detail survives the encoder.<br>**Worse:**<br>• The "Environmental mast" detection label, shown in the baseline at the same mission time, is missing in both the wall and headset captures (V-008).<br>• There is slight banding in the cloudless sky (V-020). |

## 4. Defect ledger

**Format.**
- Coordinates are pixels in the named full-resolution image, as (x0–x1, y0–y1).
- Every screenshot id is under `Captures/adnoc-step4/…`, unless the row says "baseline".

**Ownership and retest.**
- The owner is proposed. "Retest" means re-capture with `capture.sh` (and `browser_shots.py` where a row mentions the browser), then re-review.
- Rows are ordered by priority within each severity.

| ID | Severity | View / screenshot id | Region | Observation | Proposed fix | Owner |
|---|---|---|---|---|---|---|
| V-001 | major | `unity/adnoc/ADNOC-V3-pump.png`; `ADNOC-R2-pump_atlas.png`; `ADNOC-R2-pump_ptz.png` | V3: underside of the fin-fan deck over P-14 (0–1920, 0–195). R2 atlas: (410–2470, 0–245). R2 PTZ: the top band (0–1280, 0–140). | The underside of an opaque deck above a sunlit concrete floor is lit cool and bright: mean sRGB (109, 122, 139) against (79, 83, 80) in the baseline for V3 (300–1500, 0–120). It shows a coarse spangle or stucco pattern with visible repetition. It should be darker and warm from floor bounce. It reads as a light leak or a sky-lit ceiling and is the largest surface in both pump views. | Make sure the cooler deck is static, lightmapped and has valid UV2, and that it occludes in the bake. Check that the pump reflection probe at (10, 2.5, −3) is baked with the scene, not the sky alone. Replace the large-face galvanised spangle with a fine-scale painted or galvanised plate at a correct texel density. Rebake on the CPU and re-capture V3 and R2. | integrator / material-specialist |
| V-002 | major | `ADNOC-V4-foundation.png`; `ADNOC-V3b-valve.png`; `ADNOC-R1-valve_ptz.png`; `ADNOC-V2-process.png` | V4: E-08 saddle piers (1150–1550, 460–600) and the original drum piers (215–440, 370–450). V3b: the V-107 plinths (950–1125, 695–785). R1 PTZ: plinths and footings (540–880, 540–690). | The shadow-side vertical faces of the new plinths, piers and pipe-support footings are near-black (sRGB ≈ 45–55), while their sunlit tops are pale concrete and the shaded slab next to them is ≈ 75–100. The original drum piers in V4 also fell from ≈ 95 to ≈ 55–65 mean. Desert ground bounce is missing on vertical faces, so the foundations read as black rubber blocks. The intent of the V4 view (piers, grout, anchors) is lost. | Check the lightmap UV2 and the lightmap scale or texel density of the new foundation meshes, and look for overlapping or degenerate UV2. Confirm that they contribute GI and receive lightmaps rather than an occluded probe. Confirm the indirect intensity and bounce settings of the bake. Rebake, then compare against a probe-lit test. | integrator |
| V-003 | major | `ADNOC-V2-process.png`; `ADNOC-R1-valve_atlas.png`; `ADNOC-V3b-valve.png`; `ADNOC-R1-valve_ptz.png` | V2: P-203 column (770–820, 0–650) and pedestal (734–822, 754–816). R1 atlas: the same column (2427–2489, 8–740). V3b and R1 PTZ: footing discs (730–880, 570–650 in R1 PTZ). | Stretched UVs on procedural members. The vertical faces of the galvanised P-203 columns and their concrete pedestals show horizontal smear streaks. The V-107 plinths and footing discs have the same streaks, which makes the discs look like stacked tyres. This is the closest geometry in V2 and R1. | Use world-scale box or cube (or triplanar) UV projection for all procedural beams, columns, plinths and footings in the Blender recipes, with one texel density (for example ≥ 512 px/m for near-field concrete). Re-export, and add a UV-stretch check to the validator (UV area / 3D area variance per face). | blender-engineer |
| V-004 | major | `ADNOC-V1-entry.png`; `ADNOC-V3-pump.png`; `ADNOC-V3b-valve.png`; `ADNOC-V7-elevated.png`; `ADNOC-R1-valve_atlas.png`; `ADNOC-R0-dock_atlas.png` | V1: (0–1300, 760–1080). V3: the verge (0–450, 600–1080). V3b: the foreground (0–1920, 820–1010). V7: (1300–1920, 650–1080). The lower half of the R0 and R1 surround strips. | The desert sand has far too little texel density for 1.6–1.8 m eye height. At 100 % it is a soft blur with no grain or pebbles. At presentation size its low-frequency dark blotches read as dirty smears, like camouflage from V7. Its contrast standard deviation fell (V7 sand foreground ≈ 45 against 68). It is the dominant surface in V1, V3b, R0 and R1. | Layer the terrain: a macro tint at a 20–50 m scale with low blotch contrast, plus a detail albedo and normal layer of grain and small gravel at a 1–2 m tile. Height-blend the gravel verge (A-07). Add sand accumulation at the slab and road edges. Re-check at 100 %. | material-specialist / integrator |
| V-005 | major | `ADNOC-V1-entry.png` (also in V7) | The east end of P-203 against the neighbouring original rack (1250–1320, 315–385). | The P-203 lines end in open pipe ends at the module's end column. The neighbour's top line starts at a different height with an end cap. In the baseline, the line ran through continuously. The disconnection is visible in the kit entry view. | Carry the P-203 lines through to the neighbour modules at matched tier elevations (+4.3 / +5.6 m per §7), or end them in elbows and risers into equipment. Better still, also replace the two neighbours with `ind.rack.gallery_16m` (the P3 asset list, item 11, already plans "+2 neighbours"). | blender-engineer |
| V-006 | major | `ADNOC-V3-pump.png`; `ADNOC-R2-pump_ptz.png` | V3: the top discharge elbow ends at a flange next to the deck column (1080–1105, 245–315), and the west-branch valve (725–885, 365–440). R2 PTZ: the flange (744–774, 150–215) and the valve (375–550, 270–350). | Two problems on the incident pump:<br>• The P-14 discharge rises, turns and **ends at a flange** beside the cooler column. No continuation into the fin-fan inlet header (A-05) is visible from V3 or R2.<br>• On the west branch, a gate valve's bonnet, stem and handwheel are **coaxial with the pipe**. A gate-valve stem must be perpendicular to flow, so it reads as a trumpet.<br>Both are on the hero pump, at the incident site. | Complete the A-05 riser into the cooler header, inside the footprint as the §2.1 D rules require. Re-orient the valve (stem perpendicular), or use an inline valve with pipe on both sides. Re-capture V3 and R2. | blender-engineer |
| V-007 | major | `ADNOC-V3-pump.png`; `ADNOC-R2-pump_ptz.png` | V3: the pump and motor (730–1030, 480–700). R2 PTZ: the pump (440–720, 400–630) and the galvanised post (663–688, 240–630). | The pump, motor and baseplate are near-black (casing mean ≈ 47, 58, 63). In the inspection camera, the volute, seal and motor fins merge into one dark silhouette, so the hero detail is illegible in the PTZ and in the stream. A galvanised post stands directly in front of the casing in the R2 inspection framing. The lower PTZ gain (1.148 → 0.923) makes it worse. | Paint the pump and motor a mid-value industrial colour (albedo ≈ 0.25–0.35: mid grey, blue or green) and keep black only for small parts. Move the post so it does not block the seal sightline from the R2 stop (9.34, −5.96), still inside the footprint. Optionally keep the bright deck out of the PTZ metering (see V-001). | blender-engineer |
| V-008 | major (functional, interaction visibility). **Becomes a blocker if confirmed at the mast's own stop.** | `browser/adnoc_wall.png`; `browser/adnoc_headset.png`; against `Captures/baseline/browser/` | Wall: the left third of the inspection-camera panel, where the baseline label "Environmental mast · 12.1 V 85%" sits (≈ 315–617, 350–740). Headset: the inspection monitor (≈ 686–1234, 830–1080). | **At the same mission state** (robot at the dock, 0 m travelled, heading 086, 1.9× zoom; mission clock 0:21 on the wall and 0:30–0:31 in the headset), the baseline labels "Environmental mast · 12.1 V 84–85%". The candidate **shows the new M-01 mast clearly in frame but gives it no label**. Only "Valve manifold V-107 · 4.2 bar 90–91%" and "Process technician 59%" appear. The registered counts are unchanged (10/2/0/202). Checkpoint 1 of the mission is this mast.<br>**Hypothesis (not verified):** the new MET-M01 renderer bounds reach beyond the kept original BoxCollider. Line-of-sight rays to the bounds would then hit the mast's own collider before the entry point (`RobotSite.Vision.cs`, `Consider()`, ≈ L170–217), so the visible share stays below 0.25. | Log the detections deterministically at the dock and at the MET-M01 stop (−2.95, −31.04), for baseline and candidate. If confirmed, keep the visual inside the original collider's box, or let the self-collider exclusion cover the asset's own collider. This needs the integrator's judgement, and the rover and robot code contract must stay unchanged. Then re-run `browser_shots.py`. | integrator |
| V-009 | major | `ADNOC-V5-maintenance.png`; `ADNOC-R0-dock_ptz.png`; `ADNOC-V1-entry.png`; `ADNOC-V7-elevated.png`; `ADNOC-V3-pump.png` | V5: road (300–900, 700–1000). R0 PTZ: the lower half. V1: the road-to-sand edge (0–1920, 700–780). V3: slab (450–1920, 650–1080). | The ground is too clean and uniform.<br>• The near-field asphalt aggregate is good. Its brightness (sunlit ≈ 129 sRGB) is plausible for bleached asphalt.<br>• But at mid and far range the road is almost flat: the standard deviation is ≈ 6 levels over V5 (300–900, 700–1000). It has no patches, tyre polish, crack sealing, oil drips or sand drift.<br>• The road meets the sand in a hard straight drop with no edge treatment.<br>• The concrete slabs have no stains under the pump or skid, and no dust at their edges.<br>None of the A-07 ground detail is visible, and the road fills half the R0 inspection frame. | Implement A-07 as flush decals and masks: macro variation, repairs, tyre wear, sand drifts at the edges, oil stains under P-14, V-107 and E-08, and dust at slab edges, all within the 0.03 m rule. | material-specialist / integrator |
| V-010 | major (consistency; needs a user decision) | `ADNOC-V3b-valve.png`; `ADNOC-R1-valve_atlas.png`; `browser/adnoc_wall.png` | V3b: worker (329–411, 429–798). The wall inspection camera: centre. | The original low-poly `ProcessTechnician` (toy proportions, flat shading) now stands beside the detailed V-107 and M-01. The style clash is stronger than in the baseline, and it is the first thing seen in the inspection camera at the dock. The original palm, `PlantIDBoard` and consoles also clash, but less. | This is a user decision under zones §3.4 item 6: a person source (MakeHuman CC0 or a CC0 intake). Until then, at least give the worker material and normal detail without changing the name, renderer or bounds (±10 %). | lead (decision), then blender-engineer |
| V-011 | minor | `ADNOC-V7-elevated.png`; all views | V7: fractionator columns (160–260, 260–370) and tank T-101 roof (160–520, 380–420). | **Cool cast and unoccluded sky reflections.**<br>• Shaded metal has a saturated blue-violet sheen that reads as blue paint.<br>• Every candidate frame averages cooler than its baseline. Examples: V5 mean (131, 144, 158) against (119, 130, 133); V2 (132, 141, 148) against (108, 114, 111).<br>The art direction asks for natural light and a warm desert haze. | Make sure the site and local reflection probes are baked with the scene, so metal low on the structure picks up ground and structure rather than sky. Check the ground colour of the ambient and the warmth of the bounce. Re-evaluate the white balance under the same Filmic settings. | integrator |
| V-012 | minor | all views; `ADNOC-V7-elevated.png` | V7: a cut-off cloud fragment at the top-right corner (1851–1920, 0–20). V5: small cumulus near the horizon (≈ 290–320, 465–490). | The "puresky" HDRI removed the baseline clouds, leaving a plain cool gradient. Zones §6 asked for thin high cirrus and a warm haze band at the horizon. This is acceptable for a clean afternoon, but the sky has lost depth and warmth. | Build the panorama per §6: cirrus, a warm horizon band, no sun disc, and the sun at u ≈ 0.146, v ≈ 0.697. | material-specialist |
| V-013 | minor | `ADNOC-V7-elevated.png`; `ADNOC-V5-maintenance.png`; `ADNOC-V3b-valve.png` | V7: the horizon (1100–1920, 220–400). V5: the horizon (0–960, 510–560). | One small ripple pattern repeats at every distance, so ripples are still visible hundreds of metres away. The scale cue is wrong and the tiling shows. The flat plain stops abruptly at a dune wall, with no mid-distance features. | Fade the ripple detail with distance. Vary the dune layers. Add sparse shrubs and stones. Bring forward the A-16 silhouettes in the sectors these views see. | material-specialist |
| V-014 | minor (regional; planned for P4) | `ADNOC-V7-elevated.png`; `ADNOC-V3-pump.png`; `ADNOC-R2-pump_atlas.png`; `ADNOC-V3b-valve.png` | V7: (0–768, 250–295). V3: the background, left of the drum. V3b: the left edge. | The lush, round, saturated green tree masses (greenbelt cards and original trees) remain. Against the new desert they now contrast more than before. | Bring forward the planned thinning and desert recolour (≈ 30 ghaf impostors) for the sectors seen in the P3 views. | blender-engineer |
| V-015 | minor | `ADNOC-V1-entry.png` | The right end of the rack's top pipe (1840–1920, 300–330). | A soft-edged dark band on the lower half of the pipe. This is probably a lightmap seam or a discontinuity in the shadow bake. | Check the UV2 padding and lightmap resolution of that mesh, then rebake. | integrator |
| V-016 | minor | `ADNOC-R1-valve_ptz.png`; `ADNOC-R1-valve_atlas.png` | R1 PTZ: the upper-left bracket of the V-107 box (≈ 500–590, 245–320) is in empty sky. | The V-107 detection box now reaches ≈ 2–3 m above the low skid. The renderer bounds appear to include the rack-height riser or ladder. This is legal under the bounds contract, but at robot range the box looks mis-registered. | Consider moving the riser and ladder into a separate Scenery object, if the bounds class (4.5–9 m) still holds. Confirm with the integrator. | integrator |
| V-017 | minor | `ADNOC-V3-pump.png`; `ADNOC-R2-pump_atlas.png` | V3: cooler legs (260–322, 170–704) and (459–507, 197–574, near-white). | At this scale, the galvanised spangle texture on the original cooler's legs reads as pitted cast concrete. One leg is near-white with a blue cast. Structural steel elsewhere reads as steel. | Re-map these to the painted or galvanised steel used on P-203, and fix the texel scale of the spangle (V-001). | material-specialist |
| V-018 | minor | `ADNOC-V4-foundation.png`; all hero views | V4: E-08 plate (800–830, 278–310). | No equipment ID tag (S-A06: V-107, P-14, E-08, M-01, D-01) is legible in any capture, and the E-08 plate shows placeholder lines. The P3 signs S-A01..S-A09 are absent. The existing V8 signs are unchanged and as legible as before. | Add stencilled ID tags sized to stay readable in the PTZ at each stop distance. Add S-A01..S-A09 (Arabic pending a fluent reviewer). | blender-engineer |
| V-019 | minor | `ADNOC-V2-process.png`; `ADNOC-V1-entry.png`; `ADNOC-R1-valve_ptz.png` | V2: the top band of the rack (0–1920, 0–450). | Almost every rack line is the same bright, clean aluminium. There is no service colour coding, no variety in the insulation jackets, and no flow markers (S-A27). This is monotone, and cleaner than a working site. | Mix in painted lines (grey, yellow, green, fire-water red), aluminium jackets with bands, light weathering and dust on top surfaces, and S-A27 markers. | material-specialist |
| V-020 | minor (stream) | `browser/adnoc_decoded_atlas.png` | The sky near the sun glow (1800–2880, 0–300). | The decoded stream shows contour banding in the now-cloudless sky gradient: faint at normal contrast, obvious when stretched. The Unity source has none. The baseline's clouds hid this. It may show on the Quest. | Add slight dither or noise to the sky shader output before encoding, and/or give the panorama its cirrus back (V-012). Check the encoder's AQ and the bit depth settings. | integrator |

**Counts:**
- blocker 0 (V-008 is a candidate blocker);
- major 10 (V-001 to V-010);
- minor 10 (V-011 to V-020).

## 5. Checks by kit theme

- **Geometry and scale.**
  - The hero assets are plausibly scaled.
  - The new P-14 is smaller than the original package envelope. It is realistic for a 75 kW pump, but it leaves most of the slab under the cooler empty.
  - I cannot verify the bounds classes from images.
  - Valve orientation: see V-006.
- **Connection and grounding.**
  - Every new asset has a plinth, pier or base plate, and contact shadows are present.
  - Disconnections: V-005 (rack junction) and V-006 (pump discharge).
  - Nothing floats that I could identify.
- **Material realism.**
  - Good at 100 %: broom-finished concrete, asphalt aggregate, E-08 painted steel, bolts and flanges.
  - Weak: UV stretch (V-003), sand (V-004), the scale of the galvanised spangle (V-001, V-017), the monotone pipes (V-019).
- **Lighting.**
  - No clipping or crushed blacks in any frame (0.00 % of pixels ≥ 250 or ≤ 12, in both captures).
  - Sun direction, shadow direction and the sky's sun glow agree (the glow is south-west, and shadows fall north-east).
  - Indirect light is inconsistent: too dark on shaded vertical faces (V-002), too bright and blue under the cooler deck (V-001), with a cool metal cast (V-011).
- **Regional coherence.** Much better: desert plain and dunes instead of green hills. Remaining: the green tree belts (V-014) and the empty mid-distance (V-013).
- **Close range at robot height.** Clearly better for V-107, M-01 and E-08. Worse for the ground (V-004) and the dark pump (V-007).
- **Hero against original assets.** The clash is strongest with the worker (V-010) and the dark consoles and boards. The re-skinned originals (drums, tank, fractionators) blend acceptably.
- **Signs.** The legibility of the existing English and Arabic signs is unchanged. The Arabic on "Transfer gallery" looks joined, but needs a fluent reviewer. The new tags and signs are absent (V-018).
- **Stream.** See §6.

## 6. Browser and stream

- **Fidelity.** I compared the source and the decoded surround strip at the same dock pose. Both Unity R0 surround frames are at (−0.08, 0.45, −34.81), heading 86. The PTZ tiles below the strip differ, so only the strip was compared.
  - **Measured PSNR:**

    | Capture | Whole strip | Rack and road region | Desert region |
    |---|---|---|---|
    | Candidate | 37.5 dB | 35.2 dB | 38.1 dB |
    | Baseline | 37.7 dB | 34.7 dB | 39.0 dB |

  - The frames are not timestamp-locked, so these figures are indicative only.
  - Visually the encoder keeps the new detail (valve bolts, mast instruments and solar cells are visible in the decoded inspection camera).
- **UI header values** (shown, not measured by me): 18.2 Mbps / 60 fps in the baseline, 16.8 Mbps / 59 fps in the candidate.
- **Issues found:** V-008 (detection label) and V-020 (sky banding). No blockiness or ringing on the new textures beyond the baseline level.

## 7. What I could not assess

- **Motion.** Temporal artefacts (shimmer on aggregate and grating, LOD pops, aliasing on thin rails and the cable ladder, flicker) could not be assessed from stills.
- **Quest 3.** I have no in-person Quest 3 view; `adnoc_headset.png` is the browser headset layout.
- **Numbers on the assets.**
  - Real dimensions and bounds classes of the upgraded meshes.
  - Whether the V-107 dial reads 4.2 bar: too small in every capture.
  - The P-203 stencil.
  - Whether the LCP-107 cabinet and sunshade exist: I could not identify them.
  - Whether the A-01 risers from V-107 to the rack are complete.
- **The dock.** Whether the rover's wheels touch the new D-01 top (home y = 0.45). No low side view exists. The overhead and V1 views neither show nor rule out a gap.
- **Arabic.** Wording and shaping need a fluent reviewer.
- **Other conditions.** Dawn and night profiles, and performance (out of scope for this review).
- **Exact frame matching.** The browser wall and headset comparison is at the same mission state, but not at a proven identical frame.

## 8. Overall verdict and next actions

**Benchmark gate: recommend fixes first. Do not present for user approval yet.**

- **What is promising:** the candidate shows that the pipeline produces believable regional and hero content.
  - V3b, R1 and V7 are clearly better.
  - V1, V5 and R0 are better.
- **What holds it back:**
  - V3, V4 and R2 are mixed.
  - Every view carries at least one new major defect, all on the showcase route.
  - The interaction regression (V-008) must be checked before anyone looks at the demo flow.
- **Re-review plan:** after the fixes, re-capture (`capture.sh` and `browser_shots.py`) with a committed tree. I will then re-review the same ids.

**Top 10 fixes, in priority order:**

1. **V-008:** verify and fix the missing "Environmental mast" detection label (checkpoint 1). Log detections at the dock and at the M-01 stop for baseline and candidate.
2. **V-002:** fix the baked indirect on the new foundations, plinths and footings, and on the re-skinned original piers: UV2 or texel density, GI contribution, bounce. Rebake.
3. **V-001:** fix the bright blue, spangled underside of the cooler deck over P-14: deck in the bake, the pump reflection probe, texel scale.
4. **V-003:** world-scale box or triplanar UVs on every procedural beam, column, pedestal, plinth and footing. Add a UV-stretch check to the validator.
5. **V-004:** a two-scale sand terrain (macro tint plus a 1–2 m grain and gravel detail with normals), and less blotch contrast.
6. **V-006:** complete the P-14 discharge into the fin-fan (A-05), and fix the coaxial valve stem.
7. **V-007:** repaint the pump and motor in a mid value, and move the post off the R2 seal sightline.
8. **V-005:** make the rack piping continuous across P-203 and its neighbours, or replace the two neighbours (planned).
9. **V-009:** A-07 ground detail on the asphalt and slabs (wear, repairs, drifts, stains, edge treatment).
10. **V-011 and V-012:** scene-baked reflection probes and a warmer, more natural balance, plus the §6 sky panorama (cirrus and a warm haze band).

**Separately:** ask the user to decide on the person source (V-010, zones §3.4 item 6).

## 9. Scratch artefacts (session scratchpad, not durable)

All the comparison and crop images used in this review are in `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review/`:
- `sbs_*.png`: baseline above candidate, per id.
- `br_*.png`: browser.
- `*_c.png`: candidate crops at 100 %.
- The scripts `sbs.py` and `crop.py`.

They can be regenerated from the capture paths in §1.
