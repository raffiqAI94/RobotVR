#!/usr/bin/env python3
"""Path lines, drive view, mirror and the one-button flow in the headset, with a pretend headset (fake_xr.js) and the MOCK
robot.   run_local_guide_test.py <out dir>"""
import asyncio, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600); procs, checks = [], []
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_a.yaml").write_text(yaml.safe_dump(cfg)); old = dict(cfg); old.pop("camera_models"); (out / "bridge_b.yaml").write_text(yaml.safe_dump(old))
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid)); return procs[-1]
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-86s %s" % ("ok" if ok else "FAIL", name, detail))


async def main():
    from playwright.async_api import async_playwright
    t0 = time.time(); start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(2)
    start("bridge_a", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8751" % (ROOT, out / "bridge_a.yaml")); await asyncio.sleep(4)
    start("station_a", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8751 --token-file %s --port 8752" % (ROOT, token)); await asyncio.sleep(3)
    async def until(a, b):
        while not a <= (time.time() - t0 - 1.0) % 44.0 < b: await asyncio.sleep(0.05)
    async with async_playwright() as pw:
        br = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = await br.new_page(viewport={"width": 700, "height": 460}); err, sent = [], []; pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: err.append(m.text) if m.type == "error" and '/mirror/ws' not in m.text and '/real/assist' not in m.text else None); pg.on("websocket", lambda w: w.on("framesent", lambda d: sent.append(str(d))))
        await pg.add_init_script((ROOT / "tests/fake_xr.js").read_text()); await pg.goto("http://127.0.0.1:8752/real.html"); await asyncio.sleep(6); J = pg.evaluate
        await J("async () => { window.rr = await import('./js/real.js'); document.getElementById('enterVR').click(); }"); await asyncio.sleep(4); await J("() => { liveopsDeck.welcome = false; }")
        V = lambda e: J("() => { const v = rr.view(), d = liveopsDeck; return " + e + "; }"); cmds = lambda n=0: [s for s in sent[n:] if '"cmd"' in s or '"op":"acquire"' in s or '"op":"enable"' in s]
        async def A(wait=1.3): await J("() => { fakeXR.buttons.right[4] = true; }"); await asyncio.sleep(0.25); await J("() => { fakeXR.buttons.right[4] = false; }"); await asyncio.sleep(wait)
        async def stick(x, y): await J("(s) => { fakeXR.stick = s; }", [x, y])
        # ---- one button
        await J("() => rr.actions.take()"); await asyncio.sleep(0.8); await J("() => rr.actions.command('sit')"); await asyncio.sleep(1.2); await J("() => rr.actions.command('teleop_off')"); await asyncio.sleep(1.2); await J("() => rr.actions.take()"); await asyncio.sleep(1.5)
        check("sitting, not taken over, nobody in control: the first step is to take control", await V("v.step && v.step.id") == "take" and await V("v.prompt[0]") == "Take control" and await V("v.prompt[2]") == "A", str(await V("v.prompt")))
        check("no path lines while it is not standing", await V("v.guide") is None)
        await A(); check("A: control taken; next: take over the robot", await V("v.control.you") and await V("v.step && v.step.id") == "cmd:teleop_on", str(await V("v.prompt")))
        n = len(sent); await A(0.5); check("A once: it asks again before taking over", not [s for s in cmds(n) if "teleop_on" in s] and "again" in (await V("v.prompt && v.prompt[0]") or ""), str(await V("v.prompt")))
        await A(1.5); check("A again: taken over; next: stand up, keep people clear", await V("v.step && v.step.id") == "cmd:stand" and "people" in await V("v.prompt[0]"), str(await V("v.prompt")))
        n = len(sent); await A(0.6); check("A: told to stand; it says so and offers nothing while it rises", any('"stand"' in s for s in cmds(n)) and await V("v.step") is None and "Standing up" in await V("v.prompt[0]"), str(await V("v.prompt")))
        await asyncio.sleep(4.5); check("standing: path lines appear; next: start driving", await V("v.guide !== null") and await V("v.step && v.step.id") == "enable", str(await V("v.prompt")))
        await until(33.5, 34.5); await A(1.0); check("A: driving; the drive view comes up by itself", await V("v.armed") and await V("d.source") == "drive")
        n = len(sent); await A(0.4); check("A while driving does nothing", not cmds(n))
        # ---- lines follow the stick
        await stick(0, -1); await asyncio.sleep(0.8); a = await V("[v.guide.way, v.guide.front.active, v.guide.front.tone, d.runs.length, v.guide.front.left[28]]"); check("stick forward: a live path straight ahead, drawn in the picture", a[0] == "forward" and a[1] and a[2] in ("ok", "warn") and a[3] >= 4 and abs(a[4][1] - 0.34) < 0.01, str(a))
        await stick(-0.7, -1); await asyncio.sleep(0.6); l = await V("v.guide.front.left[28][1]"); wz = await V("v.odom.wz"); check("stick to the left: the path bends left, and the robot really turns left", l > 0.5 and wz > 0.05, "end %.2f m left, turning %.2f rad/s" % (l, wz))
        await stick(0.7, -1); await asyncio.sleep(0.6); l = await V("v.guide.front.right[28][1]"); wz = await V("v.odom.wz"); check("stick to the right: bends right, turns right", l < -0.5 and wz < -0.05, "end %.2f m, turning %.2f rad/s" % (l, wz))
        check("no mirror while going forward", await V("d.mirrorOn") == 0)
        await stick(0, 1); await asyncio.sleep(0.9); check("stick back: the rear-view mirror appears with a path", await V("d.mirrorOn > 0 && v.guide.rear.active")); await stick(0, 0); await asyncio.sleep(2.0); check("stick let go: the mirror goes away", await V("d.mirrorOn") == 0)
        await stick(1, 0); await asyncio.sleep(0.6); check("turning on the spot is shown as turning", await V("v.guide.way") == "turn"); await stick(0, 0); await asyncio.sleep(0.4)
        # ---- an obstacle (the mock's, driving in from the front at 8-16 s)
        await until(8.2, 9.2); tones = []
        if not await V("v.armed"): await A(0.6)
        await stick(0, -0.45)
        while (time.time() - t0 - 1.0) % 44.0 < 16.5: tones.append(await V("[v.guide && v.guide.front.tone, v.guide && v.guide.free, v.prompt && v.prompt[0], v.armed, v.hold]")); await asyncio.sleep(0.2)
        seen = [x[0] for x in tones]; check("an obstacle comes closer: amber, and the distance is called out in front of the eyes", "warn" in seen and any(x[2] and "m to something ahead" in x[2] for x in tones), " ".join(sorted(set(map(str, seen)))))
        stopped = [x for x in tones if str(x[4]).startswith("ZONE_STOP")]; first = [x[2] for x in stopped if x[2]][:1]; check("the robot's own stop zone stops it, and the line says what is free", bool(first) and "ahead" in first[0] and "backward" in first[0] and "forward" not in first[0], str(first or tones[-1]))
        check("when the obstacle has gone, the line says that", "clear again" in (await V("v.prompt && v.prompt[0]") or ""), str(await V("v.prompt")))
        check("the path never showed green inside the stop distance", not [x for x in tones if x[0] == "ok" and x[1] is not None and x[1] < 0.3])
        await stick(0, 0); await until(33.5, 34.5)
        # ---- finish
        n = len(sent); await J("() => rr.actions.finish()"); await asyncio.sleep(5.0); check("Finish: stops, sits down, gives control back", any('"sit"' in s for s in sent[n:]) and await V("!v.control.you && v.robot[0].includes('LYING')"), await V("v.robot[0]"))
        # ---- pressing again and again does not run through the steps
        await J("() => rr.actions.take()"); await asyncio.sleep(1.0); await J("() => rr.actions.command('teleop_off')"); await asyncio.sleep(1.2); await J("() => rr.actions.take()"); await asyncio.sleep(1.5); n = len(sent)
        for _ in range(14): await J("() => { fakeXR.buttons.right[4] = !fakeXR.buttons.right[4]; }"); await asyncio.sleep(0.09)
        await J("() => { fakeXR.buttons.right[4] = false; }"); check("hammering A for 1.3 s does not stand the robot up or start driving", not [s for s in sent[n:] if '"stand"' in s or '"op":"enable"' in s], str([s[:44] for s in cmds(n)]))
        await J("() => rr.actions.stop()"); ms = await J("() => { const d = liveopsDeck, t = performance.now(); for (let i = 0; i < 200; i++) { d.buildPath(rr.view().guide); } return (performance.now() - t) / 200; }"); check("cost of the lines per frame", ms < 1.0, "%.2f ms here" % ms)
        check("no script errors", not err, "; ".join(err)[:160]); await pg.close()
        # ---- a robot side without camera models (an older bridge): everything else still works, and nothing is drawn that cannot be trusted
        start("bridge_b", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8753" % (ROOT, out / "bridge_b.yaml")); await asyncio.sleep(4); start("station_b", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8753 --token-file %s --port 8754" % (ROOT, token)); await asyncio.sleep(3)
        p2 = await br.new_page(viewport={"width": 700, "height": 460}); e2 = []; p2.on("pageerror", lambda e: e2.append(str(e))); await p2.goto("http://127.0.0.1:8754/real.html?simxr=1&welcome=0"); await asyncio.sleep(8)
        r = await p2.evaluate("() => { const d = window.realPreview.deck, v = window.realPreview.api.view(); return [v.live, d.runs.length, !!d.pano, window.realPreview.api.models]; }"); check("without camera models: live, no lines, no errors", r[0] and r[1] == 0 and r[2] and not r[3] and not e2, "%s %s" % (r, e2[:1])); await br.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if checks and all(checks) else 1)
