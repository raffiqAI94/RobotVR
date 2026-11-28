# Performance, all-step5 (interleaved, measured 2026-11-28)

- **Builds compared:**
  - original: frozen `Staging/player-baseline`, commit 602a3b5;
  - remaster: commit b62d02f.
- **Method:** `RemasterPipeline/qa/evidence-all.sh all-step5`, run the same way as `perf-all-step3.md`: each site run four times, interleaved (original, remaster, original, remaster), 120 s of patrol each, at the `std` preset with streaming on.
- **Raw data:** `Captures/all-step5/perf-<site>-<baseline|candidate>-<n>/perf/`.

## Means and the proposed budget

The proposed budget, still awaiting the user's approval:
- fps no lower than original − 0.5;
- work p95 no more than 10 % above original;
- production at 58 fps or more.

| Site | fps (original → remaster) | Work p95 | CPU main p50 | Draw calls | Triangles | Budget |
|---|---|---|---|---|---|---|
| ADNOC | 59.06 → 59.38 (+0.32) | 16.96 → 16.62 ms (−2.0 %) | 14.32 → 14.41 ms | 8073 → 6083 | 3.84M → 4.46M | **within** |
| Civil Defence | 59.75 → 59.44 (−0.31) | 15.30 → 16.36 ms (+6.9 %) | 12.86 → 13.82 ms | 4931 → 3769 | 1.52M → 1.65M | **within** |
| Police | 56.23 → 53.87 (**−2.36**) | 18.84 → 20.11 ms (+6.7 %) | 15.96 → 17.62 ms | 5712 → 4144 | 2.43M → 1.85M | **fails on fps** |

**Police.**
- **Size of the regression:** the remaster frames that took longer than 25 ms rose to 200–206 per run, against 67–105 for the original.
- **Not noise:** the original's two runs differ by only 0.41 fps.
- **New since all-step3:** there, Police was 1.24 fps faster than the original.
- **Shape of the extra cost:** about +3 ms of work per frame, spread evenly over the whole patrol, not tied to one place. It shows mainly as CPU main-thread time: remaster median 13.96 ms in all-step3 against 17.62 ms in all-step5. Setpass calls rose by only 14 and draw calls by 49.
- **Ruled out:**
  - decals: Police has the fewest of the three sites (84 quads; ADNOC 123, Civil Defence 113);
  - log spam: none;
  - the robot's stuck-and-replan count: identical in original and remaster runs (3 per run on Police).
- **Next step:** reproduce on the all-step6 player with Police only, then use A/B players that drop decals, the three Police heroes and the recolour in turn, to find the change responsible.

**Production:**
- stayed configured at 60 fps in every run;
- measured minimum per run was 50–59 fps, in original-player and remaster runs alike, from the staging node running beside it on the shared GPU;
- no headset was connected.
