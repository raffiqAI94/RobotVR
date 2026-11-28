# Remaster progress

- **Checkout:** `/data/Raffiq/TatweerXR_Remaster`, git branch `remaster` (not pushed anywhere).
- **Baseline:** commit `8595562` (copy of production). Snapshot at `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`; restore-tested, see `rollback.md`.
- **Unity / pipeline:** 6000.3.28f1, URP 17.3 (Forward+, render graph), Linear colour. Robot node on Vulkan, headless.
- **Delivery mode:** server-rendered H.264 atlas (NVENC) to the browser (WebCodecs). The Quest 3 shows a mono surround of that video. See `architecture.md`.
- **Current phase:** P0 gate passed (independent QA; issues fixed). P1 zone design and P2 pipeline in progress: Blender 4.5.17 LTS installed, library and calibration verified, Unity import/material/integration tools written, CC0 materials and benchmark hero assets being produced.
- **Approvals:**
  - plan: **approved by the user on 2026-11-28**, recorded here; the approved plan is `plan.md`;
  - "no regression" performance budget (`baseline.md`): **pending user approval**;
  - benchmark: pending (after P3);
  - release: not requested.

| Task | Owner | Status | Evidence path | Blocker / next action |
|---|---|---|---|---|
| Read-only audit | lead | done | `plan.md` §1, `architecture.md` | — |
| Rollback snapshot + restore test | lead | done | `rollback.md` | — |
| Dev checkout, git + LFS, secrets excluded | lead | done | commit `8595562`, `.gitignore` | — |
| Dev safety edits (build guard, legacy API neutralised, loopback staging) | lead | done | `change-map.md` | — |
| Kit preflight + unit tests + templates | lead | done | `preflight.json`; 6/6 tests OK; `CLAUDE.md`, `.claude/` | — |
| Capture / benchmark mode in the robot node | lead | done | `RemasterCapture.cs`, `RobotSite.Capture.cs` | — |
| Baseline Unity captures (20 views + 9 robot sets), repeatable | lead | done | `Captures/baseline2/unity/` (+ repeat) | — |
| Baseline browser captures | lead | done | `Captures/baseline/browser/` | — |
| Baseline performance (frozen `player-baseline`, production watched) | lead | done | `Captures/baseline2/perf/`, `baseline.md` | Budget proposal pending user approval |
| Editor re-save of V8 scenes, verified neutral | lead | done | commit `a97e1b7`, `Captures/resave/compare_vs_baseline.json` | — |
| Independent QA review of P0 | qa-engineer | done: PASS WITH ISSUES; issues fixed (see `qa/P0-review.md` + commit log) | `qa/P0-review.md` | user look |
| P1 zone maps and asset lists per scene | uae-architect | not_run | | |
| P2 Unity runtime changes (nav proxy, Scenery layer, picker, bake-aware SiteLook, thermal fix) | integrator | done, verified neutral | `Captures/p2code`, commit `07d7306` | — |
| P2 Blender 4.5.17 LTS + rlib + calibration (axes/scale verified in Unity) | integrator | done | `licences.md`, `Staging/logs/calibration.txt` | — |
| P2 Unity tools: import rules, material builder, scene integration + validator (editor nav hash == runtime) | integrator | done | `integration/reports/*-validate-baseline.json` | — |
| P2 CC0 materials + HDRIs | material-specialist | in progress | `RemasterPipeline/out/materials/` | |
| P2/P3 ADNOC benchmark hero assets | blender-engineer | in progress | `RemasterPipeline/out/blender/` | |

## Commands actually run (P0)

- Snapshot: `tar --zstd`, `sha256sum`; restore test with `diff -r` (identical).
- `rsync -a` of the project (with Library), Live Ops code and kit into the checkout; `git init`, `git lfs install --local`.
- `unity-batch.sh …RemasterBuild.BuildStaging` (success); `…RemasterBuild.ResaveScenes` (success).
- `capture.sh probe1..3` (finding poses; not evidence), `capture.sh baseline`, `capture.sh resave`.
- `staging.sh start`, `browser_shots.py Captures/baseline/browser`, `bench.sh baseline 120`.
- Kit: `preflight.py --project .`, `python3 -m unittest discover -s tests` (6 OK), `install_templates.py --apply` (15 created, 0 conflicts).

## Validation, exceptions, untested paths

- **Production:** never stopped or modified.
  - From `baseline2` onward, its **measured** fps is logged during every capture and benchmark: 58–61 fps so far.
  - Before that, only its configured rate was watched. During the first benchmark it never stepped down, but its measured rate was not recorded.
- **Not yet tested:** Quest 3 in person (P6). Source vs decoded comparison at the same frame (P6).
