# The physical robot: discovery findings

**2026-11-30, read-only.** Method: SSH login as the robot user; listing and subscribing only; reading configuration and source (a local copy, kept out of git). Nothing was published, no service was called, nothing was changed on the robot. Addresses, coordinates and credentials are left out.

Evidence is under `Captures/robot-validation/robot/`: `graph.txt` (nodes, topics, services), `live_collision_monitor.yaml`, `rates_sensors.txt`, `rates_safety.txt`, `tf_sensors.txt`, `config/` (collision monitor, safety controller, launch files). File and line references below are to the copied source: SC = `robot_low_level_safety_controller/src/safety_controller.cpp`, CRS = `config/current_robot_safety.yaml`.

## 1. Identity

| Item | Finding |
|---|---|
| Robot | **AgiBot D1 Max** quadruped. The onboard software keeps "b2" names from an earlier Unitree B2 project, which explains the topic names. |
| Onboard computers | The "NUC" (Ubuntu 22.04, ROS 2 Humble, `rmw_zenoh_cpp`, domain 24) runs the integrator's stack. A vendor computer ("RK") runs the vendor SDK gateway; a third ("NX") is linked by Zenoh. |
| Vendor SDK access | Only through the vendor node `/rk_sdk_gateway` (`/gateway/...` topics, services and actions). Its source is not on the NUC. |
| Stack size | 95 nodes, 441 topics, 188 services. Services run as `b2-*` systemd user units. |
| Nav2 | 1.1.20 (Humble), including `nav2_collision_monitor`. |

## 2. Interfaces (live measurements)

Rates are from a 10 s subscription over the robot's own transport; large messages may be under-counted.

| Interface | Topic or endpoint | Type | Rate | Freshness / note |
|---|---|---|---|---|
| Front LiDAR | `/front_lidar` | PointCloud2 | 6.0 Hz | stamp 0.15 s old |
| Rear LiDAR | `/rear_lidar` | PointCloud2 | 5.5 Hz | stamp 0.16 s old; its clock is corrected by re-stamping downstream |
| Merged cloud | `/velodyne_points` | PointCloud2 | 4.0 Hz | stamp **0.94 s** old |
| Obstacle cloud for the teleop guard | `/velodyne_points_obstacles` | PointCloud2 | 4.0 Hz | stamp **0.95 s** old |
| Obstacle clouds for the collision monitor | `/cm/front_obstacles`, `/cm/rear_obstacles` | PointCloud2 | 6.0 / 5.4 Hz | re-stamped on arrival (true age about 0.15 s) |
| Left / right ultrasonic | `/uss/left/range`, `/uss/right/range` | Range | 9.6 Hz | 0.99 m and 1.18 m at the time; cone 34°, 0.2–2.0 m |
| Front / rear camera | `/front_camera/image_compressed`, `/rear_camera/image_compressed` | JPEG 1920×1080 | 7.2 / 5.7 Hz | stamp 0.5–0.9 s old on the grabbed frames |
| "Surround" front / rear | `/surround/{front,rear}[/hd]/image_compressed` | JPEG | 12.5 Hz | **uniform grey frames** at the time; stamp is publish time, not capture time |
| Fisheye left / right | `/fisheye/*/image_compressed` | JPEG | **0 Hz** | cameras removed 2026-11-17 per the config |
| Camera video streams | vendor media server (RTSP, HLS, WebRTC) on the vendor computer | H.264 1080p | not measured | the Command Center's `/front/` and `/rear/` proxies returned 502 |
| PTZ camera | bi-spectrum (visible + thermal) PTZ dome, driven by the operator console over the camera's own HTTP API | — | — | **present in software, switched off** (`ptz_enabled: false`); no ROS topics; optical zoom 1–25× per the code |
| Odometry | `/odom/current_pose` (vendor), `/Odometry_loc` (LiDAR localisation) | Odometry | 35 Hz / 4 Hz | `/Odometry_loc` stamp 0.84 s old |
| Transforms | `/tf`, `/tf_static` | TF | 59 Hz | ultrasonics at x +0.18 m, y ±0.10 m, facing ±90°. **No transform for either LiDAR or either camera.** `base_link` is a vendor frame that is not attached to the body frame |
| Stop-state telemetry | `/robot/safety/status` (JSON), `/robot/safety/state`, `/reason`, and Bool topics | String, Bool | 20 Hz | state at the time: `MANUAL_CONTROL`, reason `MANUAL_TAKEOVER`, owner `TELEOP`, posture `WALKING`, not stopped |
| Command gateway | `/gateway/teleop/cmd_vel` → `/rk_sdk_gateway` | vendor message | — | written by the safety controller at 20 Hz |

What the cameras showed: the front camera faced a wall panel with a fiducial marker at very short range (the robot was at or near its dock); the rear camera showed an indoor hall. Frames are kept locally only.

## 3. The motion path

