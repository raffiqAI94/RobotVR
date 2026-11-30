#!/usr/bin/env python3
"""The page's controls in a real browser against the MOCK robot (isolated ROS domain 77, loopback): run_local_page_test.py <out dir>"""
import asyncio, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_page_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append((name, bool(ok))); print("%-4s %-58s %s" % ("ok" if ok else "FAIL", name, detail))
async def main():
    from playwright.async_api import async_playwright
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); t0 = time.time(); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8793" % (ROOT, out / "bridge_page_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8793 --token-file %s --port 8723" % (ROOT, token)); await asyncio.sleep(3)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)
        page = await b.new_page(viewport={"width": 1500, "height": 1150}); await page.goto("http://127.0.0.1:8723/")
        other = await b.new_page(viewport={"width": 900, "height": 700}); await other.goto("http://127.0.0.1:8723/")
        text = lambda sel, p=page: p.inner_text(sel)
        while (time.time() - t0) % 44.0 > 3.0: await asyncio.sleep(0.2)          # start on the clear part of the mock's scene
        await asyncio.sleep(1.0)
        check("before taking control the pad and commands are disabled", await page.is_disabled(".pad button[data-d='1,0']") and await page.is_disabled("#cmds button >> nth=0"))
        await page.click("#take"); await asyncio.sleep(0.6)
        check("take control", "Release" in await text("#take"), await text("#say"))
        check("the other screen sees control is taken and cannot take it", await other.is_disabled("#take") and "Another screen" in await text("#take", other))
        await page.click("#enable"); await asyncio.sleep(0.6)
        check("enable drive", "ENABLED" in await text("#drive"), await text("#drive"))
        fwd = page.locator(".pad button[data-d='1,0']"); box = await fwd.bounding_box()
        await page.mouse.move(box["x"] + 20, box["y"] + 20); await page.mouse.down(); await asyncio.sleep(1.0)
        moving = await text("#base"); await page.screenshot(path=str(out / "driving.png"))
        await page.mouse.up(); await asyncio.sleep(0.8)
        check("hold forward at 40 %: moving 0.20 m/s; release: stationary", "0.20" in moving and "stationary" in await text("#base"), "%s -> %s" % (moving, await text("#base")))
        await page.keyboard.down("KeyA"); await asyncio.sleep(0.7); turning = await text("#base"); await page.keyboard.up("KeyA"); await asyncio.sleep(0.6)
        check("keyboard A turns, release stops", "moving" in turning and "stationary" in await text("#base"), turning)
        await page.mouse.move(box["x"] + 20, box["y"] + 20); await page.mouse.down(); await asyncio.sleep(0.6)
        await other.click("#stop"); await asyncio.sleep(0.6)
        check("STOP from the other screen stops and latches", "stationary" in await text("#base") and "operator stop" in await text("#drive"), await text("#drive"))
        await asyncio.sleep(0.6); check("pad still held after STOP: no motion", "stationary" in await text("#base")); await page.mouse.up()
        await page.click("#cmds button:has-text('Sit')"); await asyncio.sleep(1.0)
        check("Sit command reaches the robot", "LYING" in await text("#robot"), await text("#robot"))
        await asyncio.sleep(0.5); await page.click("#cmds button:has-text('Dock') >> nth=0"); await asyncio.sleep(0.4)
        check("Dock asks for a second press", "Press again" in await page.inner_text("#cmds"))
        await page.click("#cmds button:has-text('Press again')"); await asyncio.sleep(1.2)
        check("Dock confirmed: the robot's answer is shown", "fixture docking" in await text("#say"), await text("#say"))
        check("docking: stop zone paused, dock row and next step say so", "paused" in await text("#zone") and "docking" in await text("#dock") and "Docking" in await text("#next"),
              "%s | %s | %s" % (await text("#zone"), await text("#dock"), await text("#next")))
        await page.screenshot(path=str(out / "controls.png"))
        await page.click("#stop2"); await asyncio.sleep(1.2)
        check("STOP while docking does not call the robot's dock stop", "docking" in await text("#dock") and "off the dock" not in await text("#dock"), await text("#dock"))
        await page.click("#cmds button:has-text('Stop docking')"); await asyncio.sleep(1.2)
        check("Stop docking ends it: zone active again", "paused" not in await text("#zone") and "off the dock" in await text("#dock"), "%s | %s" % (await text("#zone"), await text("#dock")))
        await page.close(); await asyncio.sleep(1.0)
        check("controlling screen closed: control is free again", "Take control" in await text("#take", other) and "released" in (await text("#drive", other)).lower(), await text("#drive", other))
        await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(1 for c in checks if c[1]), len(checks))); sys.exit(0 if all(c[1] for c in checks) else 1)
