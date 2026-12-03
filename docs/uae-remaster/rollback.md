# Rollback

## Snapshot taken before any change

**Location:** `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`. Folder mode is 700 and files are 600, because the project archive contains the legacy API token file.

| File | Contents | SHA-256 |
|---|---|---|
| `TatweerXR_project.tar.zst` (78 MB) | `/data/Raffiq/TatweerXR` without Library, Temp, Logs and obj | 9e3f5d91e3b8f202eb54c786c0cb64068a70ac57f904673c312475c550668fdf |
| `TatweerXR_LiveOps.tar.zst` (74 MB) | `/data/Raffiq/TatweerXR_LiveOps`, including the running robot node player; without logs and run | 69c4f60d5fb871afee7a391157905f6f573365e2832e6309242b20e0e2ed6e8b |

### Restore test, 2026-11-28 11:05

Commands run:
1. `sha256sum -c SHA256SUMS`: both archives OK.
2. Extracted both archives into a scratch folder.
3. `diff -r` against the live folders, with the same exclusions as the archives: **no differences** (2,748 project files and 248 Live Ops files).
4. Deleted the scratch copy.

## Rolling back

**During development:** nothing in production is touched, so there is nothing to roll back. The dev checkout has its own git history on branch `remaster`. Commits are only added, never rewritten.

**After an approved release.** A release replaces the production player and project files.
1. `scripts/liveops.sh stop` in `/data/Raffiq/TatweerXR_LiveOps`.
2. Restore the player into a private temporary folder, then mirror it exactly (`--delete` removes files the release added):
   ```
   R=$(mktemp -d)        # mode 700
   tar --zstd -xf <snapshot>/TatweerXR_LiveOps.tar.zst -C "$R"
   rsync -a --delete "$R/TatweerXR_LiveOps/player/" /data/Raffiq/TatweerXR_LiveOps/player/
   rm -rf "$R"
   ```
3. If the project was replaced, restore it from `TatweerXR_project.tar.zst` the same way (private temp folder, `rsync -a --delete`, excluding `Library/`). Library rebuilds itself.
4. `scripts/liveops.sh start`. Check `curl http://127.0.0.1:8600/api/status` shows `"robot": true`.

The release step will add its own pre-release snapshot of the then-current production and a rehearsal of this procedure (P7).

## Production release, 2026-11-28 (approved by the user)

Production (`/data/Raffiq/TatweerXR_LiveOps/player/`) was switched twice with `RemasterPipeline/release/release.sh --production`
(pre-release snapshot of the replaced player, stop, install, file-by-file verification against the RC's SHA256SUMS, start,
wait for `"robot": true`). The gateway, web client, scripts and network setup were not changed. Snapshots (folder mode 700):

| When | Installed | Replaced player saved as (in `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_release/`) |
|---|---|---|
| 22:47 | RC3 `Staging/rc-20261128-rc3` (commit 04559c2, bilingual signs) | `pre-release-20261128_224733-player.tar.zst` = **the original pre-remaster player** |
| 23:08 | `Staging/rc-20261128-en` (commit 1b2107b, English-only signs) — **live** | `pre-release-20261128_230758-player.tar.zst` = RC3 |

Rehearsed on a simulated copy first (`docs/uae-remaster/qa/rollback-rehearsal.md`: install 6 s, restore 2 s, byte-identical).

**Back to the original demo:**
```
RemasterPipeline/release/rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production \
  --snapshot /data/Raffiq/TatweerXR_Snapshots/20261128_pre_release/pre-release-20261128_224733-player.tar.zst
```
It stops the service, restores the player in a private temp folder with `rsync --delete` (player logs untouched), verifies
every file against the snapshot's manifest, starts the service and waits for the robot node.

## Release candidate rc-20261129-ops (carries Live Ops code; NOT installed until the owner approves)

`Staging/rc-20261129-ops`: player from commit a2a5538 (site display name "UAE Oil Refinery") and six Live Ops code files from
d1c4808 (`code/`, checksums in `CODESUMS`; list in `RemasterPipeline/release/code-files.txt`): gateway.py, extras.py,
web/js/net.js, voice.js, xr.js, docs/protocol.md. `release.sh` now also snapshots the production copies of those files
(`pre-release-<ts>-code.tar.zst` + `.files` + `.added`) and installs them in the same stop window; `rollback.sh
--code-snapshot <that tar>` restores them (and removes files the release added). Rehearsed 2026-11-29 13:30 on a simulated
copy: install 6 s, rollback 9 s, player and code byte-identical to production afterwards.

