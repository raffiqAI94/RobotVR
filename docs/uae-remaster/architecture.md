# Architecture, functional contract and integration design

Sanitised: no tokens, addresses or device names. Line references are to files in this checkout.

## Delivery path (traced, P0)

**Server-rendered video. It is not a WebGL, WebRTC or VNC path.**

1. **Robot node.** A Linux Unity player runs `-batchmode -force-vulkan -liveops`. It loads `Assets/TatweerXR/ShowcaseV8/Scenes/{ADNOC,CivilDefence,Police}_InspectionV8.unity`.
2. **Cameras.** Each frame, `RobotCameras.RenderFrame` renders these by hand with `Camera.Render()`:
   - 3 surround cameras, or 4 in Full 360°;
   - the PTZ camera;
   - the thermal and overwatch (UAV) cameras, on alternate frames.
3. **Grade.** Every picture goes through the Live Ops grade shader. URP post-processing is off on all robot cameras.
4. **Atlas.** The pictures are packed into one 2880×1800 atlas (std preset) and converted to NV12.
5. **Transport.** Raw frames go over loopback TCP to ffmpeg, which encodes H.264 with NVENC at 18 Mbps and 60 fps.
6. **Gateway.** The aiohttp gateway serves the control room on loopback and the Tailscale address.
7. **Browsers.** Clients decode the stream with WebCodecs:
   - the wall display: DOM/CSS page plus a WebGL surround view;
   - the Quest 3 WebXR cockpit: a **mono** surround sphere with local head look and the stick driving the robot.

   The headset is a viewer of server-rendered video. It does not do 6-DoF stereo rendering. Detail density is about 13 px/° in Current view and about 8 px/° in Full 360°.

**Runtime look.** `LiveOps/Runtime/SiteLook.cs` sets the following at runtime and undoes it when the site is left:
- sun elevation, intensity and colour, clamped per site;
- Trilight ambient;
- exponential-squared fog;
- a sky built from the skybox's equirect `_MainTex`;
- shadows at 90 m with 4 cascades;
- SSAO on the PTZ camera only. The player logs that SSAO resources are missing, so in practice it never runs.

**Live robot.** The Live Ops robot is simulated (a NavMesh rover).
- The only real-robot path is the legacy `Scripts/MissionApiClient.cs`, used only by the old `Scenes/` and `Showcase/` scenes, never by V8 or Live Ops.
  - **Gated:** only the teleop motion requests (`/api/teleop/input`), behind `allowLiveRequestButton = false`.
  - **Not gated:** findings, evidence screenshots and the teleop stop request are sent even in simulation mode.
- In this checkout the legacy `baseUrl` points to a discard loopback port and the token is a dummy, so none of these requests can reach anything.

## Functional contract (must hold after the remaster)

