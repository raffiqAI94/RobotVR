#!/usr/bin/env python3
"""Breaks one part of the live stack and measures how long the control room takes to get it back.
   recovery.py ffmpeg | gateway | robot
A watcher stays connected as a viewer (reconnecting by itself) and notes when state and video come back.
  ffmpeg   kills the encoder the gateway started (SIGKILL)
  gateway  stops the gateway and starts it again the way scripts/liveops.sh does
  robot    stops the robot node and starts it again with the arguments it was running with"""
import asyncio, json, os, signal, subprocess, sys, time, aiohttp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "http://127.0.0.1:8600/ws?view=1"

class Watch:
    def __init__(self):
        self.connected_at = []; self.frames = []; self.states = []; self.videos = []; self.robot_msgs = []; self.stop = False
    async def run(self):
        while not self.stop:
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.ws_connect(URL, max_msg_size=0, timeout=2) as ws:
                        self.connected_at.append(time.time())
                        async for m in ws:
                            now = time.time()
                            if m.type == aiohttp.WSMsgType.BINARY:
                                self.frames.append((now, m.data[1] & 1))
                            elif m.type == aiohttp.WSMsgType.TEXT:
                                d = json.loads(m.data); t = d.get("t")
                                if t == "state": self.states.append((now, {k: d.get(k) for k in ("phase", "mode", "cp", "done", "elapsed", "x", "z", "site", "status", "hold")}))
                                elif t == "video": self.videos.append(now)
                                elif t == "robot": self.robot_msgs.append((now, d.get("online")))
                            if self.stop: break
            except Exception:
                pass
            await asyncio.sleep(0.05)

def pid(name):
    try: return int(open(os.path.join(ROOT, "run", name + ".pid")).read().strip())
    except Exception: return None

def alive(p):
    try: os.kill(p, 0); return True
    except Exception: return False

def first_after(xs, t0, key=None):
    for item in xs:
        tt = item[0] if isinstance(item, tuple) else item
        if tt > t0 and (key is None or key(item)): return tt - t0
    return None

async def main():
    what = sys.argv[1]
    w = Watch(); task = asyncio.ensure_future(w.run())
    await asyncio.sleep(4)
    before = w.states[-1][1] if w.states else {}
    gw = pid("gateway")
    if what == "ffmpeg":
        kids = subprocess.run(["pgrep", "-P", str(gw), "-x", "ffmpeg"], capture_output=True, text=True).stdout.split()
        if not kids: print("no encoder running under the gateway"); return
        t0 = time.time(); os.kill(int(kids[0]), signal.SIGKILL)
    elif what == "gateway":
        args = open("/proc/%d/cmdline" % gw, "rb").read().split(b"\0")
        t0 = time.time(); os.kill(gw, signal.SIGTERM)
        for _ in range(60):
            if not alive(gw): break
            await asyncio.sleep(0.05)
        down = time.time() - t0
        log = open(os.path.join(ROOT, "logs", "gateway.log"), "ab")
        extra = [a.decode() for a in args[2:] if a]
        p = subprocess.Popen(["python3", os.path.join(ROOT, "gateway", "gateway.py")] + extra, stdout=log, stderr=log, cwd=ROOT, start_new_session=True)
        open(os.path.join(ROOT, "run", "gateway.pid"), "w").write(str(p.pid))
        print("gateway stopped in %.2f s, started again (pid %d, args %s)" % (down, p.pid, " ".join(extra)))
    elif what == "robot":
        rp = pid("robot")
        args = [a.decode() for a in open("/proc/%d/cmdline" % rp, "rb").read().split(b"\0") if a]
        env = dict(os.environ); env.setdefault("DISPLAY", ":1")
        t0 = time.time(); os.kill(rp, signal.SIGTERM)
        for _ in range(100):
            if not alive(rp): break
            await asyncio.sleep(0.05)
        if alive(rp): os.kill(rp, signal.SIGKILL)
        p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        open(os.path.join(ROOT, "run", "robot.pid"), "w").write(str(p.pid))
        print("robot node stopped in %.2f s, started again (pid %d)" % (time.time() - t0, p.pid))
    else:
        print(__doc__); return
    await asyncio.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 25)
    w.stop = True; task.cancel()
    gap_start = max((f[0] for f in w.frames if f[0] <= t0), default=None)
    print("video: last frame before %.2f s before the break" % (t0 - gap_start) if gap_start else "video: no frames before the break")
    print("viewer reconnected after   %s" % ("%.2f s" % first_after(w.connected_at, t0) if first_after(w.connected_at, t0) else "- (stayed connected)"))
    print("first state after          %s" % ("%.2f s" % first_after(w.states, t0 + 0.3) if first_after(w.states, t0 + 0.3) else "none"))
    print("video message after        %s" % ("%.2f s" % first_after(w.videos, t0) if first_after(w.videos, t0) else "none"))
    k = first_after(w.frames, t0 + 0.2, key=lambda f: f[1] == 1)
    print("first keyframe after       %s" % ("%.2f s" % k if k else "none"))
    late = [f for f in w.frames if f[0] > t0 + (k or 0) + 2]
    if late:
        span = late[-1][0] - late[0][0]
        print("frame rate once back       %.1f fps" % ((len(late) - 1) / span if span > 0 else 0))
    after = w.states[-1][1] if w.states else {}
    print("mission before: %s" % json.dumps(before))
    print("mission after:  %s" % json.dumps(after))

asyncio.run(main())
