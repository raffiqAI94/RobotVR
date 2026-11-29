# Live Ops v2 — interface contract

Everything that crosses a process boundary. Robot node (Unity) ↔ gateway (Python) ↔ control room (browser, headset).
Angles are degrees. "Nose-relative" means relative to the robot body's heading: azimuth right-positive, elevation up-positive.

## 1. Video: one stream, one atlas

The robot renders several cameras and packs them into **one** frame, so every view is always live and in sync.

```
+--------------------------------------------------+
|                    pano                          |   surround view, equirectangular, full width
|   azimuth -110° (left edge) … +110° (right edge) |   elevation +40° (top) … -50° (bottom)
+----------------------+-------------+-------------+
|                      |   thermal   |     uav     |
|         ptz          +-------------+-------------+   the inspection camera gets the largest tile
|                      |          (unused)         |
+----------------------+---------------------------+
```

- `pano`: fixed to the robot body at the sensor head, never pans. Looking around in the headset is done locally by the headset.
- `ptz`: the pan/tilt/zoom inspection camera (optical zoom, evidence photos, the main picture on the wall display).
- `thermal`: the ptz camera's picture through the thermal pipeline.
- `uav`: the overwatch camera.

Presets (`quality` command, `-liveopsQuality` argument):

| name | frame | pano | ptz | thermal, uav | fps | bitrate |
| --- | --- | --- | --- | --- | --- | --- |
| `ultra` | 3840×2400 | 3840×1440 (17.5 px/°) | 1920×1080 | 960×540 | 60 | 30 Mbps |
| `std` (default) | 2880×1800 | 2880×1080 (13 px/°) | 1280×720 | 800×450 | 60 | 18 Mbps |
| `low` | 2304×1440 | 2304×864 (10.5 px/°) | 1024×576 | 640×360 | 30 | 8 Mbps |

The `layout` object in the `video` message is the source of truth; clients never assume these numbers.

If the renderer cannot hold the preset's rate it may send fewer frames; `video.fps` is the rate actually targeted.

Unity → encoder: raw **NV12** frames (W × H × 1.5 bytes, already upright) on the frame port. Colour: BT.709, limited range.
ffmpeg: `-f rawvideo -pix_fmt nv12 -s WxH -r FPS -i tcp://…` → `h264_nvenc` (same low-latency flags as before), no filters.

`video` message (Unity → gateway → clients), sent whenever the encoder (re)starts:

```json
{"t":"video","w":2880,"h":1800,"fps":60,"kbps":18000,"codec":"avc1.640034","quality":"std",
 "layout":{"pano":{"x":0,"y":0,"w":2880,"h":1080,"az":[-110,110],"el":[40,-50]},
           "ptz":{"x":0,"y":1080,"w":1280,"h":720},
           "thermal":{"x":1280,"y":1080,"w":800,"h":450},
           "uav":{"x":2080,"y":1080,"w":800,"h":450}}}
```

`x,y` are pixels from the top-left of the decoded frame. `az` is [left edge, right edge]; `el` is [top edge, bottom edge]; both linear across the tile.
A client must be layout-driven: a `video` message without `layout` means the whole frame is the `ptz` picture (old streams).

Per-frame mark (Unity → gateway, control channel, sent just before the frame): 
`{"t":"f","n":frame,"ts":capture_ms,"p":ptz_pan,"q":ptz_tilt,"v":ptz_fov,"h":heading,"x":x,"z":z}`
`p`,`q` are nose-relative; `h` is the body heading in the world (0–360); `x`,`z` the robot position in metres.
Robot nodes from 2026-11-29 add `"c":connection,"i":index`: the frame connection to the encoder (counting up from 1 per node
process) and the frame's place in it (from 0). **Pairing:** the gateway matches each encoded frame with its mark by index,
never by counting: the encoder's FLV timestamp is `index / fps` (ffmpeg drops the first frame it reads, so counting put
every frame one mark behind). Marks without `c`/`i` are indexed in arrival order per encoder, ignoring marks captured before
that encoder started. An encoded frame whose mark has not arrived waits up to 80 ms, then goes with the poses of the frame
before. `/api/status` `pairing` counts `stale` marks (earlier encoder), `not_returned` (frames the encoder dropped: 1 per
start), `waited` and `unpaired`.

Binary video message (gateway → client): 40-byte little-endian header `<BBHIdffffff` then one Annex B access unit.
`type=2, flags(bit0 keyframe), reserved, frame, capture_ms, ptz_pan, ptz_tilt, ptz_fov, heading, x, z`.
(`type=1` with a 28-byte header is the old format and is no longer sent.)

