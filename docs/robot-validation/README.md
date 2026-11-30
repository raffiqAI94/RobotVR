# TatweerXR vs the physical robot dog: validation report

**Status: interim, 2026-11-30 11:00.** The simulator stage is complete. The robot stages (discovery, stationary tests, low-speed test) have not run yet: the robot's control stack was off and this workstation has no login on the robot computer.

Requirements: `TatweerXR_Robot_Validation_Prompt.md`. Evidence paths are relative to `/data/Raffiq/TatweerXR_Remaster/`. Private addresses, coordinates and credentials are left out on purpose.

## 1. Readiness decisions (interim)

| Question | Decision today | Why |
|---|---|---|
| Can I use stationary live inspection through TatweerXR? | **No, not yet** | TatweerXR has no Real Robot Mode: no live camera on the Quest or operator screen, no PTZ control, no stop telemetry. The robot's own interfaces are not verified yet (stack off). |
| Can I start supervised low-speed VR driving? | **No** | No Real Robot Mode. The simulator's control chain has four gaps that would be unsafe on hardware (section 4). An onboard 0.5 m stop is not yet shown to exist. Who may command the robot over the network is not yet verified. |

Both decisions will be restated after the robot stages.

## 2. What runs today

**It is not one Unity application with two modes.** It is three parts:

| Part | Where | Role |
|---|---|---|
| Unity robot node (headless player) | this workstation | Plays the robot: simulated rover, cameras, readings. Renders every camera into one video frame. |
| Gateway (`gateway/gateway.py`) + encoder (ffmpeg, NVENC) | this workstation | Relays commands and telemetry, encodes the video, serves the web client. Loopback and the Tailscale address only. |
| Web client | operator screen, wall display, Quest browser (WebXR) | Displays the video and panels, captures input. The Quest reaches it over Tailscale or through the Mac relay. |

Production and staging run the same build (player and 9 code files identical to `Staging/rc-20261129-vr4` by SHA-256).

**One controller input, Quest to robot**

| Step | File and line |
|---|---|
| Left stick read with a 0.15 dead zone | `LiveOpsStaging/web/js/xr.js:527`, `:620` |
| Sent as `drive` every 66 ms; one zero on release | `xr.js:655-656` |
| Only pages with the operator role send | `web/js/net.js:36` |
| Gateway decides the role: any page without `?view` is an operator | `gateway/gateway.py:365` |
| Command forwarded to the robot node as a JSON line | `gateway.py:459` (`tell_unity`) |
| Robot node dispatches `drive` | `Assets/TatweerXR/LiveOps/Runtime/LiveOpsNode.cs:316` |
| Stored, then applied each frame; ignored 0.6 s after the last command | `RobotSite.cs:338`, `:786-803` (dead-man at `:792`) |

**One frame, robot to headset and screen**

| Step | File and line |
|---|---|
| All cameras rendered and packed into one frame | `RobotCameras.cs:454` (`RenderFrame`), called at `LiveOpsNode.cs:261` |
| Frame read back and queued with its pose mark | `RobotCameras.cs:580` (`Capture`), `GatewayLink.cs:128`, `:137` |
| Encoded (H.264) | `gateway.py:572` (`encoder_command`) |
| Paired with its mark, sent to each client | `gateway.py:287`, `:338` |
| Decoded in the browser | `net.js:85` (`onBinary`), `:54` (decoder) |
| Drawn on the operator screen / uploaded to the headset view | `web/js/app.js:272`; `xr.js:235` |

**Control authority:** there is none. Every operator page has equal command rights; there is no login, owner or lease (section 4, T3).

**Parts Real Robot Mode can reuse unchanged:** gateway transport, encoder and decoder chain, the screen and headset UI and panels, evidence photos, the report exporter, speech. **Simulation-only parts it must replace:** the Unity classes that produce state and video (`LiveOpsNode`, `RobotSite*`, `RobotCameras`, `EquipmentPicker`) and the simulated "AI vision".

## 3. Simulator: operator workflow

Environment for every row: **simulation** (staging stack, same build as production).