Once it is installed, rolling back takes **both** snapshots of that release (player + code). Going all the way back to the
original demo = the original player (`pre-release-20261128_224733-player.tar.zst`) **plus** that release's code snapshot.

## Production release, 2026-11-29 14:24 (approved by the user: "test, then switch")

After the 13:54 workstation reboot left the service stopped, the full regression ran on the new version (`Captures/p6-ops2`:
missions 6/6 on all sites, identical to p6-rc2; stop/pick/ptz pass; assistant 1391/0, insights 44/0, report 544; the three
mission scripts exited 1 only when writing their scratch JSON, fixed in tests/mission.py), the RC was rehearsed on a copy
(released and rolled-back players both ran on staging), then `release.sh --production` installed
`Staging/rc-20261129-ops2` (player a2a5538 "UAE Oil Refinery" + 7 Live Ops code files from 1986beb). Verified: robot up,
NVENC 2880x1800 @ 60 std, code on disk = CODESUMS, 0 player-log and gateway errors.

| Saved before the install (`/data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/`) | What it is |
|---|---|
| `pre-release-20261129_142400-player.tar.zst` | the player live since 2026-11-28 23:08 (rc-20261128-en, English-only remaster) |
| `pre-release-20261129_142400-code.tar.zst` (+ `.files`, `.added`) | the Live Ops code files as they were (old control room, gateway, assistant) |

**Back to yesterday's state (English remaster, old code):**
```
RemasterPipeline/release/rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production \
  --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_142400-player.tar.zst \
  --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_142400-code.tar.zst
```
**Back to the original pre-remaster demo:** same command with
`--snapshot /data/Raffiq/TatweerXR_Snapshots/20261128_pre_release/pre-release-20261128_224733-player.tar.zst` (keep the
`--code-snapshot` above).

## Production release, 2026-11-29 15:28 — VR focus streaming (approved by the user: "switch it when tests pass")

`Staging/rc-20261129-vr`: player f2d3e2f + 9 Live Ops code files from 09f12b6. Regression `Captures/p6-vr` all exit 0 (missions
6/6 on all sites, pick, ptz, stops, assistant 1391/0, insights 44/0, report 544), rehearsal passed. Verified: robot up, NVENC
2880x1800 @ 60 std (vr switches on with a headset session), UAE Oil Refinery, code = CODESUMS, 0 errors.

**Back to the 14:24 version (fixes, no VR focus):**
```
RemasterPipeline/release/rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production \
  --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_152830-player.tar.zst \
  --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_152830-code.tar.zst
```
Further back: apply the 14:24 section's commands after this one (code snapshots chain: 152830 restores the 14:24 code,
142400 restores the original code).

## Production release, 2026-11-29 15:54 — steadier VR focus window (approved by the user: "exited VR, switch it")

`Staging/rc-20261129-vr2`: same player f2d3e2f, code 059ac66 (focus window holds still inside 10°/7° of the gaze; ptz ignores
hand tremor < 1.5°). Staging check: trembling head -> 1 window centre over 135 frames; 30° turn -> one move. Verified: robot
up, NVENC, std 60 (vr with a headset), code = CODESUMS, 0 errors. Back to the 15:28 version:
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_155439-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_155439-code.tar.zst`

## Production release, 2026-11-29 16:36 — 160° VR focus window (approved by the user: "switch it")

`Staging/rc-20261129-vr3`: player 08fbdaf (3 focus cameras, 160 x 64° at 22 px/°, vr 3840x2160 @ 30, 26 Mbit/s), code c78c5db
(window re-centred only beyond 25° across / 10° up-down, 5° grid). Checks: registration <= 0.06° at 5 points, 1 window centre
through head tremor, 30 fps at 21-24 ms, smoke (ADNOC mission 6/6, pick 3/7 as before, stop link/manual), rehearsal passed.
Back to the 15:54 version:
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_163642-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_163642-code.tar.zst`

