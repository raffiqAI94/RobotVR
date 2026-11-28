# Tatweer Live Ops · remote robotic inspection with an AI copilot

A live demonstration built on the three Tatweer XR v8 scenes (ADNOC refinery, Civil Defence station, Police traffic district).

- **The workstation plays the remote site.** A simulated inspection robot patrols the scene, reads instruments, detects a staged incident and streams four cameras at once.
- **The MacBook is the control room.** Its screen is the wall display: live cameras, mission, assets, incident, AI assistant, report.
- **The Quest 3 puts the operator on the robot.** The live view surrounds them; they look around freely, drive with a stick, point at equipment to inspect it and talk to the assistant.
- **Tailscale is the site link.** Video, telemetry, voice and commands travel over the tailnet. Nothing listens on the office LAN.

The v8 scenes, scripts and the Quest build are not modified. Live Ops is a separate module that only starts when asked for.

```
 ROBOT SITE (this workstation)                              CONTROL ROOM (MacBook + Quest 3)
 ┌────────────────────────────────────┐                     ┌──────────────────────────────────┐
 │ Unity robot node (Vulkan, RTX)     │  Tailscale tunnel   │ Wall display in Chrome           │
 │  surround + inspection + thermal   │ ──────────────────▶ │ Headset view in the Quest browser│
 │  + overwatch cameras in one stream │ ◀────────────────── │  look · drive · point · talk     │
 │ Gateway: NVENC H.264, AI assistant,│  commands, voice    └──────────────────────────────────┘
 │  mission records and reports       │
 └────────────────────────────────────┘
```

## Start the site (workstation)

```bash
/data/Raffiq/TatweerXR_LiveOps/scripts/liveops.sh start
```

It starts the gateway and the robot node, waits for the stream and prints the command for the Mac. `liveops.sh status`, `stop`, `restart` and `logs` do what they say. Options: `--quality ultra|std|low`, `--attract` (unattended loop), `--tour` (cycle the three sites), `--window`, `--software`.

The workstation desktop must be logged in. The robot node renders headless on the RTX GPU through Vulkan.

## Connect the control room (MacBook)

With Tailscale connected on the Mac, run the line `liveops.sh` printed:

```bash
curl -fsSL http://100.81.75.12:8600/connect.sh | bash
```

It opens an SSH tunnel to the workstation and the wall display in Chrome at `http://localhost:8600`. `… | bash -s stop` closes it. Browsers only allow hardware video decoding, the microphone and WebXR on a secure origin; `localhost` counts as one, and so does the gateway's HTTPS address `https://100.81.75.12:8643` (self-signed: *Advanced* → *Proceed* once).

**Getting the Quest 3 in.** The **Connect headset** button on the wall display walks through it and shows the address to type. Three ways:

1. **Wi-Fi, no cable.** Quest on the same Wi-Fi as the Mac; open the `https://192.168.x.x:8643` address the connect script printed.
2. **USB cable.** Needs `adb` on the Mac and *Allow USB debugging* accepted in the headset. Run the connect line again with the cable in, then open `localhost:8600` in the Quest browser.
3. **Tailscale on the Quest.** Open `https://100.81.75.12:8643`.

In the headset choose **Enter the site (VR)**, or **Mixed reality window** to keep the room visible around a wide window onto the site. Allow the microphone when the browser asks; without it everything works except talking to the assistant.

An open page reloads itself when the site serves a newer build (never during a headset session).

## The headset: you are on the robot

| Control | Action |
| --- | --- |
| **Head** | Look around. The surround picture is fixed to the robot and rendered by the headset itself, so looking is instant |
| **Left stick** | Drive like a vehicle: forward / back, left / right turns the robot. Touching it takes manual control. **Press the stick in to stop the robot at once** |
| **Trigger** (either hand) | Point at equipment, a label or a button and pull to select or press |
| **Right hand** | The inspection camera on the monitor follows where you point; once something is selected it tracks that instead |
| **Right stick** up / down | Zoom the inspection camera. Click to reset |
| **Left grip** | Talk to the assistant: tap and speak (it hears when you have finished), or hold while speaking. Tapping also interrupts it |
| **Right grip** (hold, pointing at a panel) | Move the panel; while holding, the right stick makes it larger or smaller |
| `A` | Acknowledge the alert, then dispatch. With no alert: take a photo |
| `B` | Monitor: inspection camera / thermal / overwatch |
| `X` | Autopilot / manual |
| `Y` | Recentre the cockpit in front of you |
| **STOP** (console bar, always first) | Stops the robot at once; the same place shows **RESUME**. The incident flow keeps running |

