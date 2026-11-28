P0 audit gate: PASS WITH ISSUES

# Independent QA review of P0 (gate `audit`)

- **Reviewer:** qa-engineer (independent of the lead). Reviewed 2026-11-28, 11:35–11:50 (+04).
- **Scope:** branch `remaster`, commits `8595562` → `c6e68a7` (P0).
  - The lead committed P2 work (`07d7306`) and rebuilt `Staging/player` (11:38) while this review ran. Neither is covered here.
  - Where the working tree had moved on, P0 files were read with `git show c6e68a7:<path>`.
- **Method:** read-only. Nothing was built, started, stopped or modified. This file is the only one written.
  - The snapshot was extracted into the session scratchpad (`…/scratchpad/qa_p0`), and that folder was deleted at the end.
  - Secret values were never printed. Python compared or searched them and printed only booleans, lengths and counts.
  - Production was touched only by a read-only `diff`/`find`/`grep` and one `GET http://127.0.0.1:8600/api/status`.
- **Result:**
  - **Blockers:** none.
  - **Major:** 1 (production-impact monitoring and the claims built on it).
  - **Minor:** 13.
- **What is verified:** the substance of the gate holds. The existing architecture, the rollback snapshot, a safe dev checkout with no secret in git, the loopback-only staging, unchanged navigation and a neutral re-save all check out.

---

## 1. Snapshot: PASS

| Step | Command | Result |
|---|---|---|
| Checksums | `cd /data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster && sha256sum -c SHA256SUMS` | `TatweerXR_LiveOps.tar.zst: OK`, `TatweerXR_project.tar.zst: OK`. The hashes equal those in `rollback.md`. |
| Permissions | `stat -c '%A %U:%G %n' …` | `TatweerXR_Snapshots/` and `20261128_pre_remaster/` are `drwx------`. The three files are `-rw-------`. Owner `raffiq:raffiq`. **Owner-only: yes.** |
| Archive safety | `tar --zstd -tf … \| grep -cE '^/\|(^\|/)\.\.(/\|$)'`; `tar -tvf … \| grep '^[lh]'` | 0 absolute or `..` entries. One hard link, internal to `.utmp/` (Android build cache). |
| Extract | `tar --zstd -xf <archive>` into the scratchpad | 2,748 project files and 248 Live Ops files, matching `rollback.md`. |
| Project diff | `diff -r -q -x Library -x Temp -x Logs -x obj <extract>/TatweerXR /data/Raffiq/TatweerXR` | **exit 0, no differences.** Re-run at the end of the review: still exit 0. |
| Live Ops diff | `diff -r -q -x logs -x run -x __pycache__ <extract>/TatweerXR_LiveOps /data/Raffiq/TatweerXR_LiveOps` | **exit 0, no differences.** Re-run at the end: still exit 0. |
| Exclusion side effects | `find` for nested `Library/Temp/Logs/obj`; `cmp` of `player/logs/player.log` | None outside `Library/`. `-x logs` also hides `player/logs/`, so that folder was compared separately: identical (the archive holds the stale 23.8 MB `player/logs/player.log`). |
| Changed since snapshot | `find /data/Raffiq/TatweerXR /data/Raffiq/TatweerXR_LiveOps -newer SHA256SUMS -type f` (excluding `Library`, `Logs`) | Only `/data/Raffiq/TatweerXR_LiveOps/logs/player.log`, the running node's log, which is excluded by design. |
| Config twin | Python: production `TatweerXRConfig.json` == snapshot copy | `True`. |

**Conclusion:** production has not changed since the snapshot (apart from logs), and the snapshot is complete for its stated scope.

## 2. Dev checkout and secrets: PASS (see MIN-5)

**History**
- **Commands:** `git branch -a -vv`; `git log --all --graph`; `git reflog --all`; `git remote -v`; `git stash list`.
- **Commits:** four linear P0 commits: `8595562`, `0d2e1f4`, `a97e1b7`, `c6e68a7`. `07d7306` (P2) was appended during the review.
- **No destructive history:** the reflog holds only `commit` entries (no reset, rebase or amend). There are no remotes and no stash.
- **Integrity:** `git fsck --no-dangling` is clean. `git lfs fsck` reports OK.