## Production release, 2026-11-29 23:27 — VR jolts fixed (approved by the user: "switch ue" = switch it)

`Staging/rc-20261129-vr4`: player ab9a242 (marks carry frame connection + index; surround every frame in vr) + code 5d54231
(gateway pairs encoded frames with their marks by encoder index; headset summary reports picture cadence). Checks: vrjitter3
(0 misplaced frames over 18 window moves, surround moving on 259/261 driving frames), vrfocus3 (registration <= 0.06°),
regression `Captures/p6-vr4` (all pass; test_insights timing check re-run 44/0 x3), rehearsal passed. Verified: robot up, NVENC
2880x1800 @ 60 std, UAE Oil Refinery, code = CODESUMS, pairing 0 stale / 1 not returned (the encoder's first frame) / 0 unpaired,
no new errors. Back to the 16:36 version (vr3):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_232723-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261129_232723-code.tar.zst`

## Production release, 2026-11-30 13:36 — Real robot inside Live Ops (approved by the user: "switch it")

`Staging/rc-20261130-real1`: same player ab9a242; code e571592-era files (15): the vr4 set plus `gateway/realrobot.py`
(relay `/real/ws` to the Real Robot station on 127.0.0.1:8720), `web/real.html`, `web/js/real.js`, `web/js/realxr.js`
(new), `web/index.html`, `web/app.css` (Real robot button, headset entry choice, header fit). Checks: regression
`Captures/p6-real1` all pass, staging integration 10/10, relay + headset scene 16/16 (mock robot), rehearsal passed
(rollback 8 s, added files removed). Verified: simulator NVENC 60 fps std, code = CODESUMS, no gateway errors; Real Robot
page through https://<tailnet>:8643/real.html live with the physical robot. The workstation station was restarted with it.
Back to the 2026-11-29 23:27 version (vr4):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_133633-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_133633-code.tar.zst`

## Production release, 2026-11-30 13:57 — Real robot in the headset: keypad, remembered headset, switch robots (approved: "switch it")

`Staging/rc-20261130-real2`: same player ab9a242; code from 9d22b4d (15 files). Fixes the field report "can't take control in
VR" (the control-code question was a flat dialog, invisible in the headset): keypad on the headset console, device
remembered after one right code, "Switch to simulated robot" on the Real console and "Real robot" in the simulator's
headset menu. Checks: relay + headset 22/22, staging 11/11, page 12/12, rehearsal passed. Verified: simulator 60 fps,
code = CODESUMS, no gateway errors, headset scene through https://<tailnet>:8643 live. Station restarted with it.
Back to the 13:36 version (real1):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_135732-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_135732-code.tar.zst`

## Production release, 2026-11-30 14:21 — Real robot: drive over a jittery link, speed steps and status log in VR (approved: "switch it")

`Staging/rc-20261130-real3`: same player ab9a242; code 69ce514 (15 files). Field report 14:02-14:05: "can't drive, huge latency"
(stick input dropped as late on the hotspot link, refusal named the stick). Checks: unit 29, drive/command 32, page 12,
relay + headset 24 (mock robot), staging 11/11, rehearsal passed. Robot bridge updated in its own folder the same minute.
Back to the 13:57 version (real2):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_142051-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_142051-code.tar.zst`

## Production release, 2026-11-30 16:12 — Real robot: H.264 video, start ramp, next-step guidance, speed steps (approved: "switch it")

`Staging/rc-20261130-real4`: same player ab9a242; code from d8a8d52 + installer follow-up (15 files). Field request "smoother,
steadier, user friendly": the page decodes the robot's H.264 camera streams (WebCodecs; JPEG fallback for screens without
it), shows one next-step line, sent vs measured speed, speed −/+ on the headset console; binary points and a change-only
status log keep the link free. Robot bridge (encoders, ladder, ramp 0.8 m/s² up / instant stop) was already updated in its
own folder. Checks: unit 30, drive/command 32, page 12, relay + headset 24, staging 11/11, rehearsal passed (rollback 7 s).
Verified on production through https://<tailnet>:8643/real.html: served files = RC, simulator NVENC 60 fps, physical robot
front 7 fps 0.15 s old, rear 7.5 fps 0.24 s old, 50 ms round trip (one 2 s stall while the hotspot link dropped 60% of packets).
Back to the 14:21 version (real3):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_161228-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_161228-code.tar.zst`

## Production release, 2026-11-30 17:45 — Real robot in the simulator's own cockpit (approved: "switch it")

`Staging/rc-20261130-real7`: same player ab9a242; code 9963f5e (16 files, new `web/js/realpanels.js`). The real robot's headset
view runs the simulator's Deck: front camera main, rear optional, PTZ in the centre (not connected yet), dock exception shown.
Supersedes real5 and real6, which were never released. First attempt 17:43 was refused by release.sh (a Mac page was open);
released at 17:45 with nobody connected, no override used. With it: robot bridge updated 17:42 (PTZ off), station restarted
17:43, both after a check that nobody was driving or docking. Checks: unit 42, drive 37, page 15, relay + headset 35 (mock
robot and mock PTZ), staging 11, rehearsal passed (rollback 8 s). Not repeated: the P6 mission regression. Not tested: the
Quest, driving on the new bridge, a real PTZ picture. Verified on production through https://<tailnet>:8643 (watch only):
served files = RC, page live, front 7 / rear 7.5 fps, 0.16 / 0.23 s old, simulator up, no gateway errors.
Back to the 16:12 version (real4; the updated bridge and station were seen working with it):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_174540-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_174540-code.tar.zst`

