# Streaming and performance audit — 2026-12-02

Branch `perf/streaming-audit` (on top of `gitex/twelve-sector-simulator`). **Production was not changed.**
Everything below was measured on the staging stack (loopback 8700) on the workstation. Evidence: `Captures/stream-audit-20261202/`.

## 1. The system as it really is (checked, not assumed)

| Item | Brief said | Measured / found |
|---|---|---|
| Engine | Unity URP 17.3 | Unity 6000.3.28f1, URP 17.3 (Forward+, render graph), Vulkan, headless |
| GPU | RTX A6000 | **RTX PRO 6000 Blackwell** (96 GB). Shared: another user's vLLM (up to 80 GB, 88 % of the GPU when busy), IndexTTS 8 GB |
| Simulator frame path | GPU capture → NVENC | Atlas → NV12 conversion on the GPU (shader) → immediate GPU readback → raw NV12 over loopback TCP → ffmpeg `h264_nvenc` (ultra-low-latency, no B-frames, CBR) → FLV → gateway |
| Transport | WebSocket + WebCodecs | Same. Per-frame header carries capture time and robot pose; the page acknowledges frames; the gateway skips to the next keyframe when a page falls behind |
| Headset picture | — | **Monoscopic** video (a 220°×90° surround, or a sharp focus window for VR) wrapped around the operator inside a **locally rendered stereo cockpit**. Head look is local and instant; the remote video is not stereo |
| Stream presets | — | `std` 2880×1800 @ 60, 18 Mbit/s · `vr` 3840×1808 @ 30, 24–26 Mbit/s · `low` @ 30, 8 Mbit/s |
| Real robot video | x264 on the robot, 10–12 fps | x264 on the robot (Intel NUC), quality ladder; **the 10 fps ceiling is the robot's camera topics** (they publish ~10/s), not the encoder. Measured 2026-11-30: front 1920×1080 10/s, rear 10/s, PTZ 5/s, 0.10–0.14 s old on good Wi-Fi |
| Network | Tailscale direct P2P | The workstation side allows direct UDP (no hard NAT). **At the time of the check the Mac was reached through the Dubai DERP relay (TCP)**, not directly |

## 2. Where the time goes (desktop Chrome on the workstation, loopback)

Capture on the robot → arrived in the page → decoded → uploaded to a WebGL texture in the next animation frame
(what the headset does). These are **not Quest numbers**: Quest decode and display still need a headset session.

| Stage (std, 60 fps, fast link) | median |
|---|---|
| Render + readback (robot frame work) | 14.7 ms of a 16.7 ms frame |
| Capture → encoded (readback, TCP, NVENC) | 13 ms |
| Encoded → in the page | < 1 ms |
| Decode | 6.6 ms |
| Wait for the page's next refresh | 7.9 ms |
| **Capture → on screen** | **28 ms (p95 36, p99 38)** |

## 3. Bottlenecks found

1. **Keyframes held up slower links.** With a half-second encoder buffer a keyframe was ~250 kB (up to 530 kB), once a
   second. On a 20 Mbit/s link one keyframe takes ~100–200 ms to send: the picture fell behind every second.
2. **The stream filled the link and stayed queued.** At 17.8 of 20 Mbit/s a standing queue of ~80 ms built up; the
   bitrate fitting only reacted when a frame was 450 ms late.
3. **60 → 30 fps is GPU sharing.** When the other user's vLLM runs (88 % of the GPU), the simulator cannot hold 60 fps.
   The node then settles on a steady 30 fps on purpose (a rate wandering between 40 and 60 looks worse) and returns to 60
   with back-off once the GPU is free. Not our encoder, not the network. We cannot raise our priority on the shared GPU.
4. **WebRTC does not help on a clean link** (measured, section 5).

## 4. Changes made (staging only, on the branch)

