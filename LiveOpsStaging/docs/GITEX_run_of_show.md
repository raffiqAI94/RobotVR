# GITEX run of show · Tatweer Live Ops

## The one-line story

A robot inspects a site nobody has to walk into. An operator anywhere puts on a headset and is on that robot: looks around, drives, points at equipment to inspect it, and talks to an AI copilot that knows every live reading. An incident is detected, handled and closed, and the inspection report writes itself.

## What the visitor should take away

| Need today | What they see |
| --- | --- |
| Fewer people in hazardous areas | The robot runs the patrol; the operator is remote |
| Faster, consistent response | Alert → acknowledge → dispatch → verified, timed on screen |
| Inspection evidence and audit trail | Photos, readings against bands, work orders, a signed-off report |
| Skills shortage | An AI copilot that guides a first-time operator by voice |
| One platform across sectors | The same control room on an energy site, a civil defence station, a police district |

Say plainly that the site is a digital twin: it lets us stage a pump failure on demand. The control room, the link, the operator workflow, the assistant and the report are the product.

## Roles and layout

- **Presenter** at the wall display (the Mac, mirrored to the big screen). Runs the story with the mouse and the presenter controls (`P`).
- **Operator / visitor** in the Quest 3, seated or standing with half a metre of clear space. While they are in, the wall display shows what they look at.
- The workstation at the "site" needs nobody.

## Before the doors open (15 minutes)

1. Workstation: `scripts/liveops.sh start`. Wait for `robot true`.
2. Mac: Tailscale on, then the `curl … | bash` line. The wall display opens in Chrome; press `F`. Click once anywhere so sound is allowed.
3. Quest 3: open the address from **Connect headset**, allow the microphone, **Enter the site (VR)**. Press `Y` to centre the cockpit. Say "status" while holding the left grip: you should hear the answer in the headset.
4. Read the delay figure in the header. Under 120 ms is good. If it climbs or the picture breaks up: `P` → Stream quality → Low.
5. `P` → Restart mission. The robot waits at its dock.

## The five minutes

| Time | On the wall | Presenter says | Action |
| --- | --- | --- | --- |
| 0:00 | Inspection camera, mission checklist, map | "This is live from an inspection robot at a process unit. The site is a digital twin on a remote workstation; the link to this control room is real and encrypted." | Press **Autonomous** |
| 0:30 | Robot stops, reads a gauge, checklist ticks green; the assistant announces the result | "It runs the patrol by itself. At each checkpoint it reads the instrument against its allowed band. And it tells us what it found." | None |
| 1:00 | Visitor puts the headset on; the wall switches to their view | "Now you are on the robot. Look around: that is the live site all around you. The assistant will brief you." | Visitor: **Enter the site** |
| 1:30 | Visitor looks around, points at equipment; a card opens | "Point at anything and pull the trigger. Reading, allowed band, trend, work order: the asset's record follows the equipment." | Visitor points at the valve manifold or a vessel |
| 1:40 | The assistant: "Transfer pump P-14 is rising 12 °C a minute; out of band in about 15 seconds. Shall I inspect it?" AI insights tab: the pump at the top of the ranking | "Before any alarm: the AI has seen the trend and warns us. That is the difference between inspection and prediction." | None (it comes by itself on an autonomous patrol, about a minute in) |
| 2:00 | Alarm, red status bar, incident card, AI-vision boxes on the hot spot and the vapour | "And there it is. The robot has found the problem, the camera's AI marks the hot spot, and it waits for a human decision." | For a short visit: `P` → **Jump to incident** |
| 2:15 | Thermal on the monitor | "Thermal confirms it: 96 degrees against a 75 degree limit." | Visitor: `B`, or says "thermal" |
| 2:30 | Acknowledge, dispatch, crew countdown | "It is asking you. Just answer." | The assistant asks "Do you acknowledge?"; visitor says "yes"; it offers to dispatch; "yes" again (or `A` twice) |
| 3:10 | Reading falls, incident closed | "Crew on scene, pump isolated, the robot verifies the reading is back inside its limit. Detection to closure without anyone walking into the unit." | None |
| 3:30 | Visitor drives | "Take the stick. It drives like a vehicle." | Left stick; "go to the storage tank" also works |
| 4:10 | Another sector | "Same control room, different mission: a civil defence station on fire watch, a police traffic cordon." | Presenter clicks a site tab, or visitor says "switch to civil defence" |
| 4:40 | The report | "Every mission ends as an inspection report: an action plan with priorities, the incident timeline, the AI's early warning — 38 seconds before the alarm — the comparison with the last patrol, and annotated evidence. Ready to sign." | **Report** on the wall display, then *PDF* |
| any time | Camera view | "And this is the full 360° around the robot." | Headset: More → *Full 360° view*; or say "full 360 view" |

