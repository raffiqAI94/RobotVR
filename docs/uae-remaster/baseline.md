# Baseline (P0), measured 2026-11-28

**Source.**
- Commit `0d2e1f4`: the unmodified scenes plus the QA tooling.
- Commit `a97e1b7`: the Editor re-save of the scenes, verified neutral.
- **Renderer:** the staging robot node, built from this checkout, on the workstation GPU (RTX PRO 6000 Blackwell, Vulkan). The GPU was shared with the production robot node and other users' services throughout.

## Unity captures: `Captures/baseline/unity/`

**Fixed views:** 21 in total, at 1920×1080, rendered through the stream's own grade (see `views.json`).

| Kit view | ADNOC | Civil Defence | Police |
|---|---|---|---|
| Overview / approach | V1-entry, V2-process | V1-approach, V2-bays | V1-boulevard, V2-district |
| Hero close-up | V3-pump, V3b-valve | V3-scba, V3b-hose | V3-curb |
| Ground / material | V4-foundation | V4-parking | V4-road |
| Interior / service | V5-maintenance (cabin exterior; no interior exists) | V5-service (generator yard) | V5-office (mobile incident office; no interior exists) |
| Robot camera | R0-dock, R1-valve, R2-pump | R0-dock, R1-engine, R2-gen | R0-dock, R1-incident, R2-charge |
| Extra | V7-elevated | V7-elevated | V7-elevated |

- **Missing interiors:** two views have no interior to capture because the existing scenes have none in scope. This is recorded here, not fabricated.
- **Robot camera captures:** each is saved twice, as the atlas source frame (before NV12 and H.264) and as the PTZ tile.
- **Navigation:** fingerprints are in `*/nav.json` (see `architecture.md`).

**Repeatability.** Two runs of the same build give these results:
- **Static views:** identical, or PSNR ≥ 41 dB.
- **Views with animated content** (vapour at P-14, generator smoke, crowd, PTZ auto-exposure): 26–36 dB.

Comparisons of a candidate against the baseline must use these noise levels.

## Browser captures: `Captures/baseline/browser/`

- **Source:** the staging gateway on loopback, Chrome headless.
- **Contents per site:** wall display (`*_wall.png`) and headset preview (`*_headset.png`) at 1920×1080, plus one decoded keyframe of the stream (`*_decoded_atlas.png`, 2880×1800).
- **Robot pose:** at the dock, with the inspection camera on VALVE-V107, HYDRANT-H3 and VAN-C1 respectively.

## Performance: `Captures/baseline/perf/`

- **Run:** 120 s per site on an autonomous patrol, with the stream to NVENC active. The node was started with `-liveopsHoldRate` so it kept its 60 fps target throughout.
- **Production:** held 60 fps for the whole run (188 samples).
- **GPU utilisation:** whole-GPU utilisation averaged 39% (range 8–100%) across all users. The staging node used 538 MiB of GPU memory.

| Site | fps | Frame ms p50 / p95 / p99 | **Work ms** p50 / p95 / p99 | Draw calls p50 / p95 | Triangles p50 | Frames > 25 ms |
|---|---|---|---|---|---|---|
| ADNOC | 59.38 | 16.67 / 17.70 / 19.98 | 12.72 / 16.26 / 18.10 | 8073 / 9749 | 3.84 M | 20 |
| Civil Defence | 59.49 | 16.67 / 17.08 / 19.58 | 11.60 / 15.57 / 17.58 | 4929 / 6674 | 1.52 M | 23 |
| Police | 57.79 | 16.67 / 20.56 / 24.46 | 13.17 / 17.72 / 20.22 | 5792 / 7481 | 2.44 M | 49 |

- **What work ms covers:** every robot camera, the atlas, NV12 and the read-back wait.
- **Counters:** draw calls and triangles sum all cameras in a frame.
- **Not available:** GPU frame time is not reported by FrameTimingManager on this Vulkan/Linux player (recorded as null).

**Budget decision (amends plan §2).**
- The absolute target of "work p95 ≤ 13 ms" is not met **even by the baseline** on the shared GPU.
- Acceptance for a candidate is therefore **no regression against this baseline**, measured the same way in interleaved runs:
  - fps ≥ baseline − 0.5;
  - work p95 ≤ baseline p95 × 1.10;
  - production stays at 60 fps.
- Any exception is recorded and goes to you for approval.

## Visual state of the baseline (what the remaster addresses)

These are observations from the captures, not scores.
- **Surfaces:** large flat, uniform ground (concrete and asphalt with little aggregate, wear or joints). Clean, untextured metal on vessels and pipes.
- **Assets:** simplified, toy-like vehicles and people. Board-like signs and consoles dominate several views.
- **Lighting:** no contact shadows or bounce light (no GI). A uniform sky with a sharp, low-detail horizon.
- **ADNOC:** process equipment reads as separate objects rather than connected systems.
- **Civil Defence:** a large flat yard, with a block-style training tower.
- **Police:** repetitive window-grid façades and generic towers. The pavers and kerbs are the most credible surfaces in the scene.
