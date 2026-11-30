#!/usr/bin/env python3
"""Video on a fast link, a thin link and back, with a busy MOCK scene at 10 pictures a second and a proxy that limits the
speed.   run_local_quality_test.py <out dir>"""
import asyncio, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", MOCK_NOISE="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token)
(out / "bridge_quality_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-70s %s" % ("ok" if ok else "FAIL", name, detail))
P = {"bytes": 0, "limit": None}


async def pipe(r, w, count):
    try:
        while True:
            d = await r.read(4096 if count else 65536)
            if not d: break
            if count:
                P["bytes"] += len(d)
                if P["limit"]: await asyncio.sleep(len(d) / P["limit"])
            w.write(d); await w.drain()
    except Exception: pass
    finally: w.close()


async def proxy(r, w):
    r2, w2 = await asyncio.open_connection("127.0.0.1", 8797, limit=8192); await asyncio.gather(pipe(r, w2, False), pipe(r2, w, True))


async def main():
    from playwright.async_api import async_playwright
    await asyncio.start_server(proxy, "127.0.0.1", 8798)
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(3)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8797" % (ROOT, out / "bridge_quality_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8798 --token-file %s --port 8728" % (ROOT, token)); await asyncio.sleep(3)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]); pg = await b.new_page(viewport={"width": 1300, "height": 800}); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto("http://127.0.0.1:8728/real.html")
        async def look(sec):
            a, rows = P["bytes"], []
            for _ in range(int(sec * 2)):
                rows.append(await pg.evaluate("async () => { const m = await import('./js/real.js'), v = m.view(); return [document.getElementById('img0').width, document.getElementById('img1').width, v.cams[0].fps, v.cams[0].age, v.cams[1].age, v.live]; }")); await asyncio.sleep(0.5)
            ages = sorted(r[3] for r in rows if r[3] is not None); return {"w": rows[-1][0], "w1": rows[-1][1], "fps": sorted(r[2] for r in rows)[len(rows) // 2], "age": ages[len(ages) // 2], "worst": ages[-1], "live": sum(1 for r in rows if r[5]) / len(rows), "kB": (P["bytes"] - a) / sec / 1000}
        await asyncio.sleep(55); g = await look(15)
        check("fast link: full HD front, HD rear", g["w"] == 1920 and g["w1"] == 1280, "front %d, rear %d wide, %.0f kB/s" % (g["w"], g["w1"], g["kB"]))
        check("fast link: close to the camera's 10 pictures a second", g["fps"] >= 8.5, "%.1f per s" % g["fps"])
        check("fast link: fresh pictures", g["age"] < 0.35 and g["worst"] < 1.0, "median %.2f s, worst %.2f s" % (g["age"], g["worst"]))
        P["limit"] = 40000; await asyncio.sleep(25); t = await look(20)
        check("thin link (40 kB/s): steps down", t["w"] <= 640, "front %d wide, %.0f kB/s" % (t["w"], t["kB"]))
        check("thin link: pictures still current, status still live", t["age"] < 1.6 and t["live"] > 0.9, "median %.2f s, worst %.2f s, live %d%%" % (t["age"], t["worst"], 100 * t["live"]))
        P["limit"] = None; await asyncio.sleep(40); r = await look(10)
        check("fast again: sharper than on the thin link, fresh", r["w"] > t["w"] and r["age"] < 0.4, "front %d wide, median %.2f s" % (r["w"], r["age"]))
        check("no script errors", not err, "; ".join(err)[:120]); await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
