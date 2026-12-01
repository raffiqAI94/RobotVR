#!/usr/bin/env python3
"""The link between this workstation and the SCREEN (a headset behind a slow network): a proxy that limits the speed and has
deep buffers, as real networks do. Busy MOCK scene.   run_local_screen_link_test.py <out dir> [--old]"""
import asyncio, os, signal, subprocess, sys, time
from collections import deque
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); OLD = "--old" in sys.argv
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", MOCK_NOISE="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_screen_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-78s %s" % ("ok" if ok else "FAIL", name, detail))
P = {"limit": None, "queued": 0, "bytes": 0}; HOLD = {"s": 0.0}


async def down(r, w):                                                # a deep queue, emptied at the link's speed
    q, ev = deque(), asyncio.Event()
    async def drain():
        try:
            while True:
                while not q: ev.clear(); await ev.wait()
                at, d = q.popleft(); P["queued"] -= len(d); P["bytes"] += len(d)
                if HOLD["s"] and at + HOLD["s"] > time.time(): await asyncio.sleep(at + HOLD["s"] - time.time())
                if P["limit"]: await asyncio.sleep(len(d) / P["limit"])
                w.write(d); await w.drain()
        except Exception: pass
    t = asyncio.ensure_future(drain())
    try:
        while True:
            while P["queued"] > 4_000_000: await asyncio.sleep(0.01)      # what a kernel really buffers
            d = await r.read(8192)
            if not d: break
            q.append((time.time(), d)); P["queued"] += len(d); ev.set()
    except Exception: pass
    finally: t.cancel(); P["queued"] -= sum(len(x[1]) for x in q); w.close()


async def up(r, w):
    try:
        while True:
            d = await r.read(65536)
            if not d: break
            await asyncio.sleep(0.02); w.write(d); await w.drain()
    except Exception: pass
    finally: w.close()


async def proxy(r, w):
    r2, w2 = await asyncio.open_connection("127.0.0.1", 8761); await asyncio.gather(up(r, w2), down(r2, w))


async def main():
    from playwright.async_api import async_playwright
    await asyncio.start_server(proxy, "127.0.0.1", 8762)
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(3)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8760" % (ROOT, out / "bridge_screen_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8760 --token-file %s --port 8761" % (ROOT, token)); await asyncio.sleep(3)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True); pg = await b.new_page(viewport={"width": 1300, "height": 900}); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto("http://127.0.0.1:8762/real.html"); J = pg.evaluate
        await J("async () => { window.rr = await import('./js/real.js'); }")
        async def look(sec):
            rows = []
            for _ in range(int(sec * 2)): rows.append(await J("() => { const v = rr.view(); return [document.getElementById('img0').width, v.cams[0].fps, v.cams[0].age, v.live]; }") + [P["queued"]]); await asyncio.sleep(0.5)
            ages = sorted(r[2] if r[2] is not None else 99 for r in rows); return {"w": rows[-1][0], "fps": sorted(r[1] for r in rows)[len(rows) // 2], "age": ages[len(ages) // 2], "worst": ages[-1], "live": sum(1 for r in rows if r[3]) / len(rows), "q": max(r[4] for r in rows) / 1000}
        async def press():                                           # how long until this screen knows it has control, and has given it back
            t = time.time(); await J("() => rr.actions.take()")
            while time.time() - t < 12 and not await J("() => rr.view().control.you"): await asyncio.sleep(0.02)
            a = time.time() - t; await asyncio.sleep(0.3); await J("() => { if (rr.view().control.you) rr.actions.take(); }"); await asyncio.sleep(1.0); return a
        await asyncio.sleep(55); g = await look(10); check("fast link: full HD, fresh", g["w"] == 1920 and g["age"] < 0.35, "%d wide, %.1f fps, %.2f s old" % (g["w"], g["fps"], g["age"]))
        for name, kbps, wide, age in (("6.8 Mbit/s (the link of 2026-12-01)", 850, 640, 0.8), ("2 Mbit/s", 250, 320, 0.9), ("1 Mbit/s", 125, 256, 1.3)):
            P["limit"] = kbps * 1000; await asyncio.sleep(28); t = await look(15); p = await press()
            check("%s: pictures current" % name, t["age"] < age and t["live"] > 0.95, "%d wide, %.1f fps, median %.2f s, worst %.2f s, live %d%%, queue %.0f kB" % (t["w"], t["fps"], t["age"], t["worst"], 100 * t["live"], t["q"]))
            check("%s: Take control answers within a second" % name, p < 1.0, "%.2f s" % p)
        if not OLD:
            while not 33.5 <= (time.time()) % 44: break
            P["limit"] = 850e3; await asyncio.sleep(20); await J("() => rr.actions.take()"); await asyncio.sleep(1.0); await J("() => rr.actions.enable()"); await asyncio.sleep(0.8); armed = await J("() => rr.view().armed")
            P["limit"] = 2000; await asyncio.sleep(3.5); P["limit"] = 850e3; await asyncio.sleep(3.0); v = await J("() => [rr.view().armed, rr.view().drive[0]]")
            check("the link to the screen dies while drive is enabled: the robot is stopped and stays stopped", armed and not v[0], "%s -> %s" % (armed, v))
        if not OLD:                                                  # a path that delays everything by 4 s: it must not be called live
            await J("() => { const W = WebSocket.prototype; }"); late = await J("() => { const v = rr.view(); return v.live; }"); HOLD["s"] = 4.0; await asyncio.sleep(9); v = await J("() => [rr.view().live, rr.view().cams[0].stale, rr.view().step]"); HOLD["s"] = 0.0; await asyncio.sleep(8)
            check("everything arrives steadily but 4 s late: not called live, no driving offered", late and not v[0] and v[2] is None, "%s -> %s" % (late, v)); check("and live again once it is not", await J("() => rr.view().live"))
        P["limit"] = None; await asyncio.sleep(45); r = await look(8); check("fast again: sharper again, fresh", r["w"] >= 480 and r["age"] < 0.4, "%d wide, %.2f s" % (r["w"], r["age"])); check("no script errors", not err, "; ".join(err)[:120]); await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
_bad = [l for f in out.rglob("*.log") for l in f.read_text(errors="replace").splitlines() if "Task exception" in l or "feed tick" in l]; checks.append(not _bad) if isinstance(checks[0], bool) else checks.append(("logs", not _bad)); print("%-4s no errors in the station and bridge logs   %s" % ("FAIL" if _bad else "ok", _bad[:1]))
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
