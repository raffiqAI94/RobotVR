#!/usr/bin/env python3
"""The WRITE path, end to end, on the WORKSTATION against the MOCK robot only (isolated ROS domain 77, loopback):
a test bridge with drive.enabled TRUE, a client that behaves like an operator, and the mock, which records what
arrives on /robot/control/teleop_cmd and mirrors it into its odometry. The real robot is not involved and its bridge
configuration keeps drive.enabled false.

   run_local_drive_test.py <out dir>
"""
import asyncio, json, os, signal, subprocess, sys, time
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_drive_test.yaml").write_text(yaml.safe_dump(cfg))
procs, checks = [], []
def start(name, cmd):
    p = subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid); procs.append(p)
def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail)); print("%-4s %-70s %s" % ("ok" if ok else "FAIL", name, detail))
URL = "ws://127.0.0.1:8792/?token=" + token.read_text()


class Operator:
    def __init__(self): self.st, self.replies, self.cmds, self.seq, self.stick = None, [], [], 0, None
    async def open(self):
        import websockets
        self.ws = await websockets.connect(URL, max_size=8 << 20); self.task = asyncio.ensure_future(self.read()); self.push = asyncio.ensure_future(self.frames()); return self
    async def read(self):
        async for m in self.ws:
            if isinstance(m, str):
                d = json.loads(m)
                if d["t"] == "status": self.st = d
                elif d["t"] == "drive": self.replies.append(d)
                elif d["t"] == "cmd": self.cmds.append(d)
    async def frames(self):
        while True:
            if self.stick is not None:
                self.seq += 1; await self.ws.send(json.dumps({"t": "drive", "op": "frame", "seq": self.seq, "ms": time.time() * 1000, "vx": self.stick[0], "wz": self.stick[1]}))
            await asyncio.sleep(0.05)
    async def op(self, name):
        n = len(self.replies); await self.ws.send(json.dumps({"t": "drive", "op": name}))
        for _ in range(40):
            await asyncio.sleep(0.05)
            r = [x for x in self.replies[n:] if x.get("op") == name]
            if r: return r[-1]
        return {}
    async def cmd(self, name, wait=0.8):
        n = len(self.cmds); await self.ws.send(json.dumps({"t": "cmd", "name": name})); await asyncio.sleep(wait)
        return self.cmds[n:]
    vx = property(lambda self: self.st["odom"]["vx"] if self.st and self.st["odom"] else None)
    posture = property(lambda self: self.st["robot"].get("posture") if self.st else None)
    hold = property(lambda self: self.st["drive"]["hold"] if self.st else None)
    armed = property(lambda self: self.st["drive"]["armed"] if self.st else None)
    async def close(self): self.push.cancel(); self.task.cancel(); await self.ws.close()