## Production release, 2026-11-30 19:36 — Real robot: full-HD video (approved: "sharper video", "switch it")

`Staging/rc-20261130-real8`: same player ab9a242; code 027fdd6 (16 files; page change: `web/js/realxr.js`). With it the robot
bridge (19:35, drive and commands on, PTZ picture on, PTZ movement off); the station was not restarted. Both after a check that
nobody had control, was docking or was in a headset. Checks: unit 47, read-only 18, drive 37, page 15, link 7, quality 7, relay +
headset 35 (mocks), rehearsal passed (rollback 8 s). Not repeated: staging integration and the P6 mission regression.
Not tested: the Quest, driving on this bridge. Measured on production, watch only, 150 s: front 1920x1080 10.0/s 0.10 s old,
rear 1280x720 10.0/s 0.09 s, PTZ 1280x720 5.0/s 0.09 s, live 100 %, nothing frozen, round trip 5 ms, 844 kB/s over the robot's
Wi-Fi, 0 Wi-Fi crashes (on TASOM 5220), encoders about 22 % of one of the robot's 16 cores, bridge 38 % of one.
Back to the 17:45 version (real7; only the page needs it):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_193605-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261130_193605-code.tar.zst`

## Production release, 2026-12-01 10:35 — Headset centres itself on whoever wears it (approved: "switch it and robot restarted")

`Staging/rc-20261201-real9`: same player ab9a242; code 3fb2aeb (17 files, new `web/js/centre.js`; changed xr, realxr, real, app).
Simulator and real robot. Nobody was connected; no override used. Robot: restarted by the owner, TASOM 5180 MHz (Wi-Fi settings
not touched), bridge started 10:36 with yesterday's code (027fdd6), drive and commands on, PTZ picture on, PTZ movement off.
Checks: rules 16, both cockpits against a pretend headset 38 (simulator with its real stream on staging), relay + headset 35,
page 15, staging 11, rehearsal passed (rollback 8 s). Not repeated: P6 mission regression. Not tested: a Quest. Verified on
production through https://<tailnet>:8643: served files = RC, 4 of 4 put-ons centred on each robot (pretend headset; real robot
watch only), front 1920x1080 10/s 0.15 s old, rear 1280x720 10.5/s, PTZ 5.5/s, round trip 4 ms, simulator up, no errors.
Back to the 2026-11-30 19:36 version (real8):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_103541-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_103541-code.tar.zst`

## Production release, 2026-12-01 12:15 — Real robot: path lines, drive view, mirror, one button (approved: "switch it")

