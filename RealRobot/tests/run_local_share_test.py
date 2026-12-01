#!/usr/bin/env python3
"""Picture quality in the headset on a poor link (2026-12-01: about 3 Mbit/s through a relay, with lost packets): a proxy that
limits the speed and pauses like retransmissions do. Busy MOCK scene at 10 pictures a second.   run_local_share_test.py <out dir>"""
import asyncio, os, random, re, signal, subprocess, sys, time
from collections import deque
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", MOCK_NOISE="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600); procs, checks = [], []
login = out / "ptz_login.json"; login.write_text('{"username": "fixture", "password": "fixture"}'); login.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
cfg["ptz"].update(use=True, host="127.0.0.1", port=8789, credentials_file=str(login)); (out / "bridge_share_test.yaml").write_text(yaml.safe_dump(cfg))
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-70s %s" % ("ok" if ok else "FAIL", name, detail))
P = {"limit": None, "stall": 0.0, "q": 0}; R = random.Random(4)


async def down(r, w):
    q, ev, nxt = deque(), asyncio.Event(), [time.time() + 2]
    async def drain():
        try:
            while True:
                while not q: ev.clear(); await ev.wait()
                if P["stall"] and time.time() > nxt[0]: await asyncio.sleep(P["stall"] * R.uniform(0.5, 1.3)); nxt[0] = time.time() + R.uniform(1.5, 4.0)
                d = q.popleft(); P["q"] -= len(d)
                if P["limit"]: await asyncio.sleep(len(d) / P["limit"])
                w.write(d); await w.drain()
        except Exception: pass
    t = asyncio.ensure_future(drain())
    try:
        while True:
            while P["q"] > 4_000_000: await asyncio.sleep(0.01)
            d = await r.read(8192)
            if not d: break
            q.append(d); P["q"] += len(d); ev.set()
    except Exception: pass
    finally: t.cancel(); P["q"] -= sum(map(len, q)); w.close()


async def up(r, w):
    try:
        while True:
            d = await r.read(65536)
            if not d: break
            await asyncio.sleep(0.03); w.write(d); await w.drain()
    except Exception: pass
    finally: w.close()


async def proxy(r, w):
    r2, w2 = await asyncio.open_connection("127.0.0.1", 8782); await asyncio.gather(up(r, w2), down(r2, w))


async def main():
    import socket
    for port in (8781, 8782, 8783, 8789):                       # this workstation is shared: never talk to somebody else's service by mistake
        with socket.socket() as k:
            if k.connect_ex(("127.0.0.1", port)) == 0: sys.exit("port %d is in use by another program: nothing started" % port)
    from playwright.async_api import async_playwright
    await asyncio.start_server(proxy, "127.0.0.1", 8783)
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); start("ptz", "python3 %s/tests/mock_ptz.py 8789" % ROOT); await asyncio.sleep(3)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8781" % (ROOT, out / "bridge_share_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8781 --token-file %s --port 8782" % (ROOT, token)); await asyncio.sleep(3)
    changes = lambda: len(re.findall(r"INFO video: ", (out / "bridge.log").read_text(errors="replace")))
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]); pg = await b.new_page(viewport={"width": 420, "height": 280}); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto("http://127.0.0.1:8783/real.html?simxr=1&welcome=0"); J = pg.evaluate
        async def look(sec):
            rows, c0 = [], changes()
            for _ in range(int(sec * 4)): rows.append(await J("() => { const v = window.realPreview.api.view(); return [...window.realPreview.api.images.map((i) => i.width), v.cams[0].age, v.cams[0].fps, v.live]; }")); await asyncio.sleep(0.25)
            s = lambda k: sorted(99 if r[k] is None else r[k] for r in rows); w = s(0); return {"w": w[len(w) // 2], "wmin": w[len(w) // 10], "r": s(1)[len(rows) // 2], "p": s(2)[len(rows) // 2], "age": s(3)[len(rows) // 2], "p95": s(3)[int(len(rows) * 0.95)], "fps": s(4)[len(rows) // 2], "late": sum(1 for r in rows if (r[3] or 99) > 1.0) / len(rows), "live": sum(1 for r in rows if r[5]) / len(rows), "ch": (changes() - c0) / sec * 60}
        show = lambda t: "front %d (low %d), rear %d, ptz %d | %.1f fps, %.2f s old, p95 %.2f, over 1 s old %.0f%% | %.1f changes/min" % (t["w"], t["wmin"], t["r"], t["p"], t["fps"], t["age"], t["p95"], 100 * t["late"], t["ch"])
        await asyncio.sleep(40); g = await look(10); check("good link, PTZ on the monitor: front full HD, nothing spent on the rear", g["w"] == 1920 and g["r"] <= 480 and g["age"] < 0.35, show(g))
        P["limit"] = 400e3; P["stall"] = 0.3; await asyncio.sleep(25); t = await look(60)
        check("3.2 Mbit/s with lost packets: the front picture is at least 960 wide", t["w"] >= 960 and t["wmin"] >= 640, show(t)); check("and current", t["age"] < 0.6 and t["late"] < 0.1 and t["live"] > 0.95); check("and steady: no more than 6 changes a minute in all", t["ch"] <= 6, "%.1f" % t["ch"]); check("and never worse than the inspection camera", t["w"] >= t["p"], "%d / %d" % (t["w"], t["p"]))
        P["limit"] = 200e3; await asyncio.sleep(25); t2 = await look(40); check("1.6 Mbit/s with lost packets: front at least 640 wide, current", t2["w"] >= 640 and t2["age"] < 0.7 and t2["late"] < 0.15, show(t2))
        await J("() => { const d = window.realPreview.deck; d.cycleSource('drive'); }"); await asyncio.sleep(4); P["limit"] = 400e3; await asyncio.sleep(25); t3 = await look(20); check("drive view: front and rear get the link, the PTZ almost none", t3["w"] >= 960 and t3["r"] >= 320 and t3["p"] <= 480, show(t3))
        await J("() => { const d = window.realPreview.deck; d.cycleSource('ptz'); }")
        for lim, st, label in ((2.5e6, 0.3, "20 Mbit/s with a 0.3 s hiccup every 1.5 to 4 s (2026-12-01: 84 changes in 16 min, down to 480 wide)"), (2.5e6, 0.6, "20 Mbit/s with 0.6 s hiccups")):
            P["limit"], P["stall"] = lim, st; await asyncio.sleep(40); h = await look(50)
            check("%s: front at least 1280, few changes" % label, h["w"] >= 1280 and h["wmin"] >= 960 and h["ch"] <= 8, show(h))
        P["limit"], P["stall"] = None, 0.0; await asyncio.sleep(45); r = await look(8); check("good link again: full HD back within 45 s", r["w"] == 1920 and r["age"] < 0.35, show(r)); check("no script errors", not err, "; ".join(err)[:120]); await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
_bad = [l for f in out.rglob("*.log") for l in f.read_text(errors="replace").splitlines() if "Task exception" in l or "feed tick" in l]; checks.append(not _bad) if isinstance(checks[0], bool) else checks.append(("logs", not _bad)); print("%-4s no errors in the station and bridge logs   %s" % ("FAIL" if _bad else "ok", _bad[:1]))
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
