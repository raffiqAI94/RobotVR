P3 ADNOC benchmark, independent visual review: RECOMMEND FIXES FIRST. Latest is the re-review of `all-step3` (§10): 4 fixed, 6 major and 11 minor open, 1 of the majors new.

# Independent visual review of the ADNOC benchmark (P3, first review of capture `adnoc-step4`; re-review of `all-step3` in §10)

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

---

## 10. Re-review, 2026-11-28 (capture `all-step3`, commit `97119f8`)

**Verdict: recommend fixes first, but the benchmark is now much closer.**
- Every hero view is now better than the baseline.
- Five fixes and one decision remain before the user should be asked to approve:
  1. stretched UVs on the P-203 columns and pedestals (V-003);
  2. the flattened sun and shadow contrast (V-021, new, affects all three sites);
  3. the ground detail that was not yet done (V-009);
  4. a deterministic confirmation of the mast label (V-008);
  5. sand detail at 100 % (V-004);
  6. the person-model decision (V-010), which can go to the user now in parallel.

**Counts:**

| Status | Count | Defects |
|---|---|---|
| Fixed | 4 | V-001, V-002, V-005, V-019 |
| Major, still open | 6 | V-003, V-004, V-008, V-009, V-010, V-021 (new) |
| Minor, still open | 11 | V-006 and V-007 (both downgraded from major), V-011 to V-018 except V-019, and V-020 |
| Blockers | 0 | |

### 10.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate | `Captures/all-step3/unity/{adnoc,civildefence,police}/`. `BUILD_INFO`: commit `97119f8`, **dirty 0**, so the provenance note in §1 is resolved. |
| Browser | `Captures/all-step3/browser/*` (captured 14:12–14:13): wall, headset and decoded atlas for all three sites. |
| Navigation | For all three sites, every `nav.json` field except the added `paths` is identical to `baseline2`. ADNOC `paths`: HX-E08 and TANK-T101 are still `PathPartial`, which is the known F-005. |
| Registered detection counts | Unchanged in `Staging/logs/capture-all-step3.log`: 10/2/0/202 (ADNOC), 11/2/2/84, 14/2/5/125. |
| Robot vision in `manifest.json` | **ADNOC R1:** RACK-P203 0.97, MET-M01 0.97, VALVE-V107 0.91, GAUGE-MET-M01 0.90, HX-E08 0.76, TANK-T101 0.63, PERSON-1 0.49.<br>**ADNOC R2:** PUMP-P14 0.98.<br>**ADNOC R0:** none. The PTZ looks east along the road, and no instrument is in frame. |
| PTZ gain | ADNOC R1 and R2 are still not exposure-matched with the baseline: 0.923 against 1.749 and 1.148. The candidate scene is brighter, so auto-gain settles lower. |
| Method | The same method as §2:<br>• stacked frames: baseline, then `adnoc-step4`, then `all-step3`;<br>• 100 % and 2–3× crops of each ledger region;<br>• region statistics with numpy;<br>• edge-map overlap to tell geometry changes from material changes;<br>• source-against-decoded PSNR;<br>• contrast-stretched sky. |

### 10.2 Status per defect

