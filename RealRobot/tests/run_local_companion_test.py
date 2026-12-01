#!/usr/bin/env python3
"""The AI companion end to end, MOCK robot, real vision model, search and voice.   run_local_companion_test.py <out> <scene folder>"""
import asyncio, os, signal, socket, subprocess, sys, time
from pathlib import Path
import numpy as np, yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); scene = Path(sys.argv[2]).resolve(); B, S, G = 8841, 8842, 8843; procs, checks = [], []
for p in (B, S, G):
    with socket.socket() as k:
        if k.connect_ex(("127.0.0.1", p)) == 0: sys.exit("port %d in use: nothing started" % p)
np.save(scene / "lm.npy", np.array([[3.0, y / 10, 0.3] for y in range(-20, 20)] + [[-3.0, y / 10, 0.3] for y in range(-20, 20)], np.float32))
env = dict(os.environ, ROS_DOMAIN_ID="84", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", MOCK_SCENE=str(scene), TATWEER_REAL_STATION="http://127.0.0.1:%d" % S); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600); cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = cfg["commands"]["enabled"] = True; (out / "b.yaml").write_text(yaml.safe_dump(cfg))
(out / "gw.py").write_text("import sys, logging\nlogging.basicConfig(level=20)\nsys.path.insert(0, %r)\nfrom types import SimpleNamespace as N\nfrom pathlib import Path\nfrom aiohttp import web\nimport realrobot, mirror, companion, assistant\na = assistant.Assistant(Path(%r))\na.load(tts=True, stt=False)\napp = web.Application(); realrobot.attach(app); mirror.attach(app); companion.attach(app, N(extras=N(assistant=a), keep_search=False)); app.router.add_static('/', %r)\nweb.run_app(app, host='127.0.0.1', port=%d, print=None)\n" % (str(DEV / "LiveOpsStaging/gateway"), str(out), str(DEV / "LiveOpsStaging/web"), G))
def start(n, c): procs.append(subprocess.Popen(["bash", "-c", c], env=env, stdout=open(out / (n + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(n, ok, d=""): checks.append(bool(ok)); print("%-4s %-60s %s" % ("ok" if ok else "FAIL", n, d), flush=True)
async def main():
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); start("gateway", "python3 %s" % (out / "gw.py")); await asyncio.sleep(3); start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port %d" % (ROOT, out / "b.yaml", B)); await asyncio.sleep(4); start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:%d --token-file %s --port %d" % (ROOT, B, token, S)); await asyncio.sleep(6)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-background-timer-throttling", "--autoplay-policy=no-user-gesture-required"]); pg = await b.new_page(viewport={"width": 1280, "height": 720}); err, frames, cmds = [], [], []; pg.on("pageerror", lambda e: err.append(str(e)))
        pg.on("websocket", lambda w: (w.on("framereceived", lambda f: frames.append(f) if "assist" in w.url else None), w.on("framesent", lambda f: cmds.append(f) if "/real/ws" in w.url and isinstance(f, str) and ('"drive"' in f or '"cmd"' in f) else None)))
        await pg.goto("http://127.0.0.1:%d/real.html?simxr=1&welcome=0&mate=1" % G); await asyncio.sleep(9); J = pg.evaluate
        card = lambda: J("() => mateTest.mate.card"); check("connected", await J("() => mateTest.mate.ready")); check("guidance is spoken", any('"voice"' in f and '/voice/' in f for f in frames if isinstance(f, str)), str([f[:90] for f in frames if isinstance(f, str) and '"voice"' in f][:1]))
        aim = """([u, v]) => { const d = realPreview.deck, c = realPreview.api.models.front, r = c.ray(u, v), o = [0, 1.5, 0]; const g = [-r[1], r[2], -r[0]]; d.menu = false; for (const n in d.slots) d.slots[n].open = false; d.setRays([{ hand: 'right', origin: o, direction: g, hidden: true }]); return d.press(d.rays[0], {}); }"""
        for want, x, y in (("air conditioner", 935, 300), ("cone", 995, 355), ("plant", 650, 290), ("person", 712, 195), ("car", 1112, 355), ("chair", 870, 310)):
            await asyncio.sleep(1.2)
            for _ in range(60):
                if await J("() => realPreview.api.images[0].width") >= 1280: break
                await asyncio.sleep(0.5)
            await J("() => { mateTest.mate.card = null; }"); await asyncio.sleep(0.4); frames.clear(); t = time.time(); ok = await J(aim, [x / 1280, y / 720]); first = full = None
            while time.time() - t < 25:
                k = await card()
                if k and first is None: first = time.time() - t
                if k and k["stage"] == "done" and await J("() => mateTest.mate.state") == "idle": full = time.time() - t; break
                await asyncio.sleep(0.1)
            k = await card() or {}; check("point at: " + want, ok and want in k.get("name", ""), "%s (%s) | named %.1f s, all %.1f s | %s %s" % (k.get("name"), k.get("sure"), first or -1, full or -1, (k.get("text") or "")[:230], k.get("sources") or ""))
            bx = await J("() => [!!(mateTest.mate.card && mateTest.mate.card.box), !!realPreview.deck.boxKey, !!realPreview.deck.floatModel]"); check("   box and card" if want != "person" else "   a card, and no box on a person", bx == ([True] * 3 if want != "person" else [False, False, True]), str(bx))
            await J("(a) => { realPreview.deck.resetLayout(); realPreview.look(a, -2); }", (x - 640) / 17 * 0.75); await asyncio.sleep(1.5); await pg.screenshot(path=str(out / ("card_%s.png" % want.split()[0])))
        await J("() => { const d = realPreview.deck; d.travel = 400; d.foundAt = performance.now(); const o = d.api.view; d.api.view = () => Object.assign(o(), { odom: { vx: 0.3, wz: 0 } }); }"); await asyncio.sleep(1.5); check("the robot moves: box and card go away", await J("() => !realPreview.deck.boxKey && !realPreview.deck.floatModel"))
        check("nothing about driving was ever sent by it", not cmds, str(cmds[:2])); await J("() => mateTest.ask('stop the robot')"); await asyncio.sleep(1.5); check("voice STOP: the page sends stop", any('"stop"' in c for c in cmds)); cmds.clear()
        for q in ("drive forward", "what is it used for", "how is the battery"): frames.clear(); await J("(q) => mateTest.ask(q)", q); await asyncio.sleep(5); print("     %s -> %s" % (q, [f[f.find('"text"'):][:170] for f in frames if isinstance(f, str) and '"say"' in f]))
        check("asking for movement moves nothing", not cmds, str(cmds[:2])); check("no script errors", not err, str(err)[:150]); await b.close(); lg = (out / "gateway.log").read_text(); check("no gateway errors", "Traceback" not in lg)
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
