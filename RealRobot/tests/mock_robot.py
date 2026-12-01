#!/usr/bin/env python3
"""A MOCK robot for testing the bridge on the workstation: publishes the topics the bridge reads, with a scripted scene.
Run it only on an isolated ROS domain (run_local_test.sh sets ROS_DOMAIN_ID=77 and ROS_LOCALHOST_ONLY=1); it has nothing
to do with the real robot. Everything it shows is a FIXTURE and is labelled so in the camera pictures.

Scene (repeats every 44 s):
   0- 8 s  nothing near
   8-16 s  a target approaches the nose from 1.6 m to 0.06 m
  16-22 s  target 0.25 m behind the tail (front camera shows a clear view)
  22-28 s  target at the front-left corner, 0.40 m; left ultrasonic reads 0.45 m
  28-33 s  the rear LiDAR stops publishing (its sectors must become 'unknown')
  33-38 s  nothing near; the rear camera freezes
  38-44 s  nothing near
"""
import os
import io, json, math, time
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String
from sensor_msgs.msg import CompressedImage, PointCloud2, PointField, Range
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from std_srvs.srv import SetBool, Trigger
from PIL import Image, ImageDraw

HL, HW = 0.62, 0.34


def cloud(node, pts):
    m = PointCloud2(); m.header.frame_id = "body"; m.header.stamp = node.get_clock().now().to_msg()
    a = np.asarray(pts, np.float32).reshape(-1, 3)
    m.height, m.width, m.point_step = 1, len(a), 12; m.row_step = 12 * len(a); m.is_dense = True
    m.fields = [PointField(name=n, offset=4 * i, datatype=PointField.FLOAT32, count=1) for i, n in enumerate("xyz")]
    m.data = a.tobytes(); return m


def blob(x, y, n=40, r=0.06, seed=0):
    g = np.random.default_rng(seed); p = g.normal(0, r, (n, 3)).astype(np.float32); p[:, 0] += x; p[:, 1] += y; p[:, 2] = np.abs(p[:, 2]) + 0.4; return p


def background(front, seed):
    g = np.random.default_rng(seed); n = 150
    x = g.uniform(1.8, 3.2, n) * (1 if front else -1); y = g.uniform(-3, 3, n)
    return np.stack([x, y, g.uniform(0.3, 1.5, n)], 1).astype(np.float32)


NOISE = Image.fromarray(np.kron(np.random.default_rng(5).integers(0, 255, (68, 120, 3), dtype=np.uint8), np.ones((16, 16, 1), dtype=np.uint8))) if os.environ.get("MOCK_NOISE") else None


def load_scene(folder):
    """A captured real scene (front.jpg, rear.jpg, lm.npy from the robot's merged LiDAR) instead of the made-up one."""
    a = np.load(os.path.join(folder, "lm.npy")); a = a[(a[:, 2] > -0.42) & (a[:, 2] < 1.2)]; own = (np.abs(a[:, 0]) < HL) & (np.abs(a[:, 1]) < HW)
    return {"pts": a[~own].astype(np.float32), **{n: open(os.path.join(folder, n + ".jpg"), "rb").read() for n in ("front", "rear")}}


SCENE = load_scene(os.environ["MOCK_SCENE"]) if os.environ.get("MOCK_SCENE") else None


