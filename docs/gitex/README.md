# TatweerXR GITEX simulator

The Linux robot node runs all twelve industrial inspections alongside the existing ADNOC, Civil Defence and Police sites. The machine renders a monoscopic surround atlas and PTZ, thermal and overwatch views through the existing Unity 6000.3.28f1 URP/Vulkan pipeline. The staging gateway encodes H.264 with NVENC. The browser and Quest use the existing receiver, joystick mapping, PTZ controls and local head tracking.

## Launch and reset

Run the following in `/data/Raffiq/TatweerXR_Remaster` on robotworkstation. A local launch opens on solar PV. The header lets the operator choose any sector.

```bash
RemasterPipeline/gitex/exhibit.sh start
RemasterPipeline/gitex/exhibit.sh reset normal
RemasterPipeline/gitex/exhibit.sh reset changed
RemasterPipeline/gitex/exhibit.sh restart gitex-11
RemasterPipeline/gitex/exhibit.sh stop
```

Open the [staging operator screen](http://127.0.0.1:8700/). Choose **Full 360°** in the existing view menu to look behind the rover. Select the inspection checkpoint, use **Go to** or manual driving, and park. The equipment card and PTZ follow the selected item. The **Evidence** panel offers a stored clean comparison, a time-stamped capture with an operator note, and a report review action. For RO, select the train gauge for a reading and **Coupling C-02 and drip area** to look below it. The review takes its image and instrument reading at the same simulation time. Opening an evidence frame preserves the still and shows a live inset. Finished reports remain accessible in the report list after restart.

Normal and changed runs use the same starting pose. The well and desalination runs also offer a glare variant. Solar and wastewater offer labelled 24× playback. Free drive, pan and zoom remain available through the existing simulator. Sun, equipment positions and a separate robot-height optical review lens define each reference comparison. The physical rover camera retains the project mount.

## Build and evidence

```bash
RemasterPipeline/gitex/exhibit.sh build
RemasterPipeline/unity/unity-batch.sh TatweerXR.Gitex.Editor.CoastalCalibration.Validate
python3 RemasterPipeline/gitex/process_dimensions.py
bash RemasterPipeline/gitex/tests/proximity.sh
python3 RemasterPipeline/gitex/tests/stale_reply.py
```

The [packaged Linux player](../../Staging/TatweerXR-GITEX-Linux64.tar.gz) contains the executable, UnityPlayer.so, data directory and build record. To restore this build in the project checkout, extract it under `Staging/`. The [build manifest](../../Captures/gitex/build.json) records the archive size and SHA-256. The executable is `Staging/gitex-release/TatweerRobotNode.x86_64`. The staging launcher binds loopback 8700/9710/9711 and selects an isolated recorder. The real-station address is the closed loopback discard port. Staging does not publish new content to the live gateway or Tailscale.

- [Twelve-sector acceptance record](acceptance.md)
- [Interactive original and player comparisons](../../Captures/gitex/visual-review/index.html)
- [Original references and equipment photographs](references/REAL_OBJECT_INDEX.html)
- [Process equipment and dimensions](process-environments.md), [solar aisle](solar.md), [coastal and water-treatment sectors](coastal-field-guide.md)
- [Source and licence manifest](asset-manifest.md)
- [Instructor cards and grading key](instructor-fixtures.json)
- [Moving-cart rehearsal](process-proximity.md)

## Rehearse the branch

The staging launcher accepts ordinary robot arguments for capture and benchmarking. Run the QA player in a separate staging session from the operator rehearsal. The native pass writes each lens pose, projected markers, real frames, dry-route fingerprints, mechanical reset checks, memory and frame-time percentiles. The receiver script operates the visible sector chooser, drives and reverses, selects an asset, stores photographs, closes the review and reopens the report.

```bash
export STAGING_PLAYER=gitex-release STAGING_DATA="$PWD/Staging/gitex-data-exhibit"
LiveOpsStaging/scripts/staging.sh start --robot-arg -gitexReview --robot-arg "$PWD/Staging/gitex-review-rerun"
# The QA player exits after all 12 player.json files appear.
LiveOpsStaging/scripts/staging.sh stop
RemasterPipeline/gitex/exhibit.sh start
python3 RemasterPipeline/gitex/rehearse.py Staging/gitex-rehearsal gitex-{01..12}
python3 RemasterPipeline/gitex/revisit.py Staging/gitex-rehearsal
RemasterPipeline/gitex/quest-check.sh
```

The USB headset check uses a temporary ADB reverse port on one connected Quest and launches its browser at localhost. It records entry and exit from an immersive session on the isolated gateway. For a booth acceptance record, an operator should also judge head turns, reverse driving, readability and comfort on the intended Tailscale path. The supplied calibrated captures and browser preview identify their own test surfaces.

## Return to the previous setup

Stop the staging session with `RemasterPipeline/gitex/exhibit.sh stop`. The production services continue using their existing binaries. The original development branch is `remaster`; use `git switch remaster` when finished with this branch.
