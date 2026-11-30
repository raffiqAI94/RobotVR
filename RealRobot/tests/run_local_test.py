#!/usr/bin/env python3
"""End-to-end test on the WORKSTATION against the MOCK robot (isolated ROS domain 77, loopback only; the real robot is
not involved): mock -> bridge -> station -> page. Checks the scripted scene is reported correctly and saves screenshots.

   run_local_test.py <out dir>
"""
import asyncio, json, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1")
ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token)
(out / "bridge_test.yaml").write_text(yaml.safe_dump(cfg))
procs = []
def start(name, cmd):
    p = subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid); procs.append(p); return p
checks = []
def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail)); print("%-4s %-62s %s" % ("ok" if ok else "FAIL", name, detail))

async def main():
    import aiohttp
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); t0 = time.time(); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8791" % (ROOT, out / "bridge_test.yaml"))
    await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8791 --token-file %s --port 8721 --save %s" % (ROOT, token, out / "events"))
    await asyncio.sleep(3)
    # access control
    async with aiohttp.ClientSession() as s:
        for label, url, want in (("no token", "http://127.0.0.1:8791/", 401), ("wrong token", "http://127.0.0.1:8791/?token=nope", 401)):
            try:
                async with s.ws_connect(url) as ws: check("bridge refuses a client with " + label, False, "connected")
            except aiohttp.WSServerHandshakeError as e: check("bridge refuses a client with " + label, e.status == want, "HTTP %s" % e.status)
    info = subprocess.run(["bash", "-c", ros + "ros2 node info /tatweerxr_bridge --no-daemon"], env=env, capture_output=True, text=True, timeout=40).stdout
    (out / "node_info.txt").write_text(info)
    pubs = info.split("Publishers:")[1].split("Service Servers:")[0] if "Publishers:" in info else "?"
    user_pubs = [l.strip() for l in pubs.splitlines() if l.strip() and "/rosout" not in l and "/parameter_events" not in l]
    subs = [l.strip().split(":")[0] for l in info.split("Subscribers:")[1].split("Publishers:")[0].splitlines() if l.strip() and "/parameter_events" not in l] if "Subscribers:" in info else []
    check("read-only bridge has no publishers of its own", user_pubs == [], str(user_pubs))
    check("bridge subscribes only to the configured topics", sorted(subs) == sorted(["/robot/safety/status", "/front_camera/image_compressed", "/rear_camera/image_compressed", "/velodyne_points_obstacles", "/uss_driver/uss_left/range", "/uss_driver/uss_right/range", "/odom/current_pose"]), "%d topics" % len(subs))
    statuses, events, frames = [], [], {0: [], 1: []}
    async def listen():
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect("http://127.0.0.1:8721/ws", max_msg_size=0) as ws:
                async for m in ws:
                    now = time.time()
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "status": statuses.append((now, d))
                        elif d.get("t") == "zone_event": events.append((now, d))
                        elif d.get("t") == "hello": hello.update(d)
                    elif m.type == aiohttp.WSMsgType.BINARY and m.data[4] in (1, 2): frames[m.data[5]].append(now)
    hello = {}; task = asyncio.ensure_future(listen())
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)
        page = await b.new_page(viewport={"width": 1500, "height": 900}); await page.goto("http://127.0.0.1:8721/")
        scene = lambda: (time.time() - t0) % 44.0
        for name, at in (("front_target", 15.6), ("rear_target", 19.5), ("corner_target", 25.5), ("rear_lidar_stale", 31.0), ("rear_camera_frozen", 37.0), ("clear", 41.0)):
            while not (at <= scene() < at + 0.6): await asyncio.sleep(0.1)
            await page.screenshot(path=str(out / ("%s.png" % name)))
        # link loss: the bridge is stopped; the page must say so
        os.killpg(procs[1].pid, signal.SIGSTOP); await asyncio.sleep(9); await page.screenshot(path=str(out / "link_lost.png"))
        banner = await page.inner_text("#banner"); linktxt = await page.inner_text("#link")
        os.killpg(procs[1].pid, signal.SIGCONT)
        check("page reports a lost link to the robot", "lost" in banner.lower() or "no status" in banner.lower(), "%r / %r" % (banner[:40], linktxt[:20]))
        await b.close()
    task.cancel()
    def during(a, b): return [d for t, d in statuses if a <= (t - t0) % 44.0 < b]
    occ = lambda rows, name: sum(1 for d in rows if name in d["zone"]["occupied"]) / max(1, len(rows))
    unk = lambda rows, name: sum(1 for d in rows if name in d["zone"]["unknown"]) / max(1, len(rows))
    check("hello: drive not writable", hello.get("write", {}).get("drive") is False, str(hello.get("write")))
    quiet = during(39, 43.5); seen = sorted({x for d in quiet for x in d["zone"]["occupied"]} | {"?" + x for d in quiet for x in d["zone"]["unknown"]})
    check("clear scene: nothing occupied, nothing unknown", quiet and not seen, "%d statuses, seen %s" % (len(quiet), seen))
    check("front target inside 0.5 m is reported in 'front'", occ(during(15.3, 16), "front") > 0.8, "%.0f %%" % (100 * occ(during(15.3, 16), "front")))
    check("front target outside 0.5 m is not reported", occ(during(9, 13.5), "front") == 0, "%.0f %%" % (100 * occ(during(9, 13.5), "front")))
    rear = during(17, 21.5); check("rear target reported in 'rear' with clearance and sensor", occ(rear, "rear") > 0.9 and rear and abs(rear[-1]["zone"]["sectors"]["rear"]["clearance"] - 0.3) < 0.12 and rear[-1]["zone"]["sectors"]["rear"]["source"] == "rear_lidar",
                               "%.2f m via %s" % (rear[-1]["zone"]["sectors"]["rear"]["clearance"], rear[-1]["zone"]["sectors"]["rear"]["source"]) if rear else "")
    check("rear target does not mark the front", occ(rear, "front") == 0)
    corner = during(23, 27.5); check("corner target reported in 'front_left'; ultrasonic adds 'left'", occ(corner, "front_left") > 0.9 and occ(corner, "left") > 0.9)
    stale = during(29, 32.8); check("stopped rear LiDAR -> rear sectors 'unknown', never 'clear'", unk(stale, "rear") > 0.9 and unk(stale, "rear_left") > 0.9 and unk(stale, "front") == 0, "%.0f %%" % (100 * unk(stale, "rear")))
    ev = [d for _, d in events if d["to"] == "occupied"]
    check("zone events carry sector, clearance, sensor and time", any(d["sector"] == "rear" and d["sensor"] == "rear_lidar" and d["clearance_m"] and d["time"] for d in ev), "%d events" % len(events))
    fr = lambda i, a, b: len([t for t in frames[i] if a <= (t - t0) % 44.0 < b]) / (b - a)
    check("camera frames arrive (front, rear)", fr(0, 2, 30) > 4 and fr(1, 2, 30) > 4, "%.1f / %.1f fps" % (fr(0, 2, 30), fr(1, 2, 30)))
    check("frozen rear camera: no rear frames while frozen", fr(1, 34, 37.5) == 0, "%.1f fps" % fr(1, 34, 37.5))
    bundles = sorted((out / "events").glob("*")) if (out / "events").exists() else []
    check("evidence bundle saved for an intrusion (event + frames before and after)", any((b / "event.json").exists() and list(b.glob("front_before_*")) and list(b.glob("rear_after_*")) for b in bundles), "%d bundles" % len(bundles))
    check("drive gate reports disabled in every status", all(d["drive"]["enabled_in_config"] is False and not d["drive"]["armed"] for _, d in statuses), "%d statuses" % len(statuses))
    (out / "result.json").write_text(json.dumps({"checks": checks, "statuses": len(statuses), "events": [d for _, d in events]}, indent=1))

try:
    asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGCONT); os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(1 for c in checks if c[1]), len(checks)))
sys.exit(0 if checks and all(c[1] for c in checks) else 1)
