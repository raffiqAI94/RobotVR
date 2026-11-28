# TatweerXR remaster project rules

- Read `TatweerXR_UAE_Remaster_Kit/MASTER_PROMPT.md`, docs and specs before changing anything. If kit moved, locate it first.
- Preserve Unity version/pipeline, scene identities, GUIDs, transforms, robot interfaces and existing browser/Tailscale deployment. Do not migrate engines. No required paid assets, APIs or proprietary site data.
- Work in an approved, recoverable dev checkout. Read-only audit first; no reset/clean/destructive commands, no bypass permissions, no production deploy or VPN changes without approval. Never expose credentials/private data. Isolate live robot commands during tests.
- All three fictional UAE-inspired environments must be complete; static base visuals, natural architecture, detailed geometry, PBR and realistic lighting. No placeholder primitives as final assets. Use Blender asset generation, verified material mapping, Unity Editor integration.
- One writer per scene/shared asset. Use specialist subagents for scoped work; independent visual and regression review. Preserve existing company rules.
- Capture actual Unity and browser images, compare fixed views, log defects and measured tests. Do not invent quality or performance evidence; compilation is not acceptance. Require approval of benchmark, then finish all three.
- Maintain progress/evidence/rollback documents in dev repo and resume from them. Report blockers. Do not enable live control or switch production without explicit approval.

## This checkout (added 2026-11-28)

- **Start every session with `docs/uae-remaster/progress.md`**, then `docs/uae-remaster/architecture.md` (functional contract, integration design).
- This folder (`/data/Raffiq/TatweerXR_Remaster`, git branch `remaster`) is the dev checkout. **Production is `/data/Raffiq/TatweerXR` + `/data/Raffiq/TatweerXR_LiveOps` (gateway on 8600): never edit, build into, restart or stop it.** Rollback snapshot: `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`.
- Unity batch work only through `RemasterPipeline/unity/unity-batch.sh <Method>` (one Unity process per checkout). Staging player: `RemasterBuild.BuildStaging -liveopsOutput <checkout>/Staging/player/TatweerRobotNode.x86_64`. Never run `LiveOpsStaging/scripts/build-robot-node.sh` or `liveops.sh` (they act on production paths).
- Staging stack: `LiveOpsStaging/scripts/staging.sh start|stop|status` (loopback only, 8700/9710/9711). Evidence: `RemasterPipeline/qa/capture.sh <label>`, `browser_shots.py`, `bench.sh <label>`, `compare.py`. Check production has no headset session first (`curl -s http://127.0.0.1:8600/api/clients | tail`).
- Scene contract (details in architecture.md): scene names `*_InspectionV8`; catalogue ids are unique objects with their own MeshFilter+Renderer under the `<Site> environment` root; NavMesh is built at runtime from enabled layer-0 render meshes (route area ±20 m); layer 31 is heat; the rover is never modified. New visuals go on the Scenery layer; replaced originals keep their name/collider with renderer off + NavProxy marker. Navigation fingerprints in `Captures/baseline/unity/*/nav.json` must stay identical.
- The GPU is shared (other users' services hold ~88 GB). Bake lighting on the CPU. Speech models CPU only. Do not use other users' services (e.g. the LLM server on port 8000).
- Never commit `Assets/TatweerXR/Resources/TatweerXRConfig.json` (token). Never print its values.
