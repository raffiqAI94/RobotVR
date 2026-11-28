# Defect ledger

Severity:
- **blocker:** broken function or safety, or a missing scene.
- **major:** visibly artificial or incomplete on the showcase route.
- **minor:** a localised issue.

Each visual defect cites a screenshot id (capture label/site/view) and its region.

## Functional / non-visual (found in P0)

| ID | Where | Severity | Observation | Fix | Status |
|---|---|---|---|---|---|
| F-001 | Robot node, thermal camera | minor | The thermal camera's render target has no depth buffer, so URP warns about 30 times a second. Production `player.log` reached 710k lines (170 MB in 6.6 h). | Gave `heatMap` a 16-bit depth buffer. Capture log: 1455 warning lines (baseline) → 0 (`Captures/p2code`). | **fixed** (P2, dev) |
| F-002 | Robot node, PTZ SSAO | minor | The player logs "Couldn't find the required resources for the ScreenSpaceAmbientOcclusion render feature", so PTZ SSAO never runs. | Replace it with baked AO. If the renderer feature is fixed later, measure the depth-normals cost first. | open (P2/P5) |
| F-003 | `scripts/build-robot-node.sh` (production) | major (process) | It stops the live node and always writes the live player. In a copy of the project, the editor build's default path resolved to the production player. | Dev builds refuse production paths (done in this checkout). Production script unchanged. | mitigated |
| F-005 | ADNOC navigation (production, pre-existing) | major (functional, pre-existing) | From the dock, HX-E08 (14.1 m) and TANK-T101 (37.5 m) give `PathPartial`: their stops sit on a raised plot slab that the runtime NavMesh does not join to the route (`Captures/reach-baseline/unity/adnoc/nav.json`). The robot relies on its drive-straight-and-replan fallback there. | Not changed by the remaster: walkable layout is preserved. A ramp or kerb opening would fix it, but that changes walkable space and **needs your approval**. | open (pre-existing) |
| F-006 | Production robot node (incident caused by dev work) | major (process) | 2026-11-28 12:45:45: production fell to 41 fps and stepped itself down to 30 fps (no headset session connected). Cause: the CPU lightmapper bake plus the player build in Unity batch mode loading every core at normal priority. Production recovers by itself (back-off). | All dev batch jobs (Unity, Blender) now run at `nice 19` / `ionice idle`, captures at `nice 10`; production must be back at 60 fps before staging work continues. | mitigated |
| F-004 | Benchmark, GPU timing | minor | FrameTimingManager reports no GPU frame time on Vulkan/Linux. | Use work ms (render plus read-back) and nvidia-smi samples instead. | accepted |

## Visual (baseline → candidate)

Full reviewer findings: `qa/benchmark-visual-review.md` (V-001 … V-042). This table tracks the fixes and their retests.

| ID | Scene/view | Severity | Screenshot | Observation | Fix | Retest |
|---|---|---|---|---|---|---|
| V-003 | ADNOC V3b, V4 (P-203 column and pedestal, E-08 piers); in fact every generated asset | major | `all-step3/unity/adnoc/ADNOC-V4-foundation` (reviewer crops v2_ped, v4_pier100) | Horizontal streaks on vertical faces. **Cause:** `rlib.Builder._finish` chose the box-projection axis from `f.normal`, which is unset on faces made by `bm.faces.new` (bevelled boxes, prisms), so they all fell back to the X axis. Pipe and elbow caps used world X/Y. **Measured** stretched-UV surface on LOD0 before the fix: **13–76 % per asset** (18 assets). | `f.normal_update()` before the axis choice. Caps projected in their own plane (`_planar_uv`). New gate: `rlib.uv_stretch` (σmin/σmax < 0.25 of the surface→UV Jacobian), recorded per mesh in the manifest; `build_all.sh` fails any LOD0 above 1 %. After the fix: **0–0.7 %** (`out/blender_v003`, CD/Police `out/blender`). | fix applied; capture all-step4 |
| V-021 | All sites, every view | major | `all-step3` vs `adnoc-step7` | Sun/shadow contrast flattened by the ambient 1.2 / indirect 1.6 boost. **Measured** with `qa/shadow_ratio.py` (ground band, shadow/sun linear luminance): ADNOC V1 0.50 → 0.63, V4 0.28 → 0.53, V7 0.39 → 0.45; shadow R/B 0.67 at V4 (cool/lavender). | Ambient/indirect → ADNOC and Police 0.85 / 1.2, Civil Defence 0.75 / 1.0. Texel density stays at 3/m (that, not the boost, fixed V-002). | fix applied; capture all-step4 |
| V-008 | ADNOC browser wall at 0:21 | major → **not a defect** | `all-step3/browser/adnoc_wall.png`; `all-step3/unity` R0-dock robot-vision | No mast label in the inspection view. At the dock pose (heading 086°) the mast is 5 m to the robot's left (the assistant says so in the same frame); the 1.9× inspection camera looks ahead at V-107, which it does label (72 %). The dock capture's detection list is empty for the same reason. The mast detects at 0.97 from its own stop (R1). | none | closed |
| V-040 | Police façades | major | `all-step3/browser/police_headset.png` | Façades near-white and slightly cool: the plaster scan's mean albedo is (215, 211, 208) sRGB. | `plaster_render` target warm cream (216, 204, 180); new `plaster_render_sand` (200, 182, 150) for the WarmWhite surfaces (two-tone). | fix applied; capture all-step4 |
| V-042 | Police pavers | minor | reviewer | Pavers too bright next to the kerbs (texture mean 192, 177, 161). | `pavers` target (164, 152, 138). | fix applied |
| V-030 | Civil Defence wet patch | minor | reviewer V3b, V7 | `WetConcrete` re-skinned as plain concrete: the wet apron patch disappeared. | New `concrete_wet` (albedo 104, 101, 96; smoothness 0.74, no gloss map) for `WetConcrete` (Civil Defence and Police). | fix applied |
| V-009 | All sites, ground | major | reviewer V5, R0 PTZ, V1, V3 | Ground too clean: no stains, repairs or sand drifts. | Ground-detail decals (`GroundDecal.shader`, multiply ×2, inherits the ground's lighting): oil drips, repair patches, grime, sand drifts along kerbs; placed by `RemasterScene.Decals` only on flat allowed ground (5-point plane check), merged per 32 m cell. Plans `<site>-step4-ground.json`. | fix applied; capture all-step4 |
| V-014 / V-032 | All sites, trees | minor | reviewer CD-V4, CD-R2 | Saturated green ghaf (texture mean 103, 123, 73) against the desert. | `recolor` step (textures and UVs kept): ghaf → grey-olive (110, 114, 86), palm fronds → (90, 96, 74) / (64, 70, 58). | fix applied |
