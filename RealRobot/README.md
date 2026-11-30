# RealRobot: TatweerXR bridge to the physical robot

Separate from the simulator (`Assets/`, `LiveOpsStaging/`) and from everything on the robot. Nothing here starts by itself.

| Part | Where it runs | What it is |
|---|---|---|
| `robot/` | the robot, in its own folder `~/tatweerxr_ws` | the bridge: one ROS node, port 8790 on the Tailscale address, token + address allow-list. Reads 8 topics. Writes nothing while `drive.enabled: false` |
| `station/` | this workstation, loopback 8720 | connects to the bridge; serves the Real Robot page to this workstation directly, and to every other screen through the Live Ops gateway (`/real/ws`, same port as the simulator, so the Quest uses its usual address); asks relayed screens for the control code (`~/.config/tatweerxr/control_pin`) before they may take control; saves an evidence bundle per zone intrusion |
| `../LiveOpsStaging/web/real.html`, `js/real.js`, `js/realxr.js`, `gateway/realrobot.py` | Live Ops | the Real Robot dashboard (same theme, adaptive layout), the headset scene (VR and mixed reality), and the gateway relay. The simulator page links to it ("Real robot"); the headset entry offers Simulated robot / Real robot |
| `tests/` | this workstation | unit tests of the zone and drive gate; a mock robot; end-to-end tests on an isolated ROS domain |

```
python3 tests/test_zone.py                         # 19 unit tests
python3 tests/run_local_test.py  <out dir>         # read path against the mock: 18 checks
python3 tests/run_local_drive_test.py <out dir>    # gated write path against the mock: 21 checks
./install_on_robot.sh robot@<address>              # copies robot/ into ~/tatweerxr_ws, prepares the token; starts nothing
./go.sh start | status | stop                      # on the owner's call
python3 tests/record_position.py <label> <sector> <measured m>   # stationary target test, one position at a time
```

**Control is off until the owner switches it on.** The installed configuration has `drive.enabled: false` and
`commands.enabled: false` (the installer refuses anything else); `./go.sh control on|off` is the only switch.

| Function | How | Limits |
|---|---|---|
| Forward, backward, left and right turn | gated publisher on `/robot/control/teleop_cmd` | 0.5 m/s, 0.5 rad/s; one operator; neutral + enable; dead-man 0.3 s; latched holds |
| Stop zone | 0.5 m ahead of the nose and behind the tail (LiDAR obstacle clouds), 0.3 m each side (ultrasonics, plus LiDAR points beside the body) | an area that is not observed counts as blocked |
| Stand, sit, crawl, lock, unlock, front and rear light | `/robot/posture/command` (the robot's safety controller applies its own gates) | lease holder only; one per second; each stops driving first |
| Dock, undock, stop docking | the robot's `/dock/start`, `/dock/exit`, `/dock/stop` services | second press to confirm |
| STOP | every screen, always | latched hold |

Tests against the mock robot (isolated ROS domain, loopback): 26 unit tests, 18 read-path checks, 32 drive and
command checks, 12 page-control checks. None of the write path has run on the real robot yet.

The bridge needs the robot's own stack running (safety controller, LiDAR filters, ultrasonics): without
`/robot/safety/status` nothing is drivable, and without the obstacle clouds every sector is 'not observed'.

## In the headset

Open the usual Live Ops address on the Quest, choose **Real robot** in the entry dialog (or the "Real robot" button on
the dashboard), then **Enter VR**, **Mixed reality**, or stay on the flat dashboard.

- Ahead: the front camera, 2.6 m wide. Above it, like a mirror: the rear camera. Each shows its picture age; a stale
  picture turns grey and says FROZEN.
- Below, at hand height: the console with the top-down zone view, the robot's state, STOP, Take control, Enable drive and
  every command. Point with either controller, pull the trigger to press.
- Left stick: forward/back and turn (speed slider on the dashboard sets the cap, at most 0.5 m/s). Right A: Enable drive.
  Right B or pressing the left stick: STOP.
- Taking control from the headset asks once for the control code (`cat ~/.config/tatweerxr/control_pin` on the workstation).