| ID | Was | Status now | Evidence (`all-step3` unless stated) |
|---|---|---|---|
| V-001 deck underside | major | **fixed** | **V3 (300–1500, 0–120):** mean sRGB (111, 117, 124). Step4 was (109, 122, 139), so the blue cast is gone (B−R +13 instead of +30). The spangle pattern is replaced by a fine, neutral, mottled finish.<br>It is still lighter than the baseline (79, 83, 80). That is plausible for bounce from a sunlit slab.<br>The R2 atlas (700–1500, 30–300) agrees. |
| V-002 dark foundations | major | **fixed** | **Shaded faces, mean sRGB (step4 → now):**<br>• V3b plinth side: (47, 51, 55) → (93, 99, 106).<br>• V4 E-08 piers: (47, 50, 53) → (71, 74, 77).<br>• V4 original drum piers: (60, 66, 72) → (84, 92, 100).<br>They now read as concrete with surface texture at 100 %. |
| V-003 stretched UVs | major | **improved, still open (major)** | **Fixed:**<br>• V-107 plinth faces;<br>• the footing discs (now concrete collars, R1 PTZ (540–880, 540–690));<br>• the E-08 pier front faces.<br>**Unchanged, still smeared horizontally:**<br>• the galvanised P-203 column and its concrete pedestal: V2 (770–820, 0–650) and (734–822, 754–816), and R1 atlas (2427–2489, 8–740);<br>• the side faces of the E-08 piers and the small base plate: V4 (1060–1420, 380–640).<br>The column and pedestal are the nearest objects in V2 and in the R1 surround. |
| V-004 sand | major | **improved, still open (major)** | **Better at presentation size:** the blotches are lower. 32-px block standard deviation (step4 → now): V1 foreground 15.8 → 8.9; V3 verge 21.4 → 17.2; V7 33.7 → 26.1.<br>**Unchanged at 100 %:** the sand is still a soft blur without grain or pebbles (V1 (200–900, 780–1080); V3b (0–900, 800–1010)). The Laplacian high-frequency measure is unchanged: V1 1.26 → 1.20.<br>The grain layer is not visible at eye or robot height. |
| V-005 rack continuity | major | **fixed** | V1 (1000–1700, 260–420): the P-203 lines now run continuously through the next modules, with no end caps. V7 agrees. |
| V-006 P-14 piping | major | **improved, now minor** | **Fixed:**<br>• The discharge now drops into a grade sleeve.<br>• The east gate valve has a vertical stem on a horizontal line.<br>• The riser valve's bonnet is horizontal on a vertical line, so its stem is across the flow.<br>**Remaining:**<br>• The riser valve body also has a horizontal outlet directly opposite its bonnet, so it reads as a 4-way body. See V3 at 2× (700–1150, 180–480).<br>• The overhead line still ends visually at a flange against the deck column in V3 (≈ 1080–1105, 245–315) and R2 PTZ (744–774, 150–215). The header it is said to join cannot be seen from either kit view. |
| V-007 dark pump | major | **improved, now minor** | **Mean sRGB (step4 → now):** R2 PTZ volute (47, 58, 63) → (82, 97, 106); V3 motor (57, 61, 66) → (70, 78, 86). The green motor and pale riser now read in the PTZ and the stream.<br>**Remaining:**<br>• The baseplate is still near-black: (48, 52, 58).<br>• The galvanised post still stands in front of the casing in R2 PTZ (663–688, 240–630). |
| V-008 mast label | major | **improved, still open (major until confirmed)** | **Robot captures:** R1 vision lists MET-M01 at 0.97.<br>**Browser, inconsistent:**<br>• The **headset** capture at mission 0:30 shows "Environmental mast · 12.1 V 86%" on the inspection monitor (`browser/adnoc_headset.png`, ≈ 700–1260, 820–1080).<br>• The **wall** capture at mission 0:21, at the same dock pose (heading 086, 1.9×), still has **no mast label**. The new mast is plainly in frame there (≈ 320–520, 560–760). It lists "Valve manifold V-107 · 4.2 bar 72%", "Process technician 60%" and "Transfer gallery P-203 · 5.6 mm/s 57%". The baseline wall showed the mast label at 0:21 (85%).<br>So the label now appears, but not reliably at the first-checkpoint moment. Confidence is also lower: the wall's V-107 label is 72%, against 90–91% in step4. |
| V-009 ground too clean | major | **open** (not addressed, as stated by the integrator) | V5, R0 PTZ, V1, V3: unchanged. |
| V-010 low-poly worker | major | **open** (waiting for the user's decision) | V3b, R1, browser wall. |
| V-011 cool cast | minor | **open** | V7: the left fractionator still has a blue-violet band (100–520, 150–430). B−R on the tank roof is +20 now, against +13 in step4 and −3 in the baseline. The column is +10, against +16 and −6. No warming is measurable on metal. |
| V-012 plain sky | minor | **open** | No cirrus, no warm horizon band. |
| V-013 dune ripples | minor | **slightly improved, still open** | V7 horizon (1100–1920, 220–420): the ripples are softer under the haze, but the same pattern still repeats. |
| V-014 green tree belts | minor | **open** | V7 (0–768, 250–295); V3b left edge; V3 background. |
| V-015 pipe seam | minor | **open** | V1 (1840–1920, 300–330): the soft dark band on the top pipe is still present. |
| V-016 V-107 box in the sky | minor | **open** | R1 PTZ: the upper-left bracket is still in empty sky. |
| V-017 cooler legs | minor | **improved, still open** | The spangle is gone (V3 (240–540, 150–720)). But the legs now have a pale, blotchy finish that reads as plaster or concrete, not steel. One leg is still near-white, and the deck underside matches it. |
| V-018 tags | minor | **open** | The E-08 plate is still unreadable, and no S-A06 tags are legible. |
| V-019 monotone rack | minor | **fixed** | Green and yellow service lines are now mixed into the aluminium (V2, R1, V7). |
| V-020 sky banding | minor | **open** (not addressed, as stated) | The decoded sky (`browser/adnoc_decoded_atlas.png`, 1800–2880, 0–300), contrast-stretched, still shows contour bands. |
| **V-021** | — | **new, major** | **Flattened sun and shadow contrast after the bounce-led bake.** Shadows are lifted and slightly lavender, and the frames look hazy and washed out instead of a clear desert afternoon.<br>**Sunlit/shadow luminance ratio (p90/p10; baseline → step4 → now):**<br>• V4 slab (0–1920, 700–1080): 1.88 → 2.01 → **1.53**.<br>• V2 road and slab: 2.31 → 2.36 → **1.71**.<br>• V3 lower frame: 3.07 → 2.97 → **2.29**.<br>• V7 slab under the rack: 2.46 → 1.74 → **1.68**.<br>**Median luminance (baseline → now):** V4 92 → 145, V3b 85 → 139, V5 94 → 158.<br>**Effects:** form is lost on foundations and equipment (V4), and contact shadows weaken.<br>**The same lift appears in Civil Defence and Police (§10.4).** CD-V1 p90/p10 3.38 → 1.90, CD-V7 3.41 → 1.91, PO-V4 4.97 → 3.25.<br>**Proposed fix:**<br>• Lower the indirect or bounce multiplier, and the ambient or probe intensity, until the shadow-side concrete sits at about 0.4–0.5× its sunlit value (sRGB p90/p10 ≈ 1.9–2.2 on a sunlit slab).<br>• Keep the V-002 fix by checking the plinth faces at the same time.<br>• Check that the shadow colour is warmer (ground bounce), not lavender. |

### 10.3 Per view, ADNOC (`all-step3` against `baseline2`, with the change from `adnoc-step4`)

| View | Verdict against baseline | Change from step4 |
|---|---|---|
| V1-entry | **Better** | Better.<br>• The rack is continuous and colour-coded.<br>• The sand is less blotchy.<br>• Remaining: the pale, flat road and soft sand at 100 %. |
| V2-process | **Better** | Slightly better.<br>• Coloured service lines.<br>• Remaining: the nearest column and pedestal are still smeared (V-003), and the frame is flatter (V-021). |
| V3-pump | **Better** (was mixed) | Clearly better.<br>• The blue deck is gone.<br>• The pump reads (green motor, pale riser).<br>• The discharge reaches grade.<br>• Remaining: the overhead flange ends against the column, the legs read as plaster, and the lighting is flatter. |
| V3b-valve | **Clearly better** | Better.<br>• The plinths and footings read as concrete.<br>• Remaining: the worker (V-010), and the soft sand in the foreground. |
| V4-foundation | **Better** (was roughly equal) | Better.<br>• The E-08 piers and drum piers read as concrete.<br>• Remaining: the stretched side faces and base plate, the unreadable E-08 plate, and the lifted shadows (V-021). |
| V5-maintenance | **Slightly better** | About the same. The road is paler and flatter. |
| V7-elevated | **Better** | Slightly better.<br>• The rack reads as continuous.<br>• Remaining: the green tree belt, blue metal and flat lighting. |
| R0-dock | **Slightly better** | About the same. The road fills half the PTZ frame with no detail (V-009). |
| R1-valve | **Clearly better** | Better.<br>• The footing collars are fixed.<br>• Remaining: the smeared column in the surround (V-003). |
| R2-pump | **Better** (was mixed) | Clearly better.<br>• The deck is fixed.<br>• The pump is readable.<br>• Remaining: the post in front of the casing. |
| Browser (ADNOC) | **Equal stream quality; label partly recovered** | **Source against decoded PSNR**, same dock pose, not frame-locked (baseline / step4 / now):<br>• surround: 37.7 / 37.5 / 37.5 dB;<br>• rack and road: 34.7 / 35.2 / 35.2 dB;<br>• desert: 39.0 / 38.1 / 38.3 dB.<br>Labels: V-008 (above). Sky: V-020 (above). |

### 10.4 First pass, Civil Defence and Police (re-skin, desert, sky, bake only)

These are first impressions. The hero assets of these scenes are still being built, so the V8 vehicles, carts, people and consoles are expected to look stylised. Ids are provisional, for the integrator.

**Civil Defence (`CD-*` against `baseline2`): slightly better overall.**
- **Better:**
  - **Broom-finished apron concrete with saw-cut joints.** It holds up at 100 % (V2, V3b, V4).
  - **The skyline.** The green hills are now a desert plain with dunes (V7, V4, R0 PTZ).
  - **Equipment surfaces.** The SCBA rack and the generator have more material detail.
- **Worse:**
  - **Flatter lighting (V-021).** CD-V1 p90/p10 3.38 → 1.90; CD-V7 3.41 → 1.91; the cast shadows of the canopy lattice and the light pole are faint.
  - **Clean concrete against stylised assets.** The realistic concrete now contrasts with the smooth, toy-like appliances and hose carts (expected until their heroes land).
  - **Trees.** Green, rounded trees remain prominent (V4 skyline, R2).
  - **Road.** The asphalt is a pale, uniform grey (V1).

| Id | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| V-030 | minor | CD-V3b-hose, CD-V7-elevated | V3b (0–700, 600–1080); V7 (≈ 400–560, 640–760) | The `ApronWetPatch` (WetConcrete, a flush storytelling decal next to HOSE-H4) has effectively disappeared, leaving only a faint ghost in V7. The baseline shows a clear wet area. | Re-skin the `WetConcrete` material as wet concrete (darker albedo, lower roughness), or add `decal.ground.wet_patch` as planned. |
| V-031 | major (same cause as V-021) | CD-V1, CD-V7, CD-R0 | whole frame | The shadows are lifted, so the bright apron looks flat and hazy. | V-021 |
| V-032 | minor | CD-V4, CD-R2 | skyline | Lush, rounded green trees against the new desert. | As V-014. |

**Police (`PO-*` against `baseline2`): mixed.**
- **Better:**
  - **Interlocking herringbone pavers** on the footpaths (PO-V3, PO-R2). This is regionally right.
  - **Asphalt detail** at close range.
  - **Desert at the street ends** instead of a green hill (PO-R1, PO-V2).
- **Worse:**
  - **Façades.** Several buildings went from warm cream and beige to near-white or cool grey, which is less regional and more generic.
  - **Lighting.** Shadows are flatter and slightly violet.

| Id | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| V-040 | major | PO-V7-elevated, PO-R0-dock_ptz, PO-V1-boulevard, PO-V4-road | V7 left building (20–450, 450–700); R0 PTZ right building; V1 right-hand façades | **Façades drifted from cream to white.**<br>• V7 left building, roof and façade, mean sRGB: (191, 182, 162) in the baseline → (223, 219, 215) now.<br>• Several stone and render façades now read as white-washed or cool grey.<br>The art direction asks for sand, beige and cream, varied by building. | Re-tint the re-skinned render and stone materials towards warm sand and cream, with per-building variation. Check the albedo values against the regional palette. Keep pure white only for trims. |
| V-041 | minor | PO-V2-district | the shadow behind the barrier (1100–1700, 600–760) | The cast shadow on the asphalt has a lavender tint. The ambient light is too blue relative to the ground bounce. | As V-021 (warmer ground bounce). |
| V-042 | minor | PO-V3-curb, PO-R2-charge_ptz | footpath (0–1100, 600–1080) | The pavers are very bright (mean (226, 214, 205), against (188, 180, 165) before) and read close to white tiles in direct sun. | Lower the paver albedo slightly and add joint dirt and tone variation per paver. |

**Not visual, for the integrator. This is pre-existing: it is also in the baseline browser captures.**
- The **AI voice assistant** panel on the Civil Defence wall shows ADNOC text: "Drive to checkpoint 1, Environmental mast…".
- On the Police wall it shows Civil Defence text: "…Water point H-3…".
- The text seems to carry over from the previous site in the capture sequence. It is out of scope for this visual review.

### 10.5 Top fixes now, in priority order

1. **V-021:** restore the sun and shadow contrast. Rebalance bounce, ambient and probe intensity, make the shadow colour warmer, and re-check V-002 at the same time. All three sites are affected.
2. **V-003:** use world-scale box or triplanar UVs on the P-203 galvanised columns and concrete pedestals, the E-08 pier side faces and the base plates. Add the UV-stretch check to the validator.
3. **V-008:** log the detections deterministically at the dock pose with the 1.9× PTZ framing (several seconds of frames). Find out why the mast label is missing at 0:21 on the wall but present at 0:30 in the headset. Check the visible share against the 0.25 threshold, and occlusion by the worker and the board.
4. **V-009:** flush ground detail (A-07) on the asphalt and slabs: wear, repairs, drifts, stains, edge transitions.
5. **V-004:** make the sand's detail layer visible at 1.4–1.8 m: grain and pebble normals at a 1–2 m tile.
6. **V-040 (Police):** return the façade palette to warm sand and cream.
7. **V-006 and V-007 residue:** show where the P-14 overhead line goes beyond the column flange, give the riser valve a correct body, lighten the baseplate, and move the post off the R2 sightline.
8. **V-011 and V-012:** warm the metal reflections and build the §6 sky with cirrus.
9. **V-014 and V-032:** thin the green trees and recolour them for the desert.
10. **V-030:** bring back the wet apron patch in Civil Defence.

**Decision for the user, in parallel:** the source for the person models (V-010).

### 10.6 Not assessed in this pass

- Temporal behaviour of the new LOD groups: pops, and shadow mismatch with the LOD2 casters.
- Quest 3 in person.
- The true bounds classes.
- The Civil Defence and Police robot atlases, which I only skimmed. Their PTZ tiles and kit views were reviewed.

**Scratch images for this pass:** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review2/` (`s3_*.png` three-way stacks, `grid_*.png` for CD and PO, `br3_*.png` for the browser, crops; scripts `sbs3.py`, `crop3.py`, `grid.py`).

---

## 11. Re-review of `all-step5` (commit `b62d02f`), 2026-11-28

**Verdict: better again on all three sites, but ADNOC is not yet ready for benchmark approval.**
- **Real fixes:** UV streaks gone (V-003), sun and shadow contrast restored (V-021), Police façades and pavers back to warm tones (V-040, V-042), wet patch back (V-030), Civil Defence and Police trees desert-tinted (V-032).
- **New problems:**
  - The new ground decals add their own artefacts. Sand drifts lie along painted road lines, which puts pale smears in the carriageway (V-043, major). Repair patches read as square stickers (V-044).
  - The new Civil Defence training tower has flat, untextured walls, and its sign is now placeholder bars (V-045, major).
- **V-008 does not hold as "not a defect"** (see the table).

**Counts after this pass:**

| Status | Count | Defects |
|---|---|---|
| Fixed this round | 8 | V-003, V-021, V-030, V-031, V-032, V-040, V-041, V-042 |
| Major, open | 5 | V-004, V-008 (re-opened), V-010, **V-043 (new)**, **V-045 (new)** |
| Minor, open | 15 | V-002 (re-opened, partial regression), V-006, V-007, V-009 (down from major), V-011 to V-018 except V-019, V-020, **V-044 (new)**, **V-046 (new)** |
| Blockers | 0 | |

### 11.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate | `Captures/all-step5/unity/{adnoc,civildefence,police}/`. `BUILD_INFO`: commit `b62d02f`, dirty 0. |
| Browser | `Captures/all-step5/browser/*`, captured 15:22–15:24: wall, headset and decoded atlas for all three sites. |
| Navigation | For all three sites, `nav.json` is identical to `baseline2` apart from the added `paths` key. ADNOC HX-E08 and TANK-T101 are still `PathPartial` (F-005). |
| Robot vision (`manifest.json`) | Identical to `all-step3`, except that GEN-G02 is 0.94 instead of 0.93. |
| PTZ gain | **Not exposure-matched** with `all-step3` for:<br>• PO-R0: 0.923 → 1.015<br>• PO-R1: 0.923 → 1.017<br>• PO-R2: 1.316 → 1.749<br>• CD-R2: 1.193 → 0.923<br>These PTZ tiles were judged relatively. |
| Method | • Three-way stacks (`baseline2` / `all-step3` / `all-step5`) for all 38 image ids.<br>• Crops at 100 % and 2–4×.<br>• Region statistics with numpy.<br>• `RemasterPipeline/qa/shadow_ratio.py`, plus a shadow-core metric of my own: linear luminance p5/p75 in a named ground region, plus the R/B of the darkest 8 %.<br>• Browser wall and headset compared with `baseline` and `all-step3`.<br>• Contrast-stretched decoded sky.<br>• Code read (read-only) of `RemasterScene.Decals.cs` `TryDecal` for V-043. |

### 11.2 Status per previously open item

| ID | Was | Now | Evidence (`all-step5` unless stated) |
|---|---|---|---|
| V-001 deck underside | fixed | **still fixed** | V3 (300–1500, 0–120): mean (94, 99, 104), against (111, 117, 124) in step3 and (79, 83, 80) in the baseline. Neutral, and darker than in step3. |
| V-002 dark foundations | fixed | **partly regressed, re-opened as minor** | **Shaded faces, mean sRGB (baseline → step3 → step5):**<br>• V3b plinth (950–1125, 695–785): (91, 88, 82) → (102, 106, 112) → **(66, 67, 68)**<br>• V4 E-08 piers (1150–1550, 460–600): (105, 109, 108) → (71, 74, 77) → **(56, 57, 56)**<br>• V4 drum piers (215–440, 370–450): 94 → 84 → **64**<br>Not as bad as step4 (≈ 47), and the formed texture reads, but V4's subject is dark again. **Cause:** lower bounce plus the darker `concrete_formed` slot. |
| V-003 UV streaks | major | **fixed** | No streaks on:<br>• the P-203 column, V2 (770–820, 0–650);<br>• the pedestal, V2 (734–822, 754–816);<br>• the R1 atlas column (2427–2489, 8–740);<br>• the E-08 pier sides, V4 (1060–1420, 380–640);<br>• the V3b plinths.<br>All now show a non-directional texture. |
| V-004 sand at 100 % | major | **unchanged** | V1 (300–900, 780–1080) is still a soft blur with no grain.<br>Laplacian high-frequency (step3 → step5): V1 (200–900, 780–1080) 1.16 → 1.11; V3 verge 4.82 → 4.86.<br>32-px block standard deviation: V1 9.1 → 9.6. |
| V-005 rack continuity | fixed | still fixed | No rack geometry change in round 4. The V1 line is continuous. |
| V-006 P-14 piping | minor | **unchanged** | V3 (1087–1112, 248–322): the overhead line still ends at a flange by the column. The riser valve still has the 4-way body. |
| V-007 pump value | minor | **unchanged (slightly darker)** | **R2 PTZ (440–720, 400–630):** (84, 92, 99) → (70, 75, 77). Green motor still readable. The post is still in front, at R2 PTZ (663–688, 240–630).<br>**V3 (730–1030, 480–700):** (98, 105, 113) → (83, 86, 89). |
| V-008 mast label | major, closed in `defects.md` as "not a defect" | **re-opened, major** | **The closure reasoning does not match the evidence:**<br>• **The mast is in frame.** In `all-step5/browser/adnoc_wall.png` at mission 0:21, the new M-01 (PV panel and junction boxes, the same object R1 PTZ labels MET-M01) is **in the inspection camera at (≈ 317–512, 419–689)**. That is the spot where `baseline/browser/adnoc_wall.png` labels "Environmental mast · 12.1 V 85%" at the same mission time and the same framing (same board, worker and vessel positions).<br>• **No mast label is shown there.** The labels are V-107 72 %, Process technician 59 % and Transfer gallery 57 %.<br>• **The headset label is too late for checkpoint 1.** The headset at 0:30 does show the mast label (86 %), so the label is intermittent and late at the first checkpoint.<br>• **"5 m to your left" does not prove the mast is out of frame.** It is the assistant's distance to the mast's *stop* (−2.97, −31.05), not the mast's position.<br>• **The empty R0 detection list is not evidence either.** It comes from the capture PTZ at heading 086, which looks east down the road (R0 PTZ), not from the panned inspection framing in the wall. |
| V-009 ground too clean | major | **improved, now minor** | **Present now:**<br>• oil stains (CD-V2 (1480–1640, 953–1007); V1 (575–595, 695–705));<br>• kerb drifts placed correctly (V2 at the right kerb);<br>• repair patches.<br>**Still missing:**<br>• the road-to-sand edge is still a hard line: V1 (0–1920, 740–790) and CD-V1 (0–1920, 690–770);<br>• no tyre polish.<br>The decal artefacts are tracked separately as V-043 and V-044. |
| V-010 low-poly worker | major | unchanged | Wall inspection camera, V3b. Waiting for the user's decision. |
| V-011 cool cast | minor | **improved, still open** | **Mean B−R of the frame (baseline → step3 → step5):**<br>• V1 +7 → +19 → +12<br>• V2 +2 → +17 → +11<br>• V5 +14 → +31 → +24<br>• V7 −2 → +8 → +0<br>ADNOC V5 is still cooler than the baseline. |
| V-012 plain sky | minor | unchanged | Gradient only, in every view. |
| V-013 dune ripples | minor | unchanged (visual check only) | V7 horizon. |
| V-014 ADNOC green belt | minor | **unchanged** | **V7 (0–768, 250–300):** green-dominant pixels 10,424 → 10,209, and saturation (G − (R+B)/2) 23.3 → 19.4. The greenbelt cards are not covered by the recolour rule. |
| V-015 pipe seam | minor | unchanged | V1 (1840–1920, 300–330): the dark band is still on the lower half of the top pipe. |
| V-016 V-107 box in the sky | minor | unchanged | R1 PTZ (500–590, 245–320). |
| V-017 cooler legs | minor | unchanged | V3 (459–507, 197–574): a pale, blotchy, plaster-like leg. |
| V-018 tags | minor | **unchanged, and wider** | **Placeholder lines remain:**<br>• E-08 plate, V4 (800–830, 278–310).<br>**New hero assets repeat it:**<br>• SCBA-R2 header plates, CD-V3 (≈ 520–1330, 240–290);<br>• the TOWER-T2 sign (V-045). |
| V-020 sky banding | minor | unchanged | `all-step5/browser/adnoc_decoded_atlas.png` (1800–2880, 0–300), stretched: the same contour bands, with 96 distinct levels in both captures. |
| V-021 / V-031 flat lighting | major | **fixed** | **Shadow core p5/p75, linear (baseline → step3 → step5):**<br>• V4 slab (0–1920, 700–1080): 0.74 → 0.45 → **0.23**<br>• V2 road (300–1300, 800–1080): 0.30 → 0.50 → **0.28**<br>• V3 slab (450–1920, 700–1080): 0.19 → 0.28 → **0.19**<br>• PO-V1 (0–1920, 650–1080): 0.29 → 0.39 → **0.21**<br>• PO-V4: 0.31 → 0.28 → **0.17**<br>• CD-V7 (0–700, 850–1080): 0.16 → 0.37 → **0.26**<br>• CD-V2 (0–700, 700–1080): 0.18 → 0.33 → **0.21**<br>**`shadow_ratio.py` (step3 → step5):** V4 0.534 → 0.313; V3b 0.367 → 0.218; PO-V4 0.302 → 0.183.<br>**Median frame luminance:** V4 147 → 106 (baseline 98); V5 161 → 135 (baseline 94).<br>CD is still slightly flatter than its baseline, but within a plausible clear-sky range. |
| V-030 wet patch | minor | **fixed** | The patch is back at CD-V7 (≈ 440–600, 650–780) and CD-V2 (≈ 800–1000, 700–780). At close range (CD-V3b) it reads as darker concrete without sheen, which is acceptable. |
| V-032 CD trees | minor | **fixed** | **Green-dominant pixels (step3 → step5):**<br>• CD-V4 skyline (380–1920, 250–450): 32,800 → 1,321<br>• PO-V2 ghaf (1550–1800, 300–420): 4,364 → 35<br>• PO-R0 PTZ tree: saturation 27.2 → 8.0 |
| V-040 Police façades | major | **fixed** | PO-V7 left building (20–450, 450–700): (223, 219, 215) → (214, 200, 176), against (191, 182, 162) in the baseline. Cream and sand tones vary by building (PO-V1, PO-R0 PTZ). |
| V-041 lavender shadow | minor | **fixed** | PO-V2 (1100–1700, 600–760): R/B of the darkest 10 % went from 0.98 to 1.05. Neutral grey. |
| V-042 pavers | minor | **fixed** | PO-V3 (0–1100, 600–1080): (226, 214, 205) → (187, 172, 156); the baseline was (188, 180, 165). Joints read well. There is still no per-paver tone variation or joint dirt (not ledgered). |

### 11.3 New defects

| ID | Severity | View / screenshot id | Region (x0–x1, y0–y1) | Observation | Proposed fix |
|---|---|---|---|---|---|
| **V-043** | **major** | **ADNOC:**<br>• `ADNOC-V1-entry`<br>• `ADNOC-V5-maintenance`<br>• `ADNOC-R0-dock_ptz`<br>• `browser/adnoc_headset.png`<br>**Police:**<br>• `PO-V1-boulevard`<br>• `PO-V7-elevated`<br>**Civil Defence:**<br>• `CD-V1-approach` | **ADNOC:**<br>• V1: (190–600, 640–675)<br>• V5: (1320–1600, 895–950)<br>• R0 PTZ: (841–896, 475–530)<br>• headset surround: (1173–1220, 739–805)<br>**Police:**<br>• PO-V1: (858–898, 640–667) and (958–1100, 657–700)<br>• PO-V7: (925–990, 900–1050)<br>**Civil Defence:**<br>• CD-V1: (175–750, 825–870) and (1570–1920, 905–985) | **Sand-drift edge decals are placed along painted road markings instead of kerbs.**<br>They form pale grey rectangular smears in the middle of the carriageway, beside the yellow centre lines, white lane dashes and edge lines. Where the far side lies on open asphalt, the straight edge of the quad shows (PO-V7 x ≈ 980–986; PO-V1 (958–1100, 657–700)).<br>They are on the main Police boulevard view, and in the ADNOC dock PTZ and headset surround, the first image the user sees.<br>**Likely cause (code read, not run):** in `TryDecal` the edge search accepts any neighbour of another material that is "not lower" (`he.point.y >= h0.point.y - .01`). A flush paint mesh qualifies, and real verges are rejected because the sand terrain sits lower than the road. That is why no drift lies along the V1 road-to-sand edge. | **Edge test:**<br>• Accept only kerb, verge or plinth materials (for example `concrete_kerb`, `pavers` and plinth concrete) with a rise of at least 0.05 m.<br>• Treat road-paint materials as allowed ground.<br>• For asphalt next to lower sand, allow the edge when the neighbour is the terrain, and place the drift on the asphalt side.<br>**Shader:** feather the mask (uv1) by about 15–20 % on all four sides, so that no straight edge can show.<br>**Retest:** re-capture PO-V1, PO-V7, ADNOC V1, V5 and R0, and the headset. |
| **V-044** | minor | `PO-V2-district`; `ADNOC-V7-elevated`; `ADNOC-V5-maintenance`; `ADNOC-R0-dock_ptz`; `browser/adnoc_headset.png` | PO-V2 (320–690, 750–865); V7 (906–1039, 987–1080) and (1483–1578, 820–844); V5 (960–1590, 935–1080); R0 PTZ (621–796, 465–505); headset (980–1067, 739–779) | **`cracked_asphalt_patch` reads as a square sticker,** not as a repair. The decal is lighter and warmer (a grey-brown "cracked mud" texture) than the surrounding asphalt, with a crisp square outline set diagonally to the lane (PO-V2). A real repair patch is darker and smoother, with a sealed saw-cut border aligned to the lane. It sits in the R0 inspection frame. | Make the patch albedo about 0.8× the road, with finer aggregate, a thin dark sealant border and a few crack-seal lines. Align the yaw to the lane axis. Keep patches out of the first R0 PTZ framing, or use fewer there. |
| **V-045** | **major** (Civil Defence) | `CD-V4-parking`; `CD-R0-dock_ptz`; `CD-R0-dock_atlas` | CD-V4 tower (0–380, 0–560), flat wall patch (62–95, 150–240). CD-R0 PTZ tower (180–460, 0–380), sign (300–400, 75–150). | **The TOWER-T2 walls render as a flat, uniform cream.**<br>• On the wall patch: σ 0.3 levels and Laplacian 0.73. For comparison, the baseline tower face was 64 / 27, and the apron 18.8 / 26.<br>• There is no render texture, no grime and no window streaking, and it reads as a CG box at 100 % in the dock PTZ.<br>• The manifest says soot "is left to Unity decals", but the CD ground plan has none on walls.<br>**Signage regression:** the tower sign showed legible "TOWER" text in the baseline and step3. It is now black placeholder bars. TOWER-T2 is a route checkpoint (0.61 at the dock). | **Façade:**<br>• Check the `plaster_render` slot's UV scale and mip on this mesh (world box, 1–2 m tile).<br>• Add macro variation and vertical grime under the openings and the parapet, plus the planned soot at the south openings (as a texture layer or a wall decal set).<br>**Sign:** bake a bilingual sign texture, as for S-A*.<br>**Retest:** CD-V4 and CD-R0. |
| **V-046** | minor | `CD-V3b-hose` | Original trolley (255–725, 330–690) beside HOSE-H4 (710–1235, 360–820) | The new hose reel trolley (galvanised drum, pneumatic wheel, red frame; credible and grounded) stands next to the unchanged, flat-shaded toy trolley in the hero close-up. The clash is stronger than before. | Use HOSE-H4 for the second `HoseTrolley` too (same yaw rule), or move the second one out of the V3b frame. |

**Other checks:**
- **Decals on wrong surfaces:** none, apart from V-043.
- **Floating decals:** none found.
- **Tiling:** not visible.
- **Oil stains:** they read as fresh black splats, for example CD-V2 (1480–1640, 953–1007). That is acceptable, but they are uniformly high-contrast.

### 11.4 New hero assets (Civil Defence and Police)

| Asset | Where seen | Scale and grounding | Material read | Verdict |
|---|---|---|---|---|
| GEN-G02 | CD-V5 (880–1370, 360–690); CD-R2 PTZ (464–884, 30–560) | Plausible containerised genset on a skid, with a contact shadow. | Louvres, control panel and dirty white enclosure all hold at 100 %. | **Good.** It replaces the yellow toy block. |
| SCBA-R2 | CD-V3 (480–1360, 200–1000) | Feet on the floor; spacing plausible. | Sets, cylinders, masks and helmets read. The header plates are placeholder (V-018). | **Good.** |
| HOSE-H4 | CD-V3b (710–1235, 360–820) | The wheel and the foot touch the ground, with shadows. | Galvanised drum and red frame read. | **Good**, apart from the neighbour clash (V-046). |
| TOWER-T2 | CD-V4, CD-R0 | Height and footprint as the original. | Flat walls; the sign is a placeholder. | **Needs work** (V-045). |
| HYDRANT-H3 | CD-V1 (1780–1900, 500–590) | — | — | **Not assessable.** It is mostly hidden behind the console, and no fixed view frames it. Add a view or a stop PTZ. |
| BARRIER-ZONE-02 | PO-V2 (1500–1610, 510–685) | Water-filled barriers, mesh panels and lamps, grounded and in line. | Reads well. | **Good.** |
| CHARGE-E3 | PO-R2 PTZ (485–780, 95–720); PO-V1 (1560–1720, 480–640) | Plinth, bollards and holstered cables, grounded. | The screen does not clip (0.000 of pixels ≥ 250). | **Good.** Clearly better than the white slab. |
| MAST-S3 | PO-V7 (367–502, 715–1050) | Base plate on the pavers; the cast shadow is present. | PV panel, luminaire, CCTV pod and battery box read. | **Good.** |

LOD pops and shadow mismatch with the LOD2 casters cannot be judged from stills (not assessed).

### 11.5 Lighting balance across sites (`all-step5`)

| Site | Median frame luminance (V views) | Mean B−R (V views) | Shadow core p5/p75 | Read |
|---|---|---|---|---|
| ADNOC | 106–169 | −2 to +24 | 0.13–0.28 | Natural contrast. Slightly cool on V5. |
| Civil Defence | 122–170 | −39 to +7 | 0.21–0.26 | Warm. The apron is the brightest surface, and slightly flatter than its baseline. |
| Police | 95–170 | −19 to +11 | 0.17–0.21 | Natural. |

The three sites now sit in one consistent exposure range. No clipping problems were seen.

### 11.6 Per-site verdict

| Site | vs original (`baseline2`) | vs `all-step3` | Open items that matter most |
|---|---|---|---|
| **ADNOC** | **Better** in every fixed view and robot view | **Better**: streaks gone, real contrast, ground detail | V-043, V-044 (dock PTZ and headset), V-008, V-004, V-002 (V4 dark again), V-010, V-014 |
| **Civil Defence** | **Better**: GEN-G02, SCBA-R2, HOSE-H4, desert trees, wet patch | **Better** | V-045 (tower), V-046, V-043 (CD-V1) |
| **Police** | **Better**: warm façades, pavers, EV charger, mast, cordon | **Better** | V-043 on the main boulevard (PO-V1, PO-V7), V-044 (PO-V2) |

**Is ADNOC ready to show the user for benchmark approval? No, not yet.** This is a strict call.

**What still blocks it:**
1. **V-043:** smears in the road in V1, V5, the R0 PTZ and the headset surround. These are visible in the first stream frame.
2. **V-008:** the checkpoint-1 label is missing at 0:21, where the baseline showed it. It needs a per-frame detection log, not a "not a defect" closure.
3. **V-004:** the sand is still blurred at 100 %, and it is the dominant surface in V1, V3b, R0 and R1 (major for the third round running).
4. **V-044:** the sticker patches in the R0 PTZ.
5. **V-002:** the V4 foundations are dark again.

**Can be decided in parallel:** V-010 (person source). Present V-014 and V-012 as known minor items.

### 11.7 Top 10 fixes (visual impact per effort)

1. **V-043:** restrict edge decals to kerbs, verges and plinths with a rise of at least 5 cm, and feather the quad edges. One rule change and a rebuild; it clears 8 frames on all three sites.
2. **V-044:** a darker, smoother repair-patch material aligned to the lane. Material only.
3. **V-008:** log MET-M01 detections per frame at the dock, 0–40 s, for the baseline and the candidate in the wall framing. If the sparse open-frame mesh lowers the visible share behind the board, sample the line of sight against the kept original collider box. The robot contract stays unchanged.
4. **V-045:** texture scale and grime on the TOWER-T2 render, plus a real bilingual sign.
5. **V-002:** raise the `concrete_formed` albedo towards the slab value, and check the V3b and V4 faces at about 90–110 sRGB in shadow.
6. **V-014:** extend the `recolor` rule to the ADNOC greenbelt cards and trees in V7, V3 and V3b.
7. **V-046:** use HOSE-H4 for the second hose trolley.
8. **V-004:** a visible grain and pebble detail layer (albedo plus normal, 1–2 m tile) at eye and robot height. The effort is higher, but it is the dominant surface.
9. **V-018:** stencilled ID tags and plates (E-08, SCBA-R2 headers, TOWER-T2), baked like the S-A signs.
10. **V-006 and V-007 residue:** show where the overhead line goes, fix the riser valve body, lighten the baseplate, and move the R2 post.

**Not visual, still present:** the Police wall's AI assistant panel still shows Civil Defence text ("Water point H-3…"), as noted in §10.4.

### 11.8 Not assessed in this pass

- Motion and LOD pops.
- Quest 3 in person.
- HYDRANT-H3 (occluded).
- Source-against-decoded PSNR. It was not recomputed. The UI header reads ADNOC 59 fps / 17.8 Mbps and Police 59 fps / 17.3 Mbps.
- Arabic wording.

**Scratch images (session scratchpad, not durable):** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review3/`
- `s5_*.png`: three-way stacks.
- `d5_*.png`: step3 against step5 difference maps.
- `c_*.png`: crops.
- `sheet1.png`, `sheet_decals*.png`: contact sheets.
- `br5_*.png`, `hs5.png`, `wall_mast5.png`: browser.
- `sky5.png`: the stretched decoded sky.
- Scripts: `stack.py`, `crop.py`, `sandstat.py`, `light.py`, `shcore.py`.

---

## 12. Re-review of `all-step7` (commit `5932296`), 2026-11-28

**Verdict: visually better again on all three sites, but ADNOC is still not ready for approval.**
- **What improved:** the decal artefacts from §11 are gone (V-043 and V-044 fixed), the hose trolleys are unified (V-046), the trees are duller (V-014), and the sand has more relief.
- **Why ADNOC is still not ready:**
  - **V-008 got worse.** The mast is still unlabelled on the wall at 0:21. The headset at 0:31 has now **also lost** the "Environmental mast" label, which `all-step5` showed at 0:30.
  - **The sand (V-004) is still soft at 100 %,** and its foreground blotches became stronger (V-047, new).
  - **Shadows were partly lifted again** by the bake rebalance.

**Counts after this pass:**

| Status | Count | Defects |
|---|---|---|
| Fixed this round | 4 | V-043, V-044, V-046, V-014 (colour) |
| Major, open | 4 | V-004, V-008 (worse), V-010, V-045 (improved) |
| Minor, open | 15 | V-002, V-006, V-007, V-009, V-011, V-012, V-013, V-015, V-016, V-017, V-018, V-020, V-021 (re-opened, partial), **V-047 (new)**, **V-048 (new)** |
| Blockers | 0 | |

### 12.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate | `Captures/all-step7/unity/*` and `Captures/all-step7/browser/*`. `BUILD_INFO`: commit `5932296`, dirty 0. |
| Navigation | For all three sites, `nav.json` is identical to `baseline2` apart from `paths`. |
| Robot vision | The same as `all-step5` within ±0.02. |
| PTZ gain | **Not exposure-matched** with step5 for PO-R0 (1.015 → 0.923) and PO-R1 (1.017 → 0.957). |
| Method | • Stacks (`baseline2` / `all-step5` / `all-step7`) and step5-against-step7 difference maps for the fixed views and PTZ tiles.<br>• Contact sheets of every §11 ledger region.<br>• The same region statistics, shadow-core metric and `shadow_ratio.py` as in §11.<br>• Wall, headset and dock-sel comparison.<br>• Decoded sky check. |

### 12.2 Status per item

| ID | Was (§11) | Now | Evidence (`all-step7` unless stated) |
|---|---|---|---|
| V-043 sand drifts on paint | major | **fixed** | **The smears are gone:**<br>• PO-V1 (858–1100, 640–700)<br>• PO-V7 (925–990, 900–1050)<br>• ADNOC V1 (190–600, 640–675)<br>• V5 (1320–1600, 895–950)<br>• R0 PTZ (841–896, 475–530)<br>• CD-V1 (175–750, 825–870) and (1570–1920, 905–985)<br>**Drifts that remain** lie along real kerbs and plinths and are soft, for example PO-V1 (800–913, 641–647) at the console plinth. |
| V-044 square patches | minor | **fixed** | The patches are now soft ellipses aligned with the lane: PO-V2 (320–690, 750–865), V7 (906–1039, 987–1080), V5 (960–1590, 935–1080) and R0 PTZ (621–796, 465–505). They read as worn or repaired asphalt. |
| V-046 hose trolley pair | minor | **fixed** | Both trolleys are the new model in CD-V3b (260–1240, 330–820), CD-V7 and the CD-V4 bay. They are identical twins in the same orientation (cosmetic, not ledgered). |
| V-014 ADNOC green belt | minor | **fixed (colour)** | **Green-dominant pixels / saturation (step5 → step7):**<br>• V7 (0–768, 250–300): 10,209 / 19.4 → 6,714 / 10.4<br>• V3 background (0–1920, 150–500): 9,014 / 19.7 → 4,055 / 12.9<br>The masses are still round and dense, but now grey-olive. |
| V-004 sand at 100 % | major | **improved, still open (major)** | **V1 (200–900, 780–1080):** Laplacian 1.11 → 1.44. The step7 crop at 100 % shows more relief, but still no grain or pebbles.<br>**At the same distance the near sand is far smoother than the asphalt.** Mean pixel gradient, near sand V1 (300–800, 980–1080) against the asphalt (300–800, 640–700):<br>• |dy| 0.88 against 5.82<br>• |dx| 0.42 against 2.57<br>So the detail layer barely registers at robot or eye range.<br>**Also see V-047** (stronger blotches). |
| V-002 dark foundations | minor | **improved, still open** | **Mean sRGB (baseline → step5 → step7):**<br>• V3b plinth (950–1125, 695–785): (91, 88, 82) → (66, 67, 68) → (76, 78, 81)<br>• V4 E-08 piers (1150–1550, 460–600): (105, 109, 108) → (56, 57, 56) → (62, 64, 65)<br>• V4 drum piers: 94 → 67 → 76<br>The V4 subject is still clearly darker than the baseline. |
| V-021 sun and shadow contrast | fixed | **partly given back, re-opened as minor** | **Shadow core p5/p75, linear (step3 → step5 → step7):**<br>• V4: 0.45 → 0.23 → **0.33**<br>• V2: 0.50 → 0.28 → **0.38**<br>• CD-V7: 0.37 → 0.26 → **0.34**<br>• CD-V2: 0.33 → 0.21 → **0.29**<br>• PO-V1: 0.39 → 0.21 → **0.28**<br>For comparison the baseline was 0.74, 0.30, 0.16, 0.18 and 0.29.<br>**Median frame luminance rose by 7–16 levels.** V4: 106 → 122 (baseline 98). CD-V7: 161 → 172.<br>**Civil Defence** is drifting back towards the `all-step3` flatness. |
| V-045 TOWER-T2 | major | **improved, still major** | **Soot** is now above the training windows, CD-V4 (105–315, 105–320). The soft smudges have a similar shape at each window.<br>**The walls are still flat:** the wall patch CD-V4 (62–95, 150–240) has σ 0.3 and Laplacian 0.31 (mean (239, 222, 200)). The left face and most panels are still a CG box in CD-V4 and the CD-R0 PTZ (180–460, 0–380).<br>**The sign is still placeholder bars** (CD-R0 PTZ (300–400, 75–150)), as stated by the integrator. |
| V-008 mast label | major (re-opened) | **open, and worse** | **Wall at 0:21** (`browser/adnoc_wall.png`):<br>• The mast with the new stainless logger cabinet is in frame. The whole mast is at (≈ 317–512, 419–689); the cabinet is at (≈ 369–489, 486–689).<br>• It has no label. The labels shown are V-107 72 %, Process technician 60 % and P-203 57 %.<br>**Headset at 0:31:** only "Valve manifold V-107 · 4.2 bar 72%". In `all-step5` at 0:30 it also showed "Environmental mast · 12.1 V 86%".<br>**So the cabinet did not help, and the one place the label appeared has lost it.**<br>The cabinet itself reads well (louvred stainless box on the frame). |
| V-001 deck | fixed | still fixed | V3 (300–1500, 0–120): (102, 107, 112). Neutral, slightly lighter. |
| V-003 UV streaks | fixed | still fixed | V2 column (700–900, 300–820): no streaks. |
| V-007 pump value | minor | improved, still open | R2 PTZ pump (440–720, 400–630): (70, 75, 77) → (76, 82, 87). The post is still in front at (663–688, 240–630). |
| V-030 wet patch | fixed | still fixed (fainter) | CD-V7 (450–560, 690–760): the patch is 10 levels darker than the apron (baseline 18). It is visible in CD-V7, CD-V2 and CD-V3b. |
| V-040 and V-042 | fixed | still fixed | PO-V7 building: (219, 206, 184). PO-V3 pavers: (192, 179, 167). |
| V-006, V-015, V-016, V-017, V-018 | minor | unchanged | Same crops as §11: <br>• V-006: V3 (680–1160, 160–480)<br>• V-015: V1 (1760–1920, 280–350)<br>• V-016: R1 PTZ (450–700, 200–360)<br>• V-017: V3 legs<br>• V-018: E-08 plate V4 (770–860, 250–330) |
| V-009 ground | minor | unchanged | The road-to-sand edge is still hard: V1 (0–1920, 740–790). |
| V-010 worker | major | unchanged | Waiting for the user's decision. |
| V-011 cool cast | minor | unchanged (slightly cooler) | Frame B−R (step5 → step7): V5 +24 → +27; V1 +12 → +15. |
| V-012, V-013 | minor | unchanged | Plain sky; dune ripples. |
| V-020 sky banding | minor | unchanged | Decoded atlas sky (1800–2880, 0–300): 96 distinct levels in both captures, with the same contour bands. |

### 12.3 New defects

| ID | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| **V-047** | minor | `ADNOC-V1-entry` (also V3b) | V1 (200–900, 780–1080); near band (300–900, 880–1080) | **Side effect of the V-004 change: the sand's low-frequency blotches are stronger.** 32-px block σ (step5 → step7): 9.6 → 15.6, and 6.6 → 9.9 in the near band. At presentation size the V1 foreground again reads as dark camouflage mottling, the symptom V-004 started from in step4 (15.8). | Keep the new fine grain, but cut the macro and detail-albedo blotch amplitude back to the step5 level (block σ ≤ 10). Put the added contrast into a 0.2–1 m grain and pebble frequency instead. |
| **V-048** | minor (evidence fidelity; needed for V-008) | `unity/adnoc/ADNOC-R0-dock-sel_*`, against `browser/adnoc_wall.png` | — | **The ADNOC dock-sel view does not reproduce the browser test.** Its detection list is only `RACK-P203:0.58`. The wall at the same pose and selection labels V-107 (72 %), Process technician (60 %) and P-203 (57 %). The CD and Police dock-sel lists do match their walls: CD PERSON-2 0.87 against "Rescue specialist 88%"; Police VAN-C1 0.65 and PERSON-1 0.83 against 65 % and 83 %. | Align the dock-sel capture with the browser state (camera pan, zoom 1.9×, settle time and selection) until its list matches the wall. Then use it to verify V-008 offline. |

**Not a new defect.** HYDRANT-H3 (the selected asset in the Civil Defence browser test) is hidden behind the "Rescue readiness" board in the wall and in CD-R0-dock-sel. It is equally hidden and unlabelled in the baseline wall (`Captures/baseline/browser/civildefence_wall.png`), so this is pre-existing. The new hydrant still cannot be assessed from any capture.

### 12.4 Per-site verdict

| Site | vs original (`baseline2`) | vs `all-step5` | Note |
|---|---|---|---|
| **ADNOC** | **Better visually; worse for interaction** (V-008: no mast label at 0:21 or 0:31; the baseline had it at 0:21) | **Better visually** (V-043, V-044, V-014, foundations a little lighter); **worse on V-008** (headset label lost), V-047, and slightly flatter light | Not ready (§12.5) |
| **Civil Defence** | **Better** | **Better**: smears gone, tower soot, unified trolleys | The tower walls are still flat (V-045), and the light is drifting flat (V-021) |
| **Police** | **Better** | **Better**: boulevard smears and patch fixed | No new issues |

### 12.5 What still blocks ADNOC approval (strict)

1. **V-008 (major, worse).** The checkpoint-1 mast is now unlabelled in both the wall (0:21) and the headset (0:31). The baseline labelled it at 0:21, so this is a regression in the demo flow. The dock-sel evidence must first reproduce the browser (V-048) to prove a fix.
2. **V-004 with V-047 (major).** The sand is the dominant surface in V1, V3b, R0 and R1. At 100 % it is still soft (near-sand gradient about 1/7 of the asphalt's), and at presentation size it is blotchier than in step5.
3. **V-010.** The person-model decision from the user. It is the first thing seen in the inspection camera, and can be asked in parallel.

**Should be fixed before showing, but not blocking on their own:**
- V-002: the V4 foundations are still darker than the baseline, and they are that view's subject.
- V-021: re-check that the contrast does not slide back further.

### 12.6 Top 8 fixes

1. **V-008:** act on the per-ray log. The cabinet sits inside the area that `PlantIDBoard`'s box collider covers from the dock, so it cannot change the result. The mast needs sample points outside the board's collider silhouette (for example by reshaping or placing the cabinet within the original footprint so that part of it clears the board's box), or the board's line-of-sight test needs to use its mesh rather than its oversized box. This is the integrator's call, with the robot contract kept.
2. **V-048:** make ADNOC dock-sel reproduce the browser's detection list, so that every build verifies V-008 offline.
3. **V-004 and V-047:** make the near-range detail actually render (check the detail-layer tile size and fade distance; the near-sand gradient should approach the asphalt's), and cut the macro blotch back to block σ ≤ 10.
4. **V-002 and V-021:** lift the `concrete_formed` albedo (the shaded V3b and V4 faces should be ≥ 85–90 sRGB) instead of raising global bounce. Return the CD bake towards its step5 values (shadow core ≈ 0.2–0.25).
5. **V-045:** give TOWER-T2's render a visible texture scale and grime, so the wall patch has σ ≥ 10. Vary the soot stamps. The bilingual sign comes from the signage pipeline.
6. **V-018:** stencilled tags and plates (E-08, SCBA-R2 headers, TOWER-T2) from the same signage pipeline.
7. **V-010:** get the user's person-model decision.
8. **V-006 and V-007 residue:** where the P-14 overhead line goes, the riser valve body, and the R2 post.

### 12.7 Not assessed

Motion and LOD pops, Quest 3 in person, source-against-decoded PSNR, Arabic wording, and HYDRANT-H3 (occluded in every capture).

**Scratch images (session scratchpad, not durable):** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review4/`
- `s7_*.png`, `d7_*.png`: stacks and difference maps.
- `sh_v043.png`, `sh_v044.png`, `sh_cd.png`, `sh_wet.png`, `sh_misc.png`: per-item sheets.
- `full1-3.png`: full-frame pairs.
- `v008.png`, `hs7.png`, `times.png`, `sel_cdpo.png`, `cd_wall_hist.png`: V-008, dock-sel and browser.
- Scripts: `stack.py`, `crop.py`, `sheet.py`, `light.py`, `shcore.py`.

---

## 13. Re-review of `all-step9` (commit `6be2e88`), 2026-11-28

**Verdict: the best build so far.**
- **The sand problem is solved.** V-004 and V-047 are both fixed: real wind-ripple grain at 100 %, and no blotches.
- **Contrast is back**, so V-021 is fixed again.
- **V-008 is fixed in the robot-side evidence.** The browser-reproduction view now lists MET-M01 at 0.95.
- **Most new signs read well.** The tags, the assembly-point, PPE, EV-charging and street signs, and the "Control Room" lettering all integrate well.

**But the sign phase adds two clear defects:**
- **The new sign template for large identification signs has faint, thin grey lettering.** This makes the ADNOC gantry sign worse than the green original it replaced (V-049).
- **The Civil Defence bay headers sit behind the louvre slats** (V-050).

**ADNOC is close, but not ready for approval yet** (§13.5).

**Counts after this pass:**

| Status | Count | Defects |
|---|---|---|
| Fixed this round | 5 | V-004, V-047, V-021, V-048, V-008 (robot side; browser retest pending) |
| Major, open | 4 | V-010, V-045 (Civil Defence), **V-049 (new)**, **V-050 (new, Civil Defence)** |
| Minor, open | 15 | V-002, V-006, V-007, V-009, V-011, V-012, V-013, V-015, V-016, V-017, V-018 (improved), V-020, **V-051**, **V-052**, **V-053** (new) |
| Blockers | 0 | |

### 13.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate | `Captures/all-step9/unity/*` (44 images). `BUILD_INFO`: commit `6be2e88`, dirty 0. |
| Sign isolation | `all-step8` (commit `97e43ce`) is the same build without signs. A step8-against-step9 difference mask (\|Δ\| > 24, opened and dilated) located every sign in every view. Elsewhere, mean \|Δ\| is 0.03–1.8, so all other changes between step 8 and step 9 are negligible. |
| Navigation | For all three sites, `nav.json` is identical to `baseline2` apart from `paths`, including after the `PlantIDBoard` collider change. |
| Vision | **ADNOC-R0-dock-sel:** `RACK-P203:0.58` (step7) → `MET-M01:0.95, VALVE-V107:0.71, PERSON-1:0.66, RACK-P203:0.58` (step8 and step9). Other lists are within ±0.02 of step7, except PO-R1 BARRIER-ZONE-02, which went 0.76 → 0.97. |
| PTZ gain | **Not exposure-matched** with step7 for PO-R0 (0.923 → 0.988), PO-R0-dock-sel (0.977 → 1.083) and PO-R1 (0.957 → 1.04). |
| Browser | No step 8 or step 9 browser captures exist. Browser-only items (V-008 labels, V-020) were judged from the dock-sel capture and step7 evidence only. |
| Method | • `all-step7` against `all-step9` sheets.<br>• `all-step8` against `all-step9` sign crops at 1–4×.<br>• The §12 region statistics, the shadow-core metric and `shadow_ratio.py`.<br>• Sign-text contrast as p5/p95 grey levels. |

### 13.2 Status per item

| ID | Was (§12) | Now | Evidence (`all-step9` unless stated) |
|---|---|---|---|
| V-004 sand at 100 % | major | **fixed** | **V1 sand (200–900, 780–1080):** Laplacian 1.44 → **12.69**, now equal to the adjacent asphalt (12.09).<br>**Near sand (300–800, 980–1080):** mean \|dy\| 0.88 → **6.47** (asphalt 5.72).<br>**Visually:** fine wind ripples and grain at 100 % in V1 and V3b (0–700, 820–1010), V3 verge (0–450, 600–1080) and V7. |
| V-047 sand blotches | minor | **fixed** | **V1 32-px block σ:** 15.6 → **1.0**. The camouflage mottling is gone.<br>The other extreme, a sand surface that is now too uniform, is logged as V-053. |
| V-021 sun and shadow contrast | minor | **fixed** | **Shadow core p5/p75, linear (step7 → step9; baseline in brackets):**<br>• V4: 0.33 → **0.27** (0.74)<br>• V2: 0.38 → **0.32** (0.30)<br>• CD-V7: 0.34 → **0.26** (0.16)<br>• CD-V2: 0.29 → **0.21** (0.18)<br>• PO-V1: 0.28 → **0.22** (0.29)<br>**Median frame luminance** is back down: V4 122 → 111; CD-V7 172 → 161.<br>`shadow_ratio.py` gives V1 0.52 → 0.64, but the V1 ground band is mostly sand whose texture changed, so this is not a lighting change. |
| V-008 mast label | major | **fixed robot-side; browser retest pending** | `ADNOC-R0-dock-sel` (the browser test pose and selection) now detects **MET-M01 0.95**. Before the board's box collider was swapped for its own mesh it detected nothing. The mast and its logger cabinet are in frame at dock-sel PTZ (≈ 40–200, 470–660), with the new "M-01" tag on the cabinet.<br>**Still needed:** re-run `browser_shots.py`. The wall at 0:21 and the headset must show "Environmental mast". |
| V-048 dock-sel fidelity | minor | **fixed** | The dock-sel list now matches the step7 wall labels:<br>• V-107: 0.71 against 72 %<br>• P-203: 0.58 against 57 %<br>• technician: 0.66 against 60 %<br>It now also includes the mast. |
| V-002 dark foundations | minor | **unchanged** | **Mean sRGB (baseline → step7 → step9):**<br>• V4 E-08 piers (1150–1550, 460–600): (105, 109, 108) → (62, 64, 65) → **(62, 63, 63)**<br>• V4 drum piers (215–440, 370–450): 94 → 76 → **70**<br>• V3b plinth (950–1125, 695–785): (91, 88, 82) → (76, 78, 81) → **(81, 82, 85)**<br>The claimed lift of the `concrete_formed` albedo to (182, 177, 168) has **no measurable effect on the V4 piers**. Check which slot those faces actually use. |
| V-045 TOWER-T2 | major (Civil Defence) | **improved, still major** | **The sign now has real text** (S-C07, CD-V4 (245–300, 170–195); CD-R0 PTZ (320–400, 80–110)). But its thin grey lettering on cream is barely readable (V-049).<br>**The walls are still flat:** the wall patch (62–95, 150–240) has Laplacian 0.49 (baseline 5.86). |
| V-018 tags and plates | minor | **improved, still open** | **Now legible:**<br>• E-08: V4 (794–830, 278–313); the placeholder lines are replaced<br>• P-14: V3 (868–923, 627–661) and R2 PTZ (551–604, 533–563)<br>• V-107: V3b (995–1061, 726–768)<br>• M-01: dock-sel PTZ<br>• P-203 pedestal tag: R0 atlas (727–797, 432–479)<br>**Still open:**<br>• the SCBA-R2 header plates are unchanged placeholders: CD-V3 (≈ 520–1330, 240–290)<br>• the D-01 tag is too small to read from any capture: dock-sel (≈ 594–602, 603–627) |
| V-014 tree belt | fixed | still fixed | V7 (0–768, 250–300): saturation 10.0 (step7 10.4). |
| V-001, V-003, V-030, V-040, V-042, V-043, V-044, V-046 | fixed | still fixed | Same regions as §12.<br>• V-030 wet patch: 10 levels darker than the apron, CD-V7 (450–560, 690–760) against (600–700, 690–760).<br>• No decal artefacts were seen. |
| V-007 pump | minor | unchanged | R2 PTZ (440–720, 400–630): (73, 79, 82). The post is still in front. |
| V-006, V-009, V-011, V-012, V-013, V-015, V-016, V-017 | minor | unchanged | Same crops as §12.<br>• V-011, frame B−R: V5 +25, V1 +13; still cooler than the baseline.<br>• V-009: the road-to-sand edge is still hard. |
| V-010 worker | major | unchanged | Waiting for the user's decision. |
| V-020 sky banding | minor | not assessable | No browser capture. |

### 13.3 Signs, phase 1 (placement, scale, integration, legibility; Arabic wording not judged)

| Sign | Seen in (region) | Result |
|---|---|---|
| S-A06 tags (P-14, V-107, E-08, M-01) | V3, R2 PTZ, V3b, V4, dock-sel (see V-018) | **Good.** Flush, correctly scaled, bold dark-on-white, legible in the PTZ. |
| S-A06_D-01 (dock tag) | dock-sel PTZ (≈ 594–602, 603–627) | **Acceptable.** Flush, but illegible at robot range. Not a defect, because the dock is never inspected. |
| S-A05 (P-203 pedestal) | R0 atlas (727–797, 432–479) | **Good.** |
| S-A08 (assembly point, on poles) | V1 (0–80, 450–570); R0 PTZ (403–449, 268–337); V3b (933–983, 418–488); V7 (1486–1515, 504–538) | **Good.** Green pictogram plates, clamped and legible. |
| S-A02 (PPE, rear of the board) | V3b (153–346, 190–387); R1 atlas (598–728, 307–448) | **Good.** Strong blue and white, and the Arabic looks joined. |
| S-A26 (extinguisher) | V2 (767–809, 487–544); R0 atlas | **Good.** |
| **S-A11 (gantry sign) and S-A22 (plate)** | V1 (984–1074, 423–456); V2 (1017–1201, 444–486); V7 (779–880, 352–386); R0 atlas (306–425, 403–436); R2 atlas (2149–2349, 1078–1122) | **Defect V-049.** The legible green "Transfer gallery" sign became a white board with thin light-grey text. Text contrast at V2 (1020–1130, 455–478): p5 182 / p95 242, against 81 / 232 before. The **old "B" box is kept** beside the new "…GALLERY B…" text, so the B is duplicated. The other gantry, seen in V3, still has the green original, so the two styles are mixed. |
| S-A04 (rack plates) | V3b (1425–1463, 251–348); R1 PTZ (715–772, 299–367); R0 atlas (1218–1261, 463–519) | **Defect V-052.** A 1.2 m plate on a 0.25 m flange with no visible frame reads as a loose flag beside the column, and it uses the same faint text. |
| S-A12 (Control Room on the glazing) | V5 (783–875, 358–441) | **Mostly good.** Legible, the Arabic is joined, and the scale is right. But a lighter rectangle shows behind the letters (panel p75 62 against glazing 55): **V-051**. |
| S-A09 (dock floor marking) | V1 (929–996, 647–684); R0 atlas overwatch | **Good.** Flush, no z-fighting, reads as yellow paint. |
| S-A07 (tank shell) | — | **Not visible** in any capture (wrong side of T-101 for V7). Cannot be assessed. |
| S-A10, S-A13, S-A21, S-A25 | — | **Not in any fixed or robot view** (diff mask empty). Cannot be assessed. |
| **S-C03 (bay headers ×4)** | CD-V2 (331–394, 373–408), (683–758, 349–387), (1132–1227, 318–360), (1728–1852, 276–325); CD-V1 (699–1311, 401–433) | **Defect V-050.** Every header sits **behind the louvre slats**, which run across the sign face. Text on the header is p5 90 / p95 167. |
| S-C04, S-C05 (floor stencils) | CD-V2 (297–481, 688–710) | **Good.** Bilingual yellow stencil, flush, replacing the old one cleanly. Fainter than the old stencil, which is acceptable. |
| **S-C07 (tower)** | CD-V4 (245–300, 170–195); CD-R0 PTZ (320–400, 80–110) | Real text now, but thin grey on cream and borderless, so it reads as a faded patch (V-049). |
| S-C14 (hose-reel cabinets) | CD-R2 PTZ (13–48, 163–189) | Red plate on a red cabinet. Low contrast but plausible. Not a defect. |
| S-C26 (post sign on the verge) | CD-V1 (225–313, 443–780) | **Good.** Grounded in the sand, with a cast shadow. |
| S-C06, S-C15, S-C17, S-C18 | — | Not resolvable in any view. |
| S-P11 (EV charging plate) | PO-R2 PTZ (556–719, 120–194) | **Good.** Legible bilingual plate, though it sits proud of the charger's top bezel. |
| S-P04 (street-name blades) | PO-V2 (1764–1887, 231–305); PO-R0 PTZ (978–1050, 96–153); PO-R1 PTZ (817–868, 114–163) | **Good.** Blue blades clamped to the signal poles, legible. |
| S-P19 (crossing sign) | PO-V4 (1588–1678, 183–267); PO-R0 PTZ | **Good.** |
| S-P12 (pavilion band) | PO-V7 (267–417, 807–977) | **Plausible.** A teal band along the curved roof edge, legible from V7. No close view exists to rule out a gap or overhang. |
| S-P15 (barrier boards) | — | Not resolvable. |

### 13.4 New defects

| ID | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| **V-049** | **major** | `ADNOC-V1-entry`, `ADNOC-V2-process`, `ADNOC-V7-elevated`, `ADNOC-R0-dock_atlas`, `ADNOC-R2-pump_atlas`; `CD-V4-parking`, `CD-R0-dock_ptz` | S-A11: V2 (1017–1201, 444–486), V1 (984–1074, 423–456), V7 (779–880, 352–386). S-C07: CD-V4 (245–300, 170–195). | **The large identification-sign template (white or cream field, thin light-grey text) is illegible at route distances.**<br>The ADNOC gantry sign is a **legibility regression**: the old green sign read "Transfer gallery" in V1, V2, V7 and both atlases. The new one reads as a blank white board. V2 text contrast: p5 182 against p95 242 (old sign 81 / 232).<br>The kept "B" box duplicates the "B" in the new text.<br>The tower sign has the same faint style. | **Template:** dark text (≤ 40 sRGB) at a bold weight, cap height ≥ 1/5 of the board, with a coloured header band or border. Or keep the site's green style for the gallery signs.<br>**Gantry:** hide the old "B" box (or drop the B from the text), and restyle both gantries the same way.<br>**Retest:** V1, V2, V7, CD-V4, CD-R0. |
| **V-050** | **major** (Civil Defence) | `CD-V2-bays`, `CD-V1-approach` | CD-V2 (331–394, 373–408), (683–758, 349–387), (1132–1227, 318–360), (1728–1852, 276–325) | **The S-C03 bay headers ("APPLIANCE BAY 1–4") are placed behind the louvre band over the bay openings.** The slats cross each sign face, so the sign looks like a glitch and the text is broken up. The plan places them on the "charcoal lintel" at z 18.81, but the louvres are in front of that plane in the render. | Move the headers in front of the louvre front plane (about 2 cm proud), or onto a solid fascia above or below the louvres. Or cut the louvre band behind a backing plate. Re-capture CD-V2. |
| **V-051** | minor | `ADNOC-V5-maintenance` | (783–875, 358–441) | S-A12's lettering has a visible lighter rectangular backing on the glazing (panel p75 62 against glazing 55). It reads as a sticker card rather than cut vinyl. | Use an alpha-cut letter mask (transparent between letters), or a deliberate frosted band across the full pane width. |
| **V-052** | minor | `ADNOC-V3b-valve`, `ADNOC-R1-valve_ptz`, `ADNOC-R0-dock_atlas` | V3b (1425–1463, 251–348); R1 PTZ (715–772, 299–367) | The S-A04 rack plates (1.2 × 0.4 m) overhang a 0.25 m flange by about 0.47 m each side, with no visible frame, so they read as loose flags. They also use the faint template (V-049). | Shrink them to about 0.6 × 0.3 m, or add a visible channel frame and clamp. Use the V-049 template fix. |
| **V-053** | minor | `ADNOC-V7-elevated`, `ADNOC-V3-pump` | V7 verges (1000–1900, 650–1000); V3 verge (0–450, 600–1080) | Over-correction of V-047: with the macro variation removed (V1 block σ 1.0), the sand verges read as a uniform tan carpet from height and in mid-range. | Add back a low-amplitude macro tint at a 20–50 m scale (block σ about 4–6 at V1), keeping the new fine grain. |

### 13.5 Per-site verdict

| Site | vs original (`baseline2`) | vs `all-step7` | Note |
|---|---|---|---|
| **ADNOC** | **Better** visually. The interaction is pending the browser retest of V-008. | **Better:** sand, contrast, legible tags, mast detected. **One sign worse** (V-049, gantry). | See below. |
| **Civil Defence** | **Better** | **Mixed:** better light, the floor stencils and post sign are good, but the bay headers are new artefacts (V-050). | V-050, V-045 |
| **Police** | **Better** | **Better:** street, crossing and EV signs are all good. | No new issues. |

**What still blocks ADNOC approval (strict):**
1. **V-008 browser confirmation.** Re-run `browser_shots.py`; the wall at 0:21 and the headset at 0:30 must show "Environmental mast". The robot-side evidence now passes.
2. **V-049.** The gantry sign over the main road (V1, V2, V7) is now illegible where the original was legible. A visible regression on the showcase route.
3. **V-010.** The user's decision on the worker model (can be asked in parallel).

**Should be fixed before showing, not blocking on their own:**
- V-002: the V4 foundations are still about 40 % darker than the baseline.
- V-052: the rack plates.
- V-053: the uniform sand.

### 13.6 Top 8 fixes

1. **V-049:** the large-sign template: dark bold text, a band or border. Restyle the gantry and hide its old "B" box. One template fix repairs S-A11, S-A04, S-C07 and S-C03.
2. **V-008:** re-capture the browser (wall and headset) to confirm the mast label.
3. **V-050:** move the four bay headers in front of the louvres, or onto solid fascia.
4. **V-002:** find which slot the V4 E-08 and drum pier faces use (the formed-concrete lift did not reach them), and get the shaded faces to ≥ 85 sRGB.
5. **V-052 and V-051:** smaller, framed rack plates; alpha-cut glazing letters.
6. **V-045:** texture and grime on the TOWER-T2 walls (Laplacian 0.49 against the baseline's 5.9).
7. **V-053:** a subtle macro tint on the sand.
8. **V-018 residue:** real SCBA-R2 header plates; plus the V-006 and V-007 residue on P-14.

### 13.7 Not assessed

- Browser and stream (no step 8 or step 9 browser captures): V-008 labels, V-020.
- Signs not in any view: S-A07, S-A10, S-A13, S-A21, S-A25, S-C06, S-C15, S-C17, S-C18.
- Arabic wording and shaping. At this resolution I cannot tell whether the S-C03 Arabic line is correctly shaped; give it to the fluent reviewer first.
- Motion and LOD pops; Quest 3.

**Scratch images (session scratchpad, not durable):** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review5/`
- `ad_signs1-5.png`, `cd_signs1-3.png`, `po_signs1.png`, `misc_signs.png`, `floors.png`: sign crops, step8 against step9.
- `sand.png`, `sand2.png`, `full_ad.png`: step7 against step9.
- Scripts: `signdiff.py`, `signdiff_atlas.py` (sign location masks), `rsheet.py`, `shcore.py`, `light.py`.

---

## 14. Re-review of `all-step10` (commit `3773980`), 2026-11-28

**Verdict: ADNOC is ready to show to the user for benchmark approval, on two conditions (§14.5).** No blocker and no open major build defect remains on ADNOC.
- **Fixed this round:** the sign legibility problems (V-049, V-050, V-051, V-052).
- **Mast label confirmed** in the browser (V-008).
- **V-002 closes** as physically correct shade.
- **What remains on ADNOC:** the user's decision on the worker model (V-010), and minor items.

**Counts after this pass:**

| Status | Count | Defects |
|---|---|---|
| Fixed or closed this round | 6 | V-002 (closed as correct shade), V-008 (browser confirmed), V-049, V-050, V-051, V-052 |
| Major, open | 2 | V-010 (user decision), V-045 (Civil Defence tower walls) |
| Minor, open | 15 | V-006, V-007, V-009, V-011, V-012, V-013, V-015, V-016, V-017, V-018, V-020, V-053, **V-054**, **V-055** (new), and V-045's sign size residue folded into V-045 |
| Blockers | 0 | |

### 14.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate | `Captures/all-step10/unity/*`. `BUILD_INFO`: commit `3773980`, dirty 0. No browser capture. |
| Browser (V-008) | `Captures/all-step9/browser/*`, captured 18:34–18:36 local time. That is after the step 9 build (18:19 local) and before step 10 (18:57 local), so it shows step 9. |
| Isolation | The step9 → step10 difference is confined to the signs: mean \|Δ\| on V views is 0.04–0.83. The lighting, sand and geometry results of §13 therefore carry over unchanged. |
| Navigation | For all three sites, `nav.json` is identical to `baseline2` apart from `paths`. |
| Vision | Identical to step9 within ±0.01, including `ADNOC-R0-dock-sel`: MET-M01 0.95, VALVE-V107 0.71, PERSON-1 0.66, RACK-P203 0.58. |
| Method | • step9-against-step10 sign crops at 1–3×.<br>• Sign-text Weber contrast, (p95 − p5)/p95.<br>• For V-002, linear-luminance ratios of each surface against the sunlit slab p90 in the same frame (§14.3). |

### 14.2 Status per item

| ID | Was | Now | Evidence |
|---|---|---|---|
| V-008 mast label | fixed robot-side | **fixed** | `all-step9/browser/adnoc_wall.png` at 0:21: "Environmental mast · 12.1 V **94%**" at (≈ 324–512, 348–364), with the mast and the M-01 cabinet in frame. The baseline showed 85 % at the same time.<br>The headset at 0:31 shows "Environmental mast · 12.1 V **96%**" at (≈ 698–842, 948–958).<br>Step10 vision is unchanged. |
| V-049 sign template | major | **fixed** | **S-A11 gantry:** now ADNOC green with white text, "TRANSFER GALLERY B \| PROCESS AREA 4" plus Arabic. Weber contrast 0.25 → **0.60**, measured at V2 (1020–1130, 455–478). Legible at V2 (1017–1201, 444–486) and V7 (779–880, 352–385). The S-A22 "TANK FARM" plate is green too.<br>**S-C07 tower:** dark text with a red band, readable at 2–3× (CD-V4 (240–310, 165–205); CD-R0 PTZ (320–420, 70–120)). It is still small at these distances (see V-045).<br>**Light-panel signs** (S-C03, S-P03) have near-black text: Weber 0.75 and 0.80. |
| V-050 bay headers | major | **fixed** | All four S-C03 headers now sit on the fascia, over the old bay-number tiles and clear of the slats: CD-V2 (≈ 300–360, 365–395), (≈ 650–710, 330–350), (≈ 1110–1246, 258–307), (1710–1895, 194–264); also CD-V5 and CD-V7. Legible "APPLIANCE BAY 1–4" with numerals. The canopy rafters crop the top of bay 2, which is correct occlusion. |
| V-051 glazing rectangle | minor | **fixed** | V5 (790–870, 365–435): panel p75 **53** against glazing 55 (step9: 62). The backing rectangle is gone. But see the new V-054. |
| V-052 rack plates | minor | **fixed** | 0.8 m green plates. Legible in R1 PTZ (715–772, 299–359). Overhang beyond the flange is now about 0.28 m. V3b (1425–1463, 251–348) still shows the plate edge-on beside the column, which is acceptable at that angle. |
| V-002 foundations | minor | **closed: physically correct shade** | See §14.3. |
| V-045 TOWER-T2 | major (Civil Defence) | **improved, still major** | The sign is now real and dark-on-light (above). The walls are unchanged from §13 (Laplacian 0.49 on the wall patch). |
| V-018 tags and plates | minor | improved (§13), still open | The SCBA-R2 header plates are still placeholders: CD-V3 (≈ 520–1330, 240–290); no change since step9. |
| V-053 uniform sand | minor | unchanged | Not addressed this round. |
| V-020 sky banding | minor | **unchanged** | `all-step9/browser/adnoc_decoded_atlas.png` (1800–2880, 0–300): 96 distinct levels, the same contour bands as step7. |
| V-004, V-021, V-047, V-048, and all earlier fixes | fixed | still fixed | No change between step 9 and step 10 outside the signs. |
| V-006, V-007, V-009, V-011 to V-017 | minor | unchanged | As in §13. |
| V-010 worker | major | unchanged | Waiting for the user's decision. |

### 14.3 V-002: can it close? Yes

The coordinator is right: my V4 box was not like-for-like with the baseline.
- It mixed the E-08 pier block with the galvanised column's near-black base band and the shade under the exchanger.
- The baseline was not a valid reference either. In `baseline2` the pier face was as bright as the slab below it (both 0.28 of sunlit). The baseline's slab shadows are also flat (shadow p5 is 0.25 of sunlit, against 0.18 now). So the baseline had little or no occlusion under the shell.
- The V3b "plinth" in the baseline was a different object (the orange box).

**Linear luminance, divided by the sunlit slab p90 of the same frame (`all-step10`):**

| Surface | Region | Ratio | Reading |
|---|---|---|---|
| Sunlit slab | V4 (0–1920, 700–1080) p90 | 1.00 | reference |
| Shaded slab, frame | V4 slab p5 | 0.18 | open-sky shade |
| Shaded slab directly below the E-08 pier, under the shell | (1250–1540, 600–640) | 0.17 | |
| E-08 pier face under the shell | (1410–1540, 475–555) | **0.11** | 0.65× the slab below it |
| E-08 pier, left face | (1180–1250, 480–560) | 0.15 | |
| Original drum piers | (215–330, 375–445) and (350–440, 375–445) | 0.18 / 0.15 | equal to open-sky slab shade |
| Smaller E-08 piers, sunlit side | (590–750, 480–560) | 0.36 | |
| V3b plinth front face | (950–1125, 695–785) | 0.17 of the V3b sunlit p95 | the skid shade beside it is 0.05 |

**Why this is correct shade:**
- A vertical face under the exchanger shell loses most of its sky to the shell above it. Its light is bounce from the shaded slab and from the sunlit slab beyond. Sitting at about 0.65 of the shaded slab below it (0.11 against 0.17) is therefore what this geometry should produce.
- The other vertical shade faces (0.15–0.18) match open-sky slab shade.
- The colour is neutral: (62, 62, 61).

**No surface is still wrong in lighting terms. Two material notes, not ledgered:**
- The column's near-black band at grade reads as a wrap or coating, which is plausible.
- The new formed-concrete scan has a coarse speckle that reads slightly like exposed-aggregate or granite at 100 % (V3b plinth, E-08 piers). That is acceptable.

### 14.4 New defects and sign checks

| ID | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| **V-054** | minor | `ADNOC-V5-maintenance` | (783–875, 358–441) | S-A12 "Control Room" is now dark-grey lettering on dark glazing. Weber contrast **0.35** (p5 37 against p95 57). It is hard to read at V5's distance, and darker than step9's 0.43. | Use white or frosted (light) letters, for example sRGB ≈ 200 at 70–80 % opacity, as on real control-room glazing. |
| **V-055** | minor | `ADNOC-V2-process`, `ADNOC-V1-entry`, `ADNOC-V7-elevated` | V2 (≈ 1180–1205, 455–478) | The old gantry "B" box is kept beside the new green panel, whose text already reads "TRANSFER GALLERY B", so the B is duplicated. The planner flagged this. | Hide the box (renderer off, keeping name and collider), or cover it with a green blank. |

**Other sign checks, all good:**
- **S-A01:** the ADNOC monument face, "PROCESS AREA 4 \| SOUTH ACCESS" with Arabic. It fits the printed board exactly (V1 (522–788, 418–495)) and is large and sharp in the dock-sel PTZ (0–508, 0–301).
- **S-P03:** "AL WAHA STREET \| CIVIC CENTRE" at PO-V1 (1163–1252, 486–523) and PO-R0 PTZ (740–900, 240–310). Consistent with the S-P04 blades: Al Waha names the east–west street the board stands on.
- No floating, z-fighting or mis-scaled sign was found.

**Not assessable from stills:** the −0.5 mip bias may add shimmer on sign text in motion and through the stream. Check during the browser run.

### 14.5 Per-site verdict and ADNOC readiness

| Site | vs original (`baseline2`) | vs `all-step9` |
|---|---|---|
| **ADNOC** | **Better.** Visuals, regional read, hero equipment, legible bilingual signage; the interaction is at parity or better (mast label 94 % against 85 %). | **Better:** gantry, rack plates, monument and glazing. |
| **Civil Defence** | **Better** | **Better:** bay headers fixed, tower sign real. V-045 (flat tower walls) remains major. |
| **Police** | **Better** | **Better:** monument and street-name boards consistent and legible. |

**ADNOC ready for the user's benchmark approval: YES, with two conditions:**
1. **Before showing,** capture one `all-step10` browser set (wall, headset, decoded atlas) with `browser_shots.py`. It must confirm, through the stream, the mast label (step 10 vision is unchanged) and the sign legibility and stability after the mip bias. No browser evidence exists yet for the step 10 signs.
2. **Present V-010 (the worker model source) as an explicit decision** for the user. It is the one remaining major item on ADNOC, and it is a user decision, not a build defect.

**Known minor items to disclose (none blocking):**
- V-053: sand uniform from V7.
- V-012: plain sky.
- V-020: sky banding in the stream.
- V-011: slightly cool V5.
- V-009: hard road-to-sand edge.
- V-054 and V-055: the glazing lettering and the "B" box.
- V-006, V-007 and V-015 to V-017: pump piping, post, seam, box and legs.
- Real-name graphics: the user's decision.

### 14.6 Top 6 fixes

1. **Step10 browser capture** to confirm the stream (condition 1 above).
2. **V-054:** light or frosted glazing letters.
3. **V-055:** hide the old gantry "B" box.
4. **V-045 (Civil Defence):** a texture scale and grime layer on the TOWER-T2 render; walls with σ ≥ 10 on the wall patch.
5. **V-053:** a low-amplitude macro tint on the sand (block σ about 4–6 at V1).
6. **V-018 residue:** real SCBA-R2 header plates.

**Scratch images (session scratchpad, not durable):** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review6/`
- `v008_s9.png`: baseline and step9 wall and headset labels.
- `ad1.png`, `ad2.png`, `cd1.png`, `cd2.png`, `po1.png`, `v051.png`, `rest.png`: step9 against step10 signs.
- `v4_boxes.png`, `v3b_pl.png`: the V-002 analysis.
- `sky9.png`: the decoded sky.
- Scripts: `signdiff.py`, `rsheet.py`.

---

## 15. Re-review of `all-step11` (commit `588e333`), 2026-11-28

**Verdict: a clear step up on all three sites, with one new major defect in the shared person asset.**
- **V-010 closes.** The six toy-proportioned originals are gone. The new CC0 people are correctly scaled, lit like their surroundings, and natural at stream resolution. No face is uncanny at the PTZ distances.
- **The new vehicles read well.**
  - Civil Defence: two 7 m pumpers and R-01, an aerial appliance with "R-01" on the door.
  - Police: blue VEHICLE-A01, white and silver sedans, P-12 with "P-12" and "TRAFFIC PATROL 12" plus Arabic, and VAN-C1 with "MOBILE INCIDENT OFFICE" plus Arabic.
  - All the frozen facts hold.
- **Fixed this round:** V-054, V-055 and V-018. V-045 improves enough to drop to minor (a judgement call; see §15.2).
- **New major, V-056:** the procedural hi-vis vest has open armholes. A dark hollow shows where the shoulder should be. The worst case is the Police browser-test pose (VAN-C1 selected): the traffic officer fills the right of the inspection camera, and the hole is plain on the wall through the stream.
- **Five new minors:**
  - V-057: jagged reflective tape.
  - V-058: the officers' A-pose.
  - V-059: people's shadows detached from their feet.
  - V-060: Civil Defence lettering.
  - V-061: mottled vehicle paint.

**Counts after this pass:**

| Status | Count | Defects |
|---|---|---|
| Fixed or closed this round | 4 | V-010 (closed: replaced on all sites; residue logged as V-056 to V-059), V-018, V-054, V-055 |
| Downgraded | 1 | V-045, major → minor (still open) |
| Major, open | 1 | **V-056 (new)** |
| Minor, open | 17 | V-006, V-007, V-009, V-011, V-012, V-013, V-015, V-016, V-017, V-020, V-045, V-053, **V-057**, **V-058**, **V-059**, **V-060**, **V-061** (new) |
| Blockers | 0 | |

### 15.1 Inputs and checks

| Item | Result |
|---|---|
| Candidate (Unity) | `Captures/all-step11/unity/*`.<br>`BUILD_INFO`: commit `588e333`, dirty 0, built 16:40:32Z (20:40 local).<br>`manifest.json`: run 16:40:33Z to 16:41:42Z. |
| Candidate (browser) | `Captures/all-step11/browser/*`, written 20:45:31 to 20:46:49 local. That is after the step 11 build, so the captures show step 11. |
| Previous | `Captures/all-step10/unity/*`.<br>`Captures/all-step10/browser/*` (19:04 to 19:05 local, after the step 10 build at 18:57). |
| Original | `Captures/baseline2/unity/*`, `Captures/baseline/browser/*` |
| Navigation | For all three sites, `nav.json` is identical to `baseline2` apart from `paths`: hash, dock, stops, triangles, vertices and area. |
| Isolation | **Step 10 → step 11 difference** (\|Δ\| > 24, opened and dilated):<br>• Fixed views: mean \|Δ\| 0.05 (ADNOC-V4, unchanged) to 9.0 (CD-V3). Every large region is a person, a vehicle, the vehicle's shadow, the tower weathering, the glazing letters or the gantry box.<br>• Elsewhere: small bake differences. The ADNOC P-14 canopy underside is 15 levels darker (V3 (100–800, 90–180): 108.6 → 93.0). This is plausible occlusion, not a defect.<br>• PTZ frames: up to 47.9 on CD-R1, where the new appliance fills the frame. |
| PTZ exposure | **Not exposure-matched** with step 10 for Police: PO-R1 PTZ gain 1.042 → 0.955; PO-R0-dock-sel 1.082 → 1.037; PO-R0 0.993 → 0.988.<br>Brightness comparisons on those PTZ frames are therefore not like for like. Hue-based checks are unaffected. |
| Vision | **Changes from step 10:**<br>• PO-R1: BARRIER-ZONE-02 0.96 → absent; VEHICLE-1 0.73 → 0.63.<br>• PO-R0: VEHICLE-A01 0.96 → 0.91; VEHICLE-1 0.71 → 0.59.<br>• ADNOC-R1: PERSON-1 0.50 → absent.<br>• CD-R1: RESCUE-UNIT-01 0.76 → 0.80, and HOSE-H4 0.62 is new.<br>• CD-R0-dock-sel: PERSON-2 0.87 → 0.84.<br>**Unchanged:** `ADNOC-R0-dock-sel` (MET-M01 0.95, VALVE-V107 0.71, PERSON-1 0.66, RACK-P203 0.58). All other lists are within ±0.01.<br>See §15.4. |
| Method | • Step10-against-step11 sheets and crops at 1–8× (nearest-neighbour for pixel-level checks).<br>• An HSV hi-vis detector: hue 55–80°, S > 110, V > 90.<br>• Glyph and background means; Weber contrast (p95 − p5)/p95.<br>• For the sand, 32-px block σ and a sand-masked low-pass (Gaussian 20 px) σ.<br>• For the tower wall, σ and mean \|Laplacian\| (same patch as §11–§14).<br>• Feet-contact row profiles.<br>• PSNR of the decoded atlas against the Unity atlas. |

### 15.2 Status per item

| ID | Was (§14) | Now | Evidence (`all-step11` unless stated) |
|---|---|---|---|
| V-010 worker model | major (user decision) | **closed (replaced)** | **All six originals are replaced:**<br>• ADNOC ×2: V1 (≈ 707–760, 510–640), V3b (≈ 290–440, 410–720), dock-sel PTZ (≈ 365–506, 373–600), R1 surround.<br>• Civil Defence ×2: CD-V4 (≈ 110–170, 400–470), CD-V5 (≈ 1370–1440, 430–560), CD-R1 PTZ (0–180, 300–720), CD-V7.<br>• Police ×2: PO-V4 (≈ 905–975, 305–495), PO-V5 (≈ 740–880, 470–890), PO-V3, dock-sel PTZ (≈ 860–1060, 270–720).<br>Proportions, PPE and shading now match the hero equipment. The browser labels still attach: ADNOC "Process technician 68 %" (69 % in step 10); CD "Rescue specialist 85 %" (88 %); Police "Traffic officer 83 %" (83 %).<br>**Residual issues are new IDs:** V-056 to V-059. |
| V-054 glazing letters | minor | **fixed** | V5 (790–870, 365–435): p5 47, p50 53, **p95 107**. Weber contrast **0.56** (step 10: 0.35, dark letters). "CONTROL ROOM" and the Arabic are now light letters on dark glazing, with no backing rectangle. |
| V-055 gantry "B" box | minor | **fixed** | V2 (1128–1150, 456–474): mean (189, 191, 188), the cream box, in step 10 → (110, 140, 136), background, in step 11.<br>The box is gone in V1 (≈ 1065–1090, 428–445), V2 and V7. The green panel extent is unchanged (V2 x 1021–1193, y 451–477). |
| V-018 tags and plates | minor | **fixed** | **SCBA-R2 header plates,** CD-V3 (≈ 515–1260, 255–325): the placeholder bars are now seven plates numbered 1–7 on red squares.<br>Numeral contrast on plates 5–7, at (1006–1025, 295–304), (1105–1124, 299–314) and (1201–1219, 304–317): Weber ≈ 0.33. Readable at 1.6×; plate 4 is at (881–949, 283–310).<br>The D-01 dock tag was already accepted in §13. |
| V-045 TOWER-T2 | major (Civil Defence) | **improved → minor** | **New weathering:** vertical run-off streaks under the sills, dirt lines at each floor joint, and the soot kept. CD-R0 PTZ (180–420, 0–230) at 2× now reads as a used training tower, not a CG box.<br>**The plain wall is still smooth:** wall patch CD-V4 (62–95, 150–240) σ 0.28 → **2.14**, mean \|Laplacian\| 0.47 → **1.40** (baseline 25.5 / 5.80). The σ ≥ 10 target is **not met**, because the patch sits between streak bands.<br>**New residue:** diagonal X- and V-shaped stains repeat at the same place on each floor. See CD-V4 left face (≈ 70–190, 110–330), three instances, and CD-R0-dock-sel PTZ (290–340, 120–200). Run-off is vertical, so these read as a stamp.<br>**The downgrade is my judgement** that the "flat CG box" read is gone at robot range. **Ask for a human look** at CD-R0 and CD-V4. |
| V-053 uniform sand | minor | **slightly improved, still open** | **V1 (200–900, 780–1080):** 32-px block σ **0.96** (step 10: 0.96). The target was 4–6, so it is unchanged at V1. The mean is 8 levels darker (165 → 157).<br>**Sand-masked low-pass σ** (step 10 → step 11):<br>• V7 right verge (1350–1920, 700–1080): 0.75 → 1.05<br>• V7 far band (0–1920, 250–330): 1.39 → 3.02<br>• V3 verge (0–450, 600–1080): 2.66 → 3.64<br>The tint registers only at long range. From V7 the sand still reads as a uniform tan, now slightly darker. |
| V-020 sky banding | minor (stream) | **unchanged** | `all-step11/browser/adnoc_decoded_atlas.png` (1800–2880, 0–300): 96 distinct grey levels, identical to step 9 and step 10. |
| V-002, V-004, V-008, V-021, V-047 to V-052, and all earlier fixes | fixed or closed | still fixed | No step10→step11 change outside the regions listed in §15.1. ADNOC-V4 mean \|Δ\| is 0.05. The `ADNOC-R0-dock-sel` vision list is identical. |
| V-006, V-007, V-009, V-011, V-012, V-013, V-015 to V-017 | minor | unchanged | As in §13 and §14. |

### 15.3 People and vehicles: the questions asked

| Question | Answer, with evidence |
|---|---|
| **Natural and correctly scaled?** | **Yes.**<br>• In PO-V4 the officer's head clears the blue sedan's roof by about a head.<br>• The CD specialists match the bay doors and the hose trolleys (CD-V4, CD-V5).<br>• The ADNOC technician matches the V-107 skid (V3b) and the mast cabinet (dock-sel PTZ).<br>• Faces: PO dock-sel profile (900–990, 270–360); ADNOC dock-sel (≈ 400–520, 385–470). Both are plausible at 1:1, and nothing is uncanny at stream size.<br>• **Exceptions:** the officers' hands (V-058) and the vest armholes (V-056). |
| **Grounded?** | **Soles sit at ground level; nothing sinks or floats in geometry.**<br>• Vehicles have dark tyre contact and under-body shadow: PO-V2, PO-V3, PO-R1 PTZ, CD-R1 PTZ, CD-V2.<br>• **People in direct sun lack a contact shadow** (V-059). In the ADNOC-R1 surround the sand under the soles equals the sand beside them (155.7 against 155.4). The torso's shadow starts about 40 px below the soles (row minimum 134 at y 875; rows 835–865 are 148–164). Step 10 is the same, so this is not new, but it shows more on a realistic figure. |
| **Correctly oriented?** | **Yes.**<br>• The vehicles follow the original yaws: lane-aligned sedans, nose-out appliances in the bays, P-12 at the kerb, the van alongside the dock.<br>• Wheels are vertical, and no body intersects a kerb or another vehicle in any view. |
| **Lighting consistent?** | **Yes.**<br>• People and vehicles take the baked and probe light of their spot. Examples: the ADNOC technician in V3b sits in the slab shade; the CD-V4 specialist is in bay shade; the PO-V5 officer is in the van's shade.<br>• The new appliances' apron shadow is deeper than the old trucks'. CD-V2 apron (0–600, 760–1080) shadow core p5 0.081 → 0.053 linear. This is correct for a taller body.<br>• Car paint has no clear-coat sheen and is heavily mottled (V-061). |
| **Livery and text (frozen facts)** | **All frozen facts are correct:**<br>• **"R-01"** on the R-01 cab door: CD-R1 PTZ (178–283, 386–430).<br>• **"P-12"** on the rear quarter of P-12: PO-V3 (≈ 1600–1650, 205–225); "TRAFFIC PATROL 12" plus Arabic on the doors.<br>• **VEHICLE-A01 is blue:** PO-R1 PTZ (260–1080, 250–580); PO-V4, next to the "BLUE" station board.<br>• VAN-C1 shows "MOBILE INCIDENT OFFICE" with "مكتب الحوادث المتنقل": PO-R0-dock-sel PTZ (300–860, 230–420).<br>**Weak points (V-060):**<br>• On R-01 the hyphen and the "FI" of "FIRE" are rendered dark: hyphen (86, 76, 81) and "F" (81, 67, 72), against "R" (170, 167, 168) on red (124, 50, 59). At half size it reads "R 01".<br>• The 7 m pumpers' "FIRE RESCUE" is grey on red: CD-V3b (812–884, 280–304), text (80, 68, 67) on (92, 32, 32).<br>• No Civil Defence appliance carries Arabic. The hidden overlay had "الدفاع المدني". |
| **Old overlays** | The Civil Defence rescue overlay graphics are gone; no remnant shows in CD-R1 PTZ, CD-V1, CD-V5 or CD-V7. The step 10 "Incident survey" board seen on the van side in PO-R0-dock-sel is not in the step 11 frame. No part of it pokes through the new van body. |

### 15.4 The coordinator's vision notes, checked against the images

| Note | Image evidence | Finding |
|---|---|---|
| **PO-R1-incident: BARRIER-ZONE-02 is behind the sedans.** Step 10's 0.96 was a stale cached score. | `PO-R1-incident_ptz`. Barrier red (R > 140, G < 100, B < 100) in (860–1280, 200–420): **step9 1140 px, step10 1144 px, step11 1029 px**.<br>**Visible parts:** the left end of the red water-filled block (1017–1068, 304–374), beside the B-02 board post, and the top of the mesh panels above the white sedan's roof (to x 1158). The white sedan (TouringSedan @ 3.8, 17.9) covers the rest, with the blue A01 in front. | **Confirmed as far as stills allow.** The barrier is mostly hidden from this pose, and it was **equally hidden in step 10** (visible area −10 %). The image therefore gives no support for a 0.96 score in step 10, which fits the stale-cache explanation. I cannot verify ray counts from stills. |
| **ADNOC-R1-valve: PERSON-1 was outside the PTZ frame in both builds.** | Hi-vis detector on `ADNOC-R1-valve_ptz`: **0 px in step10 and 0 px in step11**.<br>On the technician in `ADNOC-R0-dock-sel_ptz` it finds 1,095 px (step 10) and at least 2,058 px (step 11), so the detector works.<br>In the R1 surround the technician stands at (≈ 734–800, 600–830), outside the PTZ field.<br>The largest step10→11 change in the R1 PTZ is a shading change on a rack ladder strip (690–725, 157–265). | **Confirmed.** No part of the technician is in either PTZ frame. The step 10 0.50 was a false positive from the bulkier bounds. |

### 15.5 New defects

| ID | Severity | View | Region | Observation | Proposed fix |
|---|---|---|---|---|---|
| **V-056** | **major** | `PO-R0-dock-sel_ptz` (Police browser-test pose), `browser/police_wall.png`, `ADNOC-V3b-valve`, `ADNOC-R1-valve_atlas` | PO dock-sel PTZ shoulder (900–950, 375–420). Police wall ≈ (1160–1220, 415–475). ADNOC-V3b (≈ 340–385, 495–575). R1 surround (≈ 765–800, 600–640). | **The procedural hi-vis vest has open armholes.**<br>• On the traffic officer the armhole shows a **dark hollow** where the shoulder should be: mean (52, 47, 37), p10 L 30, against the vest front's (133, 135, 64). The tan sleeve emerges from the hole's lower rim. It is plain in the inspection camera of the Police test pose, through the stream.<br>• On the ADNOC technician (V3b, side view) the navy sleeve and inner body show through a large oval hole in the vest side, breaking the reflective band.<br>• Front views are clean: ADNOC dock-sel, PO-V5. | **Fix the shared PPE generator:**<br>• Close the armhole: inner faces in vest colour, or a double-sided vest material.<br>• Shrink-wrap the vest around the shoulder so the body's shoulder and sleeve fill the opening.<br>• Or cut the armhole smaller than the arm's cross-section.<br>**Retest:** PO-R0-dock-sel PTZ, `browser_shots.py` Police wall, ADNOC-V3b, ADNOC-R1 atlas. |
| **V-057** | minor | `PO-V3-curb`, `CD-V5-service`, `CD-V4-parking`, `ADNOC-V3b-valve` | PO-V3 officer's back band (≈ 925–962, 172–194). CD-V5 knee (≈ 1395–1407, 513–523) and chest (≈ 1400–1413, 462–468). CD-V4 knees (≈ 128–146, 445–455). | **The reflective tape renders as jagged sawtooth fragments** instead of straight bands, on the vest's lower band and the coverall knee and chest bands. This looks like a position-threshold mask on a skinned or deformed mesh. It is only a few pixels at 1:1, but it reads as torn tape at the PTZ. | Make the tape a UV-straight band or separate strip geometry, generated in the garment's rest space, not from a world-space threshold. |
| **V-058** | minor | `PO-V4-road`, `PO-V5-office`, `PO-R0-dock-sel_ptz`, `browser/police_wall.png` | PO-V4 officer (≈ 905–975, 305–495). PO dock-sel PTZ hand (≈ 940–1010, 520–640). | **Both traffic officers stand in a near-A-pose:** arms held visibly away from the body, fingers fully splayed. This reads as a mannequin. In the Police test pose, the splayed hand is in the middle of the inspection camera. The ADNOC technician (holding a tablet) and the CD specialists (arms down) read naturally. | Relax the pose: arms against the body, fingers curled. Or give one officer a radio or notepad, as the ADNOC technician has. |
| **V-059** | minor (pre-existing, more visible now) | `ADNOC-R1-valve_atlas`; `PO-V4-road` | R1 surround: soles (734–796, 795–829); sand rows 830–870 below them. PO-V4: the crossing stripe below the officer. | **People in direct sun have no contact shadow, and their cast shadow starts about 40 px below the soles** (R1 surround; step 10 the same), so the figure looks slightly pasted on. Likely cause: the LOD2 shadow proxy's thin legs are lost to the shadow-map texel and bias. | For people only:<br>• cast shadows from LOD1 (they are small);<br>• and/or reduce the normal bias on their shadow renderer;<br>• or add a soft contact-blob decal under each person (flush ground decal, as in `RemasterScene.Decals`). |
| **V-060** | minor | `CD-R1-engine_ptz`, `CD-V3b-hose`, `CD-V3-scba` | R-01 door (165–300, 375–475). 7 m pumper door, CD-V3b (812–884, 280–304). | **Civil Defence appliance lettering:**<br>• R-01's hyphen and "FI" are dark grey (L ≈ 80) beside white glyphs (L 150–170), so the ID reads "R 01" when downscaled.<br>• "FIRE RESCUE" on the 7 m pumpers is grey on red: text L ≈ 71 on red L ≈ 45, in shade.<br>• There is no Arabic on any appliance, although the hidden overlay had "الدفاع المدني". The Police vehicles are bilingual. | Make all glyphs one white or reflective tone (≥ 200 sRGB albedo). Add an Arabic "الدفاع المدني" line, as on the Police livery, and send it to the fluent reviewer. |
| **V-061** | minor | `PO-V2-district`, `PO-V3-curb`, `PO-R0-dock-sel_ptz`, `PO-R1-incident_ptz` | White sedan front door, PO-V2 (860–905, 580–610). P-12 rear door, PO-V3 (1550–1644, 234–275). VAN-C1 upper side, PO dock-sel PTZ (≈ 0–240, 80–240). A01 door, PO-R1 PTZ (560–640, 350–400). | **The vehicle paint reads as weathered and matte, almost concrete-like,** on the white and silver bodies, the van and P-12.<br>• White-sedan door: high-pass σ 3.7 and p95 − p5 18, against 1.0 and 5 for step 10's teal sedan in the same box.<br>• P-12 rear door: p5 32 / p95 98, with grey blotches at 4×.<br>• No clear-coat reflection is visible.<br>Police service vehicles would be clean and glossy. | Cut the grime-mask amplitude on body panels by about half (keep it in the sills and arches), and raise smoothness to clear-coat values (≈ 0.8 to 0.9). |

### 15.6 Browser and stream

- **Fidelity:** PSNR of the decoded atlas against the Unity atlas at the same pose (dock-sel) is unchanged:
  - ADNOC: surround 37.6 → 37.9 dB, PTZ 35.5 → 35.7 dB.
  - Civil Defence: surround 37.8 → 37.9 dB, PTZ 35.2 → 35.6 dB.
  - Police: surround 35.3 → 35.5 dB, PTZ 36.1 → 36.0 dB.
- **No new stream artefacts** in the wall, headset or decoded-atlas stills. The new vehicles and people show no visible blocking or ringing at wall size.
- **Through the stream:** the V-056 hollow is fully visible in `police_wall.png`, and the V-061 mottling on the van carries through the stream unchanged.
- **Sky banding (V-020)** is unchanged (96 levels).
- **Not assessable from stills:** shimmer of sign text and livery under motion (the −0.5 mip bias), and LOD pops on the new vehicles (82–88 k triangles at LOD0 for the Police ones). Check them in a live session.

### 15.7 Per-site verdict and P4 gates ("full scene and visual evidence")

| Site | vs original (`baseline2`) | vs `all-step10` | P4 gate |
|---|---|---|---|
| **ADNOC** | **Better** | **Better:** realistic technicians, legible glazing letters, the duplicate "B" gone. | **Pass once V-056 is fixed.**<br>• The scene is complete and the evidence is real (Unity and browser).<br>• V-056 shows on the V3b and R1 views. The browser-test pose shows the technician front-on and clean.<br>• Minors to disclose: V-053, V-057, V-059, plus those in §14.5. |
| **Civil Defence** | **Better** | **Better:** convincing appliances (R-01 correct), real numbered SCBA plates, a weathered tower. | **Pass.**<br>• No open major.<br>• Get a human look at the tower (V-045, now minor) and at the appliance lettering (V-060).<br>• The Arabic signage review is still outstanding. |
| **Police** | **Better** | **Better** for the vehicles: blue A01, P-12 and VAN-C1 liveries. **Worse** in one place: the officer in the test pose (V-056). | **Not yet.**<br>• V-056 is the most visible human artefact on the Police route, in the inspection camera at the browser-test pose.<br>• After the shared vest fix, re-capture `PO-R0-dock-sel` and the Police browser wall.<br>• Minors: V-058, V-061. |

### 15.8 Top 8 fixes

1. **V-056:** close or shrink-wrap the vest armholes in the shared PPE generator. One fix repairs Police and ADNOC. Retest PO-R0-dock-sel, the Police browser wall, ADNOC-V3b and the R1 atlas.
2. **V-058:** a relaxed pose for the traffic officers, with fingers curled, or one holding a radio.
3. **V-057:** reflective tape as straight UV bands or strip geometry.
4. **V-060:** uniform white appliance lettering (fix the R-01 hyphen and "FI"), plus an Arabic "الدفاع المدني" line for the fluent reviewer.
5. **V-061:** halve the grime on vehicle body panels and add clear-coat smoothness.
6. **V-059:** contact shadows for people: LOD1 as the shadow caster, lower bias, or a contact-blob decal.
7. **V-045 residue:** replace the repeated diagonal X and V stains with vertical run-off that varies per bay, and add a fine render grain.
8. **V-053:** a sand macro tint visible at V1 (block σ 4–6; now 0.96).

### 15.9 Not assessed

- Motion: shimmer of signs and livery, LOD transitions on the new vehicles and people, and any animation (all are static).
- Arabic wording and shaping on the vehicle liveries ("الدورية المرورية ١٢", "مكتب الحوادث المتنقل"). This goes to the fluent reviewer with the sign proof sheet.
- Ray counts behind the vision changes (§15.4). Only visibility in the image is checked.
- Quest 3 in person.
- Police PTZ brightness against step 10 (gains not matched; §15.1).

**Scratch images (session scratchpad, not durable):** `/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/review7/`
- **People:**
  - `po_shoulder_nn.png`, `po_officer_ptz.png`, `br_po_officer.png`, `ad_v3b_arm_nn.png`, `arms.png`: V-056 and V-057.
  - `po_face.png`, `po_hand.png`, `po_v4_officer.png`, `po_v5_officer.png`: V-058.
  - `ad_r1_tech.png`, `ad_r1_shdiff.png`, `feet2.png`: V-059.
  - `cd_v4p.png`, `cd_v5p_nn.png`, `cd_r1_p.png`: the Civil Defence specialists.
- **Vehicles:**
  - `cd_r1_small.png`, `cd_r1_text2.png`, `cd_v3b_text.png`, `cd_doors.png`: V-060.
  - `po_v2_sedan.png`, `po_p12.png`, `po_p12_panel.png`, `po_r1_car.png`, `po_r0sel_small.png`, `po_misc.png`, `po_v7.png`: V-061 and the frozen facts.
- **Vision:** `po_r1_bar.png`, `po_r1_bar2.png`, `ad_r1a.png`.
- **Open items:** `cd_tower.png`, `cd_tower2.png`, `tower_left.png` (V-045); `v054.png`; `v055.png`; `scba_hdr.png`, `scba4.png` (V-018); `ad_v7.png` (V-053).
- **Browser:** `br_adnoc_wall.png`, `br_civildefence_wall.png`, `br_police_wall.png`, `br_police_headset.png`, `headsets.png`.
- **Scripts:** `diff.py` (step diff masks), `pair.py`, `rsheet.py`, `tex.py` (σ and Laplacian), `blk.py` (block σ).
