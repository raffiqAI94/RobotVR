# Remaster progress

- **Checkout:** `/data/Raffiq/TatweerXR_Remaster`, git branch `remaster` (not pushed anywhere).
- **Baseline:** commit `8595562` (copy of production). Snapshot at `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`; restore-tested, see `rollback.md`.
- **Unity / pipeline:** 6000.3.28f1, URP 17.3 (Forward+, render graph), Linear colour. Robot node on Vulkan, headless.
- **Delivery mode:** server-rendered H.264 atlas (NVENC) to the browser (WebCodecs). The Quest 3 shows a mono surround of that video. See `architecture.md`.
- **Current phase:** P3 ADNOC benchmark under iteration (independent visual review: 0 blockers, 10 major, 10 minor; fixes being applied), and at your request (2026-11-28) Civil Defence and Police brought onto the same pipeline in parallel (re-skin, desert terrain + HDRI sky, baked light; hero assets in Blender).
- **Approvals:**
  - plan: **approved by the user on 2026-11-28**, recorded here; the approved plan is `plan.md`;
  - "no regression" performance budget (`baseline.md`): **pending user approval**;
  - benchmark: pending (after P3);
  - release: not requested.

| Task | Owner | Status | Evidence path | Blocker / next action |
|---|---|---|---|---|
| P0 audit gate | lead + qa-engineer | **pass** (independent QA) | `evidence.json`, `qa/P0-review.md` | — |
| P1 zone design (3 sites), asset catalogue (213 ids), signage (76, Arabic needs fluent review) | uae-architect | done | `design/` | your decisions: real agency names on existing signs; people/vehicle model source |
| P2 runtime contract code (nav proxies, Scenery layer, picker/LOS on visuals, bake-aware SiteLook, thermal fix) | integrator | done, nav hashes identical on all three sites | commits; `integration/reports/` | — |
| P2 CC0 materials (23) + 3 HDRIs, URP library (31 materials), desert terrain macro | material-specialist + integrator | done | `licences.md`, `Captures/materials/` | — |
| P2 Blender pipeline: Blender 4.5.17 LTS, rlib/parts, 18 ADNOC/kit assets, deterministic rebuild (18/18 identical) | blender-engineer | done | `RemasterPipeline/out/blender_final/` | — |
| P2 Unity integration: rebuild-from-baseline, re-skin, upgrades with LODs + LOD2 shadows/colliders, placements, validator (nav hash, corridor intrusions vs originals, ground height), CPU bake | integrator | done | `RemasterScene.cs`, `RemasterLighting.cs` | — |
| P3 ADNOC benchmark | integrator | iterating | `Captures/adnoc-step*`, `qa/benchmark-visual-review.md` | fix review items; re-review; interleaved perf in a quiet GPU window; then your visual approval |
| P4 Civil Defence + Police first pass (re-skin, desert, sky, bake) | integrator | first pass captured, fixes running | `Captures/all-step1`, `all-step2` | hero assets in Blender (8 non-vehicle) |

## Notes and incidents
- 2026-11-28 12:45 production stepped down to 30 fps for 4.5 min during a dev bake + build at normal priority (F-006); all dev jobs now run at nice 19 / ionice idle.
- Captures/adnoc-step5 measured the step-4 player (rebuild had failed on a compile error, pipeline continued): **void**. Pipelines now stop on any Unity exception, commit before building, and evidence refuses players not built from a clean HEAD.
- Performance on the shared GPU is noisy (other users' jobs): candidate vs baseline is always measured interleaved; step-4 result before optimisations: -1.1 fps, +9 % work p95 (ADNOC).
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
