# TatweerXR UAE remaster: read-only audit and implementation plan

## Context

You want the three existing simulation scenes rebuilt as complete, natural, highly detailed fictional UAE environments: an ADNOC-inspired oil and gas campus, a Civil Defence emergency campus, and an Abu Dhabi Police-inspired urban district.
- **Must be preserved:** every current function: robot, navigation, controls, browser control room, Tailscale link, headset.
- **Contract:** `/data/Raffiq/TatweerXR_UAE_Remaster_Kit` (78 files, identical to the zip), with gates P0 to P7 and an evidence ledger.
- **This plan** is the P0 read-only audit plus the implementation plan for your approval. Nothing has been changed so far.

Decisions you have already made:
- **Free CC0 textures and HDRI skies** (Poly Haven / ambientCG) are allowed, each logged in a licence ledger.
- **A portable Blender LTS** goes into the dev folder. The system Blender 3.0.1 stays untouched.

---

## 1. Audit findings (read-only)

### Workstation
- **GPU:** RTX PRO 6000 Blackwell (98 GB), shared with other users. Their language-model and voice servers hold about 88 GB, and the GPU showed 100% load when checked, so **about 8 GB is free**.
- **CPU and memory:** 192 cores, 503 GB RAM.
- **Disk:** `/data` has 7.2 TB free.
- **Tools:**
  - Unity 6000.3.28f1 with Linux and Android modules.
  - Blender 3.0.1, git, git-lfs, ffmpeg, Node.
  - Playwright with Chrome, which is already used by `tests/shot.py`.
  - Pillow with raqm (proper Arabic shaping).
  - Arabic fonts: the Kacst family.
- **Unity Editor:** no Editor currently has the project open.

### Project `/data/Raffiq/TatweerXR`
- **Version control and backups:** **not under Git**. The existing backups in `/data/Raffiq/*Backup*` are partial (a few scenes or scripts) and none of them is a complete restore point.
- **Render pipeline:** URP 17.3 with Forward+ and render graph, Linear colour.
- **Quality levels:** `PC_RPAsset` serves Standalone and the robot node; `Mobile_RPAsset` serves Android.
- **Live scenes:** `Assets/TatweerXR/ShowcaseV8/Scenes/{ADNOC,CivilDefence,Police}_InspectionV8.unity`. They were installed pre-built and have never been saved by the Unity Editor.
  - **Meshes:** 345 mesh assets, all imported (no Unity primitives). Triangle counts are about 586k (ADNOC), 271k (Civil Defence) and 367k (Police).
  - **Materials and textures:** 70 materials (63 URP Lit), 112 textures, 71 MB in total.
  - **Lighting:** all lights are realtime. There are no lightmaps, light or reflection probes, LODGroups or occlusion culling data, and nothing is marked static. All objects sit on layer 0, flat under the `<Site> environment` root. The ground is a 1200 × 1200 m `Landscape` mesh.
- **Older scenes:** `Scenes/`, `Showcase/`, `ShowcaseV7/` and `_Recovery`. They are not used by the live demo.

### Delivery path (as traced)
**Server-rendered video, not WebGL or WebRTC.**
1. The Linux robot node (`TatweerXR_LiveOps/player`, running `-batchmode -force-vulkan`) loads the V8 scenes.
2. Each frame it renders 3–4 surround cameras, a PTZ camera, a thermal camera and an overwatch camera by hand.
3. It grades them with its own shader, packs them into a 2880×1800 NV12 atlas and sends it to ffmpeg.
4. ffmpeg encodes H.264 with NVENC at 18 Mbps and 60 fps.
5. The gateway (port 8600, listening on loopback and the Tailscale address) serves the control room.
6. Browsers decode the stream with WebCodecs.

Consequences:
- **URP post-processing Volumes never reach the stream.** Robot cameras have post-processing off.
- **Lighting is overridden at runtime** by `LiveOps/Runtime/SiteLook.cs`: sun elevation clamped per site, Trilight ambient, exponential-squared fog, a sky built from the skybox's equirect `_MainTex`, 90 m four-cascade shadows, SSAO on the PTZ camera only.
- **GPU headroom is thin.** The node holds 60 fps only while its work stays under 13 ms; measured recoveries were at 11.1–12.2 ms. It has dropped to 40–48 fps and stepped down to 30 fps before.
- **Quest 3 is a viewer, not a renderer.** It shows this video wrapped around the operator: a mono surround view where head movement is local and the stick drives the robot. It is not stereo 6-degrees-of-freedom rendering. Detail density is about 13 px/° in Current view and about 8 px/° in Full 360°. The finest detail reaches people through the PTZ inspection view and the wall display. The headset will be reported this way.