async def main():
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); t0 = time.time(); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8792" % (ROOT, out / "bridge_drive_test.yaml")); await asyncio.sleep(4)
    scene = lambda: (time.time() - t0) % 44.0
    async def until(t):
        while not (t <= scene() < t + 1.0): await asyncio.sleep(0.05)
    a = await Operator().open(); b = await Operator().open(); await asyncio.sleep(1.0)
    check("before anything: nothing reaches the robot", a.vx == 0 and a.st["robot"]["stopped"] is True, "vx %s" % a.vx)
    a.stick = (1.0, 0.0); await asyncio.sleep(0.6)
    check("stick pushed without lease or enable: no motion", a.vx == 0)
    r = await a.op("acquire"); check("operator A takes the lease", r.get("ok"), r.get("result"))
    r = await b.op("acquire"); check("operator B is refused while A holds it", r.get("ok") is False and str(r.get("result")).startswith("BUSY"), r.get("result"))
    r = await a.op("enable"); check("enable with the stick pushed is refused", r.get("ok") is False and r.get("result") == "STICK_NOT_NEUTRAL", r.get("result"))
    a.stick = (0.0, 0.0); await asyncio.sleep(0.3); r = await a.op("enable"); check("enable after neutral", r.get("ok"), r.get("result"))
    a.stick = (1.0, 0.0); await asyncio.sleep(1.0)
    check("full stick drives at the 0.5 m/s cap", a.vx is not None and abs(a.vx - 0.50) < 0.02, "vx %.2f m/s" % a.vx)
    a.stick = (0.0, 1.0); await asyncio.sleep(0.9); check("left turn, capped", abs(a.st["odom"]["wz"] - 0.50) < 0.02 and a.vx == 0, "wz %.2f rad/s" % a.st["odom"]["wz"])
    a.stick = (-1.0, 0.0); await asyncio.sleep(1.0); check("backward, capped", abs(a.vx + 0.50) < 0.02, "vx %.2f m/s" % a.vx)
    # commands: only from the operator in control; each one stops driving first
    r = await b.cmd("sit"); check("a command from a screen without control is refused", r and r[-1]["ok"] is False and r[-1]["result"] == "NOT_IN_CONTROL", r[-1]["result"] if r else "no reply")
    a.stick = (1.0, 0.0); await asyncio.sleep(0.4); r = await a.cmd("crawl")
    check("command while driving: sent, and driving stops with a latched hold", r and r[-1]["ok"] and a.posture == "CRAWLING" and a.vx == 0 and a.hold == "COMMAND:crawl", "posture %s, hold %s" % (a.posture, a.hold))
    r = await a.cmd("stand", wait=0.3); check("a second command within one second is refused", r and r[-1]["result"] == "TOO_SOON", r[-1]["result"] if r else "")
    await asyncio.sleep(1.0); r = await a.cmd("sit"); check("sit", r and r[-1]["ok"] and a.posture == "LYING", a.posture)
    a.stick = (0.0, 0.0); await asyncio.sleep(0.3); r2 = await a.op("enable"); check("drive cannot be enabled while the robot sits", r2.get("ok") is False and "POSTURE" in str(r2.get("result")), r2.get("result"))
    await asyncio.sleep(0.8); r = await a.cmd("reboot"); check("a command outside the allow-list is refused", r and r[-1]["result"] == "COMMAND_NOT_ALLOWED", r[-1]["result"] if r else "")
    await asyncio.sleep(1.1); r = await a.cmd("dock", wait=1.2); check("dock: service called and the robot's answer relayed", len(r) == 2 and r[0]["result"] == "CALLED" and r[1]["ok"] and "fixture docking" in r[1]["result"], str([x["result"] for x in r]))
    # the owner's dock exception: while the robot docks itself, no zone stops and no stick; only Stop docking ends it
    await asyncio.sleep(0.6); d = a.st.get("dock") or {}
    check("docking: dock status relayed, stop zone paused", d.get("phase") == "docking" and a.st["zone"].get("paused") == "docking", "phase %s, paused %s" % (d.get("phase"), a.st["zone"].get("paused")))
    await asyncio.sleep(1.1); r = await a.cmd("stand"); check("stand", r and r[-1]["ok"] and a.posture == "WALKING", a.posture)
    a.stick = (0.0, 0.0); await asyncio.sleep(0.3); r2 = await a.op("enable"); check("while docking, drive cannot be enabled", r2.get("ok") is False and r2.get("result") == "DOCK_DOCKING", r2.get("result"))
    await a.op("stop"); await asyncio.sleep(1.0); d = a.st.get("dock") or {}
    check("STOP stops TatweerXR driving only: it never calls the robot's dock stop", d.get("phase") == "docking", "phase %s, last %s" % (d.get("phase"), d.get("last_command")))
    r = await b.cmd("dock_stop"); check("Stop docking from a screen without control is refused", r and r[-1]["result"] == "NOT_IN_CONTROL" and a.st["dock"]["phase"] == "docking", r[-1]["result"] if r else "no reply")
    await a.cmd("dock_stop", wait=1.2); d = a.st.get("dock") or {}
    check("Stop docking (own button) ends it, zone active again", d.get("phase") is None and d.get("last_command") == "idle" and not a.st["zone"].get("paused"), "phase %s, last %s" % (d.get("phase"), d.get("last_command")))
    r2 = await a.op("enable"); check("docking stopped: neutral + enable re-arms", r2.get("ok"), r2.get("result"))
    # start the next part on a clear scene (the mock's scene repeats every 44 s)
    a.stick = (0.0, 0.0); await until(2.0); await asyncio.sleep(0.3); await a.op("enable")
    a.stick = (1.0, 0.0); await asyncio.sleep(0.6)
    b.stick = (0.0, 1.0); await asyncio.sleep(0.5); check("B's frames are ignored", abs(a.st["odom"]["wz"]) < 0.01, "wz %.2f" % a.st["odom"]["wz"]); b.stick = None
    # a target approaches the nose (scene 8-16 s of the next round) while A keeps the stick fully forward
    await until(12.5); slow = a.vx
    await until(15.6)
    check("slows down as the target nears the zone", slow is not None and 0.0 < slow < 0.45 and a.vx == 0, "%.2f m/s 2 s before the zone" % slow)
    check("target inside 0.3 m: stop and latched hold naming the sector", a.vx == 0 and not a.armed and a.hold == "ZONE_STOP:front", a.hold)
    await until(17.0)                                # the front is clear again, the stick is still pushed
    await asyncio.sleep(1.0); check("obstacle gone, stick still pushed: the robot stays stopped", a.vx == 0 and not a.armed, a.hold)
    r = await a.op("enable"); check("re-enable needs a neutral stick first", r.get("ok") is False, r.get("result"))
    a.stick = (0.0, 0.0); await asyncio.sleep(0.3); r = await a.op("enable"); check("neutral + enable re-arms", r.get("ok"), r.get("result"))
    a.stick = (1.0, 0.0); await asyncio.sleep(1.0); check("target behind (scene 16-22 s) does not block forward", abs(a.vx - 0.50) < 0.02, "vx %.2f" % a.vx)
    a.stick = (-1.0, 0.0); await asyncio.sleep(0.5); check("but blocks reverse: stop, hold names the rear", a.vx == 0 and a.hold == "ZONE_STOP:rear", a.hold)
    a.stick = (0.0, 0.0); await until(29.5)
    r = await a.op("enable"); check("rear LiDAR stale: enable refused, area not observed", r.get("ok") is False and str(r.get("result")).startswith("SENSORS_NOT_FRESH"), r.get("result"))
    await until(34.5); await asyncio.sleep(0.3); r = await a.op("enable"); check("sensors back: enable works again", r.get("ok"), r.get("result"))
    a.stick = (0.6, 0.0); await asyncio.sleep(0.7); moving = a.vx
    a.stick = None; t1 = time.time()                 # frames stop arriving, the connection stays open
    while a.vx and time.time() - t1 < 2: await asyncio.sleep(0.02)
    check("frames stop arriving: zero within the dead-man and latched", moving > 0.1 and a.vx == 0 and time.time() - t1 < 0.75 and a.hold == "DEADMAN", "moving %.2f -> 0 after %.2f s, hold %s" % (moving, time.time() - t1, a.hold))
    a.stick = (0.6, 0.0); await asyncio.sleep(0.8); check("frames resume with the stick pushed: no motion", a.vx == 0 and not a.armed)
    a.stick = (0.0, 0.0); await asyncio.sleep(0.3); await a.op("enable"); a.stick = (0.6, 0.0); await asyncio.sleep(0.6); moving = a.vx
    await a.close(); await asyncio.sleep(0.8)        # the driver's connection drops while driving
    check("driver's connection drops: zero, hold LINK_LOST, lease free", moving > 0.1 and b.vx == 0 and b.hold == "LINK_LOST" and b.st["drive"]["driver"] is None, "hold %s" % b.hold)
    await asyncio.sleep(1.5); check("after the stop the bridge publishes nothing", b.st["robot"]["stopped"] is True)
    await b.close()
    (out / "drive_result.json").write_text(json.dumps(checks, indent=1))

try:
    asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(1 for c in checks if c[1]), len(checks)))
sys.exit(0 if checks and all(c[1] for c in checks) else 1)