class Mock(Node):
    def __init__(self):
        super().__init__("mock_robot_fixture")
        self.t0 = time.time(); self.frame_no = 0; self.heard = None
        self.status = self.create_publisher(String, "/robot/safety/status", 10)
        self.merged = self.create_publisher(PointCloud2, "/velodyne_points_obstacles", qos_profile_sensor_data)
        self.uss = {s: self.create_publisher(Range, "/uss_driver/uss_%s/range" % s, qos_profile_sensor_data) for s in ("left", "right")}
        self.takeover = True
        self.create_service(SetBool, "/robot/control/manual_takeover", self.on_takeover)
        self.cam = {n: self.create_publisher(CompressedImage, "/%s_camera/image_compressed" % n, qos_profile_sensor_data) for n in ("front", "rear")}
        self.odom = self.create_publisher(Odometry, "/odom/current_pose", qos_profile_sensor_data)
        # what a bridge with drive enabled would send (never the case in the read-only tests): only recorded
        self.create_subscription(Twist, "/robot/control/teleop_cmd", self.on_cmd, 10)
        # posture, lights and dock commands: recorded and mirrored into the status (FIXTURE behaviour, not the real robot's)
        self.posture, self.detail, self.dock = "WALKING", "FIXTURE", "idle"
        self.dock_pub = self.create_publisher(String, "/dock/status", 10)
        self.create_subscription(String, "/robot/posture/command", self.on_posture, 10)
        for name, state in (("start", "docking"), ("exit", "undocking"), ("stop", "idle")):
            self.create_service(Trigger, "/dock/" + name, lambda req, res, state=state: self.on_dock(res, state))
        self.create_timer(0.05, self.fast); self.create_timer(0.167, self.clouds); self.create_timer(0.1, self.ranges); self.create_timer(0.1 if os.environ.get("MOCK_NOISE") else 0.15, self.images)

    def on_cmd(self, m):
        self.heard = (time.time(), m.linear.x, m.angular.z)

    def on_posture(self, m):
        new = {"stand": "WALKING", "sit": "LYING", "crawl": "CRAWLING", "lock": "LOCKED", "unlock": "STANDING"}.get(m.data)
        if new: self.posture = new
        self.detail = "FIXTURE last command: " + m.data

    def on_takeover(self, req, res):
        self.takeover = bool(req.data); res.success = True; res.message = "fixture teleop mode " + ("on" if req.data else "off"); return res

    def on_dock(self, res, state):
        self.dock = state; self.detail = "FIXTURE dock: " + state; res.success = True; res.message = "fixture " + state; return res

    def t(self):
        return (time.time() - self.t0) % 44.0

    def fast(self):
        heard = self.heard and time.time() - self.heard[0] < 0.5
        s = {"state": "MANUAL_CONTROL", "reason": "MANUAL_TAKEOVER", "detail": self.detail, "posture": self.posture, "estop": False, "operator_estop": False,
             "safety_takeover": True, "manual_takeover": self.takeover, "autonomous_enabled": False, "comm_fault": False, "motor_overtemp": False, "owner": "TELEOP" if self.takeover else "UNKNOWN",
             "teleops_owned": True, "walking": True, "stopped": not heard, "teleop_override": False, "override_guard": "IDLE", "obstacle_sensing_fresh": True}
        self.status.publish(String(data=json.dumps(s)))
        self.dock_pub.publish(String(data=json.dumps({"connected": True, "arc_state": "FIXTURE_" + self.dock.upper(), "docking": self.dock == "docking",
                                                      "undocking": self.dock == "undocking", "charging": False, "vendor_has_motion": self.dock in ("docking", "undocking"),
                                                      "can_exit": False, "last_command": self.dock, "last_error": ""})))
        o = Odometry(); o.header.stamp = self.get_clock().now().to_msg()
        if heard: o.twist.twist.linear.x, o.twist.twist.angular.z = self.heard[1], self.heard[2]
        self.odom.publish(o)

    def clouds(self):
        if SCENE is not None:
            m = cloud(self, SCENE["pts"]); m.header.frame_id = "velodyne"; self.merged.publish(m); return
        t = self.t(); f, r = [background(True, 1)], [background(False, 2)]
        if 8 <= t < 16: f.append(blob(HL + 1.6 - 1.54 * (t - 8) / 8, 0.0, seed=int(t * 6)))
        if 16 <= t < 22: r.append(blob(-(HL + 0.25), 0.05, seed=int(t * 6)))
        if 22 <= t < 28: f.append(blob(HL + 0.20, HW + 0.28, seed=int(t * 6)))
        # one merged cloud, like the robot's LiDAR package; while the rear LiDAR is 'down' its half is simply missing
        m = cloud(self, np.concatenate(f + ([] if 28 <= t < 33 else r))); m.header.frame_id = "velodyne"; self.merged.publish(m)

    def ranges(self):
        t = self.t()
        for side, val in (("left", 0.45 if 22 <= t < 28 and SCENE is None else 1.0), ("right", 1.2)):
            m = Range(); m.header.stamp = self.get_clock().now().to_msg(); m.header.frame_id = "uss_%s_link" % side
            m.radiation_type, m.field_of_view, m.min_range, m.max_range, m.range = Range.ULTRASOUND, 0.0, 0.0, 0.0, float(val)   # the raw driver leaves the limits at 0
            self.uss[side].publish(m)

    def images(self):
        t = self.t(); self.frame_no += 1
        for name, colour in (("front", (40, 70, 110)), ("rear", (90, 60, 40))):
            if name == "rear" and 33 <= t < 38: continue          # frozen rear camera
            if SCENE is not None:
                m = CompressedImage(); m.header.stamp = self.get_clock().now().to_msg(); m.format = "jpeg"; m.data = SCENE[name]; self.cam[name].publish(m); continue
            im = Image.new("RGB", (1280, 720), colour); d = ImageDraw.Draw(im)
            if NOISE is not None: k = (self.frame_no * 37) % 600; im.paste(NOISE.crop((k, k // 2, k + 1280, k // 2 + 720)))      # a busy scene: costs real bits
            x = int(640 + 500 * math.sin(time.time() * 1.5)); d.rectangle([x - 40, 300, x + 40, 420], fill=(240, 200, 40))
            d.text((40, 40), "FIXTURE · %s camera · frame %d · scene %.1f s" % (name.upper(), self.frame_no, t), fill=(255, 255, 255))
            d.text((40, 70), "ARROW POINTS TO THE ROBOT'S LEFT  <----", fill=(255, 255, 255))
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=70)
            m = CompressedImage(); m.header.stamp = self.get_clock().now().to_msg(); m.header.frame_id = "camera_" + name; m.format = "jpeg"; m.data = buf.getvalue()
            self.cam[name].publish(m)


def main():
    rclpy.init(); n = Mock()
    try: rclpy.spin(n)
    except KeyboardInterrupt: pass


if __name__ == "__main__":
    main()