### Live robot safety
- **The Live Ops robot is purely simulated.** No ROS, `cmd_vel` or outbound robot calls exist in the Unity runtime or the gateway.
- **The only real-robot path** is the old `Scripts/MissionApiClient.cs` (HTTP teleop with a token). It is used only by the old `Scenes/` and `Showcase/` scenes, never by V8 or Live Ops, and is gated by `allowLiveRequestButton = false`.
- **No server is listening:** neither the 48 h starter backend nor the ROS 2 bridge is running.

### Functional contract the remaster must keep
From the V8 runtime and the Live Ops code:
1. **Scene names:** exactly `*_InspectionV8`. The site JSON is loaded by scene name.
2. **Required components:** `InspectionMission` (with its catalogue JSON), `FieldOperator` with its camera (the template for every robot camera) and `AdaptiveDetails`. The sun must be `RenderSettings.sun`.
3. **Environment root:** exactly one root ending in `" environment"`. The picker only tests meshes under it.
4. **Catalogue equipment** (7 ids per site, e.g. `PUMP-P14`):
   - exactly one active object with that name;
   - MeshFilter and Renderer on that object itself;
   - a readable mesh;
   - its bounds stay within the size thresholds (4.5 m, 9 m and 30 m).
5. **Positions:** all come from `ShowcaseV8/Missions/*.json` (`landing` and `aim`). Moving equipment means editing those files.
6. **Robot:** found by mesh name nearest the dock (`InspectionRover`, `ROVER-R2`, `ROVER-P2`). Its mesh bounds set its footprint and camera heights: mast 1.36 m, PTZ 1.46 m, surround 1.80 m.
7. **Navigation:** the NavMesh is **built at runtime from every enabled layer-0 render mesh** within route area ±40 m. Every new layer-0 mesh would change where the robot can drive and where it stops. A mesh without Read/Write would leave holes in the player build.
8. **Names the runtime reacts to:**
   - `Technician`, `Specialist` and `Officer` are treated as people;
   - `PATROL-UNIT`, `RESCUE-UNIT` and `Fire_Engine` get heat signatures;
   - `Sedan` and `Fire_Engine` are treated as vehicles;
   - `GaugeReadout` becomes a gauge reading;
   - CivilDefence's `Generator exercise vapour` is switched off by name.
9. **Layers and colliders:** layer 31 is reserved for heat signatures. Colliders are used only for the AI-vision line of sight and the overwatch camera.
10. **Overview map:** an orthographic render of layer 0 from above.
11. **V8 validator rules:** every material has `_BaseMap`, there are no missing scripts, and the plate and console names stay unique.

### Defects found on the way (not visual)
- **Log flood:** the thermal camera's render texture has no depth buffer, so URP warns about 30 times a second. `player.log` has reached 710k lines (170 MB in 6.6 h).
- **PTZ ambient occlusion has never loaded:** the player logs "Couldn't find the required resources for the ScreenSpaceAmbientOcclusion render feature", so the PTZ SSAO never actually runs. Baked AO will replace it.
- **Build paths that endanger production:**
  - `scripts/build-robot-node.sh` stops the live node and always writes the live `player/`.
  - The editor build's default output for a copy of the project placed next to it resolves to the **production** player.
- **Installer mismatch:** after the first Editor save, the V8 installer (`TatweerXR_Showcase_v8/scripts/install_v8.py`) will report "installation differs". From then on the dev checkout is the canonical copy.

---

## 2. Integration design: preserve every contract, free the visuals

**The idea: the robot keeps navigating on exactly today's geometry, and the new visuals sit on top.** Scene YAML is never edited by hand. All changes go through Editor scripts that run a dry-run report first, then apply with Undo and an explicit save. The design was checked against the Live Ops, V8 and URP/AI-Navigation package sources.

- **The rover is never touched.** It has no proxy and keeps its mesh, bounds and nose axis. At Police and Civil Defence the rover is itself a catalogue item.
- **Scenery that gets replaced** (ground, roads, buildings, original props):
  - The original object stays exactly where it is, keeping its name and collider. Its renderer is switched **off**, and it gets a `NavProxy` marker component.
  - The navigation build keeps `CollectSources(layer 0)` and then **appends the marked proxy meshes explicitly**, so the NavMesh input is identical to today.
  - Disabled renderers are already ignored by the picker, by the AI-vision people/vehicle scan, by cameras and by the headset build, so no camera masks change.
