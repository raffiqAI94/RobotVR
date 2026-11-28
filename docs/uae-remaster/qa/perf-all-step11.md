# P5 rendering profiles and performance (all-step11 → release 2026-11-28)

Measured on the staging stack beside the live production node (shared GPU). Raw data: `Captures/all-step11/perf-*/perf/` (bench.json, frames.csv, production.csv). Summary by `RemasterPipeline/qa/perf_summary.py all-step11`.

## Method
- **std (the operator default):** `evidence-all.sh all-step11`, interleaved original (`Staging/player-baseline`, 602a3b5) / remaster (588e333), two rounds per site, 120 s of patrol each, streaming on, rate held (`-liveopsHoldRate`).
- **low / ultra:** `p5-profiles.sh all-step11`, remaster only, two rounds, all sites. These presets also change the stream size and rate (30 fps), so they are compared with each other, not with std.
- **Profiles (`SiteLook.Profile`, follows the stream preset):** std renders exactly as before the remaster's P5 work; low: LOD bias × 0.7, shadow reach × 0.7 (surround 1 cascade at 40 m, PTZ 2 cascades); ultra: LOD bias × 1.4, shadow reach × 1.25.

## Results

| site | build | preset | runs | fps | work p50 / p95 ms | CPU main p50 ms | draw calls | triangles | frames > 25 ms | reserved MB | production fps mean / min | headsets |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| adnoc | original (602a3b5) | std | 2 | 59.56 | 12.61 / 15.81 | 13.74 | 8073 | 3.84M | 8 | 285 | 60.0 / 59 | 0 |
| adnoc | remaster (588e333) | low | 2 | 29.99 | 11.84 / 14.79 | 13.02 | 4327 | 2.87M | 3600 | 501 | 60.1 / 57 | 0 |
| adnoc | remaster (588e333) | std | 2 | 58.98 | 13.81 / 17.23 | 14.96 | 6150 | 4.43M | 5 | 501 | 60.0 / 58 | 0 |
| adnoc | remaster (588e333) | ultra | 2 | 29.98 | 20.95 / 25.37 | 23.27 | 6822 | 5.03M | 3599 | 502 | 60.1 / 58 | 0 |
| civildefence | original (602a3b5) | std | 2 | 59.58 | 11.87 / 15.60 | 13.11 | 4924 | 1.52M | 3 | 303 | 59.8 / 56 | 0 |
| civildefence | remaster (588e333) | low | 2 | 29.99 | 10.84 / 13.37 | 11.96 | 2768 | 1.59M | 3600 | 609 | 60.1 / 57 | 0 |
| civildefence | remaster (588e333) | std | 2 | 59.59 | 12.40 / 16.06 | 13.51 | 3772 | 2.32M | 4 | 622 | 60.0 / 57 | 0 |
| civildefence | remaster (588e333) | ultra | 2 | 29.98 | 20.55 / 24.27 | 23.09 | 3999 | 2.52M | 3598 | 630 | 60.1 / 58 | 0 |
| police | original (602a3b5) | std | 2 | 59.02 | 12.16 / 15.72 | 13.46 | 5831 | 2.45M | 7 | 287 | 60.1 / 59 | 0 |
| police | remaster (588e333) | low | 2 | 29.99 | 11.61 / 15.29 | 12.77 | 2944 | 1.89M | 3600 | 605 | 60.1 / 57 | 0 |
| police | remaster (588e333) | std | 2 | 59.08 | 13.64 / 17.16 | 14.80 | 4305 | 2.84M | 8 | 617 | 60.0 / 58 | 0 |
| police | remaster (588e333) | ultra | 2 | 29.98 | 18.95 / 24.23 | 20.96 | 4668 | 3.06M | 3599 | 614 | 60.1 / 58 | 0 |


**Against the proposed budget (fps ≥ original − 0.5, work p95 ≤ +10 %, production ≥ 58 fps; budget still awaiting the user's approval):**
- **Civil Defence:** 59.58 → 59.59 fps, work p95 +3.0 %: within.
- **Police:** 59.02 → 59.08 fps, work p95 +9.2 %: within. P-001 (Police −0.4…−2.4 fps in all-step5) no longer reproduces.
- **ADNOC:** 59.56 → 58.98 fps (**−0.58**, both runs 58.9–59.0 against 59.4–59.7), work p95 +9.0 %: **outside the proposed fps budget by 0.08 fps**.
- **Production** (read-only watch): mean 59.8–60.1 fps, minimum 56–59 in original and remaster windows alike; no headset connected.
- **Cost profile:** the remaster draws fewer calls (ADNOC 6150 vs 8073) but spends ~1.2–1.5 ms more CPU main-thread time per frame on ADNOC and Police. Not yet profiled (next step: per-change A/B as in perf-all-step5).

## Return from the 30 fps fall-back (`RemasterPipeline/qa/recovery_ab.py`)

The node drops to 30 fps when it cannot hold 60 for 6 s (shared GPU) and returns when its smoothed frame work stays under a limit for 20 s. Forced with the node's test hook per site:

| player | site | fps before | work at 30 fps (ms, mean) | back to 60 |
|---|---|---|---|---|
| 602a3b5 | adnoc | 60 | 10.7 | 30.4 s |
| 602a3b5 | civildefence | 60 | 10.9 | 30.4 s |
| 602a3b5 | police | 60 | 12.4 | 32.4 s |
| 588e333 | adnoc | 60 | 13.4 | **not within 120 s** |
| 588e333 | civildefence | 30 | 13.8 | **not within 120 s** |
| 588e333 | police | 30 | 13.9 | **not within 120 s** |

Original returns in 30–32 s; the all-step11 remaster never returned (13 ms limit). RC2 (`b423fd6`, limit 14.5 ms):

| player | site | fps before | work at 30 fps (ms, mean) | back to 60 |
|---|---|---|---|---|
| b423fd6 | adnoc | 60 | 12.4 | 30.4 s |
| b423fd6 | civildefence | 59 | 13.7 | **not within 120 s** |
| b423fd6 | police | 30 | 14.2 | **not within 120 s** |

RC3 (`04559c2`, limit 14.5 ms with a leaky count like the fall-back's own; released, also in the English-only release `1b2107b`):

| player | site | fps before | work at 30 fps (ms, mean) | back to 60 |
|---|---|---|---|---|
| 04559c2 | adnoc | 60 | 12.7 | 30.4 s |
| 04559c2 | civildefence | 60 | 13.2 | 34.4 s |
| 04559c2 | police | 60 | 13.2 | 30.4 s |

**Operator workaround if the stream ever stays at 30 fps:** change the quality preset (std → low → std); a preset change clears the fall-back.