**Baseline commit is an exact copy of production.**
- **Method:** `git archive 8595562` was compared file by file against production, in Python, with LFS files checked by oid.
- **Assets:** 2,656 files, identical. The only production files absent are `Resources/TatweerXRConfig.json` and its `.meta`.
- **Packages:** 2 of 2 identical.
- **ProjectSettings:** 26 of 26 identical.
- **LiveOpsStaging:** 58 of 58 identical to production Live Ops (excluding `player/`, `logs/`, `run/` and `__pycache__`).

**The secret config is not tracked.**
- **Commit names:** `git log --all --name-only --format='' | grep -c 'Resources/TatweerXRConfig.json'` returns **0**.
- **Ignore rules:** `.gitignore` excludes the file and its `.meta`, and `git status --ignored` shows them ignored.

**The token value is in no git object.**
- **Method:** a Python process loaded the token from the production config. It scanned every object in the object database (`git cat-file --batch-all-objects`, unreachable objects included), every LFS object in `.git/lfs/objects`, and all commit messages.
- **First scan (2,843 blobs):** 0 hits.
- **Re-scan after `07d7306` (2,888 blobs and 642 LFS objects):** 0 hits.
- **Session id:** this value appears once, as the code default in `Assets/TatweerXR/Scripts/TatweerXRConfig.cs`. It is not a secret.
- **Production baseUrl:** 0 hits.

**Dev config values (non-secret fields only)**
- `baseUrl == 'http://127.0.0.1:9'`
- `allowLiveRequestButton == False`

**Finding (MIN-5)**
- The dev config's `apiToken` equals the production token (Python boolean `True`).
- A scan of the working tree (3,305 files, `Library/` excluded) found the token in exactly two files:
  - `Assets/TatweerXR/Resources/TatweerXRConfig.json`, mode 644;
  - `Staging/player/TatweerRobotNode_Data/resources.assets`, mode 664.
- Both are git-ignored.

## 3. Build guard: PASS (gaps: MIN-4)

- **Default output:** `LiveOpsMenu.cs:47-48` builds to `<checkout>/Staging/player/TatweerRobotNode.x86_64`.
  - The diff against `8595562` shows the previous default was `../../TatweerXR_LiveOps/player/…`, the production player. So the F-003 mitigation is real.
- **Refusal:** `LiveOpsMenu.cs:49-50` refuses any destination containing `/TatweerXR_LiveOps/player/` unless `-liveopsAllowProduction` is passed. It throws `BuildFailedException` before `BuildPipeline.BuildPlayer`.
- **No other path in:** `RemasterBuild.BuildStaging` only calls `LiveOpsMenu.BuildRobotNode()`. `unity-batch.sh:6` refuses unless the checkout path ends in `/TatweerXR_Remaster`.
- **Unchanged during review:** the working-tree `LiveOpsMenu.cs` equals `0d2e1f4` (`git diff --quiet`).
- **Gaps (MIN-4):**
  - The check is a plain substring match with no symlink resolution. So a symlink, or `…/TatweerXR_LiveOps/player` without the trailing slash, gets through. So does any other path under `/data/Raffiq/TatweerXR_LiveOps/` or `/data/Raffiq/TatweerXR/`.
  - The copied production scripts `LiveOpsStaging/scripts/liveops.sh` and `build-robot-node.sh` are still executable.
    - They are inert today: they resolve to `LiveOpsStaging/player` and `TatweerXR_Remaster/TatweerXR`, which don't exist.
    - However, `liveops.sh start` would bind port 8600, the Tailscale address and 8643 if a player ever appears at `LiveOpsStaging/player`.

## 4. Staging isolation: PASS (hygiene: MIN-11)

**Launcher (`staging.sh`)**
- **Gateway:** started with `--local-only --port 8700 --tls-port 0 --control-port 9710 --frame-port 9711`.
- **Robot node:** started with `-liveopsPort 9710`. It has its own `TMPDIR`, its own `XDG_CONFIG_HOME`, and `TATWEER_LIVEOPS_DATA` under `Staging/`.
- **Stopping:** pid files live in `Staging/run`, and `stop` kills only those pids.

**Gateway (`gateway.py:603-633` with `--local-only`)**
- **Listeners:** `tail=None`, so `hosts=["127.0.0.1"]`. The TLS listener is skipped. The control server is on 127.0.0.1.
- **Encoder:** ffmpeg listens on `tcp://127.0.0.1:<frame-port>`.
- **Frame port:** the node takes it from the gateway's `videoReady` message (`LiveOpsNode.cs:283-287`), not from a default. Its host defaults to 127.0.0.1.
- **Off by default:** no LLM URL, and TTS is off.

