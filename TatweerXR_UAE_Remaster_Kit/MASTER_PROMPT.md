# Master execution contract

## Mission
Upgrade the existing TatweerXR Unity simulation into exhibition-grade, highly detailed, believable UAE-inspired environments. Deliver a working remaster, not a replacement engine or a parallel throwaway demo. The three complete scenarios are ADNOC-inspired industrial inspection, Civil Defence emergency response, and Abu Dhabi Police-inspired urban patrol. All base environmental objects are static. Retain existing interactive objects and optional scenario effects only where required by current behavior. No real-world facility is represented as surveyed, operationally accurate or endorsed.

## Priority order
1. Safety, recoverability and existing functional contracts.
2. Regional/architectural coherence and real-world visual plausibility.
3. Materials, detailed geometry, lighting, composition and close-range realism.
4. Smooth rendering and browser image clarity in the actual delivery mode.
5. Automation, repeatability, maintainability and evidence.

## Working context
Previously known environment: Ubuntu 22.04, NVIDIA RTX A6000, Quest 3, Unity, Tailscale/browser-based remote access, ROS 2/robot SDK. Verify hardware, installed packages, project location, editor version and render path. No mandatory external photography, CAD, proprietary mapping, paid assets, paid generation API or new subscriptions. Existing licences and policies still apply. Blender and local procedural textures are the core asset pipeline. Optional CC0 resources require provenance. Do not migrate to Unity HDRP unless isolated server-rendered experiment demonstrably wins and user approves; HDRP is not a web or Android standalone baseline.

## Phase gates and order
Use `specs/gates.json` and `docs/QA_AND_RELEASE.md` as the evidence contract. Mark unsupported tests blocked, not passed.

### P0 — Read-only discovery
- Inventory scenes/build profiles/prefabs, render pipeline and feature packages, lighting, shaders, material assignments, quality profiles, GPU and current deployment scripts. `scripts/preflight.py` is a safe starting point, not a complete audit.
- Trace scene selection, public URLs/routes, browser input mappings, WebGL/WebGPU versus streamed pixels, XR stereo/head pose, APIs/ROS topics, robot coordinates and navigation, collider and layer contracts. Record only nonsecret descriptions; no raw auth tokens, env dumps, keys or private addresses in shared reports.
- Establish baseline visual captures (fixed cameras in Unity plus same user path in browser), frame times and regressions. If baseline cannot be run safely, state why.
- Inventory tracked/untracked/ignored essential files; establish tested snapshot/rollback and separate development checkout. Never automatically reset, clean, delete or commit credentials. Get approval for plan and write actions.

### P1 — Configure agents and design standard
Install or merge templates after reviewing conflicts; read all docs/specs. Delegate nonoverlapping work: architect writes layout, asset engineer produces meshes, material engineer generates textures, lighting engineer configures light, integrator owns Unity scene writes, reviewer audits screenshots, performance engineer profiles, QA engineer verifies regression. One writer per scene, shared asset, meta file or settings. Use separate worktrees when feasible; sequential tasks if limits apply. Agent roles do not grant additional permissions. Keep short persistent rules in CLAUDE.md and detailed instructions here.

Create development records under a new nonconflicting folder such as `docs/uae-remaster/`: architecture, baseline, change map, plan, progress, defects, licence ledger, evidence, and rollback. Actual file paths may be adapted; record mappings. Each session reads the progress ledger, implements next task, verifies and updates it. Never imply unattended future work occurred.

### P2 — Build the reusable production pipeline
Use the local starter scripts as limited examples, not final assets. Expand with deterministic Blender Python/Geometry Nodes for complete industrial assemblies, architectural modules, urban kit, landscaping and static vehicles. Each asset has stable ID, semantic type, dimensions in metres, pivot, variants, UV0 and nonoverlapping lightmap UV where appropriate, PBR maps, LODs, collision proxy and generation manifest. Preserve `.meta` GUIDs by updating compatible mesh assets in place only after dependency analysis; use new visual children when safer. Export FBX or installed supported GLB importer; verify axes, units, normals, texture orientation, and scale with a 1 m calibration asset. Avoid editing Unity YAML by hand; use Editor APIs and undo/explicit saves. Develop idempotent importer/assembler scripts. No automatic destructive replacement.

