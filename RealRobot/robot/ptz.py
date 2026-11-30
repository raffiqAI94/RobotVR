"""The robot's inspection camera (HikMicro bi-spectrum PTZ, Hikvision ISAPI) as one more camera of the bridge.

Reading: JPEG pictures (101 visible, 201 thermal) while somebody is connected, at most one every 0.2 s.
Moving (only with `control`): absolute positions inside configured limits. An absolute move ends by itself, so a lost link
can never leave the head turning; only the newest wanted position is kept, at most five a second.
Login: the camera locks an account after repeated refusals. After a refusal nothing is sent for 60 s, and after three
refusals in a row nothing more until the bridge is restarted.
"""
import json
import logging
import math
import os
import re
import stat
import threading
import time

log = logging.getLogger("tatweerxr_bridge.ptz")
STREAMS = {"visible": 101, "thermal": 201}


def number(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


class PtzCamera:
    def __init__(self, cfg, wanted, on_picture, session=None, clock=time.monotonic, sleep=time.sleep):
        self.cfg, self.wanted, self.on_picture, self.session, self.clock, self.sleep = cfg, wanted, on_picture, session, clock, sleep
        self.use, self.control = bool(cfg.get("use")), bool(cfg.get("use") and cfg.get("control"))
        self.source, self.status, self.refused, self.quiet_until = "visible", "off" if not self.use else "starting", 0, 0.0
        self.pose, self.target, self.lock = None, None, threading.Lock()
        self.base = "http://%s:%d" % (cfg.get("host", ""), int(cfg.get("port", 80)))

    def start(self):
        if self.use:
            threading.Thread(target=self.run, daemon=True, name="ptz-picture").start()
            threading.Thread(target=self.run_pose, daemon=True, name="ptz-pose").start()

    def state(self):
        return {"use": self.use, "control": self.control, "status": self.status, "source": self.source,
                "pan": self.pose and self.pose[0], "tilt": self.pose and self.pose[1], "zoom": self.pose and self.pose[2]}

    # ---- wishes from the operator
    def set_source(self, source):
        if source in STREAMS:
            self.source = source

    def goto(self, pan, tilt, zoom):
        if not self.control or self.status != "ok":
            return False
        c, new = self.cfg, []
        low = (-float(c.get("max_pan", 120)), float(c.get("min_tilt", -45)), 1.0)
        high = (float(c.get("max_pan", 120)), float(c.get("max_tilt", 45)), float(c.get("max_zoom", 10)))
        with self.lock:
            now = self.target or self.pose
            if now is None:
                return False                       # where it looks is not known yet: no move
            for i, v in enumerate((pan, tilt, zoom)):
                v = number(v)
                new.append(now[i] if v is None else max(low[i], min(high[i], v)))
            self.target = tuple(new)
        return True

    # ---- camera side
    def login(self):
        path = os.path.expanduser(self.cfg.get("credentials_file", ""))
        if not os.path.exists(path):
            self.status = "no_login"; return False
        if stat.S_IMODE(os.stat(path).st_mode) & 0o077:
            self.status = "login_file_not_private"; return False      # chmod 600 first
        try:
            d = json.load(open(path)); user, password = d["username"], d["password"]
        except Exception:
            self.status = "login_file_unreadable"; return False
        import requests
        from requests.auth import HTTPDigestAuth
        self.session = requests.Session(); self.session.auth = HTTPDigestAuth(user, password); self.session.trust_env = False
        return True

    def request(self, method, path, body=None, timeout=2.5):
        r = self.session.request(method, self.base + path, data=body, timeout=timeout, headers={"Content-Type": "application/xml"} if body else None)
        if r.status_code == 401:
            raise PermissionError
        if r.status_code == 403 and method == 'PUT':
            self.control = False; log.warning('this camera user may not move the camera: view only')
            return b''
        if r.status_code >= 400:
            raise OSError("HTTP %d" % r.status_code)
        self.refused = 0
        return r.content

    def failed(self, e):
        if isinstance(e, PermissionError):
            self.refused += 1; self.quiet_until = self.clock() + 60.0; self.target = None
            self.status = "login_refused" if self.refused < 3 else "login_refused_stopped"
            log.warning("camera refused the request (%d); quiet for 60 s", self.refused)
        else:
            self.status, self.quiet_until = "unreachable", self.clock() + 2.0
            self.target = None

    def step(self):
        """One picture. Returns the seconds to wait."""
        if self.refused >= 3:
            return 5.0
        if not self.wanted() or self.clock() < self.quiet_until:
            return 0.2
        if self.session is None and not self.login():
            return 5.0
        t0, stamp = self.clock(), time.time()
        try:
            jpeg = self.request("GET", "/ISAPI/Streaming/channels/%d/picture?videoResolutionWidth=1280&videoResolutionHeight=720" % STREAMS[self.source])
            if not jpeg.startswith(b"\xff\xd8"):
                raise OSError("not a JPEG")
            self.status = "ok"; self.on_picture(jpeg, stamp)
        except Exception as e:
            self.failed(e)
        return max(0.02, 0.2 - (self.clock() - t0))

    def step_pose(self):
        """Read where it looks; send the newest wanted position, if any."""
        if self.status != "ok" or not self.wanted() or self.clock() < self.quiet_until:
            with self.lock:
                self.target = None                 # nobody watching or no camera: a wish does not wait for later
            return 0.5
        path = "/ISAPI/PTZCtrl/channels/1/absoluteEx"
        try:
            with self.lock:
                target, self.target = self.target, None
            if target and self.control:
                self.request("PUT", path, "<PTZAbsoluteEx><elevation>%.2f</elevation><azimuth>%.2f</azimuth><absoluteZoom>%.2f</absoluteZoom><horizontalSpeed>30</horizontalSpeed>"
                             "<verticalSpeed>30</verticalSpeed></PTZAbsoluteEx>" % (target[1], target[0] % 360.0, target[2]))
            text = self.request("GET", path).decode("utf-8", "replace")
            v = [float(re.search(r"<%s[^>]*>\s*([-\d.]+)" % tag, text).group(1)) for tag in ("azimuth", "elevation", "absoluteZoom")]
            self.pose = (round((v[0] + 180.0) % 360.0 - 180.0, 1), round(v[1], 1), round(v[2], 2))
        except Exception as e:
            self.failed(e if isinstance(e, PermissionError) else OSError(str(e)))
        return 0.2

    def run(self):
        while True:
            self.sleep(self.step())

    def run_pose(self):
        while True:
            self.sleep(self.step_pose())
