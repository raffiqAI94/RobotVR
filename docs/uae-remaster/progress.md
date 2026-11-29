# Remaster progress

- **Checkout:** `/data/Raffiq/TatweerXR_Remaster`, git branch `remaster` (not pushed anywhere).
- **Baseline:** commit `8595562` (copy of production). Snapshot at `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`; restore-tested, see `rollback.md`.
- **Unity / pipeline:** 6000.3.28f1, URP 17.3 (Forward+, render graph), Linear colour. Robot node on Vulkan, headless.
- **Delivery mode:** server-rendered H.264 atlas (NVENC) to the browser (WebCodecs). The Quest 3 shows a mono surround of that video. See `architecture.md`.
- **Current phase:** **released to production 2026-11-28 23:08** (English-only signs, commit `1b2107b`, `Staging/rc-20261128-en`). All gates pass except `headset` (blocked: the user's in-person Quest check). Rollback commands in `rollback.md`.
- **Approvals:**
  - plan: **approved by the user on 2026-11-28**, recorded here; the approved plan is `plan.md`;
  - "no regression" performance budget (`baseline.md`): **pending user approval**;
  - benchmark: **APPROVED by the user on 2026-11-28** (standard for all three sites); was submitted (all-step10, commit 3773980; independent review §14: ADNOC 0 blockers, 0 open major build defects; browser evidence `Captures/all-step10/browser`); V-010 people models is a user decision;
  - release: **approved by the user on 2026-11-28** (20:55, conditional on verification; 22:42 "switch it when RC3 is ready", accepting the 30->60 fps recovery risk if the RC3 recovery test is only partial). Hold if the RC3 capture check fails (navigation, detections, visuals).

| Task | Owner | Status | Evidence path | Blocker / next action |
|---|---|---|---|---|
| P0 audit gate | lead + qa-engineer | **pass** (independent QA) | `evidence.json`, `qa/P0-review.md` | — |
| P1 zone design (3 sites), asset catalogue (213 ids), signage (76, Arabic needs fluent review) | uae-architect | done | `design/` | your decisions: real agency names on existing signs; people/vehicle model source |
| P2 runtime contract code (nav proxies, Scenery layer, picker/LOS on visuals, bake-aware SiteLook, thermal fix) | integrator | done, nav hashes identical on all three sites | commits; `integration/reports/` | — |
| P2 CC0 materials (23) + 3 HDRIs, URP library (31 materials), desert terrain macro | material-specialist + integrator | done | `licences.md`, `Captures/materials/` | — |
| P2 Blender pipeline: Blender 4.5.17 LTS, rlib/parts, 18 ADNOC/kit assets, deterministic rebuild (18/18 identical) | blender-engineer | done | `RemasterPipeline/out/blender_final/` | — |
| P2 Unity integration: rebuild-from-baseline, re-skin, upgrades with LODs + LOD2 shadows/colliders, placements, validator (nav hash, corridor intrusions vs originals, ground height), CPU bake | integrator | done | `RemasterScene.cs`, `RemasterLighting.cs` | — |
| P3 ADNOC benchmark | integrator | **approved by the user 2026-11-28** | `Captures/adnoc-step*`, `all-step3`, `qa/benchmark-visual-review.md` (re-review §10) | round 4 fixes (below) → capture all-step4 → re-review → your visual approval |
| P4 Civil Defence + Police | integrator | heroes integrated in plans (not yet captured) | `Captures/all-step3`; `integration/*-step2-heroes.json` | capture all-step4 |
| Blender heroes CD/Police (8: hydrant, generator, SCBA rack, hose trolley, training tower, cordon barrier, EV charger, lighting mast) | blender-engineer | done, all gates pass incl. UV < 1 % | `RemasterPipeline/out/blender/`, `recipes/README.md` | — |
| Evidence all-step3: browser (wall, headset, decoded atlas) for 3 sites + interleaved perf | qa | running/done | `Captures/all-step3/browser`, `perf-*` | evaluate vs budget |

### 2026-11-29 evening: occasional VR jolts — resume here
- **User (after the vr3 release, live 16:36):** "steady now and sharp but some frames randomly got jitter, shaking and vibrating".
  Headset summary of that session: 45/23,813 headset frames over 20 ms (90 Hz), decode 18–32 fps, delay 84–217 ms.
- **Measured (`Captures/field-20261129/vrjitter.py`, staging; every frame's header + decoded picture compared pair by pair):**
  1. **Root cause:** every frame carried the robot's mark of the frame before. ffmpeg drops the first frame it reads
     (`-fflags nobuffer` during the probe; 40 in, 39 out, first output = input 1, FLV ts 33 ms; same for x264 and NVENC) and the
     gateway paired encoded frames with marks by counting. Invisible on flat screens; in VR each focus-window move drew one
     frame 25–30° away from where it belonged (vrjitter1: picture changed one frame before its tag at all 15 moves).
  2. With a focus window the surround rendered on alternate frames: while the robot moved, it stood still on 131 of 261 frames,
     so the edge of the sharp window shook at 15 Hz (driving, turning, also "Return to dock").
  3. Not causes: robot pose with nobody driving (spread 0.0), picture with robot and window still (shift 0.0 px), robot frame
     pacing (30 fps, capture interval p95 37 ms), untagged frames (0).
- **Live since 23:27 (`rc-20261129-vr4`).** **Fixes (commit ab9a242, player + gateway):** gateway pairs by the encoder's own index (FLV timestamp × fps); marks carry
  their frame connection and index (`"c"`, `"i"`); older players indexed on arrival, marks from before the encoder start
  dropped; a frame whose mark is late waits ≤ 80 ms; `/api/status` `pairing` counters. Surround renders every frame in vr.
  **vrjitter3 (new player):** 18 window moves, picture and tag change on the same frame, 0 misplaced frames, pairing
  0 stale / 0 unpaired; surround still on 2 of 261 moving frames; work p50 21.3 / p95 23.3 ms at a steady 30 fps.
- **Headset summary (commit 5d54231)** now reports how many refreshes each picture stayed up (1/2/3/4/5+; 3 = even at 90 Hz),
  pictures never shown, window moves, untagged frames: the next Quest session shows whether any judder left is the link.
- Side effect: every reported delay so far included one extra frame (~33 ms); the true delay is that much lower.

### 2026-11-29 afternoon: VR focus streaming
- **User:** the flat-screen camera view is sharp but the VR view is low-detail; VR must reach the same level to justify itself.
- **Measured:** headset surround was 13.1 px/° (Current view) / 8 px/° (360°) against ~22–25 px/° the Quest 3 shows.
- **Built (player f2d3e2f, code a7ba7bb):** `vr` preset (3840x1808 @ 30, 24 Mbit/s) used automatically for a headset session:
  a 110x64° focus window at 21.8 px/° rendered by two cameras around the operator's gaze (20 Hz from the headset), its centre
  carried per frame (type-3 header); small half-rate shadowless surround for the periphery; wall display's surround view uses
  the window too. Evidence `Captures/field-20261129/{vrfocus,vrcompare,vredge}`: registration 0.0° (NCC 0.955), window follows
  the head, steady 30 fps at 15–16 ms work (std 14–16 ms at 57–59 fps), same-view crops std vs vr.
- **Live since 15:28** (`rc-20261129-vr`, regression `Captures/p6-vr` all pass). **Not yet verified on the Quest itself:** hardware decode of 3840x1808@30 and the feel of the window following the head (falls back to std by itself after 15 s of slow decoding).

### 2026-11-29: field fixes after the user's VR check
- **User reports (remote Quest via the Mac relay):** ~4 s delay / 2–26 fps on a ~5.6 Mbit/s link; 360° not visible in VR;
  assistant speaking on its own; view, panels and camera not lined up after recentre; rename ADNOC → "UAE Oil Refinery".
- **Findings (measured):** the delay was link backlog hidden in the SSH tunnel/kernel buffers (old code over an emulated
  5.6 Mbit/s link: 13.7 s p50, 20 fps). Robot side alignment is exact (centred ptz at az 0.0/el −4.4 in the surround,
  old and new player, front and full; drives along its heading) — the misalignment was the headset: saved panel moves
  and the ptz following a resting right hand. The stream stayed on Low after the automatic step-down.
- **Fixes (LiveOpsStaging, commits a2a5538, d1c4808, 1986beb):** frame confirmations + skip-ahead + link-fit bitrate cap
  (new code over the same link: 30 fps, p95 149 ms; recovers to full rate when the link improves; hidden/asleep pages
  never set the cap); quality restored at each headset session; assistant operator-led (guidance/hands-free off,
  follows the robot's unattended mode); 360 switch closes the menu + caption; one Recentre aligns view, panels and
  camera (also at session start); ptz follows only a raised hand; site display name "UAE Oil Refinery" (player).
- **Release tooling:** RCs can carry Live Ops code (`release/code-files.txt`, CODESUMS, code snapshot + rollback);
  dev-only scripts (liveops.sh, staging.sh, build-robot-node.sh carry guards) are refused. Rehearsed 13:30.
- **Evidence:** `Captures/field-20261129/` (link A/B JSON + harness, headset-view screenshots + notes, alignment measurements), `Captures/p6-ops` (regression).
- **Cleanup (user-approved):** /data/Raffiq now holds only TatweerXR, TatweerXR_LiveOps, TatweerXR_Remaster, TatweerXR_Snapshots.
- **Live since 2026-11-29 14:24:** `rc-20261129-ops2` (player a2a5538 + code 1986beb) after a full regression (`Captures/p6-ops2`) and a rehearsal; rollback commands in `rollback.md`. The workstation had rebooted at 13:54 (nothing restarts Live Ops by itself).
- **Open (user):** VR check of the new build (headset gate), Arabic review, real agency names, perf budget.

### State after the production release (2026-11-28 23:08)
- **Live in production:** `rc-20261128-en` (commit `1b2107b`): all-step13 scenes (people with fixed garment winding) + English-only sign textures + live-node fall-back recovery at 14.5 ms smoothed work with a leaky count. Verified after the switch: robot up, NVENC, 60 fps, 0 player-log errors.
- **Snapshots / rollback:** `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_release/` — `..._224733` = original pre-remaster player, `..._230758` = RC3 (bilingual). Commands in `rollback.md`.
- **Evidence:** `evidence.json` (check_evidence: only `headset` not pass), `qa/perf-all-step11.md` (P5), `qa/asset-pipeline.md`, `qa/licence-coverage.md`, `qa/rollback-rehearsal.md`, `Captures/p6-rc2` (regression), `Captures/all-step13/14` (final captures), review §15.
- **Lessons:** V-056 was misdiagnosed once (vest rim); root cause was `rlib.Builder.build()` recalculating normals on imported garments — check people with back-face culling (`side_cull.py`-style render), not Workbench previews. Unreviewed Arabic briefly reached production (22:47–23:08) before the English-only switch.
- **Open (user):** VR check (headset gate); Arabic fluent review of `RemasterPipeline/out/signs/proof_sheet_ar.pdf` (then remove `out/signs_en`, rebuild, re-release); real agency names; performance budget approval (ADNOC −0.58 fps vs proposed −0.5).
- **Open (next work):** ADNOC/Police +1.2–1.5 ms CPU main thread (profile per change); minors V-057–V-061 (officer pose, tape, CD lettering, paint grime, contact shadows), V-045 stains, V-053 sand; independent re-review of the V-056 fix.

### State at all-step11 (2026-11-28 night)
- **Latest build:** commit `588e333` (player `Staging/player`, clean), `Captures/all-step11` (Unity + browser). People (CC0 MakeHuman data, procedural PPE), CD heavy vehicles and Police light vehicles are all integrated as upgrades; navigation identical to step10/baseline on all sites (hash, dock, stops, paths); 0 intrusions.
- **Validator change (48ea622):** the corridor check samples only NavMesh triangles reachable from home or a catalogue stop point (unreachable roof/vehicle islands were false errors); control run proved a real 6 cm VAN-C1 hit is still caught.
- **Detections vs step10:** stable; two explained changes (PO-R1 BARRIER-ZONE-02 is behind the sedans, step10's 0.96 was a stale cached score; ADNOC-R1 PERSON-1 was a bounds-edge false positive outside the PTZ frame).
- **Running / to finish (P5–P7):** `run-evidence11.sh` chain = `SKIP_BROWSER=1 evidence-all.sh all-step11` (interleaved std perf) → `p5-profiles.sh all-step11` (low/ultra) → `p6-regression.sh p6-step11`; summaries with `RemasterPipeline/qa/perf_summary.py <label>`. Asset double build: `asset-determinism.sh blender_rc2` → `qa/asset-pipeline.md`. Visual re-review §15. Then `release/make-rc.sh rc-<date>`, `release/rehearse.sh Staging/rc-<date>` → `qa/rollback-rehearsal.md`, licence coverage `qa/licence_coverage.py` (0 uncovered), `evidence.json` gates + `check_evidence.py`.
- **Production switch:** only with the user's explicit approval: `TATWEER_RELEASE_APPROVED=yes release.sh --target /data/Raffiq/TatweerXR_LiveOps --rc Staging/rc-<date> --snapshots <dir> --production`.

### State at all-step9 (2026-11-28 evening)
- **Latest build:** commit 6be2e88, `Captures/all-step9`. All three sites:
  - navigation identical (hash, dock, stops, paths);
  - 0 intrusions;
  - detections stable; ADNOC dock-with-V-107 view detects MET-M01 0.95 (V-008 fixed via the PlantIDBoard mesh collider, a plan `colliders` step).
- **Plans per site:** step1 re-skin and recolour, step2 heroes (+ colliders, CD trolleys), step3 rack line (ADNOC), step4 ground decals, step5 signs.
  - Run: `multi-pipeline.sh <label> adnoc=<s1,s2,s3,s4,s5> civildefence=<s1,s2,s4,s5> police=<s1,s2,s4,s5>`.
  - Long chains go in a script with the commit message in a file (heredoc-in-chain parse failures).
- **Signs:**
  - `RemasterPipeline/signs` (renderer, strings, proof sheet `out/signs/proof_sheet_ar.pdf`) → `RemasterSigns.BuildMaterials` (called by `BuildAll`) → plan step `signs` (`RemasterScene.Signs.cs`).
  - Phase 1 placed 55 faces. Deferred: S-A03 and S-C11 (robot clearance); S-A01/S-P03 monuments, which need a re-render at 4.64 × 1.19 m (the boards are 1.35 m tall); hosts not built; four real-name replacements gated on the user.
  - **The Arabic is unreviewed.** Nothing ships before the fluent reviewer returns the proof sheet.
- **Fixed since round 4:**
  - V-003, V-008, V-009, V-014, V-021 (balanced), V-030, V-040, V-042, V-043, V-044, V-046, V-048;
  - V-004/V-047 cause found and fixed (URP detail UV is relative to base tiling).
- **Open:**
  - V-010: people models, the user's decision.
  - V-045: tower walls flat; soot added; sign placed in step 9.
  - V-002: shaded foundations; re-review.
  - P-001: Police −0.4…−0.7 fps in quiet windows; levers in `qa/perf-all-step5.md`.
  - Signs phase 2.
  - Performance evidence for step 9 not yet measured.
- **Review loop:** the independent reviewer is reviewing all-step9 (§13 of `qa/benchmark-visual-review.md`). The review page is the artifact SnVt7K5nXZRsDGuSBFNZRX (round 8).

### Round 4 (2026-11-28, after re-review of all-step3) — resume here
Applied in the working tree, to be built and captured as **all-step4**:
1. **V-003 UV streaks** (root cause in `rlib._finish`: unset face normals): fixed + `uv_stretch` gate in manifests and `build_all.sh` (> 1 % on LOD0 fails). ADNOC/kit rebuilt into `out/blender_v003` and synced (`RemasterPipeline/unity/sync-models.sh <out> [ids]`).
2. **V-021 flat lighting:** bake ambient/indirect lowered (ADNOC, Police 0.85/1.2; CD 0.75/1.0). Measure with `RemasterPipeline/qa/shadow_ratio.py Captures/<a> Captures/<b> --site <site>`.
3. **V-040/V-042/V-030:** plaster warm cream + `plaster_render_sand`, pavers darker, `concrete_wet` (RemasterMaterials Targets/Variants).
4. **V-009 ground detail:** `GroundDecal.shader` + `RemasterScene.Decals.cs`; plans `<site>-step4-ground.json` (own group "UAE Remaster ground detail" — each plan rebuilds its own group).
5. **V-014/V-032 trees:** `recolor` rules in the step1 plans (ghaf/palm fronds grey-olive).
6. **CD/Police heroes:** `civildefence-step2-heroes.json` (5), `police-step2-heroes.json` (3); yaw = original object yaw, offset 0.
7. V-008 closed as not a defect (mast outside the inspection camera's view at the dock pose).
Run order: `unity-batch.sh TatweerXR.Remaster.EditorTools.RemasterMaterials.BuildAll`, then
`multi-pipeline.sh all-step4 adnoc=<step1,step2,step3,step4-ground> civildefence=<step1,step2,step4-ground> police=<step1,step2,step4-ground>` (full paths under docs/uae-remaster/integration/).
Follow-up (not blocking): `rlib.lathe` uses u = angle × r_max, so flat discs at r/r_max < 0.25 stretch (the hose trolley works around it with `parts.planar_uv_along`); put planar UVs for near-radial profile segments into `lathe` at the next full rebuild.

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

- 2026-11-28: user approved ADNOC as the benchmark, approved CC0 people and vehicle models, and asked to complete all remaining phases in one pass (production switch still needs explicit approval; real-name and Arabic-review decisions still open).