## Three sectors

| Visitor | Site | The moment |
| --- | --- | --- |
| Energy, industry | ADNOC Refinery | Pump bearing over-temperature with vapour at the seal; the gas reading rises as the robot approaches |
| Civil defence, safety | Civil Defence Station | Standby generator smoking; overwatch shows the plume, thermal the housing |
| Police, city operations | Police Traffic District | Heat and fuel vapour at an incident vehicle inside the cordon |

## A two-minute version

`P` → **Jump to incident** as the visitor arrives. Headset on, look around, alert, "acknowledge", thermal, "dispatch the crew", closure, report.

## Without a headset

The whole story works from the wall display: click equipment in the picture, use the incident panel, type or speak to the assistant (hold `V`), press `3` and drag to look around the surround camera.

## Unattended loop

Workstation: `scripts/liveops.sh restart --attract` (add `--tour` to cycle the sites). Turn the assistant's *Guidance* off for long unattended runs, or keep the Mac's volume low. `scripts/liveops.sh restart` returns to operator control.

## Lines worth having ready

- "How fast is it?" Read the delay off the header. It is measured on every frame, from the robot's camera to this display.
- "Is that a real robot?" "The site is a digital twin, so we can stage a failure on demand. The control room, the link and the workflow are what you would use with the physical robot." The assistant gives the same answer if asked.
- "Where does the AI run?" "On the site workstation: speech recognition, answers and voice. Nothing goes to a cloud service."
- "What does the assistant know?" "The live state of the site: every reading, band, alert and work order. It answers from that, and it can act: drive to an asset, take a photo, open a work order."
- "What if the link drops?" "The robot keeps its patrol and holds on an alert. The control room reconnects by itself and picks up the live state."
- "Can more people watch?" "Yes. Any number of screens and headsets can join; audience screens are view-only."

## If something goes wrong on stage

| What you see | Do |
| --- | --- |
| "Waiting for the robot at the site" | Keep talking. Workstation: `scripts/liveops.sh restart`. The wall display reconnects by itself in about 20 s |
| "Connecting to the site gateway" | The tunnel on the Mac dropped. Run the connect line again |
| Headset shows a flat browser page | **Enter headset view**, then **Enter the site** |
| Cockpit is behind or beside the visitor | `Y` on the left controller |
| Visitor feels unsteady when the robot turns | Hand back to autopilot (`X`), or **STOP** (console bar, the drive-stick click, `H` on the wall display, or "stop the robot"); turning is the only motion they do not make themselves |
| Something must stop now | **Stop robot** in the header (`H`), STOP in the headset, or say "emergency stop". **Resume** in the same place |
| Assistant misheard | Repeat with the asset's short name ("the pump"), or type it on the wall display |
| Assistant talks over the presenter | *Guidance* switch off; it still answers |
| Incident already used this mission | `P` → **Restart mission**, then **Jump to incident** |
| Picture breaks up | `P` → Stream quality **Low** |

## Rehearsal checklist

- [ ] Full five minutes on the real Mac and Quest, on the event network or a phone hotspot
- [ ] Delay figure noted; session summary read on the workstation (`curl http://127.0.0.1:8600/api/clients`)
- [ ] Voice heard in the headset and on the wall display; volume set for the hall
- [ ] Spoken commands tried by two different people with the hall noise you expect
- [ ] Each of the three sites opened once; one report opened and one PDF saved
- [ ] Quality **Low** tried once so you know what it looks like
- [ ] `--attract` loop left running for ten minutes
