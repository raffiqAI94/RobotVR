# Change map: dev checkout vs production

Every change made in this checkout against production `/data/Raffiq/TatweerXR` and `/data/Raffiq/TatweerXR_LiveOps`. Scene-level mappings (original renderer → replacement) are added per scene as they are produced: `scene-map-<site>.json`, written by the scene mapper's dry run.

## P0

| File | Change | Ships in release? |
|---|---|---|
| `Assets/TatweerXR/LiveOps/Editor/LiveOpsMenu.cs` | The default build output is `<checkout>/Staging/player`. Paths containing `/TatweerXR_LiveOps/player/` are refused without `-liveopsAllowProduction`. | yes (safety) |
| `Assets/TatweerXR/LiveOps/Runtime/LiveOpsNode.cs` | QA hooks: `QaMode` (set only by `-liveopsCapture` / `-liveopsBench`), `LastWorkMs`, read-only accessors, `LoadSiteForQa`. Normal runs are unchanged. | yes (inert) |
| `Assets/TatweerXR/LiveOps/Runtime/RobotCameras.cs` | `CaptureView`, `SaveAtlas`, `SavePtzTile` (QA only); keeps the template camera reference. | yes (inert) |
| `Assets/TatweerXR/LiveOps/Runtime/RobotSite.Capture.cs` (new) | `NavFingerprint`, `PlaceForCapture`, `PlaceAtDock` (QA only). | yes (inert) |
| `Assets/TatweerXR/LiveOps/Runtime/RemasterCapture.cs` (new) | Capture and benchmark driver; it only starts with the QA flags. | yes (inert) |
| `Assets/TatweerXR/Remaster/Editor/RemasterBuild.cs` (new) | Batch entry points `BuildStaging` and `ResaveScenes`. | yes (editor only) |
| `ProjectSettings/ProjectSettings.asset` | `enableFrameTimingStats: 1` | yes |
| `Assets/TatweerXR/ShowcaseV8/Scenes/*_InspectionV8.unity` | First Editor re-save. Unity added its standard settings blocks; no content change (verified). | yes |
| `Assets/TatweerXR/Resources/TatweerXRConfig.json` | **Dev only, untracked:** `baseUrl` points to a discard loopback port. | **no** (production keeps its own) |
| `LiveOpsStaging/gateway/gateway.py` | `--local-only` option. | optional |
| `LiveOpsStaging/scripts/staging.sh` (new), `LiveOpsStaging/tests/*.py` | Staging ports (8700). | no (staging only) |
| `CLAUDE.md`, `.claude/`, `.cursor/rules/` | Kit templates plus the project section. | no |