| Requirement | Exact test | Result | Evidence | Next action |
|---|---|---|---|---|
| Movement | Operator drives 3 s | **Verified**: 5.0 m, 15.7° | `Captures/robot-validation/sim/workflow/workflow.json` | — |
| Both displays show the Unity scene | Screenshots of operator screen and headset preview at each step | **Verified** (desktop preview of the headset view) | `…/workflow/*_screen.png`, `*_headset.png` | Repeat on the Quest itself |
| Point and select | Point at an asset's bearing | **Verified with a caveat**: pointing at the pump 35 m away selected the pipe gallery in front of it on the same line of sight | `workflow.json` ("tried") | Acceptable in simulation; on the robot, selection must come from image coordinates |
| Inspect | `inspect` on the selection | **Verified**: reading recorded, out of band, logged | `workflow.json` | — |
| Evidence | `snapshot` | **Verified**: photo E-001 stored and shown on both displays | `…/workflow/evidence.jpg`, `4_inspected_both.jpg` | — |
| Export a report | `/report/current` and `.pdf` | **Verified**: 6 pages; names site, robot, control mode, times; carries E-001; the embedded picture is the captured frame (match 1.0); a SHA-256 of the original is printed; marked "Digital twin demonstration — simulated site and readings" | `…/workflow/report.pdf`, `report_pages_1_5.jpg` | — |
| Simulator inputs cannot reach the real drivetrain | Live sockets of gateway, robot node and encoder; scan of the deployed player; code audit | **Verified**: only loopback connections; no process connected to the robot; no robot address in player or gateway. The legacy teleop client is compiled into the player but no V8 or Live Ops script uses it, and its packaged address is a dead loopback port | commands in section 8 | Repeat the passive check on the robot's `last_command` topic once its stack is up |
| Headset on the Quest | — | **Untested** this pass | — | One Quest session (also closes the open check of last night's jolt fix) |

## 4. Simulator: control authority, stops and frozen feeds

Evidence: `Captures/robot-validation/sim/controltests.json` and `.log` (two runs agree), `…/sim/frozenfeed/frozenfeed.json`, `…/sim/assistant_stop.log`.

| # | Exact test | Measured | Result | What a real robot needs |
|---|---|---|---|---|
| T1 | Operator's commands stop arriving, socket stays open | Robot at rest after 2.2 s and **1.94 m** from 1.9 m/s | Works as designed, **too slow**: 4× the 0.5 m zone | Dead-man on the robot, on the command's own timestamp, with a stop distance inside the zone budget |
| T1b | Is that silent link shown? | `hold` empty; status still "Manual control" | **Gap** | A visible "no operator command" hold |
| T2 | Viewer page sends drive | 0.000 m | **Verified** | — |
| T3 | Two operators drive at once | Second operator's turn replaced the first's forward: 0.00 m, 98° | **Gap** | One driver at a time; others refused and told who drives |
| T3b | Second operator drives while the first is idle | 1.82 m, no hand-over | **Gap** | Explicit take-over, shown on both displays |
| T4 | STOP while driving, stick still pushed | Rest after about 1.0 s; 0.000 m afterwards; `hold=operator` | **Verified** | The same hold on the robot |
| T4b | Camera commands while stopped | Camera does not move | **Note** | PTZ View needs the opposite: base held, camera free |
| T4c | RESUME with the stick still pushed | Moving again after 0.42 s | **Gap** | Neutral stick and a deliberate re-enable |
| T5 | Only operator's connection closes while driving | Rest after 1.0 s, 0.18 m; `hold=link`; event logged | **Verified** | The same on the robot without the gateway's help |
| T5b | New operator connects with the stick pushed | Moving after 0.40 s; hold released by itself | **Gap** | Neutral stick and a deliberate re-enable after any link loss |
| T6 | Typed to the assistant: "Go to the storage vessel" | Robot drove itself 8.2 m in 7 s | **Gap** | Assistant advisory only; no path from it to motion |
| T6b | Typed "stop" to the assistant | Robot stopped after 1.9 s but `paused=False`: not a held stop | **Gap** | "Stop" must be a held stop by a fixed path |
| F-A | Video frozen 7.2 s, stick held at half | Marked "Video stalled" on both displays only after 2.5 s; robot travelled **6.3 m** with no fresh picture; "LIVE" badge and "20 ms" delay stayed on screen; the headset text says the robot holds position while it was driving | **Failed** against the requirement | Frame age always visible; automatic hold when the driving view is stale |
| F-B | Robot node frozen 7.5 s, stick held | Both displays marked stalled; last speed stayed on screen; robot continued at once when it came back | **Gap** | Telemetry age checked separately; re-enable after recovery |
| S-1 | Ask the assistant "Why did the robot stop?" during an operator stop | "The robot is stopped. Say resume to continue." | **Partly**: from structured state, but no cause, source or time; `hold` is never used | A structured stop event with cause, direction, sensor, time |
| — | Regression test of the link hold (`tests/stoptest.py link`) | It sends a message the gateway discards; the robot never held; the script exits 0 | **Test defect** (in every earlier regression run) | Replace with T5 |
| — | Always-visible mode, robot and drive state | Mode and site on both displays; robot name on the screen only; no "drive enabled" indicator anywhere | **Gap** | One status strip on both displays |

## 5. The robot: what is known so far

Environment: **physical robot, passive observation only** (listening and reading published pages; nothing sent).

| Interface | Finding | State |
|---|---|---|
| Robot computer | On the tailnet and on the same local network as this workstation | reachable |
| SSH | Open, key login only | no login for this workstation yet |
| Operator console (two ports) | Answers only to devices on the robot's own network | not reachable from here, by design |
| "TATWEER Command Center" web app | Violations and patrol product; its API is not the motion interface | running |
| Telemetry socket of that app | Pushes to anyone who connects. Only GPS arrived (11 Hz) | control stack **off** |
| Command path, from the app's client code | rosbridge-style messages: velocity on `/b2/teleop/cmd_vel`; enable, ready and last-command topics under `/b2/teleop/`; e-stop, state, reason and reset under `/robot/safety/`; manual take-over under `/robot/control/` | **unverified on the robot** |
| Front and rear cameras | Expected behind the app at `/front/` and `/rear/` | not serving (stack off) |
| PTZ, front/rear LiDAR, left/right ultrasonics, transforms, odometry, collision monitor | No trace in anything published | **unknown** |
| Robot model | Hostname and an old starter kit say AgiBot D1 Max; the bridge uses Unitree B2 topic names | **to resolve** |

**Safety finding to resolve first:** the app's client opens the telemetry and control socket without any login, and the same socket accepts publish and service-call messages. Whether a device on the tailnet could publish a velocity command is not verified. It will be checked by reading the bridge's code and configuration on the robot, never by sending.

Every requirement in sections 2 and 3 of the request that needs the robot (feeds on both displays, PTZ view, 0.5 m zone, stop measurements) is **untested**. For the Quest and operator screen they are also **not implemented** in TatweerXR.

## 6. AI

**What exists in the app:** a rule-based local assistant with local speech. No image is sent to any model. The optional text model is switched off in production. It can command the robot (T6).

**Rehearsal of the requested behaviour**, in a test harness outside the app, local models only (`qwen3-vl:8b` for images, `qwen3:8b` for text), simulator frames and one labelled fixture stop event. Evidence: `Captures/robot-validation/ai/ai_rehearsal.json`, `.log` and the images beside them.

| Case | Result | Observed |
|---|---|---|
| Inspect a selected region | **Verified** (6.0 s) | Described the pipe rack, quoted the partly visible sign text, stated what it could not judge, suggested one closer view |
| Readable label | **Verified** (1.6 s) | Quoted "ASSEMBLY POINT A2" exactly |
| Unreadable label | **Verified** (1.4 s) | "not legible", asked for a closer zoom, no guess |
| Model offline | **Verified** (immediate) | Operator message; selection, frame and notes stay usable |
| Late reply after a camera change | **Verified** as a rule | A result is shown as current only if its selection id matches; otherwise it is filed under its own selection |
| Explain a stop: rear LiDAR, PTZ facing forward | **Failed for free rephrasing** | The text model dropped the direction, sensor and clearance. The fixed message built from the event fields carries them all. The camera line was correctly attributed ("PTZ camera (facing forward): …") |

Conclusion for the design: the stop message shown to the operator is always the fixed one built from the event fields. Model text is optional, checked for the same facts, and discarded when they are missing.

**Untested:** all of this on real robot frames, and inside the app.

## 7. Proposed changes (not applied)

Smallest first. Diffs will follow once the robot's interfaces are known, because several depend on them.

1. **Gateway: control lease.** One operator holds the drive lease; others are refused and shown who drives; explicit take-over. Closes T3, T3b.
2. **Gateway and client: neutral and re-enable.** After a stop, a link loss, a view switch or a take-over, drive is accepted only after a neutral stick and a deliberate enable. Closes T4c, T5b, F-B.
3. **Drive messages carry a sequence number and send time.** Stale ones are dropped. Closes the "delayed command counts as fresh" gap.
4. **Visibility hold.** Frame age shown on both displays; zero drive and a hold when the driving view is older than a set limit. Closes F-A.
5. **Assistant made advisory.** No motion or mode commands from it; "stop" uses the same held stop as the button. Closes T6, T6b.
6. **Structured stop event** in the state (cause, direction, sensor, time, clearance, hold) and a fixed message built from it. Closes S-1.
7. **Real Robot Mode**, as an adapter that speaks the gateway's existing protocol: robot telemetry in, robot cameras into the same video frame (front and rear side by side, PTZ full screen), commands out only through the robot's onboard gateway and collision monitor, never directly to the vendor SDK.
8. **Robot-relative top-down safety view** on both displays: nose, footprint, 0.5 m boundary, sensor coverage, triggered sector, PTZ bearing.
9. Replace the defective link-hold regression test with T5.

## 8. Reproduce

```
cd /data/Raffiq/TatweerXR_Remaster
LiveOpsStaging/scripts/staging.sh start
python3 RemasterPipeline/qa/robot-validation/controltests.py Captures/robot-validation/sim
python3 RemasterPipeline/qa/robot-validation/workflow.py     Captures/robot-validation/sim/workflow
python3 RemasterPipeline/qa/robot-validation/frozenfeed.py   Captures/robot-validation/sim/frozenfeed
python3 RemasterPipeline/qa/robot-validation/ai_rehearsal.py Captures/robot-validation/ai <frame> <sign image> <box> <forward frame>
LiveOpsStaging/scripts/staging.sh stop
# isolation: live sockets of the production processes
ss -Htnp | grep -E "pid=($(cat /data/Raffiq/TatweerXR_LiveOps/run/gateway.pid)|$(cat /data/Raffiq/TatweerXR_LiveOps/run/robot.pid)),"
```

## 9. What is needed next, in order

1. Add this workstation's public key to the robot user's `authorized_keys` and give the username (the robot accepts key logins only).
2. Power the robot's control stack with the robot **standing still and drive disabled**.
3. Read-only discovery over SSH: model, SDK, command gateway and who may command it, cameras, PTZ, LiDAR, ultrasonics, transforms, odometry, stop telemetry, collision monitor, direct SDK callers.
4. Stationary tests with the operator at the robot: feed identity and delay, PTZ limits, the 0.5 m zone at eight positions, the rear-zone case with the PTZ facing forward, fault behaviour.
5. Only if an onboard monitor is shown to stop the base locally: the supervised low-speed test, driven by the operator with the robot's own controller.
6. One Quest session on the simulator.

## 10. Operator improvements (preliminary ranking, from what was observed)

1. **Frame age and an automatic hold on a stale driving view.** The robot drove 6.3 m on a frozen picture while the screen still said "LIVE" and "20 ms".
2. **One always-visible strip: mode, robot, who drives, drive enabled or held and why.** Today the hold reason is never shown and a held stick drives at once after Resume or a reconnect.
3. **Robot-relative top-down view with the PTZ-bearing arrow and the triggered sector.** Nothing shows where the camera points relative to the nose, or where a stop came from.

One-click saving of frames and the sensor event around a stop is the next candidate; it will be ranked after the stop tests on the robot.