Below the horizon sits one dashboard row, like a vehicle's: **map** with the gas and ambient sensors, **mission** (checklist or site log, autopilot, return to dock), the **camera monitor** with the console bar (STOP, control, monitor source, photo, more), the **asset card** (or the incident, the list of monitored assets, or the mission summary at the end), and the **assistant**. A status bar sits above the horizon; it turns red on an alert, red with ROBOT STOPPED when stopped, and grey with the reason when the link or the video drops.

**Floating cards and panels.** Selecting equipment opens a compact card floating beside it in the world, with its reading, trend and the next action; × closes it. Every dashboard panel has a handle on its top edge: point at it and hold the right grip to move the panel anywhere around you (the stick resizes it), × closes it, and **More → Panels** reopens it or resets the layout. The layout is remembered on the headset.

The **More** menu holds the three sites, the **camera view** (*Full 360° view* all around the robot, or *Current view*: the front 220°, sharper), new mission, stop/resume, spoken guidance, hands-free answers, the panels, controls help, recentre and exit. The camera view can also be switched by voice ("full 360 view", "current view") and in the presenter controls; it applies to every screen.

Preview the headset view on any screen: `http://localhost:8600/?simxr=vr` (drag to look, click to press; `&welcome=0`, `&az=`, `&el=`, `&fov=`). `?simxr=ar` previews the mixed-reality window.

## The wall display

| Area | What |
| --- | --- |
| Left | Mission checklist and controls, robot telemetry and gas sensors, site map (click an asset to select it) |
| Centre | The live picture with labels, alert banner and status line; below it the four cameras (inspection, thermal, surround, overwatch): click one or press `1`–`4`. Then the site log and evidence photos |
| Right | **Asset** card (reading, band, trend, work order, actions), **Incident** (timeline, acknowledge, dispatch), **All assets**; below it the **AI assistant** |
| Header | Sector and site tabs, link quality, **Stop robot / Resume robot**, **Report**, **Connect headset**, presenter controls |

Selecting equipment also opens a compact **floating card** beside it in the picture (× or `Esc` closes it); the full card stays on the right. The stage has zoom, centre and photo buttons in its corner. Panels can be **folded** with the chevron in their header (remembered on that screen).

While someone is in the headset the centre picture switches to the surround camera and follows what they look at (presenter controls can turn that off). On the surround camera, drag to look around and click to select.

Keys: `H` stop / resume the robot · `W A S D` drive · arrows aim · `+ −` zoom · `1`–`4` cameras · `Enter` acknowledge / dispatch · `Space` photo · `I` inspect · `G` go to · `M` autopilot / manual · `Esc` clear selection · tap or hold `V` to talk · `/` type to the assistant · `P` presenter controls · `F` full screen.

A second screen for the audience can open `http://localhost:8600/?view=1`: same picture, no controls.

## The AI assistant

It runs on the site workstation (speech recognition, answers and voice are all local; nothing leaves the tailnet). It always answers from the robot's live state.