- **New visuals** go on one new layer, **Scenery**. It is visible to every camera and excluded from the navigation build.
  - New visuals are parented under the `<Site> environment` root, because a second root ending in " environment" would break the picker.
  - Names avoid the runtime keywords (`Technician`, `Sedan`, `Fire_Engine`, `GaugeReadout`, and so on) unless a detection is intended.
  - Vision line-of-sight keeps the original colliders. New solid walls or buildings near the routes get simple box colliders. See-through detail (railings, fences, foliage) gets none, so it doesn't hide detections.
- **Catalogue equipment** (e.g. PUMP-P14) keeps the same GameObject: name, transform, components, and its MeshCollider on the original mesh.
  - Its MeshFilter gets the detailed readable mesh and moves to Scenery. Bounds stay under the 4.5 m, 9 m and 30 m thresholds.
  - A child copy `PUMP-P14.nav` keeps the original mesh, with its renderer off, no collider and the NavProxy marker.
  - The picker and vision line-of-sight test the **original** triangles and report the visual object, so their main-thread cost stays at today's level.
- **Code changes in the dev checkout** (exact lines known):
  - nav source append: `RobotSite.cs:206-218`;
  - map camera mask gets `+Scenery`: `RobotSite.cs:249`;
  - heat signatures skip disabled renderers: `RobotSite.cs:296-305`;
  - the picker uses proxy triangles and skips static-batched meshes: `EquipmentPicker.cs:37-94`;
  - AdaptiveDetails skips proxies, which matters only for the headset build.
- **Automatic checks, not by eye:**
  - no new visual may intrude into walkable space;
  - visible ground stays within ±3 cm of the proxy ground along the routes;
  - **NavMesh proof:** a hash of `NavMesh.CalculateTriangulation()` plus the dock and checkpoint coordinates must equal the baseline and the recorded mission fixture.

**Lighting:**
- **Baking:** "Baked Indirect" with the CPU progressive lightmapper (192 cores, no GPU memory). Direct sun and its shadows stay realtime, so the moving robot is lit and shadowed correctly.
- **Prerequisites the scenes lack today:**
  - The V8 meshes have no lightmap UVs. New Scenery meshes come with authored UV2. Any original kept visible is lit by light probes instead.
  - Each scene gets a LightingSettings asset.
  - The sun is switched to Mixed at **exactly SiteLook's runtime values** (intensity 2.15 / 2.1 / 1.9; elevation within each site's limits; Police fixed at 40°).
  - `Sky.shader` gets persistent properties, so reflection probes bake the same sky the stream shows.
- **SiteLook change (minimal):** per-site look values move into `Resources/LiveOps/<scene>_Look` assets, shared by the runtime and the bake-prep tool. When a scene has lightmaps, SiteLook skips its ambient and sky overrides and warns if the sun differs from the bake. Scenes without a bake behave exactly as today.
- **Fallback, tested as an A/B:** Adaptive Probe Volumes, which need no UV2 and keep SiteLook's runtime ambient working.
- **Sky:** a CC0 HDRI goes in the equirect `_MainTex`, the path SiteLook already uses.
- **Grade:** stays the Live Ops grade shader with neutral exposure. URP post-processing is not used by the stream.

**Performance (measure first; levers in order of expected effect):**
1. Per-camera shadows in `SiteLook.PrepareCamera`. Today shadow passes outnumber colour passes about 4 to 1, at roughly 20 per frame.
   - Surround cameras: 2 cascades at 60 m.
   - Overwatch: 2 cascades.
   - PTZ: unchanged.
2. Turn off depth and opaque textures on robot cameras, which nothing reads.
3. Detailed meshes cast shadows through a low-poly shadow-only stand-in; small props cast none.
4. LODGroups on Scenery, with per-camera LOD bias.
5. Layer cull distances for small props.
6. GPU Resident Drawer, tried only with its one-frame-lag fix (render after its update step) and the lightmap shader variant kept.

Budget follows the node's own rule: **work p95 ≤ 13 ms at the std preset, 60 fps.** Texture memory is planned against the ~8 GB of free VRAM, at 2K for hero sets and 1K for the rest.

**Asset pipeline:**
- **Blender recipes:** deterministic Python, seeded by stable asset id. They produce bevels, weighted normals, UV0 plus a non-overlapping lightmap UV2, LOD0–2, collider proxies, FBX export, a manifest and a 1 m calibration asset.
- **Industrial kit:**
  - piping: pipes with bend radius, flanges with bolt circles, valves and stems;
  - machinery: pump and motor skids with guards, vessels, exchangers, columns with ladders and platforms;
  - structures and services: grating, handrails, pipe racks, cable trays, cabinets, foundations.
