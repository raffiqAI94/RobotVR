# P6 functional regression (staging, loopback 8700; production untouched, live robot commands off)

Runner: `RemasterPipeline/qa/p6-regression.sh <label>`. Per-script logs are in `Captures/<label>/p6/`.

## all-step10 player (commit 3773980), 2026-11-28

| Check | Result |
|---|---|
| Unattended mission, ADNOC (`mission.py adnoc 420 5`) | completed in 228 s; incident on P-14 raised and acknowledged; out-of-band assets offered work orders |
| Unattended mission, Civil Defence | completed in 192 s; incident on G-02 |
| Unattended mission, Police | completed in 189 s; incident on VEHICLE-A01 |
| Operator stop and link hold (`stoptest.py` manual, auto, errand, alert, link) | all 5 behave as specified (hold, release, resume) |
| PTZ priority rules (`ptz.py`, 3 sites) | rules followed; deselect returns the camera to transit (rule 4) |
| Assistant (`test_assistant.py`) | 1391 checks, 0 failed |
| Insights (`test_insights.py`) | 44 checks, 0 failed |
| Report (`test_report.py`) | 544 checks passed |
| Pointing along each asset's bearing (`pickdir.py`) | ADNOC 2 of 7 / Civil Defence 2 of 7 / Police 5 of 7 (see below) |

### Pointing test against the original

The frozen original player (`STAGING_PLAYER=player-baseline`, `Captures/p6-baseline/p6/`) scores ADNOC 3/7, Civil Defence 2/7 and Police 5/7.
- **Other misses:** the original misses the same assets. The robot dock (rover in the way) and distant assets blocked by `PlantIDBoard` or the pipe manifold miss the same way in both builds.
- **Regression:** a ray along VALVE-V107's bearing passed through gaps in the new manifold's LOD2 and selected the vessel behind it (`BulletVessel`, VIS-0108).
- **Fix:** `EquipmentPicker` also tests an upgraded object's invisible original (`<name>.nav`) mesh, so a ray that meets either the visual or the original selects the asset.
- **Retest:** on the release-candidate player.

### Not covered here
- **Quest 3 in person:** needs the user with the headset, so it is **blocked** until then.
- **Source vs decoded stream quality:** measured in the evidence runs (decoded atlases in `Captures/<label>/browser/`).