- **Talk**: tap the left grip in the headset (or `V`, or the red button on the wall display) and speak; it hears when you have finished. Holding works too. Or type. A spoken command is transcribed in under a second; the answer starts playing after one to two seconds and continues sentence by sentence.
- **A conversation, not commands**: when something needs a decision it asks ("Transfer gallery P-203 is out of band. Shall I open a work order?") and listens for the answer by itself; "yes" carries it out. *Hands-free answers* can be switched off.
- **Interrupt it**: tap the grip, press *Stop talking*, or say "quiet" / "stop talking".
- **Emergency stop by voice**: "stop the robot", "emergency stop", "halt"; then "resume".
- **Guidance**: it briefs a visitor entering the headset, announces checkpoint results, alerts and what to do next. *Spoken guidance* switch on the wall display, or in the headset menu; for an unattended loop it is best off.
- **One voice in the room**: the headset speaks when someone is in it, otherwise the wall display does.
- **Fallbacks**: if the assistant is not running, its panel says so and every control still works; if the microphone is refused, it says so and typing still works.
- **In a noisy hall**: when it listens by itself after a question, words not meant for it are ignored. With loud talkers right next to the operator (measured: hall noise within 10 dB of the operator's voice) prefer holding the grip while speaking, and switch *Hands-free answers* off.
- **No cloud, no free-form model**: answers come only from the live site data and a short product brief, so it does not invent readings. A local language model was tested for open questions and left off because it stated things that were not true.

What it understands (natural variations and imperfect transcripts are fine):

| Topic | Examples |
| --- | --- |
| Situation | "status" · "anything need attention?" · "which assets are out of band?" · "what's next?" · "battery" · "gas levels" |
| An asset | "what is the reading on the pump?" · "tell me about V-107" · "is the exchanger ok?" · "how far is the tank?" · "show me the tank" |
| Movement | "go to the pump" · "start the patrol" · "stop" · "take manual control" · "return to dock" · "restart the mission" |
| Inspection, maintenance | "inspect it" · "take a photo and flag it" · "open a work order" · "start the service" · "verify the repair" |
| Incident | "acknowledge" · "dispatch the crew" · "what happened?" · "what should I do?" · "is the crew on the way?" |
| Views | "thermal" · "normal camera" · "drone view" · "zoom in" · "centre the camera" |
| Sites, reports | "switch to civil defence" · "summarise the mission" · "generate the report" |
| Follow-ups, explanations | "and the valve?" · "what about its trend?" · "go there" · "do the same for the dock" · "why?" · "why is it out of band?" · "what does that mean?" · "what would you do?" |
| Trends, comparison, estimates | "is the pump getting hotter?" · "is it stable?" · "what is the worst reading?" · "compare the pump and the exchanger" · "brief me" · "how long until the mission is done?" |
| Tasks it runs for you | "inspect everything that is out of band" · "patrol and tell me when you find something" · "take me through the incident" · "stop" or "cancel" ends any of them |
| Safety, conversation | "stop the robot" · "emergency stop" · "resume" · "quiet" · "yes" / "go ahead" / "no" / "not now" · "repeat that" · "guidance off" |
| Help, visitors | "help" · "how do I drive?" · "who are you?" · "what does this system do?" · "is this real?" · "how would the police use it?" · "where does the AI run?" · "can it connect to a real robot?" |

Assets can be named by label, id, everyday name ("the fire truck"), spoken code ("P fourteen"), "checkpoint three", or "it" for the selected one. "Yes" carries out what it last suggested. English only.

## AI insights and AI vision

- **AI insights** (gateway, every 2 s): for each monitored asset a health score (0–100), risk, trend and rate, a forecast of when it would leave its allowed band at the current rate, how unusual its behaviour is, and the change since the previous patrol. Wall display: the **AI insights** tab ranks the assets by risk, and the asset card carries an AI line. Headset: the asset list is ranked by AI risk and the cards carry the same line.
- **Early warning**: the assistant warns once per asset when a forecast says it will leave its band within about three minutes, before any alarm, and offers to send the robot.
- **AI vision**: the inspection camera's detections (equipment with its live reading, hot spots, vapour or smoke, people, vehicles) are drawn as labelled boxes with confidence on the wall display and the headset monitor, and are attached to every evidence photo.
- **Honest labelling**: the analytics run on the live readings of the digital twin; the detections are simulated in the twin. The assistant says so when asked.

## Inspection, monitoring and maintenance

Every instrument of the site is monitored live, and anything a camera can see can be selected.

- **Inspect**: the robot scans the asset and logs the reading (within about 14 m). **Go to**: it drives itself there and inspects.
- **Photo**: an evidence frame from the inspection camera, attached to the asset and the report.
- **Work order**: *Open work order* → *Start service* → *Verify repair*. The reading returns inside its band after service, and the order closes only when the robot has verified it on the spot.
- **Out-of-band findings**: each site starts with a few instruments outside their band; the robot marks them and recommends a work order.
- **The staged incident** is separate and critical; it uses the alert flow (acknowledge, dispatch, crew on scene, verified, closed):

| Site | Incident | Response |
| --- | --- | --- |
| ADNOC refinery | Transfer pump P-14 bearing over-temperature, vapour at the seal | Dispatch maintenance crew |
| Civil Defence station | Standby generator G-02 smoke and over-temperature | Dispatch fire crew |
| Police traffic district | Incident vehicle A01 engine-bay heat and fuel leak | Dispatch patrol and recovery |

The operator has the robot from the start: it waits at its dock until driven or put on autopilot. An autonomous patrol begins with a 22 s pre-departure check at the dock (`departure` in the site script). For an unattended loop: `scripts/liveops.sh restart --attract`.

Readings evolve: on each site the incident asset degrades from the mission start, so the AI forecast warns about a minute in, the reading leaves its band 15–60 s before the alarm, and the alarm fires when the robot inspects it. Measured on the live robot (ADNOC): AI warning at 1:05, band crossed at 1:20 (as forecast), alarm at 1:39.

**Presenter controls** (`P`): restart mission, jump to incident, clear incident, return to dock, pause/resume, auto-loop, tour, auto-acknowledge, stream quality, operator-view following, sound.

## Reports

Every mission is recorded on the site workstation and produces a structured inspection report: header and mission identity, executive summary with key figures and route plan, findings and recommended actions, results by checkpoint with band gauges, incident record with timeline, work orders, asset condition overview with trends, evidence photos, mission log, sign-off.

- **Report** button on the wall display: the current mission (interim while it runs, final when finished) and every previous mission, each as a page or a PDF.
- `/report/<mission id>` is the page, `/report/<mission id>.pdf` the A4 PDF, `/api/missions` the list.
- The report states on every page that it is a digital twin demonstration.

## The stream

One H.264 stream carries all four cameras as an atlas, so every view is live and in sync (details in `docs/protocol.md`).

| Preset | Frame | Surround | Inspection | Rate | Bitrate | Site-side delay |
| --- | --- | --- | --- | --- | --- | --- |
| `std` (default) | 2880×1800 | 220° × 90°, 13 px/° | 1280×720 | 58–60 fps | 17.5 Mbps | 37 ms |
| `ultra` | 3840×2400 | 17.5 px/° | 1664×936 | 30 fps | 30 Mbps | 69 ms |
| `low` | 2304×1440 | 10.5 px/° | 1024×576 | 30 fps | 8 Mbps | 49 ms |

Measured on this workstation with the GPU shared. If the renderer cannot hold 60 it settles at a steady 30 by itself. A headset that cannot decode fast enough asks for the next lighter preset by itself and logs it. The standard preset needs about 18 Mbps from the site to the control room (the earlier build used 12).

## Rebuild after changing the Unity project

```bash
/data/Raffiq/TatweerXR_LiveOps/scripts/build-robot-node.sh
```

Close the Unity Editor first. The story is data: `Assets/TatweerXR/LiveOps/Resources/LiveOps/<scene>.json` (route, texts, values, sensors, incident).

## Where things are

| Path | What |
| --- | --- |
| `scripts/liveops.sh`, `scripts/controlroom-mac.sh` | Start/stop on the workstation; the script served to the Mac as `/connect.sh` |
| `gateway/gateway.py` | Encoder control, relay, web server |
| `gateway/extras.py`, `assistant.py`, `report.py`, `templates/` | Assistant, mission records, reports |
| `web/` | Wall display (`js/app.js`), headset view (`js/xr.js`, `js/panels.js`), voice (`js/voice.js`) |
| `docs/protocol.md` | Every message between robot, gateway and control room |
| `tests/` | `replay.py` (stand-in site with a recorded mission and an angle-grid test pattern), `assist.py` (talk to the assistant), `shot.py` (screenshots), `ctl.py` (commands, frame grabs), `test_assistant.py`, `test_report.py` |
| `/data/Raffiq/TatweerXR/Assets/TatweerXR/LiveOps/` | Unity module |
| `~/.local/share/TatweerXR/LiveOps/` | Evidence photos, mission records, reports, voice cache |

To see what a headset actually did: `curl http://127.0.0.1:8600/api/clients`. Each page logs the build it runs, and every headset session ends with a summary line (duration, delay, slow frames, decode rate, driving, stick releases, controller dropouts, presses, times spoken to the assistant).

## If something is off

| Symptom | Check |
| --- | --- |
| Mac script says the site does not answer | Tailscale connected on both machines; `liveops.sh status` on the workstation |
| "Open the secure address to see live video" | The page was opened by IP over http. Use `http://localhost:8600` after the connect command, or the `https://` address |
| "Waiting for the robot at the site" | `liveops.sh status`; `liveops.sh logs`. The workstation desktop must be logged in |
| Video stutters or the delay climbs | Presenter controls → Stream quality **Low**. The delay figure in the header shows the effect at once |
| Headset shows a flat page | Press **Enter headset view**, then **Enter the site** |
| Cockpit is behind or beside the operator | `Y` on the left controller, or Menu → Recentre view |
| Assistant does not hear | The microphone was refused: reload the page in the Quest browser and allow it. The assistant panel says so |
| "Link to the site lost" / "Video stalled" on the picture | Nothing to do: the page reconnects and the site restarts the stream by itself; the last picture stays, dimmed. The robot holds position when nobody is in control |
| A headset panel was closed or moved away | More → Panels: reopen it, or *Reset layout* |
| Assistant talks too much | *Guidance* switch off; it still answers questions |
| Encoder falls back to "x264 (CPU)" | All NVENC sessions on the GPU are in use. It still streams; free the GPU for full quality |

## Honest notes

- The site is a simulation. The wall display, the assistant and the report all say so; readings, detections and crews are scripted.
- **Tested on this workstation**: the full pipeline on the real stream, all three sites, the wall display and the headset view in a desktop preview, the surround geometry against an angle grid, the assistant by text, by synthetic speech through the microphone path and through a browser's microphone capture, and the report as HTML and PDF.
- **Not yet tested on the physical Quest 3 or from the Mac**: decoding the larger stream in the Quest browser, comfort while the robot turns, the real microphone in a real booth, the voice as heard by a person. Do one full rehearsal on the real devices and read `/api/clients` afterwards.
- The assistant's speech recognition was tuned with synthetic voices and added noise, not with real accents at an exhibition.
- The logo in `web/assets/` is a redraw of the image sent in chat. To use the official artwork, replace `tatweer-logo-dark.png` (light wordmark for dark backgrounds), `tatweer-logo.png` (for light backgrounds, used by the report) and `tatweer-mark.png` (symbol only).
