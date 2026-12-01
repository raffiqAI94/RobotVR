#!/usr/bin/env python3
"""The laptop changes network in the middle of driving: every connection of the screen breaks, nothing for a while, then it comes
back through a different, slower link, later through a fast one. MOCK robot.   run_local_network_change_test.py <out dir>"""
import asyncio, os, signal, socket, subprocess, sys, time
from collections import deque
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); PORTS = B, S, G, X = 8791, 8792, 8793, 8795
for p in PORTS:
    with socket.socket() as k:
        if k.connect_ex(("127.0.0.1", p)) == 0: sys.exit("port %d is in use by another program: nothing started" % p)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", MOCK_NOISE="1", TATWEER_REAL_STATION="http://127.0.0.1:%d" % S); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600); procs, checks = [], []
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True; (out / "bridge_net_test.yaml").write_text(yaml.safe_dump(cfg))
(out / "mini_gateway.py").write_text("import sys\nsys.path.insert(0, %r)\nfrom aiohttp import web\nimport realrobot\napp = web.Application(); realrobot.attach(app); app.router.add_static('/', %r)\nweb.run_app(app, host='127.0.0.1', port=%d, print=None)\n" % (str(DEV / "LiveOpsStaging/gateway"), str(DEV / "LiveOpsStaging/web"), G))
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-80s %s" % ("ok" if ok else "FAIL", name, detail))
N = {"up": True, "limit": None}; live = set()


async def pipe(r, w, slow):
    q, ev = deque(), asyncio.Event()
    async def drain():
        try:
            while True:
                while not q: ev.clear(); await ev.wait()
                d = q.popleft()
                if slow and N["limit"]: await asyncio.sleep(len(d) / N["limit"])
                w.write(d); await w.drain()
        except Exception: pass
    t = asyncio.ensure_future(drain())
    try:
        while True:
            d = await r.read(8192)
            if not d: break
            q.append(d); ev.set()
    except Exception: pass
    finally: t.cancel(); w.close()


async def proxy(r, w):
    if not N["up"]: w.transport.abort(); return
    r2, w2 = await asyncio.open_connection("127.0.0.1", G); live.add(w); live.add(w2)
    try: await asyncio.gather(pipe(r, w2, False), pipe(r2, w, True))
    finally: live.discard(w); live.discard(w2)


async def main():
    from playwright.async_api import async_playwright
    t0 = time.time(); await asyncio.start_server(proxy, "127.0.0.1", X); start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(3)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port %d" % (ROOT, out / "bridge_net_test.yaml", B)); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:%d --token-file %s --port %d" % (ROOT, B, token, S)); await asyncio.sleep(2); start("gateway", "python3 %s" % (out / "mini_gateway.py")); await asyncio.sleep(2)
    pin = Path("~/.config/tatweerxr/control_pin").expanduser().read_text().strip()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True); pg = await b.new_page(viewport={"width": 1200, "height": 900}); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto("http://127.0.0.1:%d/real.html" % X); await asyncio.sleep(12); J = pg.evaluate; await J("async () => { window.rr = await import('./js/real.js'); }"); V = lambda e: J("() => { const v = rr.view(); return " + e + "; }")
        async def live_again(limit):
            t = time.time()
            while time.time() - t < limit:
                if await V("v.live && v.cams[0].age != null && v.cams[0].age < 0.8"): return time.time() - t
                await asyncio.sleep(0.1)
            return None
        await pg.click("#take"); await asyncio.sleep(0.8); await pg.fill("#pinValue", pin); await pg.click("#pinOk"); await asyncio.sleep(1.0)
        while not 33.5 <= (time.time() - t0) % 44 < 35: await asyncio.sleep(0.1)
        await J("() => rr.actions.enable()"); await asyncio.sleep(0.8); await pg.keyboard.down("KeyW"); await asyncio.sleep(1.2); moving = await V("v.base[0]")
        N["up"] = False; [w.transport.abort() for w in list(live)]; await asyncio.sleep(1.5); p2 = await b.new_page(); await p2.goto("http://127.0.0.1:%d/" % S); await asyncio.sleep(3); other = await p2.inner_text("#base"), await p2.inner_text("#drive"); await p2.close()
        check("network gone while driving: the robot has stopped and is released", "moving" in moving and "stationary" in other[0] and "ENABLED" not in other[1], "%s -> %s" % (moving, other)); check("the page says the link is lost", "live" not in await pg.inner_text("#link"), await pg.inner_text("#link")); await asyncio.sleep(5)
        N["up"], N["limit"] = True, 250e3; s = await live_again(20); check("back on a slow network (2 Mbit/s): live picture by itself, nothing to press", s is not None and s < 6, "after %s s" % (None if s is None else round(s, 1)))
        check("the stick key still held: the robot does not move by itself", "stationary" in await V("v.base[0]") and await V("!v.armed && !v.control.you")); await pg.keyboard.up("KeyW")
        await asyncio.sleep(12); a = sorted([await V("v.cams[0].age") for _ in range(20)]); check("picture current on the slow network", a[10] < 0.9, "%.2f s" % a[10])
        t = time.time(); await pg.click("#take")
        while time.time() - t < 8 and not await V("v.control.you"): await asyncio.sleep(0.05)
        check("control again with one press, no code asked", await V("v.control.you") and not await pg.is_visible("#pin"), "%.2f s" % (time.time() - t))
        for k, (lim, off) in enumerate(((None, 1.0), (400e3, 4.0), (125e3, 2.0))):
            N["up"] = False; [w.transport.abort() for w in list(live)]; await asyncio.sleep(off); N["up"], N["limit"] = True, lim; s = await live_again(25); await asyncio.sleep(1.5); check("change %d (%s): live again by itself" % (k + 2, "fast" if lim is None else "%.1f Mbit/s" % (lim * 8 / 1e6)), s is not None and s < 8, "after %s s" % (None if s is None else round(s, 1)))
        N["limit"] = None; await asyncio.sleep(40); w = await J("() => document.getElementById('img0').width"); check("on a fast network at the end: sharp again", w >= 1280, "%d wide" % w); check("no script errors", not err, "; ".join(err)[:120]); await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
_bad = [l for f in out.rglob("*.log") for l in f.read_text(errors="replace").splitlines() if "Task exception" in l or "feed tick" in l]; checks.append(not _bad) if isinstance(checks[0], bool) else checks.append(("logs", not _bad)); print("%-4s no errors in the station and bridge logs   %s" % ("FAIL" if _bad else "ok", _bad[:1]))
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if checks and all(checks) else 1)
