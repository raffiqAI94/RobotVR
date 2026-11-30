# TatweerXR bridge (robot side)

A separate, self-contained folder. It does not belong to, modify or depend on writing to any of the robot's existing
workspaces, services or configuration. Removing this folder removes it completely.

| | |
|---|---|
| Process | one Python process, ROS node `/tatweerxr_bridge`; started only by `./start_bridge.sh`, never automatically |
| Port | 8790, on the Tailscale address only; token + address allow-list (`bridge.yaml`, `secrets/token`) |
| Reads | 8 topics, newest message only: `/robot/safety/status`, `/front_camera/image_compressed`, `/rear_camera/image_compressed`, `/cm/front_obstacles`, `/cm/rear_obstacles`, `/uss/left/range`, `/uss/right/range`, `/odom/current_pose` |
| Writes | **nothing** while `drive.enabled: false` (the node then has no publisher). With `drive.enabled: true`: one gated publisher on `/robot/control/teleop_cmd` |
| Never does | change mode, posture, e-stop, ownership, parameters, or any file outside this folder |

```
./start_bridge.sh        # self-test, then start in the background (logs/bridge.log)
./stop_bridge.sh
python3 tatweerxr_bridge.py --selftest     # after sourcing the robot's ROS environment
```

`zone.py` holds the stop-zone geometry (0.5 m outward from the footprint, corners included; unobserved = unknown) and
the drive gate. It is unit-tested on the TatweerXR workstation (`RealRobot/tests`).