**VR focus stream (`quality: "vr"`, 3840x2160 @ 30, 26 Mbit/s).** While a headset session runs, the gateway switches the robot to the
`vr` preset (`{"cmd":"quality","s":"vr","a":1}`; `a:1` = automatic, kept out of the site log) and back to the previous quality
when it ends (gateway `--no-vr-focus` turns this off). The layout gains a `focus` tile, e.g.
`"focus":{"x":0,"y":0,"w":3520,"h":1408,"span":[160,64]}`: a sharp equirectangular window (160 x 64°, 22 px/°: wider than
the headset's view) around where the operator looks; the `pano` tile shrinks to a small surround that only fills the rest. The headset reports its
gaze (`{"t":"head","a":yaw,"b":pitch}`, 20 Hz, nose-relative degrees); the gateway passes it to the robot as the internal command
`{"cmd":"gaze","a","b"}` — only when the gaze is more than 25° across or 10° up/down from the current
centre (then snapped to 5°), so the window stays still through ordinary head movement. Each frame of this stream carries the window centre it was rendered with: frame mark fields
`"fa","fe"`, and binary message **type 3** with a 48-byte header `<BBHIdffffffff` = the type-2 header + `focus_az, focus_el`.
The window covers azimuth `focus_az ± span[0]/2` and elevation `focus_el ± span[1]/2` (centre elevation within ±14°).
Clients draw the `focus` tile over the `pano` at exactly that frame's centre (pages that only know types 1 and 2 ignore type 3).

Frame confirmation (client → gateway, at most every 40 ms, always the newest frame that arrived, decoded or not):
`{"t":"ack","n":frame,"v":1|0}` (`v`: the page is on screen). Frames arrive in order, so it confirms every frame sent before.
The gateway uses it to keep the delay low on a slow link (an SSH tunnel and kernel buffers can hold seconds of video
that the gateway's own queue never sees):
- a page whose oldest unconfirmed frame was sent more than 450 ms (+ its round trip) ago has frames skipped up to the next
  keyframe that it can take in time;
- an operator page on screen that keeps falling behind (5 of 10 s) gets the encoder's bitrate capped at 80 % of what its
  link carries while busy (minimum 1.5 Mbit/s); the cap is raised 25 % at a time after 45 s of keeping up (up to 85 % of
  the measured link, above that every 3 minutes), and lifted when that page leaves or a new headset session starts.
  Hidden pages and pages that stopped confirming (a headset taken off) never set the cap. `stats.cap` and
  `/api/status` (`cap_kbps`, per client `delay_ms`, `received_kbps`, `link_kbps`) show it.
Pages that do not confirm (older builds) are served as before.

## 2. Commands (client → gateway → Unity): `{"cmd":name,"s":string,"a":num,"b":num,"c":num}`

Unchanged: `site`, `tour`, `mode`(s=auto|manual), `select`(s=id or ""), `inspect`, `flag`, `wo`(s=diagnose|service|validate), `goto`, `ack`, `dispatch`,
`snapshot`, `mission`(s=pause|resume|dock|restart), `incident`(s=trigger|clear), `loop`, `autoack`, `quality`, `ptz`(a=pan step, b=tilt step, c=zoom step), `fov`, `centre`, `pick`(a=u,b=v in the **ptz tile**).

Changed / new:

| cmd | fields | meaning |
| --- | --- | --- |
| `drive` | a=forward −1…1, b=turn −1…1 | Always vehicle-style: `a` moves along the nose, `b` turns the body (max 45°/s, eased). No gaze coupling. Times out after 0.6 s. |
| `pickdir` | a=azimuth, b=elevation (nose-relative) | Select whatever lies in that direction from the sensor head (same result as `pick`: instrument card or visual card). |
| `aim` | a=azimuth, b=elevation (nose-relative) | Point the ptz camera there. Ignored while an asset is selected (see below). Counts as operator camera input for 1.5 s. |

Removed (accepted, ignored): `look`, `reref`, `view`, `stereo`.

PTZ behaviour, in priority order:
1. An asset is selected → the ptz camera tracks it and frames it (auto zoom to fit, operator zoom via `ptz` c / `fov` still applies as a multiplier and holds).
2. The robot is inspecting a checkpoint or attending an alert → tracks that target (as today).
3. Recent `aim` / `ptz` input (1.5 s for `aim`, 6 s for `ptz`) → follows it.
4. Otherwise → eases to straight ahead, slightly down, 50° field of view.

## 3. State (Unity → clients, ~10 Hz) — additions only

Existing fields stay. `assets[].az/el/d` are nose-relative bearings from the sensor head and the distance in metres. Add:
- `ptzOn`: id of the asset the ptz camera is tracking, or "".
- `aimAz`, `aimEl`: where the ptz camera points (nose-relative) — same as `pan`,`tilt`, kept for clarity.

## 4. AI assistant (gateway)

Client → gateway (JSON on the control WebSocket):
- `{"t":"ask","text":"…","src":"text"|"voice"}` — a question or instruction in words.
- `{"t":"mic","on":true,"rate":16000}` … binary frames whose first byte is `0x03` followed by PCM16LE mono … `{"t":"mic","on":false}` → the gateway transcribes and treats the result as an `ask`.
- `{"t":"guide","on":true|false}` — spoken guidance on/off.

Gateway → every client:
- `{"t":"assistant","id":n,"role":"user"|"assistant"|"guide","text":"…","audio":"/voice/<file>"|null,"ms":duration,"ui":[…],"from":client_device}`
  `ui` lists things the screens should do themselves: `{"ui":"view","s":"thermal"|"ptz"|"uav"|"surround"}`, `{"ui":"report"}` (offer the report link).
- `{"t":"assistant_state","state":"idle"|"listening"|"thinking"|"speaking","guide":bool}`

Audio is played by an immersed headset if there is one, otherwise by the wall display (clients decide from `stats.immersed`).

## 5. Reports (gateway)

- `GET /api/missions` → list of recorded missions `[{"id","site","started","ended","status","findings"}]`, newest first.
- `GET /report/<id>` → the structured inspection report as a print-ready HTML page.
- `GET /report/<id>.pdf` → the same as PDF.
- `{"t":"report_ready","id":…,"url":"/report/<id>","pdf":"/report/<id>.pdf","summary":{…}}` is broadcast when a mission completes.

## 6. Operator's line of sight

An immersed headset sends `{"t":"head","a":azimuth,"b":elevation}` (nose-relative) five times a second and `{"t":"head","on":false}` when it leaves.
The gateway relays it to every other screen, where the surround view can follow what the operator is looking at.

## 7. Surround coverage: front or full 360°

Command `{"cmd":"pano","s":"front"|"full"}` (also accepted from the assistant). State field `pano: "front"|"full"`.
- `front` (default): the pano tile covers azimuth −110…+110°, elevation +40…−50° (as before).
- `full`: the same pano tile (same pixels, same frame size, no encoder restart) covers azimuth −180…+180°, elevation +40…−50°.
The robot re-sends the `video` message with the new `layout.pano.az`; clients rebuild their surround from it. A `video`
message whose `w`, `h` and `codec` are unchanged must not restart the client's decoder.

## 8. AI vision (robot → state)

State field `vision`: what the inspection camera's detector reports in the current PTZ picture, about 10 Hz.
`[{"id":"PUMP-P14","kind":"asset"|"hotspot"|"vapour"|"smoke"|"person"|"vehicle"|"gauge","label":"Transfer pump P-14","conf":0.97,"box":[u0,v0,u1,v1],"value":"96 °C"|null}]`
`box` is normalised to the ptz tile (0..1 from its top-left). Only things actually visible in the picture (in frame and not
hidden behind something). Confidence is simulated in the twin but must behave plausibly (lower when far, small or partly hidden).
Snapshot messages carry the detections at capture time: `snapshot.vision` (same shape).

Readings now evolve: the incident asset degrades visibly before its alert (a steady rise over the mission that crosses its
allowed band before the alert threshold), so a trend-based forecast can warn ahead of the alarm.

## 9. AI insights (gateway → clients, every 2 s)

```json
{"t":"insights","ts":ms,"summary":"one sentence",
 "assets":[{"id":"PUMP-P14","label":"Transfer pump P-14","unit":"°C","value":82.1,
            "health":34,                      // 0–100, 100 = well inside band and steady
            "risk":"low"|"medium"|"high"|"critical",
            "trend":"rising"|"falling"|"stable","rate":0.42,"per":"min",    // rate in unit per minute
            "forecast":{"limit":75,"which":"max"|"min","seconds":540,"conf":0.8}|null,   // when it will cross a band edge at this rate
            "anomaly":0.0–1.0,                // how unusual the recent behaviour is for this asset
            "since":{"mission":"ADNOC-…","value":79.0,"delta":3.1}|null,      // vs the same asset in the previous mission
            "advice":"short recommended action"}],
 "ranking":["PUMP-P14","RACK-P203",…]}       // most at risk first
```
Built by `gateway/insights.py` (`Insights(data_dir)`: `observe(msg)`, `snapshot() -> dict`, `history(asset_id) -> [(ts, value)]`),
from the robot's state stream and the recorded previous missions. The assistant answers from it and the mission recorder keeps it.
