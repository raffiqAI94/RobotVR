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

| ID | Scene/view | Severity | Screenshot | Observation | Fix | Retest |
|---|---|---|---|---|---|---|
