# Simulator proximity rehearsal

In an industrial simulator sector, open **Proximity rehearsal**, select a body-relative side and start **Crossing cart**. The cart enters the selected sector, dwells and leaves. The panel reports the nearest outward clearance at the robot body edge. A valid sweep with no return within 3.40 m displays **> 3.40 m**. Missing data displays a dash and latches the stop. After the cart clears the envelope, release the drive stick and select **Release hold**.

The footprint derives from the placed rover mesh's bounds in its body coordinate frame. At the authored orientation its width is 0.86372 m and its length is 1.166 m. The front/rear simulated LiDAR and side simulated ultrasonics sample horizontal sections of the moving proxy solids at 0.36 m and 0.60 m above the rover origin. The simulator uses the shortest distance from a body edge to a visible cross-section in the outward half-plane. This includes diagonal corners and the tilted drawbar. The stop threshold is 0.50 m on each edge. The moving actors use the same physical box colliders for this calculation and simulation scene contact. The sensors follow body yaw independently of the inspection camera.

A synthetic sample normally arrives every 50 ms of elapsed time. A gap exceeding 250 ms latches a data hold. The rehearsal can inject `lost` and `restore`. Restored input and clear sectors allow an explicit `release`. Each new industrial scene constructs its own sampler and clears its test cart when unloaded. The staging test communicates with the loopback simulator gateway.

Run `RemasterPipeline/gitex/tests/proximity.sh` to check edge distances, contact, diagonal corners and rotated sectors with the local Unity assemblies. With the built staging simulator running, execute the following from the remaster checkout. The script chooses the oil-field simulator scene, points the PTZ away, drives against the held state, checks all four crossings and finally injects a data interruption.

```sh
python3 RemasterPipeline/gitex/tests/staging_proximity.py --port 8700 --out Captures/gitex/proximity.json
```

## Packaged player results

On 2 December 2026, the staging player reported signed footprint bounds of −0.432/+0.432 m laterally and −0.583/+0.583 m longitudinally. The operator WebSocket received a held sample at front 0.493 m, rear 0.440 m, left 0.280 m and right 0.280 m. These are the first captured telemetry samples meeting the threshold on each pass. In all four cases the held rover moved 0.000 m under a drive command, remained latched after the lane cleared, and released on explicit command. A separate loss-of-data pass rejected release until data returned and the operator re-enabled travel. The PTZ was aimed 80° away from the rover’s nose on the passes. Physical headset display and comfort remain pending. [Staging state evidence](../../Captures/gitex/proximity.json) · [Browser footprint capture](../../Captures/gitex/proximity-overlay.png)