- **Architecture kit:** UAE contemporary façade modules (fins, mullions, recesses, parapets, roof HVAC screens, covered entrances, mashrabiya-style screens) and interiors only where they already exist.
- **Urban kit:**
  - road and kerb: road and junction modules, kerbs and kerb ramps, pavers, drainage grates, manholes, bollards;
  - street furniture: streetlights, shade structures, bus shelters, a generic guard booth and barriers;
  - landscape: date palms, ghaf trees and shrubs.
- **Static vehicles:** generic fire appliance, patrol car, SUV, pickup and van, all with fictional livery.
- **Materials:** scanned CC0 textures where they beat procedural ones, plus local generation for trims, dirt masks and decals. A packer writes the URP channel layout (metallic in R, smoothness in A, occlusion in G) at real-world metre tiling.
- **Signs:** bilingual signs rendered by Pillow with raqm. All names and identifiers are fictional, with no real logos.
- **Unity tools** (new `Assets/TatweerXR/Remaster/Editor/`): importer rules (Read/Write on, colour spaces, normal maps, compression), material builder, prefab/LOD assembler, scene mapper (dry-run report of original → replacement, then apply with Undo and an explicit save), bake runner, validators.

---

## 3. Dev checkout, backup and staging (first write actions, on approval)

1. **Rollback snapshot** at `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`.
   - Contents: tar archives of the project (without Library, Temp and Logs) and of the Live Ops package with the current player, plus `SHA256SUMS`. Owner-only permissions, because the project contains the old API token file.
   - **Restore test:** extract into the scratchpad, `diff -r` against the originals, and record the result in `docs/uae-remaster/rollback.md`.
2. **Dev checkout** at `/data/Raffiq/TatweerXR_Remaster/`.
   - The Unity project root is a full copy including Library (faster first open).
   - Extra top-level folders outside `Assets/`: `TatweerXR_UAE_Remaster_Kit/`, `RemasterPipeline/` (Blender recipes, texture tools, CC0 sources, exports), `docs/uae-remaster/`, `Captures/`, `LiveOpsStaging/` (code copy of the gateway and web), `Tools/` (portable Blender, ignored).
3. **Git with LFS** in the dev checkout. Binaries go in LFS. Library, Temp, Logs, Tools, staging data and `Resources/TatweerXRConfig.json` are ignored (the token is never committed). Make a baseline commit, then one commit per task. No reset, clean, force or history rewrite.
4. **Dev-only safety edits:**
   - `BuildRobotNode` refuses to build without an explicit `-liveopsOutput` path.
   - The dev copy's old-API `baseUrl` points to an unroutable loopback port.
   - Staging scripts run a separate gateway on loopback only: ports 8700 / 9710 / 9711, no TLS, its own data, log, `TMPDIR` and `XDG_CONFIG_HOME`, controlled by pid files. **Nothing new is added on the tailnet.**
5. **Kit scripts:** the kit's own `preflight.py` was blocked by the permission check during this read-only audit, so its inventory was done by hand above. It runs in the dev checkout, together with the kit's unit tests.
6. **Kit templates** go into the dev checkout with the kit's non-overwriting installer. There is no existing `CLAUDE.md` or `.claude/` to merge. Progress, defect, licence, evidence and rollback files go under `docs/uae-remaster/`.

**Production stays untouched until you approve a release:**
- `/data/Raffiq/TatweerXR`, `/data/Raffiq/TatweerXR_LiveOps`, the running gateway (8600) and the robot node.
- Tailscale, the firewall and the network.

**GPU sharing:**
- Baking runs on the CPU.
- The staging node runs only during capture and benchmark windows, and only when `/api/clients` shows no live headset session.
- The live node's frame rate is watched, and staging stops if it steps down.

---

## 4. Phases, deliverables and gates (`specs/gates.json`)