**Capture and bench**
- `capture.sh` uses port 9719, where nothing listens, so no gateway is involved.
- `bench.sh` uses the staging gateway and port 9710.

**Listeners now (`ss -ltnp`)**
- **Production:** 127.0.0.1:8600, the Tailscale address on 8600 and 8643, and 127.0.0.1:9610.
- **Staging:** nothing on 8700, 9710 or 9711 (staging is stopped).
- **Verdict:** staging binds only to loopback, and its ports (8700, 9710, 9711, 9719) are distinct from production's (8600, 8643, 9610, 9611).

**Remaining production references in the staging copy at `c6e68a7` (MIN-11)**
- `tests/mission.py:79` greps the production `logs/gateway.log`. This is read-only, but it mixes production data into a staging test.
- `tests/wait_free.sh` reads the 8600 status. This is intended (the headset check).
- `web/js/app.js:646` hard-codes a gate link to port 8643.
- `browser_shots.py:16` refuses only `:8600` in the URL.

## 5. Navigation proof: PASS (wording: MIN-6)

**Fingerprints are identical.**
- **Command:** `cmp Captures/baseline/unity/<site>/nav.json Captures/resave/unity/<site>/nav.json` for adnoc, civildefence and police: identical for all three.
- **Earlier runs:** `sha256sum` shows the same files are also identical in `probe1`–`probe3`.
- **Docs:** the vertex and triangle counts, areas and hashes match the table in `architecture.md`. The hashes are `d171b627…baf0e`, `124e799c…3fa106` and `f40e63e3…2a948`.

**What the fingerprint covers.** `RobotSite.Capture.cs` at `c6e68a7` hashes three things:
- the runtime `NavMesh.CalculateTriangulation()`, rounded to 1 mm;
- the dock;
- the snapped `stopPoint[]`, computed as `OnNavMesh(landing)`.

Production broadcasts the same `stopPoint` x/z and `home` in its `site` message. `RobotSite.cs` at `c6e68a7` is identical to production's.

**ADNOC stops vs the production recording**

Python compared the baseline `nav.json` with the `site` message in `LiveOpsStaging/tests/fixtures/mission_adnoc.jsonl`:

| Stop | Distance (x/z) |
|---|---|
| MET-M01 | 0.049 mm |
| VALVE-V107 | 0.446 mm |
| HX-E08 | **0.664 mm (max)** |
| PUMP-P14 | 0.344 mm |
| TANK-T101 | 0.209 mm |
| RACK-P203 | 0.357 mm |
| dock | 0.176 mm |

- `mission_adnoc_v2.jsonl` gives identical results.
- DOCK-D01 is not a checkpoint in the recording.
- **All values are within the 1 mm rounding of `nav.json`** (the worst case is about 0.71 mm).
- **Limitation:** only ADNOC has a production recording. Civil Defence and Police stops were not compared against production.

## 6. Baseline evidence completeness: PASS WITH GAPS (MIN-1, MIN-2, MIN-3, MIN-8)

Mapped against `specs/scenarios.json` (6 views per scene), `docs/uae-remaster/views.json` and `Captures/baseline/unity/manifest.json`. The manifest has 41 entries, all `ok:true`: 3 nav, 20 views and 18 robot images. It sits at `Captures/baseline/unity/manifest.json`, not per site.

| Kit view | ADNOC | Civil Defence | Police |
|---|---|---|---|
| 1 overview / approach | V1-entry, V2-process ✓ | V1-approach, V2-bays ✓ | V1-boulevard, V2-district ✓ |
| 2 hero close-up | V3-pump, V3b-valve ✓ | V3-scba, V3b-hose ✓ | V3-curb ✓ |
| 3 ground / material | V4-foundation ✓ | V4-parking ✓ | V4-road ✓ |
| 4 interior / service room | **V5-maintenance: exterior of the cabin** (declared, no interior) | **V5-service: exterior generator yard** (labelled "(generator yard)" but **not** counted as missing) | **V5-office: exterior of the mobile office** (declared, no interior) |
| 5 existing robot camera | R0-dock, R1-valve, R2-pump: atlas + PTZ ✓ | R0, R1-engine, R2-gen ✓ | R0, R1-incident, R2-charge ✓ |
| extra | V7-elevated | V7-elevated | V7-elevated |