`Staging/rc-20261201-real10`: same player ab9a242; code f892827 (18 files, new `web/js/guide.js`; changed real.html, real, realxr,
realpanels, xr). Nobody was connected; no override used. Robot bridge 12:14 (camera_models in hello; zone.py unchanged; drive and
commands on, PTZ picture on, PTZ movement off) after a check that nobody had control or was docking. Station not restarted.
Checks: geometry 30, path and one-button 25, relay + headset 36, centring 38 (simulator with its real stream), rules 16, drive
37, page 15, link 7, read-only 18, staging 11, zone 32 and PTZ/ladder 15 unit tests, rehearsal passed (rollback 8 s). Not
repeated: P6 mission regression, quality. Not tested: a Quest, real driving, the lines on the live robot (it was lying: hidden
as designed). Verified through https://<tailnet>:8643, watch only: served files = RC, both robots centred, camera models
received, front 1920x1080 10/s 0.07 s old, rear 1280x720 10.5/s, PTZ 5/s, round trip 5 ms, simulator up, no gateway errors.
Back to the 10:35 version (real9; works with the new bridge):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_121510-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_121510-code.tar.zst`

## Production release, 2026-12-01 13:48 — Real robot: a slow headset link no longer freezes the view (approved: "switch it")

`Staging/rc-20261201-real11`: same player ab9a242; code 4bdeaf2 (18 files; page change: `web/js/real.js`). With it the workstation
station was restarted (13:47). The robot bridge was not touched. Nobody was connected, in control or docking. Field report 13:07:
"frozen, can't connect and control" (Quest through the Mac on another network, 6.8 Mbit/s, 3.86 MB queued). Checks: screen link
12 (old code fails it: pictures 21 to 62 s old, control unanswered for 12 s), headset 36, guide 25, read-only 18, page 15,
staging 11, link 7, rehearsal passed (rollback 8 s). Not repeated: centring, drive, quality, P6. Not tested: a Quest. Verified on
the LIVE robot through https://<tailnet>:8643 with the connection throttled (watch only): full speed 0.12 s old, 6.8 Mbit/s
0.36 s (full HD), 2 Mbit/s 0.12 s (960 wide, worst 0.96), live 100 % throughout; path lines and drive view seen live.
Back to the 12:15 version (real10): restart the station from f892827 as well, or leave it (it works with the old page, unpaced):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_134803-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_134803-code.tar.zst`

## Production release, 2026-12-01 16:37 — Real robot: 300 mm front and rear, shared picture quality, Mac reconnect (approved: "switch it", "finish it and switch it now")

`Staging/rc-20261201-real13`: same player ab9a242; code 50933af (19 files, new `scripts/controlroom-mac.sh`). real12 was never
released (stuck at 320 wide after 0.6 s hiccups) and must not be. Robot bridge 16:37 (stop zone 0.30 m front, rear, sides; drive
and commands on, PTZ picture on, PTZ movement off); station restarted 16:37; nobody in control, guard passed; no override used.
One screen was watching. Checks: zone 34 and PTZ units, drive 37, link 7, page 15, read-only 18, screen link 12, network change
11, share 11, Mac 20 (pretend Mac), rehearsal (rollback 8 s). Not repeated on the final code: headset relay, guide and centring in
the browser, quality, P6. Not tested: a Quest, a real Mac, stopping distance on the robot. Live 16:38 to 16:39 (watch only): front
1920x1080, 0.1 s old, zone 0.3/0.3.
KNOWN FAULT, live: the station's `tell_feeds` task died at 16:43:14 (`Feed.tick`: ceiling is None while pressed, TypeError). Until
the station restarts the robot uses its old quality ladder (80 changes 16:43 to 16:47). The same error is in the station logs of
the network-change run (16:30:55, counted 11/11) and screen-link rerun (16:49:34): those passes do not prove the new logic. The
owner checked at about 16:53, found it fine and postponed the fix. The drive gate and the stop zone run on the robot, not here.
UNCOMMITTED in the checkout: `RealRobot/station/realrobot_station.py` (pacer stays with one screen) and `tests/test_pacer.py`; a
station restart from this checkout loads it, and the crash is still in it.
Back to the 13:48 version (real11) also needs the old bridge (f892827: 0.5 m zone) and station (4bdeaf2):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_163701-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_163701-code.tar.zst`

## Production release, 2026-12-01 17:55 — Outsiders' screen: mirror.html shows what the person in the headset sees (approved: "switch it")

`Staging/rc-20261201-real14`: same player ab9a242; code 769cfc4 (22 files; new gateway/mirror.py, web/mirror.html, web/js/mirror.js).
Nobody was connected, guard idle, no override. Robot bridge and station not touched (the known station fault of real13 is still
there). Checks: outsiders' screen 32 (mock robot; with the gateway rule removed in a copy a screen could stop the mock robot),
simulator on staging 12, headset relay 36, centring 37, path lines 25, page 15, rehearsal (rollback 7 s). Screen link 11 of 12: the
failure is the station fault. Not tested: a Quest, a real TV, the headset's frame rate. Staging could reach the live station
(17:29:57 to 17:30:17, watching only): closed in staging.sh.
Back to the 16:37 version (real13; works with the same bridge and station):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_175447-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_175447-code.tar.zst`

