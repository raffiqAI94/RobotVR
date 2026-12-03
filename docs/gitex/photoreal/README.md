# GITEX photoreal pass — five demo sectors (2026-12-02/03)

Branch `gitex/photoreal-demo` (on `perf/streaming-audit`). Release candidate `Staging/rc-20261203-photo1`
(player commit c7772fb, 223 files). **Not in production** until approved.

Sectors: 02 oil refinery, 05 gas turbine, 09 airport, 11 seawater desalination, 12 wastewater.

![Reference / before / after](../../../Captures/gitex-photoreal/reference-before-after.jpg)

## What changed

| Layer | Change | All five |
|---|---|---|
| Light | Baked indirect light from an HDR sky, CPU lightmaps on surfaces, light probes, box-projected reflection probes; the sun moved from behind the locked camera to the side (gas turbine: behind-left, so the inspected intake is sunlit) | yes |
| Finishes | Six flat Codex colours given the remaster library's textures (stainless, galvanised, blue paint, membrane shells, roof, hall floor); clarifier water with ripple normal and gloss; the desalination sea on its own material | 11, 12 (+09 roof) |
| Wear | Oil stains, dust, sand drift and road patches (remaster decal placer, seeded) | yes |
| Models | Blender recipes (`RemasterPipeline/blender/recipes/gitex/`), placements in `placements/*.json`, notes `airport.md`, `process.md`, `water.md` | yes |
| Hall | 19 baked high-bay lamps in the desalination hall | 11 |

Models per sector: airport — unbranded narrow-body airliner, boarding bridges, 37 terminal curtain-wall bays, GPU,
belt loader, carts, chocks, cones, bollards, 28 m flood masts; gas turbine — inlet filter house (GT-02 plate kept),
turbine hall, HRSG with banded stacks, road barriers, mountain backdrop; refinery — rack rebuilt with 16 lines and
cable trays, two dressed towers, three horizon units, the five unsupported decks removed from the picture;
desalination — hall lamps and cable tray, glazed louvre walls, concentrate manifolds, trench drains, bollards;
wastewater — clarifier launder/weir/centre works, bridge dressing (rides on the moving bridge), six plant buildings,
aeration basins, tanks, lamp posts.

## Contract kept

- **Navigation:** fingerprints identical to the current build on all five sectors (`nav.json` per sector). Replaced
  Codex meshes stay in the navigation build (renderer off + NavProxy); the refinery decks are cut from a visual copy
  only. All new models are on the Scenery layer with no colliders.
- **Inspection:** every target and "changed" fixture visible in the PTZ captures (pump joint, GT-02 gauge and debris,
  AP-B04 chock, RO-02 gauge and C-02 coupling, clarifier foam).
- **Other sectors:** 01, 03, 04, 06, 07 pixel-identical; 08 and 10 identical after the sea fix (mean difference 0.04 / 0.14
  from moving water).

## Measured (staging, full std stream 2880×1800 @ 60 through NVENC to Chrome; GPU otherwise idle at the time)

| Sector | Render | Frame work before → after (of 16.7 ms) | Capture→shown p95 before → after |
|---|---|---|---|
| 02 refinery | 60 fps | 8.0 → 9.0 ms | 36 → 34 ms |
| 05 gas turbine | 60 | 7.8 → 9.2 | 36 → 35 |
| 09 airport | 60 | 9.5 → 12.7 | 34 → 35 |
| 11 desalination | 60 | 9.3 → 12.1 | 34 → 36 |
| 12 wastewater | 60 | 8.3 → 10.8 | 37 → 32 |

0 frames skipped. With the other user's vLLM busy, the airport and desalination have the least headroom and will fall
back to the steady 30 fps sooner than before. Rollback rehearsal on a production copy: release ran at 60 fps; rollback
12 s, byte-identical (`docs/uae-remaster/qa/rollback-rehearsal.md`).

## Open

- Gas-turbine filter face reads darker than the reference (dark filter screen behind the hoods).
- Clarifier water reflects a blue sky; the reference water is greener.
- Third refinery tower not dressed (would swallow a drum); original towers still drawn inside the dressed ones.
- Airport: the boarding bridge is at one fixed extension; the cone is red (no orange in the library).
- No Quest session on this build yet.

## Reproduce

```
RemasterPipeline/unity/sync-models.sh RemasterPipeline/out/gitex-blender      # after rebuilding recipes
RemasterPipeline/unity/unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Run [-gitexSectors 2,5,9,11,12]
RemasterPipeline/unity/build-player.sh player-photoreal
RemasterPipeline/gitex/photoreal_review.sh player-photoreal <out>            # locked/PTZ/nav per sector
RemasterPipeline/gitex/photoreal_perf.sh player-photoreal <out>              # full stream on staging
```
The pass runs on top of `GitexBuild` output; regenerating a sector requires running it again.
