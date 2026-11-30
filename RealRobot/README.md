# RealRobot: TatweerXR bridge to the physical robot

Separate from the simulator (`Assets/`, `LiveOpsStaging/`) and from everything on the robot. Nothing here starts by itself.

| Part | Where it runs | What it is |
|---|---|---|
| `robot/` | the robot, in its own folder `~/tatweerxr_ws` | the bridge: one ROS node, port 8790 on the Tailscale address, token + address allow-list. Reads 8 topics. Writes nothing while `drive.enabled: false` |
| `station/` | this workstation, loopback 8720 | connects to the bridge, serves the Real Robot view (front and rear camera with frame age, top-down zone view, status strip, zone events) and saves an evidence bundle per intrusion |
| `tests/` | this workstation | unit tests of the zone and drive gate; a mock robot; end-to-end tests on an isolated ROS domain |

```
python3 tests/test_zone.py                         # 19 unit tests
python3 tests/run_local_test.py  <out dir>         # read path against the mock: 18 checks
python3 tests/run_local_drive_test.py <out dir>    # gated write path against the mock: 21 checks
./install_on_robot.sh robot@<address>              # copies robot/ into ~/tatweerxr_ws, prepares the token; starts nothing
./go.sh start | status | stop                      # on the owner's call
python3 tests/record_position.py <label> <sector> <measured m>   # stationary target test, one position at a time
```

**Driving stays off.** `drive.enabled` is false in the installed configuration and the installer refuses any other
value. The gate (one driver, neutral + enable, dead-man 0.3 s, late-frame rejection, 0.5 m zone from the footprint with
corners, unknown = stop, 0.30 m/s cap, latched holds) is proven against the mock only. It needs the stationary
detection test on the real sensors, and the owner's decision, before it is ever enabled on the robot.
