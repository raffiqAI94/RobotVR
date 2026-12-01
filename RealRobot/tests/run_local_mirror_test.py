#!/usr/bin/env python3
"""The outsiders' screen against the MOCK robot: shows what the headset shows, can do nothing, gives nothing away.
   run_local_mirror_test.py <out dir>"""
import asyncio, json, os, signal, socket, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); PORTS = B, S, G = 8831, 8832, 8833
for p in PORTS:
    with socket.socket() as k:
        if k.connect_ex(("127.0.0.1", p)) == 0: sys.exit("port %d is in use by another program: nothing started" % p)
env = dict(os.environ, ROS_DOMAIN_ID="82", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", TATWEER_REAL_STATION="http://127.0.0.1:%d" % S); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600); procs, checks = [], []
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True; (out / "bridge_mirror.yaml").write_text(yaml.safe_dump(cfg))
(out / "gw.py").write_text("import sys\nsys.path.insert(0, %r)\nfrom aiohttp import web\nimport realrobot, mirror\napp = web.Application(); realrobot.attach(app); mirror.attach(app); app.router.add_static('/', %r)\nweb.run_app(app, host='127.0.0.1', port=%d, print=None)\n" % (str(DEV / "LiveOpsStaging/gateway"), str(DEV / "LiveOpsStaging/web"), G))
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-86s %s" % ("ok" if ok else "FAIL", name, detail), flush=True)
def differ(a, b):
    from PIL import Image, ImageChops
    import numpy as np
    x, y = Image.open(a).convert("RGB"), Image.open(b).convert("RGB"); d = np.asarray(ImageChops.difference(x, y)).max(2); return float((d > 40).mean()), float(d.mean())


async def main():
    import aiohttp
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); t0 = time.time(); await asyncio.sleep(3)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port %d" % (ROOT, out / "bridge_mirror.yaml", B)); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:%d --token-file %s --port %d" % (ROOT, B, token, S)); await asyncio.sleep(2); start("gateway", "python3 %s" % (out / "gw.py")); await asyncio.sleep(2)
    pin = Path("~/.config/tatweerxr/control_pin").expanduser().read_text().strip(); base = "http://127.0.0.1:%d/" % G
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"]); err = []
        async def page(path, w=960, h=540): p = await b.new_page(viewport={"width": w, "height": h}); p.on("pageerror", lambda e: err.append(str(e))); await p.goto(base + path); return p
        tv = await page("mirror.html", 1280, 720); await asyncio.sleep(1.5); await tv.screenshot(path=str(out / "tv_waiting.png")); check("nobody in the headset: the screen says it is waiting", "Waiting for the headset" in await tv.inner_text("#say"))
        hs = await page("real.html?simxr=1&welcome=0&share=1&fov=100"); bytes_ = []; hs.on("websocket", lambda w: None); await asyncio.sleep(6)
        check("headset on: the screen shows it by itself", await tv.evaluate("() => document.getElementById('wait').hidden") and "physical robot" in await tv.inner_text("#what"), await tv.inner_text("#what"))
        tw = await page("real.html?view=1&mirror=1&fov=100"); await asyncio.sleep(5); P = hs.evaluate; V = tw.evaluate
        async def same(name, limit=0.01):
            await asyncio.sleep(2.2)
            best = 1.0                                  # the mock's yellow square moves: two pictures a frame apart differ there. A wrong layout differs every time.
            for _ in range(6):
                await asyncio.gather(hs.screenshot(path=str(out / (name + "_headset.png"))), tw.screenshot(path=str(out / (name + "_screen.png")))); best = min(best, differ(out / (name + "_headset.png"), out / (name + "_screen.png"))[0])
                if best < 0.004: break
                await asyncio.sleep(0.35)
            return best < limit, "%.2f %% of the picture differs" % (100 * best)
        ok, d = await same("straight"); check("same picture: looking straight ahead", ok, d)
        for az, el in ((35, -25), (-40, -30), (0, 20)): await P("([a, e]) => realPreview.look(a, e)", [az, el]); ok, d = await same("look_%d_%d" % (az, el)); check("same picture: looking %d / %d degrees" % (az, el), ok, d)
        await P("() => realPreview.look(0, -20)")
        for name, do in (("menu open", "realPreview.deck.menu = true"), ("menu closed", "realPreview.deck.menu = false"), ("map closed", "realPreview.deck.slots.map.open = false"), ("map back, camera panel moved and larger", "{ const s = realPreview.deck.slots; s.map.open = true; s.monitor.az = 18; s.monitor.scale = 1.3; realPreview.deck.layout(); }"), ("panels back, rear camera in the middle", "{ realPreview.deck.resetLayout(); realPreview.pressId('src:rear'); }"), ("rear view as the main picture", "{ realPreview.deck.main = 1; }"), ("front again", "{ realPreview.deck.main = 0; realPreview.deck.cycleSource('ptz'); }"), ("a message", "realPreview.deck.toast = { text: 'Message for the operator', role: 'toast', from: performance.now(), until: performance.now() + 9000 }")):
            await P("() => { %s }" % (do if do.startswith("{") or ";" in do else do + ";")); ok, d = await same(name.replace(" ", "_").replace(",", "")); check("same picture: " + name, ok, d)
        await hs.mouse.move(480, 420); await asyncio.sleep(1.0); a = await V("() => mirrorView.deck.rays.length"); check("the hand's ray is there", a == 1, str(a))
        # the code
        await P("() => realPreview.api.actions.take()"); await asyncio.sleep(1.5); seen = await P("() => !!realPreview.api.view().pin"); r = await V("() => [mirrorView.deck.rays.length, mirrorView.deck.hover, mirrorView.state.pressed, JSON.stringify(mirrorView.state), realMirrorView()]".replace(", realMirrorView()", "")); await tw.screenshot(path=str(out / "code_screen.png")); await hs.screenshot(path=str(out / "code_headset.png"))
        for digit in pin: await P("(d) => realPreview.pressId('pin:' + d)", digit)
        check("code being entered: no ray, no highlighted key, no keypad, not in the data", seen and r[0] == 0 and not r[1] and not r[2] and pin not in r[3] and "entered" not in r[3], "keypad in the headset %s" % seen)
        await P("() => realPreview.pressId('pin:ok')"); await asyncio.sleep(2); you = await P("() => realPreview.api.view().control.you")
        if not you: await P("() => realPreview.api.actions.pin('ok')"); await asyncio.sleep(1.5); you = await P("() => realPreview.api.view().control.you")
        check("code accepted in the headset", you); ok, d = await same("control"); check("same picture: the operator has control", ok, d)
        while not 41 <= (time.time() - t0) % 44 < 43: await asyncio.sleep(0.1)
        await P("() => { const a = realPreview.api.actions; a.stick(0, 0); a.enable(); }"); await asyncio.sleep(0.8); await P("() => { window.drv = setInterval(() => { realPreview.api.actions.stick(0.6, 0.2); realPreview.api.sendFrame(); }, 50); }"); await asyncio.sleep(1.6)
        for _ in range(40):
            if await P("() => realPreview.api.view().armed"): break
            await P("() => realPreview.api.actions.stick(0, 0)"); await asyncio.sleep(0.1)
        mv, best, drawn = "", 1.0, ""
        for _ in range(6):                       # both at the same moment, and only while it is really driving before and after
            if not await P("() => realPreview.api.view().armed"):
                await P("() => realPreview.api.actions.stick(0, 0)"); await P("() => { clearInterval(window.drv); }"); await asyncio.sleep(1.2); await P("() => { const a = realPreview.api.actions; a.stick(0, 0); realPreview.api.sendFrame(); a.enable(); window.drv = setInterval(() => { a.stick(0.6, 0.2); realPreview.api.sendFrame(); }, 50); }"); await asyncio.sleep(1.5); continue
            await asyncio.gather(hs.screenshot(path=str(out / "drive_headset.png")), tw.screenshot(path=str(out / "drive_screen.png")))
            if await P("() => realPreview.api.view().armed"): mv = await P("() => realPreview.api.view().base[0]"); drawn = await V("() => [mirrorView.deck.source, !!mirrorView.deck.runs.length].join()"); best = min(best, differ(out / "drive_headset.png", out / "drive_screen.png")[0])
            if best < 0.06: break
        check("driving: the screen shows the same drive view and path lines", "moving" in mv and best < 0.06 and drawn == "drive,true", "%.2f %% differs, %s, %s" % (100 * best, mv, drawn))
        await P("() => { clearInterval(window.drv); realPreview.api.actions.stick(0, 0); realPreview.api.actions.stop(); if (realPreview.api.view().control.you) realPreview.api.actions.take(); }"); await asyncio.sleep(1.0)
        # Attacks from the screen, while an operator (a plain client, 20 frames a second) has control and drives.
        async with aiohttp.ClientSession() as ses:
            op = await ses.ws_connect(base + "real/ws", max_msg_size=0); now = {"armed": False, "st": {}}; seq = [0]; stick = [0.0]
            async def hear():
                async for m in op:
                    if m.type == aiohttp.WSMsgType.TEXT and '"status"' in m.data[:40]: now["st"] = json.loads(m.data); now["armed"] = now["st"]["drive"]["armed"]
            async def drive():
                while True: seq[0] += 1; await op.send_str(json.dumps({"t": "drive", "op": "frame", "seq": seq[0], "ms": int(time.time() * 1000), "vx": stick[0], "wz": 0.0})); await asyncio.sleep(0.05)
            tasks = [asyncio.ensure_future(hear())]; await op.send_str(json.dumps({"t": "drive", "op": "acquire", "pin": pin})); await asyncio.sleep(1.0); tasks.append(asyncio.ensure_future(drive()))
            while not 41 <= (time.time() - t0) % 44 < 43: await asyncio.sleep(0.1)
            await op.send_str(json.dumps({"t": "drive", "op": "enable"})); await asyncio.sleep(0.6); stick[0] = 0.1; await asyncio.sleep(0.8)
            log = lambda: (out / "bridge.log").read_text(errors="replace"); size = len(log()); st0 = len((out / "station.log").read_text())
            quiet = lambda: [l for l in log()[size:].splitlines() if any(w in l for w in ("drive:", "INFO command", "ptz:"))]
            before = now["armed"]; check("(an operator is driving)", before)
            await V("() => { const a = window.realMirrorApi; a.actions.stop(); a.actions.take(); a.actions.command('sit'); a.actions.enable(); a.actions.release && a.actions.release(); a.actions.next(); a.actions.finish(); a.sendFrame(); }"); await tw.keyboard.press("Space"); await tw.keyboard.press("Escape"); await tw.keyboard.press("KeyW"); await tv.keyboard.press("Space"); await asyncio.sleep(0.8)
            check("the screen's page cannot stop, take, sit, release or drive", before and now["armed"] and not quiet(), "robot heard %s" % quiet()[:2])
            async with ses.ws_connect(base + "real/ws?mirror=1") as w:
                for m in ({"t": "drive", "op": "stop"}, {"t": "drive", "op": "acquire", "pin": pin}, {"t": "drive", "op": "release"}, {"t": "cmd", "name": "sit"}, {"t": "ptz", "pan": 10}, {"t": "photo"}, {"t": "see", "cams": [1]}, {"t": "got", "cam": 0, "n": 1}, {"t": "budget", "kbps": 100}, ["x"], 5): await w.send_str(json.dumps(m))
                await w.send_str("{bad"); await asyncio.sleep(1.2)
            check("nor can anything else through its door (stop, take with the right code, sit, camera, photo)", before and now["armed"] and not quiet() and now["st"]["robot"]["posture"] == "WALKING", "robot heard %s" % quiet()[:2])
            async with ses.ws_connect(base + "mirror/ws?as=viewer") as w:
                await w.send_str(json.dumps({"t": "p", "k": "sim", "h": [0] * 16})); await w.send_str(json.dumps({"t": "s", "k": "sim"})); await asyncio.sleep(0.8)
            check("a screen cannot pretend to be the headset", "physical robot" in await tv.inner_text("#what"))
            async with ses.ws_connect(base + "mirror/ws?as=wearer") as w:
                for m in ("{bad", "[]", "5", json.dumps({"t": "p"}), json.dumps({"t": "x", "k": "sim"}), json.dumps({"t": "p", "k": "other"})): await w.send_str(m)
                await asyncio.sleep(0.5)
            check("nonsense from a headset page is ignored", "physical robot" in await tv.inner_text("#what"))
            async with ses.ws_connect(base + "real/ws?mirror=1") as w: await w.send_str(json.dumps({"t": "caps", "h264": False})); await asyncio.sleep(2.0)
            check("a screen that cannot play video does not change the operator's video", "cameras from the robot as" not in (out / "station.log").read_text()[st0:])
            for t in tasks: t.cancel()
            await op.close(); slow = await ses.ws_connect(base + "real/ws?mirror=1", max_msg_size=0); await slow.send_str(json.dumps({"t": "caps", "h264": True})); slow._response.connection.transport.pause_reading(); await asyncio.sleep(8)
            check("a stuck screen does not slow the operator", await P("() => realPreview.api.view().cams[0].age") < 0.6 and await P("() => realPreview.api.view().live"), "%.2f s" % await P("() => realPreview.api.view().cams[0].age")); await slow.close()
        # cost, delay, and the headset coming off
        n = await P("""async () => { let b = 0, n = 0; const o = WebSocket.prototype.send; WebSocket.prototype.send = function (d) { if (this.url.includes('mirror')) { b += d.length; n++; } return o.call(this, d); }; await new Promise((r) => setTimeout(r, 4000)); WebSocket.prototype.send = o; return [b / 4000, n / 4]; }"""); check("what it costs the headset's link: under 25 kB/s", 1 < n[0] < 25, "%.1f kB/s, %.0f messages/s" % tuple(n))
        await P("() => realPreview.look(30, 0)"); t = time.time()
        while time.time() - t < 3 and abs(await V("() => mirrorView.deck.gaze.yaw - 30")) > 1.0: await asyncio.sleep(0.02)
        check("the screen follows a head turn within 0.6 s", time.time() - t < 0.6, "%.2f s" % (time.time() - t))
        await hs.close(); await asyncio.sleep(4); check("headset off: the screen says so, nothing stays frozen", not await tv.evaluate("() => document.getElementById('wait').hidden"), await tv.inner_text("#say"))
        hs = await page("real.html?simxr=1&welcome=0&share=1"); await asyncio.sleep(6); check("headset on again: back by itself", await tv.evaluate("() => document.getElementById('wait').hidden")); await tv.screenshot(path=str(out / "tv_live.png"))
        check("no script errors", not err, "; ".join(err)[:160]); await b.close()
        logs = "".join((out / (n + ".log")).read_text(errors="replace") for n in ("bridge", "station", "gateway")); bad = [l for l in logs.splitlines() if ("Error" in l or "Task exception" in l) and "_ARRAY_API" not in l]; check("no errors in the bridge, station and gateway logs", not bad, "; ".join(bad)[:120])
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if checks and all(checks) else 1)