**Counts and sizes**
- **Fixed views:** **20** (7 + 7 + 6), **not 21** as `baseline.md` and `progress.md` state (MIN-1).
- **Fixed-view size:** all 1920×1080.
- **Robot sets:** 9, each saved as an atlas at 2880×1800 and a PTZ tile at 1280×720. The PTZ size is not stated in `baseline.md`, and robot entries in the manifest carry no w/h.
- **Interior views:** all three are exterior substitutes, but `baseline.md` says "two views have no interior" (MIN-2).

**No blank images.** A Python/PIL greyscale check over all 47 baseline PNGs gave a standard deviation of 33–73. None is blank.

**Visual check.** I looked at 12 images myself, downscaled:
- ADNOC-V1-entry, ADNOC-V3-pump, ADNOC-V5-maintenance, ADNOC-R1-valve_ptz;
- CD-V3b-hose, CD-V5-service;
- PO-V3-curb, PO-V5-office;
- adnoc_wall, civildefence_wall, civildefence_decoded_atlas, police_headset.

All are real renders of the named views and sites. Two hero views are weak for before/after comparison:
- **ADNOC-V3-pump:** the pump is partly behind a support column and vapour.
- **ADNOC-R1-valve PTZ:** mostly blocked by a foreground block.

**Browser captures (`Captures/baseline/browser`)**
- **Contents:** 3 sites × (wall 1920×1080, headset preview 1920×1080, decoded atlas 2880×1800).
- **Robot pose:** the images confirm the robot at the dock, with the inspection camera on VALVE-V107, HYDRANT-H3 and VAN-C1.
- **What each shows:**
  - the wall display shows the inspection camera, plus surround, thermal and overwatch tiles;
  - the headset preview shows the robot surround view with the inspection monitor.
- **Kit requirement:** "overview and inspection per scenario" is met at the robot viewpoint. The browser cannot show the free fixed views, because the architecture is server-rendered robot cameras only.
- **Gap:** `baseline.md` does not state this mapping (MIN-8).

**Kit capture metadata (MIN-3).** The kit requires each capture to record its camera, pose, FOV, resolution, exposure, scenario timestamp and commit.
- **Recorded:** Unity version, GPU, API, time, and per-view id/fov/w/h.
- **Missing:** the commit, the exposure and a scenario timestamp.
- **Not frozen:** vapour, smoke, crowd and PTZ auto-exposure run freely during capture.

## 7. Performance numbers: numbers PASS / method MAJOR (MAJ-1, MIN-7)

**Transcription.** Every value in the `baseline.md` table matches `Captures/baseline/perf/bench.json`: fps, frame ms p50/95/99, work ms p50/95/99, draw calls p50/95, triangles p50 and frames > 25 ms. `status.txt` reads `finished`.

**Recomputed fps.** frames / (`endedUtc` − `startedUtc`):

| Site | Frames | Elapsed | fps | Matches |
|---|---|---|---|---|
| ADNOC | 7126 | 120.010 s | 59.38 | ✓ |
| Civil Defence | 7140 | 120.016 s | 59.49 | ✓ |
| Police | 6936 | 120.013 s | 57.79 | ✓ |

**Code checks.** The frames > 25 ms threshold is `1.5 × 1000/60` (`RemasterCapture.cs:224`) ✓. `throttled` is false at all sites, consistent with `-liveopsHoldRate`.

**Cannot verify:** the p50/p95/p99 values. Only summaries are saved, not per-frame samples.

**gpu.csv** (recomputed in Python)
- **Samples:** 188, from 11:22:15 to 11:28:43, about 2 s apart. The doc says 188 ✓.
- **GPU utilisation:** mean 39.1%, range 8–100% ✓.
- **Staging GPU memory:** 522, 536 and 538 MiB by site. The doc's "538 MiB" is the maximum.
- **Whole-GPU memory:** 10.5–91.1 GB, from other users' services.
- **Production kbps:** 15,201–20,842.
- **Production fps column:** `60` in **188 of 188** samples.