```
(a) Autonomous (Nav2)
    controller → velocity smoother → COLLISION MONITOR → yield manager → safety controller → vendor gateway → SDK

(b) Remote teleop, "Manual takeover"  (the robot's state during this discovery)
    operator console → /robot/control/teleop_cmd → safety controller → vendor gateway → SDK
    no collision monitor, no obstacle guard

(c) "Hold to override" during an autonomous mission
    operator console override socket → safety controller OBSTACLE GUARD → vendor gateway → SDK
    no collision monitor
```

- In (b) the controller forwards the operator's command as it is (SC:2601-2604: `out = manual_cmd_`). Only E-stop, motor over-temperature and a critically low battery block it (SC:2584-2586; CRS:113-115).
- The collision monitor sits between `/cmd_vel_smoothed` and `/b2_nav/cmd_vel_cm` and sees only Nav2 and follow-me commands.
- The obstacle guard runs only in the override branch (SC:2605-2616), which needs the robot in autonomous mode.
- Teleop speed limits: 2.0 m/s in the console, 3.0 m/s in the controller. There is no low-speed mode.

## 4. The stop zones against the 0.5 m requirement

Requirement: stop for any obstacle within **0.5 m outward from the footprint boundary**, corners included.

Footprint used below: nominal ±0.55 m × ±0.30 m; the measured body in the robot's own configuration is ±0.62 m × ±0.34 m (second figure in each cell).

| Side | Collision monitor, as running (narrow profile) | Collision monitor, normal profile | Override guard |
|---|---|---|---|
| Front, within ±0.38 m of the centre line | 0.50 / 0.43 m | 0.50 / 0.43 m | 0.40 / 0.33 m |
| Rear | 0.12 / 0.05 m | **0** (the 0.50 m circle ends inside the tail) | 0.40 / 0.33 m |
| Left / right | 0.12 / 0.08 m | 0.20 / 0.16 m near the middle only | no stop for forward motion |
| Corners | 0.17 / 0.09 m diagonal | **0** | 0.02 m / none (rotation circle 0.65 m) |
| Applies to remote teleop | **no** | **no** | only in override during autonomy |

Other facts that bear on the zone:

- **Blind box.** Points inside ±0.62 m × ±0.34 m are removed from every obstacle cloud. Nothing touching the body is seen.
- **Height band.** The collision monitor's clouds start about 0.30 m above the floor (the configuration comments say 0.15 m). Low objects are not seen by it.
- **Six or more points** are needed to trigger a stop zone.
- **Ultrasonics stop nothing.** Both are disabled as collision monitor sources and are display-only in the console.
- **Stale sensor.** In this Nav2 release a source older than 2.5 s is ignored, not treated as a stop (the node's own log text: "Ignoring the source"). The override guard does the opposite: a missing, stale or late cloud is a stop.
- **Detection delay.** The override guard reads a cloud that is about 0.95 s old at 4 Hz. At 1.0 m/s the robot covers about a metre before the guard can react.
- **No latch.** After an obstacle clears, motion resumes by itself while a command is still held. Nothing asks for a neutral stick.
- **Self-started motion.** In autonomy the yield manager begins a slow reverse by itself after the front zone has been blocked for 5 s.

## 5. Who can command the robot over the network

| Entry point | Protection | Can it move the robot? |
|---|---|---|
| Command Center telemetry socket (the `/gps` path seen earlier) | none | **No.** It runs read-only (`gps_only: true`, verified live); every command is refused. The earlier concern is closed. |
| Operator console (two HTTPS ports) | source address must be on the robot's own networks or one listed address; no login in the running mode; a 30 s control lease between browsers | **Yes**: manual teleop up to 2.0 m/s with no obstacle stop, the guarded override, missions, posture, e-stop |
| Teleops dashboard | loopback only (needs an SSH tunnel); running with its **live** backend | **Yes**, and it writes to the vendor gateway directly, **bypassing the safety controller** |
| **ROS 2 transport (Zenoh router)** | **none: no authentication, no access control, robot firewall inactive; listening on every interface; reachable from this workstation over the tailnet** (connection test only) | **Potentially yes.** Any device that reaches it and runs ROS 2 with the same transport and domain could publish any topic, including velocity commands to the vendor gateway. Not attempted. |
| Vendor handset | vendor | Yes; it pre-empts everything except e-stop |
| SSH | key login | the robot user has password-less administrator rights |

## 6. Fail-safes in the safety controller

| Condition | Autonomy / override | Remote teleop (manual takeover) |
|---|---|---|
| Command stops arriving | zero after 0.2 s / 0.5 s | zero after 0.5 s; console dead-man 0.35 s |
| Operator link lost | override: latched stop | console sends zero; the browser **resumes by itself** if the pad is still held after a stall |
| Operator heartbeat to the controller | not required (`require_remote_heartbeat: false`) | not required |
| Base feedback missing | blocks motion after 2 s, but LiDAR odometry also counts as "feedback" | **does not block** |
| Hardware e-stop | stop, latch, explicit reset needed | stop; after reset the next command drives |
| Operator e-stop released | autonomy **continues by itself** | — |

## 7. Stop telemetry available for a display

- `/robot/safety/status` (JSON, 20 Hz): state, reason, e-stop flags, owner, walking / stopped, and for the override the blocked direction (`FRONT_STOP`, `REAR_STOP`, `LEFT_STOP`, `RIGHT_STOP`, `ROTATION_STOP`, `CLOUD_STALE`, …).
- There is **no obstacle reason** in the reason list, **no measured clearance**, and no event time. A collision monitor stop appears only in its log.
- `/surround/obstacle_contour`: nearest distance in 180 sectors at 4 Hz, display-only, published only while subscribed. This is the only per-direction distance feed.
- The collision monitor publishes the shapes of its zones (`/b2_nav/polygon_stop*`).

## 8. Requirement by requirement

| Requirement | Test | Environment | Result | Next action |
|---|---|---|---|---|
| Identity, model, SDK, ROS release | SSH, process and package listing | physical robot | **Verified** | — |
| Front and rear camera feeds exist and are fresh | subscription, frame grab | physical robot | **Verified** (6–7 Hz JPEG; stamps 0.5–0.9 s old) | measure camera-to-display delay once a display exists |
| Feed identity, orientation, mirroring with a moved marker | — | physical robot | **Untested** | operator moves a marker at front and rear |
| PTZ control and feedback, 360° pan, tilt limits, zoom | configuration read | physical robot | **Untested**: PTZ switched off | enable the PTZ in the console, then test |
| Front / rear LiDAR, left / right ultrasonics present | subscription | physical robot | **Verified** | — |
| Sensor poses, field of view, minimum range, blind areas | transforms, configuration | physical robot | **Partly**: ultrasonic poses known; LiDAR extrinsics are marked as placeholders; no camera or LiDAR transforms | measure on the robot |
| Remote driving passes through an onboard collision monitor | source and live parameters | physical robot | **Failed**: manual teleop bypasses the collision monitor and the obstacle guard | add a guard to the manual teleop branch, or drive only through the guarded override |
| 0.5 m outward from the footprint, corners included | zone geometry | physical robot | **Failed** by configuration (table in section 4) | redefine the zones from the measured footprint |
| Stop on stale sensors | source, node text | physical robot | **Failed** for the collision monitor (ignored); **verified by design** for the override guard | physical test of the guard |
| Stop on bad transforms | — | physical robot | **Untested** | physical test |
| Stop on loss of operator heartbeat | source | physical robot | **Partly**: command timeouts exist; no heartbeat requirement | enable and test |
| Stop on missing base feedback | source | physical robot | **Failed** for teleop | — |
| Releasing an obstacle or restoring a link never starts motion | source | physical robot | **Failed**: non-latching guards, browser auto-resume, yield back-off, e-stop release in autonomy | require neutral and re-enable |
| Robot-side stop event with cause, direction, sensor, time, clearance | topic and source read | physical robot | **Partly**: direction only, and only in override | add a structured stop event |
| Static 0.5 m tests with a soft target at eight positions | — | physical robot | **Untested** | robot on open floor, operator places the target; detection can be read from the obstacle clouds without any motion |
| Rear target with the PTZ facing forward | — | physical robot | **Untested** (PTZ off) | after the PTZ is enabled |
| Low-speed stop: time and distance to standstill | — | physical robot | **Not run**: the precondition fails for remote teleop (no onboard stop in that path) | possible today only for the autonomy and override paths, as a separate supervised test |

## 9. Changes the robot side needs before supervised VR driving (proposals)

1. **Close the open ROS transport**: restrict the Zenoh router to the robot's internal interfaces or add access control; turn the firewall on. Until then anyone on the tailnet or the robot's networks may be able to command the robot.
2. **Put an obstacle stop in the manual teleop branch** of the safety controller (the override guard's logic, fail-closed on stale data), and a low-speed cap for remote driving.
3. **Redefine the stop zones from the measured footprint plus 0.5 m**, corners included, and use the fast clouds (0.15 s) for the teleop guard, not the 0.95 s merged cloud.
4. **Latch stops**: resume only after a neutral command and a deliberate re-enable. Remove the browser auto-resume for remote driving.
5. **Publish a structured stop event**: cause, direction, triggering sensor, time, measured clearance, hold state.
6. Decide the role of the ultrasonics (they currently stop nothing) and of low obstacles (below 0.30 m).
7. Stop the Teleops dashboard's live backend, or route it through the safety controller.
8. Give TatweerXR its own identity on the operator console (token mode or one allowed address) and integrate through the console's guarded interfaces: status push for telemetry, the override socket for driving, the console's PTZ interface for the camera.