| Phase | Work | Evidence / gate |
|---|---|---|
| **P0 finish** | Steps in §3. Capture and benchmark mode added to the dev robot node:<br>• `-liveopsCapture`: fixed camera ids, 1920×1080, same grade path as the stream, plus atlas source frames.<br>• `-liveopsBench`: 120 s patrol; CPU/GPU frame time p50/p95/p99, work ms, draw calls, triangles, VRAM, with other users' GPU load recorded.<br>First Editor re-save of the V8 scenes as **its own commit**. Fileids are kept and the missing settings blocks are added with player defaults. Then a player build, with NavMesh hash and checkpoints compared to the baseline. **Baseline:** 6 kit views × 3 scenes, robot cameras, and browser captures (wall display and headset preview) from the staging gateway. NavMesh hash and stop-point snaps recorded. | `audit` (independent QA review, then you) |
| **P1** | Kit agents and skills installed in the dev checkout. Zone maps fitting the kit's zones onto each existing layout (routes unchanged). Asset list per zone. Sign list with Arabic wording **for your fluent reviewer**. | Architecture and change-map documents |
| **P2** | Portable Blender LTS; recipe library plus calibration; CC0 intake with ledger; texture packer; Unity importers and tools; NavProxy, Scenery layer and code changes from §2; SiteLook look assets, Sky shader properties and LightingSettings. Also the thermal depth-buffer fix that stops the log flood. Tests: import idempotence, 1 m scale, channel packing, Read/Write on, `_BaseMap` set, no missing scripts or pink materials; **NavMesh identical to baseline**; all catalogue ids pickable; vision detections unchanged at fixed poses. | `asset_pipeline` |
| **P3 ADNOC benchmark** | The first ~30 m of the patrol (dock → metering skid MET-M01 → valve manifold VALVE-V107 → pipe rack RACK-P203 → exchanger HX-E08) plus the incident asset PUMP-P14 as hero. It covers the kit's hero list: flanged elbow, pump and motor skid, valve manifold, grated platform, cabinet, foundation, ground (asphalt, concrete, gravel, sand), desert sky and surroundings. Baked light. Defect loop with an independent visual reviewer on real images, then a performance comparison. | `benchmark`: **before/after Unity and browser captures; your visual approval** |
| **P4** | Full ADNOC (all six zones and the horizon), then Civil Defence, then Police. Backgrounds and non-walkable areas come first. Any change to walkable layout, such as a new interior, comes to you as a proposal. Each scene gets assets, integration, bake, six views, a defect loop and a regression run. | `adnoc`, `civil_defence`, `police` |
| **P5** | Per-preset quality profiles (std, ultra, low) for lighting, shadows and LOD. Performance report against the baseline. | `rendering` |
| **P6** | Staging regression of every control: drive, pick, PTZ, Current/Full 360°, site switch, assistant, AI vision, reports. Source-vs-decoded comparison (PSNR/SSIM, bitrate, delay). Quest test on your headset in person (marked blocked if not done). | `browser`, `headset` |
| **P7** | Full regression, licence ledger, `check_evidence.py`, rollback rehearsal, staging release candidate. **The production switch happens only on your explicit approval:** build into the live player path, keep the snapshot player for rollback. | `regression`, `licences`, `release_candidate` |

Working method:
- **Scene writes:** I am the only writer for scenes, settings and meta files.
- **Subagents:** briefed from the kit's roles (Blender engineer, material specialist, UAE architect, visual reviewer, QA, performance). They work in separate output folders, at most two or three at a time, because earlier sessions hit usage limits.
- **Progress:** each session starts from `docs/uae-remaster/progress.md`.

---

## 5. Verification (per gate, real artefacts only)

- **Unity captures:** from the staging robot node's capture mode (the delivery renderer itself). Same camera id, pose, FOV, exposure and 1920×1080 for baseline and candidate. Full frames plus 100% crops.
- **Browser captures:** `LiveOpsStaging/tests/shot.py` with `LIVEOPS_URL=http://127.0.0.1:8700/`, wall display and `?simxr=vr`, with the robot driven to the same poses.
- **Functional:**
  - Live Ops tests ported to the staging port: `test_assistant`, `test_insights`, `test_report`, plus a full autonomous mission, stop/resume and drive on each site.
  - NavMesh and stop-point equality, picker and vision checks.
  - No errors in `player.log`.
- **Performance:** 120 s per scene, baseline and candidate interleaved to cancel the shared-GPU noise; p50/p95/p99 reported as measured.
- **Evidence ledger:** `docs/uae-remaster/evidence.json` checked with the kit's `check_evidence.py`. Any gate not run stays `not_run` or `blocked`.

## 6. Limits and items that need you

- **Realism ceiling:** "photorealistic" is the target, not a promise. Real-time URP at 60 fps on a shared GPU, delivered through an 18 Mbps stream, sets the ceiling. Close-up realism shows best in the PTZ view and on the wall display. The headset view is a mono panorama at stream resolution.
- **Approval checkpoints:** plan (now), benchmark visuals (after P3), production release (after P7).
- **Arabic signage:** needs review by a fluent person on your side.
- **Real organisation names:** the existing site names in the UI (e.g. "ADNOC Refinery") stay as your product labels. The 3D signage will be fictional, with no real logos, per the kit.
- **Quest native app:** the older standalone app built from V8 is not part of the live demo and will not be rebuilt. Putting the remastered scenes into it would need a separate mobile-optimised pass.
- **Effort:** this is a multi-session build. The benchmark is the first point where you will see real before/after images.
