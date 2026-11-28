# Remaster progress

- **Checkout:** `/data/Raffiq/TatweerXR_Remaster`, git branch `remaster` (not pushed anywhere).
- **Baseline:** commit `8595562` (copy of production). Snapshot at `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`; restore-tested, see `rollback.md`.
- **Unity / pipeline:** 6000.3.28f1, URP 17.3 (Forward+, render graph), Linear colour. Robot node on Vulkan, headless.
- **Delivery mode:** server-rendered H.264 atlas (NVENC) to the browser (WebCodecs). The Quest 3 shows a mono surround of that video. See `architecture.md`.
- **Current phase:** P0 complete, pending independent QA review and your look. **Next:** P1 zone maps and P2 pipeline.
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
| P2 portable Blender, recipes, CC0 intake, Unity tools, nav proxy code | blender / material / integrator | not_run | | |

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
