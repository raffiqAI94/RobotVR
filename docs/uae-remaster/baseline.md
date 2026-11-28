# Baseline (P0), measured 2026-11-28

**The official baseline is `Captures/baseline2/`**, made with the frozen staging player `Staging/player-baseline`.
- **Built from:** commit `602a3b5`, recorded in `BUILD_INFO`. The V8 scene content is unchanged from production; only the Editor re-save was applied, and it was verified neutral.
- **Renderer:** the robot node's own stream path on the workstation GPU (RTX PRO 6000 Blackwell, Vulkan).
- **GPU sharing:** the GPU was shared with the production robot node and other users' services throughout.
- **Earlier set:** `Captures/baseline/` was taken before the capture was made repeatable. It is kept for reference.

## Unity captures: `Captures/baseline2/unity/`

**Fixed views:** 20 in total, at 1920×1080, rendered through the stream's own grade (`docs/uae-remaster/views.json`).

| Kit view | ADNOC | Civil Defence | Police |
|---|---|---|---|
| Overview / approach | V1-entry, V2-process | V1-approach, V2-bays | V1-boulevard, V2-district |
| Hero close-up | V3-pump, V3b-valve | V3-scba, V3b-hose | V3-curb |
| Ground / material | V4-foundation | V4-parking | V4-road |
| Interior / service | V5-maintenance: **exterior stand-in** (cabin; no interior exists) | V5-service: **exterior stand-in** (generator yard; no interior in scope) | V5-office: **exterior stand-in** (mobile incident office; no interior exists) |
| Robot camera | R0-dock, R1-valve, R2-pump | R0-dock, R1-engine, R2-gen | R0-dock, R1-incident, R2-charge |
| Extra | V7-elevated | V7-elevated | V7-elevated |

Count: 7 (ADNOC) + 7 (Civil Defence) + 6 (Police) = 20 fixed views.
- **Interiors:** none of the three scenes has an interior in the area the robot can reach, so all three "interior / service" views are exterior stand-ins. They are declared, not fabricated.
- **Robot camera:** each robot-camera capture is saved twice, as the atlas source frame (before NV12 and H.264) and as the PTZ tile, at the dock and two patrol stops per site.
- **Navigation:** fingerprints are in `*/nav.json` (see `architecture.md`).

**Repeatability, measured with `compare.py baseline2 baseline2-repeat`, file `Captures/baseline2-repeat/compare_vs_baseline2.json`.**
- **Setup:** captures run on a fixed 1/60 s clock with fixed particle seeds.
- **Fixed views:** all 20 are pixel-identical across runs.
- **Robot-camera atlas and PTZ frames:** 41.6–53 dB, because the PTZ auto-exposure meters asynchronously.

**Comparing a candidate:** the fixed views carry no noise, so any difference is a real change. Robot-camera frames should be judged visually.

## Browser captures: `Captures/baseline/browser/`

- **Source:** staging gateway on loopback, Chrome headless, 1920×1080.
- **Robot pose:** at the dock, with the inspection camera on VALVE-V107, HYDRANT-H3 and VAN-C1 respectively.

How they map to the kit's browser views:

| Kit view | File | What it shows |
|---|---|---|
| **Overview** | `<site>_wall.png` | The wall display: surround view, map, mission list, asset card, assistant. |
| **Inspection** | `<site>_wall.png` | The same wall display; its main tile is the inspection camera framing the selected asset. |
| Headset | `<site>_headset.png` | Headset preview (`?simxr=vr`): the cockpit as the Quest shows it. |
| Decoded stream | `<site>_decoded_atlas.png` | One decoded keyframe of the H.264 stream (2880×1800), for comparing source with decoded output. |

## Performance: `Captures/baseline2/perf/`

**Run:** 120 s per site on an autonomous patrol, stream to NVENC active, node held at its 60 fps target (`-liveopsHoldRate`).

**Files:**
- `frames.csv`: every frame (20,941 rows).
- `bench.json`: per-site statistics.
- `production.csv`: production's **measured** delivered fps, read-only, every 2 s.
- `staging.csv`: staging bitrate.

| Site | fps | **Work ms** p50 / p95 / p99 | CPU main thread ms p50 / p95 / p99 | Draw calls p50 | Triangles p50 |
|---|---|---|---|---|---|
| ADNOC | 59.37 | 12.91 / 16.32 / 18.18 | 14.10 / 17.82 / 19.87 | 8073 | 3.84 M |
| Civil Defence | 59.23 | 12.60 / 16.58 / 18.62 | 13.91 / 18.06 / 20.71 | 4918 | 1.52 M |
| Police | 55.90 | 14.96 / 19.04 / 21.27 | 16.31 / 22.46 / 25.69 | 5696 | 2.42 M |

- **Production during this run:** 190 samples, measured 58–61 fps, mean 59.7. The watchdog would have stopped staging below 50 fps or if production stopped answering; neither happened.
- **Staging stream:** mean 17.4 Mbps.
- **Captures:** production measured 59–61 fps during both baseline2 captures (`production.csv` in each capture folder).
- **What work ms covers:** all robot cameras, the atlas, NV12 and the read-back wait.
- **Not available:** GPU frame time and graphics-driver memory are not reported by this Vulkan/Linux release player (recorded as null or 0).

**Run-to-run variation on the shared GPU is real.** Compared with the first baseline (`Captures/baseline/perf/`), Police went from 57.8 to 55.9 fps and from 17.7 to 19.0 ms work p95. Candidates are therefore always benchmarked **interleaved** with `player-baseline`, back to back, under the same conditions.

**Budget proposal (pending your approval).**
- The plan's absolute "work p95 ≤ 13 ms" is not met even by the baseline on this shared GPU.
- Proposed acceptance for a candidate, against the interleaved baseline run:
  - fps ≥ baseline − 0.5;
  - work p95 ≤ baseline p95 × 1.10;
  - production stays ≥ 58 fps measured.
- Exceptions are recorded and brought to you.

## Visual state of the baseline (what the remaster addresses)

These are observations from the captures, not scores.
- **Surfaces:** large flat, uniform ground (concrete and asphalt with little aggregate, wear or joints). Clean, untextured metal on vessels and pipes.
- **Assets:** simplified, toy-like vehicles and people. Board-like signs and consoles dominate several views.
- **Lighting:** no contact shadows or bounce light (no GI). A uniform sky with a sharp, low-detail horizon.
- **ADNOC:** process equipment reads as separate objects rather than connected systems.
- **Civil Defence:** a large flat yard, with a block-style training tower.
- **Police:** repetitive window-grid façades and generic towers. The pavers and kerbs are the most credible surfaces in the scene.
