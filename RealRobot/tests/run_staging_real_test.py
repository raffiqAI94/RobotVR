#!/usr/bin/env python3
"""The Live Ops STAGING stack (loopback 8700, simulator) with the Real Robot relay pointed at a MOCK robot station:
simulator page and headset preview still clean, Simulated/Real switch, Real Robot page through the real gateway code.
   run_staging_real_test.py <out dir>"""
import asyncio, json, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
S = DEV / "LiveOpsStaging/scripts/staging.sh"
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd, e=env): procs.append(subprocess.Popen(["bash", "-c", cmd], env=e, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append((name, bool(ok))); print("%-4s %-64s %s" % ("ok" if ok else "FAIL", name, detail))
PIN = Path("~/.config/tatweerxr/control_pin").expanduser()
async def main():
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8795" % (ROOT, out / "bridge.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8795 --token-file %s --port 8726" % (ROOT, token)); await asyncio.sleep(3)
    subprocess.run([str(S), "stop"], capture_output=True)
    r = subprocess.run([str(S), "start"], capture_output=True, text=True, env=dict(os.environ, TATWEER_REAL_STATION="http://127.0.0.1:8726"))
    check("staging stack starts with the relay", "running" in r.stdout and json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status", timeout=5))["robot"])
    log = (DEV / "Staging/logs/gateway.log"); txt = log.read_text()[-4000:] if log.exists() else ""
    check("gateway log: relay attached", "real robot relay" in txt, [l for l in txt.splitlines() if "real robot" in l][-1:] )
    pin = PIN.read_text().strip()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        errs = []
        sim = await b.new_page(viewport={"width": 1600, "height": 950}); sim.on("pageerror", lambda e: errs.append("sim: " + str(e)))
        await sim.goto("http://127.0.0.1:8700/", wait_until="domcontentloaded"); await asyncio.sleep(9)
        await sim.screenshot(path=str(out / "sim_page.png"))
        check("simulator dashboard runs, with the Simulated/Real switch", await sim.locator("#toReal").count() == 1 and "UAE" in await sim.inner_text("#sites"), (await sim.inner_text("#linkText"))[:40])
        pv = await b.new_page(viewport={"width": 1400, "height": 900}); pv.on("pageerror", lambda e: errs.append("preview: " + str(e)))
        await pv.goto("http://127.0.0.1:8700/?simxr=vr&welcome=0", wait_until="domcontentloaded"); await asyncio.sleep(9); await pv.screenshot(path=str(out / "sim_headset_preview.png"))
        check("simulator headset preview runs without script errors", not [e for e in errs if e.startswith("preview")], "; ".join(errs)[:120])
        await pv.evaluate("() => { window.liveopsDeck.menu = true; window.liveopsDeck.dirty.menu = true; }"); await asyncio.sleep(1.0)
        hits = await pv.evaluate("() => { return (window.liveopsDeck.hits.menu || []).map((h) => h.id); }")
        await pv.screenshot(path=str(out / "sim_headset_menu.png"))
        await pv.evaluate("() => window.liveopsDeck.press({ hit: { id: 'real', surface: 'menu' } }, window.liveopsHooks)"); await asyncio.sleep(3)
        check("simulator headset menu has 'Real robot', and it opens the Real robot headset view", "real" in hits and "real.html" in pv.url, pv.url)
        await sim.click("#toReal"); await sim.wait_for_url("**/real.html"); await asyncio.sleep(5)
        check("Real robot page through the staging gateway shows live data", "live" in await sim.inner_text("#link") and "old" in (await sim.inner_text("#age0")).lower(), await sim.inner_text("#link"))
        await sim.click("#take"); await asyncio.sleep(0.6)
        check("control code asked through the gateway", await sim.is_visible("#pin"))
        await sim.fill("#pinValue", pin); await sim.click("#pinOk"); await asyncio.sleep(0.8)
        check("right code gives control", "Release" in await sim.inner_text("#take"))
        await sim.click("#cmds button[data-name='front_light_on']"); await asyncio.sleep(1.0)
        check("a command goes through the gateway to the robot", "front light on" in (await sim.inner_text("#say")).lower(), await sim.inner_text("#say"))
        await sim.click("#take"); await asyncio.sleep(0.5); await sim.screenshot(path=str(out / "real_page.png"))
        check("no script errors on either page", not [e for e in errs if not e.startswith("preview")], "; ".join(errs)[:120])
        await b.close()
    st = json.load(urllib.request.urlopen("http://127.0.0.1:8700/api/status", timeout=5))
    check("simulator still streaming", st["robot"] and st["stats"]["fps"] > 20, "%s fps" % st["stats"]["fps"])
try: asyncio.run(main())
finally:
    subprocess.run([str(S), "stop"], capture_output=True)
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(1 for c in checks if c[1]), len(checks))); sys.exit(0 if all(c[1] for c in checks) else 1)