**But that column is not a measured frame rate (MAJ-1).**
- **What it records:** `production_fps` is `/api/status` → `video.fps`, which is the *configured* stream rate (`bench.sh:26`).
- **When it changes:** only when production's own throttle steps down. That happens when smoothed fps stays below 0.86 × 60 ≈ 51.6 for more than 6 s (`LiveOpsNode.cs:192-200` in the production code).
- **Not recorded:** the measured rate, `stats.fps`.
- **What the artifact supports:** "production never stepped its stream down during the benchmark". It does not support "production held 60 fps".
- **Weak abort guard:** `bench.sh:28` aborts only on exactly `30`. An unreachable status, `robot:false` or any other value does not abort.
- **No monitoring of captures:** nothing recorded production during `capture.sh` or `browser_shots.py`.
  - Production's `player.log` does not record node events: 0 matches for the step-down text, and 0 for "Mission started".
  - So the claim cannot be checked after the fact.

**Production now.** `GET http://127.0.0.1:8600/api/status` (fps fields only): `robot: True`, `video.fps: 60`, **measured `stats.fps: 61`**, 18,344 kbps, 0 clients, 0 headsets.

**Other gaps (MIN-7)**
- **`cpuFrameMs`:** identical to `frameMs` in every statistic, because it includes the frame-rate wait. So it carries no CPU-cost information.
- **`gpuFrameMs`:** null (F-004, accepted).
- **Not recorded:** RAM, load time, shader-compile issues, browser decode/render metrics and the staging stream kbps.

## 8. Re-save neutrality: PASS (threshold note: MIN-3)

**Build order is valid.** Unity logs and file mtimes show the re-save capture used a player rebuilt from the re-saved scenes:
1. `ResaveScenes` ran 11:29:12–11:29:33 (scenes written at 11:29:25).
2. `BuildStaging` ran 11:29:42–11:30:09.
3. `capture-resave` ran 11:30–11:31.
4. Commit `a97e1b7` at 11:31:42.

**Stored results reproduced.**
- **Command:** `python3 -I RemasterPipeline/qa/compare.py Captures/baseline/unity Captures/resave/unity` (read-only).
- **Result:** reproduces `Captures/resave/compare_vs_baseline.json` exactly (38 of 38 PSNR values).

**Same-build noise.**
- **Command:** `compare.py Captures/baseline/unity Captures/probe3/unity`. Both runs come from the same 11:11 build.
- **Static views:** identical, or ≥ 41.6 dB.
- **Exceptions:** PO-V2 (39.9) and PO-V4 (35.9), which contain animated people.
- **Animated set:** 26.4–36.0 dB.
- **Probes 1–2:** they used other poses for some views (around 9–12 dB), so they are valid noise pairs only where poses match.

**Re-save vs same-build noise, per view.** 32 of 38 are within the same-build range. 6 are 0.9–7 dB lower:

| View | Re-save | Same-build pairs |
|---|---|---|
| ADNOC-V2 | 64.2 | ≥ 71.5 |
| ADNOC-V7 | 57.6 | ≥ 59.3 |
| CD-R1-engine atlas | 47.6 | ≥ 49.1 |
| CD-V1 | 41.7 | ≥ 44.9 |
| CD-V7 | 48.5 | ≥ 49.4 |
| PO-V2 | 38.5 | ≥ 39.6 |

- **Why:** for CD-V1 and PO-V2, the changed pixels fall in the same small regions in both the re-save and the same-build pair (x ≈ 1822–1919 and x ≈ 650–850). The mean signed difference is about 0. This is animation phase, not a content change.

**Documented band already exceeded.** ADNOC-R2-pump_ptz scores **25.7 dB** in the re-save comparison and 25.0 dB in the probe2 pair. Both fall below the documented 26–36 dB band, so that band is not a safe threshold (MIN-3).

**Independent YAML check** (Python, per object fileID, `0d2e1f4` → `a97e1b7`)
- **Objects removed:** none.
- **Objects added:** 3 per scene, the standard settings blocks (classes 29, 157 and 196).
- **Value changes:** Transform position, rotation and scale, and BoxCollider size and centre, differ by ≤ 1e-5 m absolute and ≤ 1e-7 relative. That is float re-serialisation.
- **Everything else:** Unity format upgrades: Light v10 → v11 field renames, Camera inline maps rewritten as blocks, RenderSettings v9 → v10 defaults, and the `m_StaticBatchInfo` layout.
- **Conclusion:** the re-save is neutral.

## 9. Other claims and safety gaps