## Production release, 2026-12-01 18:35 — Real robot: AI companion (approved: "switch it")

`Staging/rc-20261201-real15`: same player; code 12ead1c (24 files; new gateway/companion.py, web/js/companion.js). Robot bridge and
station not touched. Uses the shared Ollama (qwen3-vl:8b) and a private SearXNG (127.0.0.1:8891, ~/.local/share/tatweerxr/searxng,
start.sh; not started after a reboot). Checks: rules 10, headset relay 36, outsiders' screen 32, page 15, path lines 24 of 25 (the test
page has no /real/assist), companion 11 of 13 (cone unsure, plant "palm leaf"; before the last fix). Not tested: a Quest, the microphone.
Back to real14: `rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_183451-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_183451-code.tar.zst`

## Production release, 2026-12-01 19:10 — Real robot: 3D box and floating card; station fix (approved: "release above request with fine tune everything overall")

`Staging/rc-20261201-real16`: same player; code bdc17b9. Station restarted from the same commit (fixes the tell_feeds crash, stays with one
screen). Robot off, bridge untouched. Checks on final code: companion 19 of 20 (far cone: says not sure), relay 36, outsiders' screen 31
of 32 (the mock had stopped, pictures 0.01 % apart); just before the last visual changes: drive 37, link 7, page 15, guide 25, screen link
13, network change 12, share 12 (these now fail on any station error). Not tested: a Quest, the real robot.
Back to real15 (works with this station): `rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_190955-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261201_190955-code.tar.zst`

## Production release, 2026-12-02 19:59 — 12 GITEX sectors + streaming fixes (approved: "switch it")

`Staging/rc-20261202-stream1`: player 325ea2d (15 sites, same player as rc-20261202-gitex1, which was never released on its own);
code 58431a8 (39 files; new web/js/diag.js). Encoder buffer 66 ms, NVENC p1, delay-based link fitting, diagnostics overlay
(` key, /api/diag), headset refresh/missed-frame reports. Old encoder behaviour without a rollback: set TATWEER_VBV_MS=0
TATWEER_NVENC_PRESET=p4 TATWEER_QUEUE_MS=0 for the gateway. Nobody was connected. Robot bridge and station not touched.
Checks: rehearsal (rollback 10 s), production after the switch: 58 fps, p1 / 1188k buffer, 15 sites, operator page
decoding 60 fps at 17 ms, real.html and mirror.html load without errors; stream matrix and soak in docs/streaming/README.md.
Not tested: a Quest.
Back to real16 (2026-12-01 19:10):
`rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261202_195909-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261202_195909-code.tar.zst`

## Production release, 2026-12-03 11:41 — rc-20261203-photo1: GITEX photoreal pass on 02/05/09/11/12 (approved: "switch it")

Player commit c7772fb (docs 16a9e9c), 223 files, installed identical to the RC; snapshot + verify 18 s, install 7 s.
Checked on production: sectors 09, 05, 02, 11, 12 load in 0.1–0.5 s at 60 fps (frame work 8.9–12.2 ms), operator
page without errors; production returned to its default site (UAE Oil Refinery), 0 clients. Rehearsal: rollback 12 s,
byte-identical. Details: `docs/gitex/photoreal/README.md`.

Rollback (returns to rc-20261202-stream1):
```
RemasterPipeline/release/rollback.sh --target /data/Raffiq/TatweerXR_LiveOps --production \
  --snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261203_114113-player.tar.zst \
  --code-snapshot /data/Raffiq/TatweerXR_Snapshots/20261129_pre_release/pre-release-20261203_114113-code.tar.zst
```