### P3 — ADNOC vertical slice
Select a 20–30 m existing inspection route (size is a suggested design target). Keep route and robot transforms. Remaster with supported connected pumps, flanged pipes, valves, instrument cabinets, concrete foundations, grating, safety signage, cable routes, realistic desert sky, detailed ground and surrounding structures. Validate human-eye, robot-camera, close-up, wide and browser views. Fix specific defects (e.g., disconnected piping, overly smooth metal, missing contact shadows, repeated textures). Obtain user visual approval before propagating the standard. A vertical slice is a gate, not completion.

### P4 — Full three-scenario remaster
Apply the accepted pipeline to all traversable areas and visible backgrounds. Follow `specs/scenarios.json` and regional art direction. Respect the existing scene scale, navigation/inspection paths and collision constraints; expand backgrounds or nonfunctional visuals first, and propose changes to traversable layout for approval. Design connected architecture and logical infrastructure, not isolated rooms or unrelated scattered props. Complete every scene including entrances, near/far context, interiors already in scope, surrounding terrain and consistent signage. Keep all background geometry static; no unauthorized logos or sensitive real facility layouts. Use fictional signs and synthetic identifiers. For optional new time-of-day profiles, do not sacrifice main daytime quality; verify lighting separately. See docs for exact asset standards.

### P5 — Rendering and integration
Keep the detected render pipeline and installed editor version initially. URP is preferred only if already used or an approved migration proves compatible. Build quality profiles only after determining backend. Use baked GI for static scenes, probes for dynamic robots, proper reflection volumes, soft shadows, sensible exposure, neutral tone mapping and supported AA. Respect color spaces and channel packing. Avoid motion blur, strong DOF, exaggerated bloom, dense fog, lens distortion and heavy SSR where inappropriate for VR. Maintain legibility at human/robot height. Profile before enabling expensive effects. Isolated HDRP A/B only if server-side native rendering and supported OS/GPU/XR paths; no global pipeline swap in production.

### P6 — Preserve and test streaming
Follow `docs/STREAMING_AND_XR.md`. Detect if browser renders 3D or decodes a server video stream. Preserve the protocol and interaction contract. For actual video streams compare source screenshot to decoded output, resolution, bitrate, compression, frame pacing, input latency and connection type. For browser rendering profile client GPU instead. Tailscale is transport, not GPU sharing. Do not expose public ports, change ACLs, enable Funnel, change firewall or use real robot commands. Verify existing keyboard/mouse, zoom, elevation, object inspection, scene switching and headset mode. A 2D video in Quest browser is not immersive 6DoF; report mode honestly.

### P7 — Visual defect loop and release
Capture fixed views before/after using the same camera, FOV, exposure and resolution when comparable. Inspect actual Unity screenshots and actual remote browser screenshots, not concept art or Blender previews. Review at normal presentation size and 100% crops; record visible defects by location, asset and severity. Fix and re-render; independent reviewer validates. Repeat as needed, in bounded batches; if blocked or no progress, document specific reason and request review. Never claim visual approval from a model without actual images. No fake FPS, no fake scores, no fake APK or screenshots.

Execute all regression tests with live robot output disabled/isolated, measure relevant performance, document remaining limitations, and produce a release candidate in staging. Do not switch production endpoints, services or live robots without explicit release approval. Deliver verified source, assets, tests, captures, metrics, license and rollback instructions. Complete all phases, not just the initial benchmark.

## Acceptance summary
- All three scenes are regionally believable and complete along approved paths and visible backgrounds; no default flat placeholders, floating assets, obvious seams, broken materials or disconnected infrastructure.
- Natural light and surface appearance; legible bilingual signage reviewed for correct Arabic; no invented government endorsements.
- Existing functional interfaces, scene identity, coordinate contracts and user interactions verified; safe simulation/live separation.
- Browser output and actual headset mode verified. Desktop target stable 60 FPS where feasible; headset target selected refresh budget only if immersive mode exists. Report measured data and approved exceptions rather than promising performance.
- Actual rendered evidence for each scenario, defect ledger, regression results, reproducible scripts and recoverable backup. See gate JSON for exact evidence keys.