| Claim (doc) | Finding |
|---|---|
| "21 views" (`baseline.md`, `progress.md`) | **20.** MIN-1. |
| "two views have no interior" (`baseline.md`) | **Three** kit interior views are exterior substitutes. MIN-2. |
| "Production: stayed at 60 fps during every staging capture and benchmark" (`progress.md:40`); "held 60 fps for the whole run" (`baseline.md:40`) | Only the benchmark was monitored, and only for the configured rate. MAJ-1. |
| "baseline stops match the production mission recordings to within 0.7 mm" (`architecture.md`) | True for ADNOC (0.664 mm). There are no recordings for the other two sites. MIN-6. |
| Legacy `MissionApiClient` "gated by allowLiveRequestButton = false" (`architecture.md`) | Only live teleop is gated (`QuestMissionController.cs:123,303`). `CreateFinding`, `UploadSimulationScreenshot` and the `/api/teleop/stop` POSTs are ungated (harmless in dev, because of the discard port). In a clean clone with no config, the code default `baseUrl` is a LAN address. MIN-9. |
| "restore-tested" (`rollback.md`) | Extract + `diff` re-verified here. The stop/rsync/start procedure is not rehearsed, and the doc says so (P7). Procedure gaps: MIN-10. |
| "Kit preflight + unit tests: 6/6 OK" | Re-run: `TMPDIR=<scratch> python3 -B -m unittest discover -s tests` gives `Ran 6 tests … OK`. |
| Audit gate artifacts listed in `evidence.json` | All 10 exist, are non-empty and are tracked in git. |
| Baseline built from `0d2e1f4` | Captures were taken at 11:18, before the 11:29 commit. Every P0 code file except `RobotCameras.cs` was last written before the 11:11:06 build started. P2 work has since rewritten `RobotCameras.cs` (11:37), so its state at build time can't be proven from timestamps. No evidence of drift. MIN-3 asks that the commit be recorded in the manifest. |
| Plan "approved", budget amended to "no regression" | No artifact of the user's approval exists in the checkout. Cannot verify. MIN-13. |
| Staging test and browser behaviour | The CD wall shows ADNOC assistant lines carried over after the site switch, and "control room link lost/restored" events. The latter is expected from how `browser_shots.py` connects. Pre-existing behaviour; an observation only. |

---

## Issues

### Major

**MAJ-1. Production-impact monitoring is weak, and the claims built on it are overstated.**
- **Evidence:**
  - `RemasterPipeline/qa/bench.sh:26` records `video.fps` (configured), not `stats.fps` (measured).
  - `bench.sh:28` aborts only on exactly `30`.
  - Nothing monitored production during `capture.sh` and `browser_shots.py`.
  - `progress.md:40` and `baseline.md:40` claim production held 60 fps.
  - The candidate budget rule "production stays at 60 fps" depends on this signal.
- **Fix, before any further staging run and before P3:**
  - Record `stats.fps` and `stats.kbps` next to `video.fps`.
  - Abort when measured fps stays below about 55 for 3 consecutive samples, or when the status is unreachable, `robot` is not true, or `video.fps` is not 60.
  - Run the same monitor in the background during capture and browser runs, and save its CSV as an artifact.
- **Fix in the docs now:** reword to "production never stepped its stream down during the benchmark (188 samples of the configured rate); captures and browser shots were not monitored".

### Minor

- **MIN-1. Wrong view count.** `baseline.md` and `progress.md` say 21 fixed views; there are 20.
  - **Fix:** correct the text.
- **MIN-2. Interior substitutes undercounted.** CD-V5-service (an exterior generator yard) stands in for "mechanical/service room" but is not declared missing.
  - **Fix:** declare it. Ask the user to confirm that no in-scope interior exists in any of the three scenes (`scenarios.json` lists "operations", "services" and "admin" zones), and record this as an approved deviation, or plan new interiors in P1.
- **MIN-3. Capture determinism and metadata.**
  - No fixed scenario timestamp, so animated hero views vary by 25–36 dB between runs. The documented 26–36 dB band is already exceeded (25.7 dB).
  - The manifest and `bench.json` lack the commit hash, exposure, and robot image sizes.
  - The run-to-run noise evidence lives only in git-ignored `Captures/probe*`.
  - **Fix:**
    - In `-liveopsCapture`, freeze time, animation and particle seeds and PTZ exposure.
    - Write `git rev-parse HEAD` (and a dirty flag) into the manifest and `bench.json`.
    - Commit two same-build runs and set **per-view** thresholds from them.
