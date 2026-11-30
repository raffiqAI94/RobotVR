#!/usr/bin/env python3
"""Real Robot page through the gateway relay (control code), at three screen sizes, and the headset scene in its
desktop preview. MOCK robot only (isolated ROS domain 77, loopback).   run_local_relay_test.py <out dir>"""
import asyncio, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1", TATWEER_REAL_STATION="http://127.0.0.1:8724"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
login = out / "ptz_login.json"; login.write_text('{"username": "fixture", "password": "fixture"}'); login.chmod(0o600)
cfg["ptz"].update(use=True, control=True, host="127.0.0.1", port=8726, credentials_file=str(login))
(out / "bridge_relay_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
(out / "mini_gateway.py").write_text('''import sys
sys.path.insert(0, %r)
from aiohttp import web
import realrobot
app = web.Application(); realrobot.attach(app); app.router.add_static("/", %r)
web.run_app(app, host="127.0.0.1", port=8725, print=None)
''' % (str(DEV / "LiveOpsStaging/gateway"), str(DEV / "LiveOpsStaging/web")))
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append((name, bool(ok))); print("%-4s %-66s %s" % ("ok" if ok else "FAIL", name, detail))
PIN = Path("~/.config/tatweerxr/control_pin").expanduser()
async def main():
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); t0 = time.time(); await asyncio.sleep(2)
    start("ptz", "python3 %s/tests/mock_ptz.py 8726" % ROOT)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8794" % (ROOT, out / "bridge_relay_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8794 --token-file %s --port 8724 --save %s" % (ROOT, token, out / "photos")); await asyncio.sleep(3)
    start("gateway", "python3 %s" % (out / "mini_gateway.py")); await asyncio.sleep(2)
    pin = PIN.read_text().strip()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        sim = await b.new_page(viewport={"width": 1500, "height": 950}); await sim.goto("http://127.0.0.1:8725/index.html")
        check("simulator page offers 'Real robot' in the header and in the headset entry", await sim.get_attribute("#toReal", "href") == "real.html" and await sim.locator("#entry a[href='real.html?xr=1']").count() == 1)
        await sim.click("#toReal"); await sim.wait_for_url("**/real.html"); await asyncio.sleep(4)
        page = sim; text = lambda sel: page.inner_text(sel)
        check("Real Robot page through the gateway relay shows live data", "live" in await text("#link") and "old" in (await text("#age0")).lower(), "%s · front %s" % (await text("#link"), await text("#age0")))
        check("and links back to the simulated robot", await page.get_attribute("#toSim", "href") == "./")
        while (time.time() - t0) % 44.0 > 3.0: await asyncio.sleep(0.2)
        await page.click("#take"); await asyncio.sleep(0.6)
        check("through the relay, Take control asks for the control code", await page.is_visible("#pin") and "Take control" in await text("#take"))
        await page.fill("#pinValue", "000000" if pin != "000000" else "111111"); await page.click("#pinOk"); await asyncio.sleep(0.7)
        check("a wrong code is refused", await page.is_visible("#pin") and "not right" in await text("#pinText") and "Take control" in await text("#take"), await text("#pinText"))
        await page.fill("#pinValue", pin); await page.click("#pinOk"); await asyncio.sleep(0.8)
        check("the right code gives control", not await page.is_visible("#pin") and "Release" in await text("#take"))
        await page.click("#enable"); await asyncio.sleep(0.6); await page.keyboard.down("KeyW"); await asyncio.sleep(0.9); moving = await text("#base"); await page.keyboard.up("KeyW"); await asyncio.sleep(0.7)
        check("drive through the relay: W moves, release stops", "moving" in moving and "stationary" in await text("#base"), moving)
        for name, size in (("desktop", (1500, 950)), ("tablet", (1024, 768)), ("narrow", (430, 900))):
            await page.set_viewport_size({"width": size[0], "height": size[1]}); await asyncio.sleep(0.8)
            await page.screenshot(path=str(out / ("layout_%s.png" % name)), full_page=True)
            wide = await page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            check("layout fits a %s screen without sideways scrolling" % name, wide)
        await page.click("#take"); await asyncio.sleep(0.5)
        # the headset scene, in its desktop preview, directly on the station (no code needed on the workstation itself)
        xr = await b.new_page(viewport={"width": 1500, "height": 950}); errors = []
        xr.on("pageerror", lambda e: errors.append(str(e))); xr.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        sockets = []; xr.on("websocket", lambda w: sockets.append(w.url))
        await xr.goto("http://127.0.0.1:8724/real.html?simxr=1&welcome=0"); await asyncio.sleep(6)
        point = "(id) => window.realPreview.pressId(id)"
        press = "() => 0"          # pointing and pressing happen together, like a trigger pull in the headset
        hov = await xr.evaluate(point, "take"); await xr.evaluate(press); await asyncio.sleep(0.8)
        state = await xr.evaluate("() => window.realPreview.api.view().control.you")
        check("headset scene: a ray at 'Take control' finds the button, pressing takes control", hov == "take" and state is True, "hover %s, control %s" % (hov, state))
        while (time.time() - t0) % 44.0 > 6.0: await asyncio.sleep(0.2)
        hov = await xr.evaluate(point, "enable"); await xr.evaluate(press); await asyncio.sleep(0.6)
        await xr.evaluate("() => window.realPreview.api.actions.stick(1, 0)"); await asyncio.sleep(0.9)
        v = await xr.evaluate("() => { const v = window.realPreview.api.view(); return [v.armed, v.base[0]]; }")
        check("headset scene: Enable, then the stick drives", hov == "enable" and v[0] is True and "moving" in v[1], str(v))
        await xr.evaluate("() => window.realPreview.look(0, 0)"); await asyncio.sleep(0.5); await xr.screenshot(path=str(out / "headset_scene.png"))
        shown = await xr.evaluate("() => getComputedStyle(document.getElementById('xr')).display !== 'none'")
        check("headset preview canvas is on screen", shown)
        hov = await xr.evaluate(point, "halt"); await xr.evaluate(press); await asyncio.sleep(0.7)
        v = await xr.evaluate("() => { const v = window.realPreview.api.view(); return [v.armed, v.base[0], v.drive[0]]; }")
        check("headset scene: STOP on the console stops with the stick still pushed", hov == "halt" and v[0] is False and v[1] == "stationary" and "operator stop" in v[2], str(v))
        hov = await xr.evaluate(point, "cmd:sit"); await xr.evaluate(press); await asyncio.sleep(1.0)
        check("headset scene: Sit from the console reaches the robot", hov == "cmd:sit" and "LYING" in await xr.evaluate("() => window.realPreview.api.view().robot[0]"))
        sp0 = await xr.evaluate("() => window.realPreview.api.view().speed")
        await xr.evaluate(point, "speed:1"); await asyncio.sleep(0.3); await xr.evaluate(point, "speed:1"); await asyncio.sleep(0.3)
        sp1 = await xr.evaluate("() => window.realPreview.api.view().speed")
        await xr.evaluate(point, "speed:-1"); await asyncio.sleep(0.3)
        sp2 = await xr.evaluate("() => window.realPreview.api.view().speed")
        check("headset console: speed + and − change the cap in 0.05 m/s steps", abs(sp1 - sp0 - 0.10) < 0.001 and abs(sp2 - sp1 + 0.05) < 0.001, "%.2f -> %.2f -> %.2f" % (sp0, sp1, sp2))
        lg = await xr.evaluate("() => window.realPreview.api.view().log.map((e) => e.kind + ': ' + e.text)")
        check("headset console: status log shows drive and command lines", any("drive:" in x for x in lg) and any("command:" in x for x in lg), " | ".join(lg[:4]))
        # ---- the same cockpit as the simulator
        same = await xr.evaluate("""async () => { const m = await import('./js/xr.js'), d = window.realPreview.deck; return [d instanceof m.Deck, JSON.stringify(Object.keys(m.PANELS).sort()) === JSON.stringify(Object.keys(d.surfaces).filter((n) => n !== 'float').sort()),
          Object.entries(m.PANELS).every(([n, p]) => d.surfaces[n].canvas.width === p.px[0] && d.surfaces[n].canvas.height === p.px[1]), (d.hits.bar || []).length]; }""")
        check("the real robot runs the simulator's own cockpit: same panels, sizes, five-button bar", same == [True, True, True, 5], str(same))
        wsurl = [w for w in sockets if not w.endswith("/real/ws")]
        check("the simulator's link is never opened on this page", not wsurl, str(wsurl))
        P = lambda expr: xr.evaluate("() => { const v = window.realPreview.api.view(), d = window.realPreview.deck; return " + expr + "; }")
        check("inspection camera (PTZ) picture is live in the centre monitor", await P("v.ptz.status") == "ok" and await P("v.cams[2].has && !v.cams[2].stale") and await P("d.source") == "ptz", str(await P("[v.ptz.status, v.cams[2].age]")))
        await xr.screenshot(path=str(out / "headset_ptz.png"))
        await xr.evaluate(point, "source"); await asyncio.sleep(1.0)
        check("Monitor button: thermal", await P("[d.source, v.ptz.source].join()") == "thermal,thermal"); await xr.screenshot(path=str(out / "headset_thermal.png"))
        await xr.evaluate(point, "source"); await asyncio.sleep(0.6)
        check("Monitor button: rear camera as an option", await P("d.source") == "rear"); await xr.screenshot(path=str(out / "headset_rear_monitor.png"))
        await xr.evaluate(point, "source"); await asyncio.sleep(0.8); check("Monitor button: back to the PTZ, visible", await P("[d.source, v.ptz.source].join()") == "ptz,visible")
        await xr.evaluate("() => window.realPreview.api.actions.ptzGoto(25, -8, 3)"); await asyncio.sleep(1.2)
        check("PTZ follows the operator in control", await P("[v.ptz.pan, v.ptz.tilt, v.ptz.zoom].join()") == "25,-8,3", str(await P("[v.ptz.pan, v.ptz.tilt, v.ptz.zoom]")))
        await page.evaluate("async () => { const r = await import('./js/real.js'); r.actions.ptzGoto(-60, 0, 1); }"); await asyncio.sleep(1.0)
        check("PTZ ignores a screen that has no control", await P("v.ptz.pan") == 25, str(await P("v.ptz.pan")))
        await xr.evaluate(point, "snapshot"); await asyncio.sleep(4.2); shots = list((out / "photos").glob("*_photo/*.jpg"))
        check("Photo button saves front, rear and PTZ pictures", {p.name.split("_")[0] for p in shots} >= {"front", "rear", "ptz"}, ", ".join(p.name for p in shots))
        await xr.evaluate(point, "menu"); await asyncio.sleep(0.6); await xr.screenshot(path=str(out / "headset_menu.png"))
        hov = await xr.evaluate(point, "main:1"); await asyncio.sleep(0.6); await xr.screenshot(path=str(out / "headset_rear_view.png"))
        check("Menu: rear view on the main screen", hov == "main:1" and await P("d.main") == 1)
        await xr.evaluate(point, "menu"); await asyncio.sleep(0.5); await xr.evaluate(point, "main:0"); await asyncio.sleep(0.4); check("Menu: back to the front view", await P("d.main") == 0)
        await xr.evaluate("() => window.realPreview.look(0, -34)"); await asyncio.sleep(0.6); await xr.screenshot(path=str(out / "headset_console.png"))
        await xr.evaluate("() => window.realPreview.look(-42, -30)"); await asyncio.sleep(0.6); await xr.screenshot(path=str(out / "headset_left.png"))
        await xr.evaluate("() => window.realPreview.look(42, -30)"); await asyncio.sleep(0.6); await xr.screenshot(path=str(out / "headset_right.png"))
        check("headset scene runs without script errors", not errors, "; ".join(errors)[:160])
        await xr.close(); await asyncio.sleep(1.0)            # its control is released when the screen goes
        # ---- the headset scene THROUGH THE GATEWAY (as on the Quest): control code on the console keypad, then remembered
        q = await b.new_page(viewport={"width": 1500, "height": 950}); qerr = []; q.on("pageerror", lambda e: qerr.append(str(e)))
        await q.goto("http://127.0.0.1:8725/real.html?simxr=1&welcome=0"); await asyncio.sleep(6)
        await q.evaluate("() => { try { localStorage.removeItem('realDeviceKey'); sessionStorage.clear(); } catch (e) {} }")
        V = lambda expr: q.evaluate("() => { const v = window.realPreview.api.view(); return " + expr + "; }")
        h = await q.evaluate(point, "take"); await asyncio.sleep(0.9)
        check("headset via gateway: Take control shows the keypad on the console (not a hidden web dialog)", h == "take" and await V("v.pin && v.pin.reason") == "PIN_REQUIRED" and not await q.is_visible("#pin"))
        wrong = "000000" if pin != "000000" else "111111"
        for k in list(wrong) + ["ok"]:
            await q.evaluate(point, "pin:" + k); await asyncio.sleep(0.25)
        await asyncio.sleep(0.8)
        check("keypad: a wrong code says so", await V("v.pin && v.pin.reason") == "PIN_WRONG")
        for k in pin: await q.evaluate(point, "pin:" + k); await asyncio.sleep(0.25)
        await q.evaluate(point, "pin:ok"); await asyncio.sleep(1.0)
        key = await q.evaluate("() => localStorage.getItem('realDeviceKey')")
        check("keypad: the right code gives control and the headset is remembered", await V("v.control.you") is True and bool(key) and await V("v.pin") is None)
        await q.evaluate(point, "take"); await asyncio.sleep(0.6)
        await q.reload(); await asyncio.sleep(6); await q.evaluate("() => sessionStorage.clear()")
        await q.evaluate(point, "take"); await asyncio.sleep(0.9)
        check("remembered headset: next time Take control works without the code", await V("v.control.you") is True and await V("v.pin") is None)
        await q.evaluate(point, "take"); await asyncio.sleep(0.5)
        await q.evaluate(point, "menu"); await asyncio.sleep(0.6); await q.evaluate(point, "switch"); await asyncio.sleep(2.5)
        # (the entry dialog itself needs a headset browser; this test browser has none, so the address is what is checked)
        check("'Switch to simulated robot' on the console opens the simulator's headset entry", "/real.html" not in q.url and q.url.endswith("/?xr=1"), q.url)
        check("no script errors in the headset flow", not qerr, "; ".join(qerr)[:160])
        await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(1 for c in checks if c[1]), len(checks))); sys.exit(0 if all(c[1] for c in checks) else 1)