| # | Contract | Where |
|---|---|---|
| 1 | Scene names exactly `*_InspectionV8`. The site script is loaded by scene name. | `LiveOpsNode.cs:14,96` |
| 2 | `InspectionMission` with its catalogue JSON, `FieldOperator` with its camera (the template for every robot camera), `AdaptiveDetails`, and `RenderSettings.sun`. | `RobotSite.cs:75-90`, `SiteLook.cs:33` |
| 3 | Exactly one root ending in `" environment"`. The picker scans only MeshFilters under it. | `RobotSite.Assets.cs:47`, `EquipmentPicker.cs:37` |
| 4 | Each catalogue id (7 per site) is one active object with its own MeshFilter and Renderer and a readable mesh. Bounds stay below 4.5 m, 9 m and 30 m (the thresholds that change behaviour). | `RobotSite.cs:233-239`, `RobotSite.Vision.cs:40` |
| 5 | Positions come only from `ShowcaseV8/Missions/*.json` (`landing` / `aim`). | |
| 6 | The rover is found by name nearest the dock. Its mesh bounds set the footprint and camera heights; the nose is along local X (`robotYaw -90`). **It is never modified.** | `RobotSite.cs:151-204` |
| 7 | **The NavMesh is built at runtime from enabled layer-0 render meshes** within the route area ±20 m (the code adds 40 m to the volume's size). Agent radius 0.42, height 1.8, step 0.3, slope 28°. | `RobotSite.cs:206-218` |
| 8 | Name keywords: `Technician` / `Specialist` / `Officer` → person; `PATROL-UNIT` / `RESCUE-UNIT` / `Fire_Engine` → heat signature; `Sedan` / `Fire_Engine` → vehicle; `GaugeReadout` → gauge; CivilDefence `Generator exercise vapour` is hidden by name. | `RobotSite.cs:296-305`, `RobotSite.Vision.cs:46-67` |
| 9 | Layer 31 is reserved for heat. Colliders are used only for vision line of sight and the overwatch camera. | `RobotCameras.cs:18,468` |
| 10 | The overview map is an orthographic render of layer 0 from y = 180. | `RobotSite.cs:242-263` |
| 11 | V8 validator: every material has `_BaseMap`, no missing scripts, and plate and console names are unique. | `ShowcaseV8/Editor/ShowcaseBuilder.cs:50-89` |

**Proof of navigation:** `nav.json` in each capture set holds a `paths` record too (path status and length from the dock to every stop, recorded as-is; pre-existing unreachable stops are not changed by the remaster), and a SHA-256 of the runtime NavMesh triangulation (vertices rounded to 1 mm) plus the dock and every snapped stop. The ADNOC baseline stops match the production mission recordings (`LiveOpsStaging/tests/fixtures/mission_adnoc*.jsonl`) to within 0.7 mm. No production recordings exist for Civil Defence and Police; for those sites the baseline fingerprint itself is the reference.

| Site | Vertices | Triangles | Walkable m² | SHA-256 (baseline) |
|---|---|---|---|---|
| adnoc | 1984 | 876 | 4247.93 | d171b627…baf0e |
| civildefence | 2140 | 944 | 6605.35 | 124e799c…3fa106 |
| police | 2480 | 1076 | 6889.80 | f40e63e3…2a948 |

## Integration design (approved plan §2)

- **Scenery that gets replaced:**
  - The original object stays exactly where it is, with its name and collider. Its renderer is switched off and it gets a `NavProxy` marker.
  - The navigation build keeps `CollectSources(layer 0)` and appends the marked proxy meshes explicitly, so the NavMesh input is unchanged.
- **New visuals** go on the new **Scenery** layer.
  - They are visible to every camera and excluded from the navigation build.
  - They are parented under the `<Site> environment` root.
  - Names avoid the keyword rules above unless a detection is intended.
  - New solid walls and buildings near the route get simple box colliders. See-through detail gets none.
- **Catalogue equipment** keeps its GameObject: name, transform, components, and its MeshCollider on the original mesh.
  - Its MeshFilter gets the detailed readable mesh, and the object moves to Scenery.
  - A child `<id>.nav` keeps the original mesh, with its renderer off and the NavProxy marker.
  - The picker and vision test the original triangles.
- **Code changes, scheduled for P2:**
  - nav source append: `RobotSite.cs:206-218`;
  - map camera mask gets `+Scenery`: `RobotSite.cs:249`;
  - heat signatures skip disabled renderers: `RobotSite.cs:296-305`;
  - the picker uses proxy triangles and skips static-batched meshes: `EquipmentPicker.cs`;
  - AdaptiveDetails skips proxies.
- **Lighting:**
  - Baked Indirect with the CPU progressive lightmapper; direct sun and its shadows stay realtime.
  - The sun is set to SiteLook's exact runtime values.
  - The per-site look moves into `Resources/LiveOps/<scene>_Look` assets.
  - When lightmaps are present, SiteLook skips its ambient and sky overrides.
  - `Sky.shader` gets persistent properties, so reflection probes bake the sky that the stream shows.
  - Fallback, tested as an A/B: Adaptive Probe Volumes.
- **Performance levers** (measure first):
  1. Per-camera shadow cascades for the surround cameras.
  2. Depth and opaque textures off on robot cameras.
  3. Low-poly shadow casters.
  4. LODGroups on Scenery.
  5. Layer cull distances.
  6. GPU Resident Drawer, only together with its frame-order fix.

## QA tooling (this checkout)

| Tool | What it does |
|---|---|
| `RemasterPipeline/unity/build-player.sh <name>` | Staging player in `Staging/<name>/` with `BUILD_INFO` (commit). `player-baseline` is frozen for back-to-back comparisons. |
| `RemasterPipeline/qa/prodwatch.py` | Read-only production watchdog (measured fps). It stops the staging process if production drops below 50 fps or stops answering. Used by capture and bench. |
| `RemasterPipeline/qa/capture.sh <label>` | The staging node in `-liveopsCapture` mode renders the fixed views in `docs/uae-remaster/views.json` through the stream grade at 1920×1080. It also writes the atlas and PTZ source frames at the dock and two stops per site, and `nav.json`. No gateway is needed. |
| `RemasterPipeline/qa/browser_shots.py <dir>` | Wall display and headset preview (`?simxr=vr`) at 1920×1080, plus one decoded atlas frame from the staging stream. |
| `RemasterPipeline/qa/bench.sh <label> [s]` | 120 s autonomous patrol per site with the full stream path. Records per-frame frame/work/CPU time, draw calls and triangles, plus nvidia-smi samples. Aborts if production steps down. |
| `RemasterPipeline/qa/compare.py A B` | PSNR, mean absolute difference and changed-pixel ratio per matching image. |
| `RemasterPipeline/qa/contact_sheet.py` | Contact sheets for review. |