- **MIN-4. Build guard scope.**
  - The guard is a substring match, with no symlink resolution and no coverage of other production paths.
  - The production `liveops.sh` and `build-robot-node.sh` are still executable in `LiveOpsStaging/scripts`.
  - **Fix:**
    - Refuse any destination whose real path is outside the checkout unless `-liveopsAllowProduction` is passed.
    - Explicitly refuse real paths under `/data/Raffiq/TatweerXR_LiveOps` and `/data/Raffiq/TatweerXR/`.
    - Put a first-line refusal in the two copied scripts, or remove their execute bit.
- **MIN-5. Live token duplicated in the dev tree.**
  - The dev config holds the real production `apiToken` (mode 644), and the staging player embeds it in `resources.assets` (mode 664).
  - This is no wider than production's own 644 file, but it is unnecessary: the dev `baseUrl` is a discard port.
  - **Fix:** replace `apiToken` (and `sessionId`) in the dev config with dummy values, `chmod 600` it, and rebuild the staging player. Never package `Staging/player` or the dev working tree.
- **MIN-6. Navigation claim overreaches.** Only ADNOC is compared with a production recording.
  - **Fix:** reword the claim. Getting Civil Defence and Police recordings would need a production site switch, which is not allowed without approval.
- **MIN-7. Performance baseline gaps.**
  - Per-frame samples are not saved, so the percentiles can't be checked independently.
  - `cpuFrameMs` is uninformative.
  - RAM, load time, shader-compile issues, browser decode/render metrics and staging stream kbps are not recorded.
  - **Fix:** save a per-frame CSV and add the missing metrics. They can be measured later from a build of `a97e1b7` before P3.
- **MIN-8. Browser evidence mapping not documented.**
  - **Fix:** state in `baseline.md` that the wall is the inspection view, the headset preview is the robot-surround overview, and free fixed views cannot be shown in the browser by design.
- **MIN-9. Legacy API gating overstated.** Only teleop is gated by `allowLiveRequestButton`.
  - **Fix:** reword `architecture.md`. Consider a loopback-discard fallback when the config is missing in dev builds.
- **MIN-10. Rollback procedure gaps.**
  - `rsync -a` without `--delete` leaves files a release added.
  - Extracting into `/tmp/restore` with the default umask exposes the token.
  - **Fix:** extract into a mode-700 folder, restore with `rsync -a --delete` (or a folder swap), delete the scratch copy, and rehearse in P7 as planned.
- **MIN-11. Staging test hygiene.**
  - `tests/mission.py` reads production's `gateway.log`.
  - The `browser_shots.py` guard checks only `:8600`.
  - **Fix:** point `mission.py` at `Staging/logs`, and allowlist `127.0.0.1:8700` in `browser_shots.py`.
- **MIN-12. Process and provenance.**
  - P2 (`07d7306`) was committed, and `Staging/player` rebuilt, while the P0 gate was still under review.
  - Nothing records which commit built the current player.
  - **Fix:** stamp the build commit into `Staging/player/` and into every manifest. Keep a separate baseline player built from `a97e1b7` for the interleaved no-regression runs that `baseline.md` requires.
- **MIN-13. Approvals cannot be verified.** The plan approval and the budget amendment in `baseline.md` (which changes plan §2) have no approval artifact.
  - **Fix:** get explicit user approval of the amended budget, at the latest at the `benchmark` gate. QA does not approve on the user's behalf.

## Recommendation and next action

1. **Before the gate is recorded as pass:**
   - **Docs:** fix MIN-1, MIN-2, MIN-6, MIN-8 and MIN-9, and reword the claims under MAJ-1.
   - **Ledger:** set `audit` to `pass` in `evidence.json`, with reviewer `qa-engineer`, and add this file as an artifact.
2. **Before the next staging benchmark (P3):**
   - **Monitor:** implement the MAJ-1 monitor.
   - **Captures:** add MIN-3 determinism and commit stamping.
   - **Baseline player:** add the MIN-12 separate baseline player.
   - **Re-run:** run the baseline capture and benchmark again with these changes.
3. **Housekeeping:**
   - **Dev hardening:** MIN-4, MIN-5, MIN-10 and MIN-11 are low-effort.
   - **Approval:** user approval of the budget amendment (MIN-13).
4. **User's own look:** still required, per `progress.md`.