| Change | Flag (default) | Effect |
|---|---|---|
| Encoder buffer 66 ms instead of 0.5 s | `--vbv-ms` / `TATWEER_VBV_MS` (66; 0 = before) | Keyframes ~40–55 kB instead of ~250 kB; average picture quality unchanged (PSNR equal), the keyframe itself is softer for a few frames (35–37 dB vs 40) |
| NVENC preset p1 instead of p4 | `--nvenc-preset` / `TATWEER_NVENC_PRESET` (p1) | Encode 3.0 ms instead of 4.9 ms, PSNR unchanged |
| Delay-based link fitting | `--queue-ms` / `TATWEER_QUEUE_MS` (60; 0 = off) | A page whose median delay stays 60 ms above its floor counts as behind; the stream is capped to 80 % of what its link carries and probed up again later |
| Diagnostics overlay | press <kbd>`</kbd> or open with `?diag` | Render fps, frame work, GPU load/temperature/VRAM, encoder and its latency, stream, capture→encoded, per-client delay and link, Tailscale path (direct / relay), headset refresh and missed frames; **Export** saves 10 min as JSON. Endpoint `/api/diag` |
| Headset self-report | — | Session start logs the headset's refresh rate and offered rates; once a second it reports measured fps and missed refreshes (interval > 1.5 × nominal); the session summary includes them |
| WebRTC relay prototype | not started by anything; not shipped | `gateway/rtc_relay.py`: passes the NVENC frames through aiortc without re-encoding, poses on a data channel keyed by RTP timestamp |

## 5. Before / after (capture → on screen, ms; desktop Chrome)

| Preset, link | before p50 / p95 / p99 | after p50 / p95 / p99 | shown fps before → after |
|---|---|---|---|
| std 60 fps, fast | 29 / 37 / 41 | 28 / 36 / 38 | 49 → 51 |
| std, 20 Mbit/s + 40 ms RTT | 115 / 173 / 223 | **62 / 77 / 88** | 38 → 46 |
| std, 8 Mbit/s + 40 ms RTT | 57 / 131 / 195 | **52 / 79 / 91** | 38 → 42 |
| vr 30 fps, fast | 40 / 57 / 103 | 45 / 56 / 60 | 29 → 30 |
| vr, 20 Mbit/s + 40 ms RTT | 87 / 271 / 332 | **71 / 95 / 127** | 21 → 29 |
| low 30 fps, fast | 19 / 34 / 36 | 18 / 20 / 22 | 30 → 30 |

Links are simulated by a shaping TCP proxy (rate + delay; no packet loss: that needs root for `tc netem`). 40 s per run.
"Shown fps" below the stream rate on std is the page's 60 Hz refresh: two frames can arrive within one refresh.

**WebSocket vs WebRTC, same stream, loopback:** WebSocket 30 ms (p95 38); WebRTC 59 ms (p95 66–68), both with
Chrome's jitter buffer target 0 and default. Chrome's WebRTC playback (jitter buffer + compositor) adds ~30 ms.
WebRTC stays off. It could still win on a lossy direct UDP path; it cannot win over a DERP relay (DERP is TCP).
A fair test needs the Mac on a direct Tailscale path, or root for `netem`.

**Encoder recovery** (encoder killed): picture back in 0.56 s at 59.6 fps.
**Long run:** see section 7.

## 6. Not done, and why

| Item | Status | What it needs |
|---|---|---|
| Quest numbers (refresh, decode, missed frames, delay in the headset) | **untested** — the overlay and the session summary now collect them | one headset session on a build with these changes (production switch, your OK) |
| Tailscale direct path for the Mac | diagnosed only: the workstation side allows UDP; the Mac's network forced DERP at the time | check on the Mac's network (venue Wi-Fi often blocks UDP); no VPN changes made |
| Real robot 25–30 fps | **not possible through the current topics** (they publish ~10/s). The robot's own relay offers the body cameras as H.264 at ~20–25 fps (RTSP, robot's internal network, untested): forwarding that without re-encoding is the path. The NUC also has Intel VA-API/Quick Sync for any re-encode | robot online, you at the robot, your OK to read that stream from our separate workspace (no change to the robot's own software) |
| Photoreal pass on all 15 scenes | not started | several days of Blender/Unity work; open fidelity gaps on the 12 GITEX sectors are listed in `docs/gitex/` and memory. Your choice of which sectors to demonstrate decides the order |
| Zero-copy GPU → NVENC (no readback) | not done | a native NVENC plugin with Vulkan/CUDA interop; would save a few ms of the 13 ms capture→encoded. Low value against the risk |
| Graphics profiles Performance / Balanced / Ultra | exist as stream presets `low` / `std` / `ultra` (+ `vr`) with the automatic 60 → 30 fall-back; no new profile added | — |

## 7. Long run (2 h, staging)

`RemasterPipeline/qa/stream/soak.sh`: 12 × 10 min, a different site each block, memory logged every minute.
Stopped after 1 h 21 min (9 blocks) for the production release. 9 sites, std 60 fps, fast link: render 57–60 fps,
capture → on screen p50 25–32 ms, p99 35–44 ms, worst frame 110 ms; 0 frames skipped, 0 decoder errors, every site ready in
under 2 s. Memory over 80 min: robot node 1003 → 1032 MB RSS (+3 %, flat after the first site changes), VRAM 1319 → 1034 MB,
gateway 1106 → 1107 MB: no growth trend. Results: `Captures/stream-audit-20261202/soak/`.

**Released to production 2026-12-02 19:59** as `rc-20261202-stream1` (with the 12 GITEX sectors).

## 8. Rollback

All new behaviour is behind flags with the old values one setting away:
`TATWEER_VBV_MS=0 TATWEER_NVENC_PRESET=p4 TATWEER_QUEUE_MS=0` restores the earlier encoder and link fitting exactly.
A release would go through the normal `make-rc.sh` / `release.sh` path with its snapshot and rollback (`docs/uae-remaster/rollback.md`).

## 9. Reproduce

```
LiveOpsStaging/scripts/staging.sh start
RemasterPipeline/qa/stream/matrix.sh <out dir> <prefix>          # presets x links, stream_bench.py
python3 RemasterPipeline/qa/stream/rtc_bench.py <out.json>         # WebRTC relay, same measures
python3 RemasterPipeline/qa/stream/nvenc_bench.py <atlas.png> <out.json>
RemasterPipeline/qa/stream/soak.sh <out dir>                        # 2 h
```

Note: `LiveOpsStaging/tests/recovery.py` reads pid files from `LiveOpsStaging/run/`, but staging writes them to
`Staging/run/` (pre-existing; ran with the path corrected).
