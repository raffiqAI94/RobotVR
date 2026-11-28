# Performance, all-step3 (interleaved, measured 2026-11-28)

- **Builds compared:**
  - original: frozen `Staging/player-baseline`;
  - remaster: `Staging/player`, commit 97119f8 (all-step3).
- **Method:** `RemasterPipeline/qa/evidence-all.sh all-step3`. Each site was run four times, interleaved: original, remaster, original, remaster.
- **Each run:** 120 s of patrol at the `std` preset, 60 fps target, with streaming on.
- **Raw data:** `Captures/all-step3/perf-<site>-<baseline|candidate>-<n>/perf/{bench.json,frames.csv,production.csv}`.
- **Shared GPU:** other users' services held the GPU at 100 % utilisation and about 90 GB of memory throughout.
- **Background load:** two Blender processes (nice 19, 4 threads each) were running during part of the window.

## Per run

| Site | Build | Run | fps | work p50 (ms) | work p95 (ms) | CPU main p95 (ms) | Draw calls p50 | Triangles p50 | Frames > 25 ms | Reserved memory (MB) |
|---|---|---|---|---|---|---|---|---|---|---|
| ADNOC | original | 1 | 58.81 | 13.09 | 17.73 | 19.10 | 8073 | 3.84M | 2 | 285 |
| ADNOC | original | 2 | 56.01 | 15.57 | 19.90 | 21.36 | 8073 | 3.84M | 23 | 285 |
| ADNOC | remaster | 1 | 58.55 | 13.80 | 17.83 | 19.27 | 5928 | 4.46M | 12 | 429 |
| ADNOC | remaster | 2 | 54.50 | 16.78 | 20.08 | 21.48 | 5897 | 4.43M | 21 | 429 |
| Civil Defence | original | 1 | 59.10 | 12.88 | 16.89 | 18.53 | 4921 | 1.52M | 1 | 303 |
| Civil Defence | original | 2 | 58.74 | 13.33 | 17.31 | 19.05 | 4923 | 1.52M | 14 | 303 |
| Civil Defence | remaster | 1 | 58.20 | 14.21 | 17.97 | 19.60 | 3574 | 1.13M | 14 | 463 |
| Civil Defence | remaster | 2 | 58.26 | 14.11 | 17.66 | 19.61 | 3580 | 1.13M | 13 | 463 |
| Police | original | 1 | 55.97 | 15.02 | 18.90 | 22.42 | 5693 | 2.42M | 71 | 303 |
| Police | original | 2 | 58.97 | 11.88 | 15.29 | 18.98 | 5816 | 2.45M | 9 | 287 |
| Police | remaster | 1 | 58.54 | 12.54 | 16.02 | 19.72 | 4094 | 1.66M | 17 | 479 |
| Police | remaster | 2 | 58.88 | 12.72 | 16.22 | 18.97 | 4097 | 1.66M | 12 | 463 |

## Means and the proposed budget

The proposed budget, still awaiting the user's approval:
- fps no lower than original − 0.5;
- work p95 no more than 10 % above original;
- production at 58 fps or more.

| Site | fps (original → remaster) | Work p95 | Draw calls | Triangles | Budget |
|---|---|---|---|---|---|
| ADNOC | 57.41 → 56.52 (**−0.88**) | 18.81 → 18.95 ms (+0.7 %) | −27 % | +16 % | Work p95 within budget. The fps drop exceeds −0.5 but is far smaller than the original's own run-to-run spread (58.81 vs 56.01). **Inconclusive.** |
| Civil Defence | 58.92 → 58.23 (**−0.69**) | 17.10 → 17.81 ms (+4.2 %) | −27 % | −26 % | Work p95 within budget. The fps drop exceeds −0.5 by 0.19, in a quieter window (original spread 0.36). **Marginal miss on fps.** |
| Police | 57.47 → 58.71 (+1.24) | 17.09 → 16.12 ms (−5.7 %) | −29 % | −32 % | **Within budget.** |

- **Production:** the production node stayed configured at 60 fps in every run and never stepped down, with no headset connected.
- **Production dips:** measured fps fell below 58 in 0–5 of about 65 samples per run (minimum 48, a single sample in CD remaster run 2). Dips occur in original-player runs too, so they come from running a staging node beside production on the shared GPU, not from the remaster.
- **Memory:** reserved memory rises by 145–176 MB per site (new meshes, lightmaps and textures).
- **Not measured:** GPU frame time is not available on Vulkan/Linux (F-004); work ms (render plus read-back) is the GPU-side proxy.

## Reading and next steps
- **Not yet confirmed:** the remaster's cost is within the noise of this shared GPU. One quiet-window re-measure is needed before the budget can be called met or missed for ADNOC and Civil Defence.
- **Draw calls:** 27–29 % lower on every site, from merged re-skin meshes and LOD.
- **Triangles:** higher only at ADNOC, where the six heroes and the rack line add about 0.6M.
- **Not covered:** the round-4 changes (decals, Civil Defence and Police heroes) come after this measurement and need their own interleaved run (all-step4).
