#!/usr/bin/env python3
"""Auto-centring, end to end: the headset code of BOTH cockpits against a pretend headset (fake_xr.js), the real robot's with
the MOCK robot.   run_local_centre_test.py <out dir> [simulator base url]     (default: the simulator page without a stream)"""
import asyncio, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; DEV = ROOT.parent; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); SIM = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8731/index.html"
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_centre_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-84s %s" % ("ok" if ok else "FAIL", name, detail))
F = lambda w: "side %+.1f°, front %+.1f°, down %.1f°, %.2f m, %s" % (w["side"], w["front"], -w["el"], w["far"], w["state"])
centred = lambda w: abs(w["side"]) < 4 and abs(w["front"]) < 4 and -34 < w["el"] < -25 and 0.9 < w["far"] < 1.2 and w["state"] == "locked"


async def suite(b, name, url, real):
    pg = await b.new_page(viewport={"width": 900, "height": 600}); err, sent = [], []; pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("websocket", lambda w: w.on("framesent", lambda d: sent.append(str(d))))
    await pg.add_init_script((ROOT / "tests/fake_xr.js").read_text()); await pg.goto(url, wait_until="domcontentloaded"); await asyncio.sleep(6)
    J = pg.evaluate; W = lambda: J("() => fakeXR.where()"); say = lambda n: "%s: %s" % (name, n)
    async def wear(**k): await J("(k) => Object.assign(fakeXR, k)", k)
    async def glide(wait, **k): await J("(k) => fakeXR.glide(k)", k); await asyncio.sleep(wait)
    await J("() => document.getElementById('enterVR').click()"); await asyncio.sleep(9 if not real else 3)
    await wear(yaw=0); await asyncio.sleep(3); await J("() => { liveopsDeck.welcome = false; }"); w = await W(); check(say("first person: centred without pressing anything"), centred(w), F(w))
    people = [(0.4, 1.75, -0.2, 120), (-0.8, 1.25, 0.5, -75), (1.5, 1.6, 1.0, 180), (0, 1.48, 0, 30), (-0.3, 1.82, 0.9, -140)]
    good, worst = 0, ""
    for x, y, z, yaw in people:                                         # asleep in somebody's hands, then on the next head
        await J("() => fakeXR.sleep(true)"); await wear(x=x, y=y, z=z, yaw=yaw, pitch=0, roll=0); await asyncio.sleep(1.2); await J("() => fakeXR.sleep(false)"); await asyncio.sleep(3.0); w = await W(); good += centred(w); worst = worst if centred(w) else F(w)
    check(say("taken off and put on 5 times, 5 heights, 5 directions: centred every time"), good == 5, "%d of 5 %s" % (good, worst))
    await J("() => { const s = liveopsDeck.slots; s.map.az = 120; s.mission.az = -5; liveopsDeck.layout(); }"); await J("() => fakeXR.sleep(true)"); await asyncio.sleep(1.0); await J("() => fakeXR.sleep(false)"); await asyncio.sleep(3.0); w = await W()
    check(say("panels the last person dragged away are back in their places"), w["slots"]["map"] < -50 and w["slots"]["mission"] < -30, str(w["slots"]))
    await wear(pitch=-80, roll=0, y=1.0); await asyncio.sleep(1.5); w = await W(); off = w["state"] == "off"; await wear(pitch=0, y=1.5, yaw=45, x=0.2, z=0.1); await asyncio.sleep(3.0); w = await W()
    check(say("handed over without going to sleep: noticed, next person centred"), off and centred(w), F(w))
    await wear(tracked=False); await asyncio.sleep(1.3); await wear(tracked=True, yaw=-20); await asyncio.sleep(3.0); w = await W(); check(say("tracking lost and back: centred"), centred(w), F(w))
    await wear(yaw=70); await J("() => fakeXR.reset()"); await asyncio.sleep(2.5); w = await W(); check(say("the headset's own recentre button: centred"), centred(w), F(w))
    await glide(6, y=1.15); w = await W(); check(say("sits down: the console comes down too"), -34 < w["el"] < -25, F(w))
    await glide(7, x=1.6, z=-0.9); w = await W(); check(say("steps more than a metre away: the console comes along"), 0.9 < w["far"] < 1.2 and abs(w["side"]) < 5, F(w))
    h0 = await W(); await glide(5, yaw=70 - 55, pitch=-25); w = await W(); check(say("looks down at a side panel for 4 s: nothing moves"), abs(w["front"] - h0["front"] - 55) < 3 and abs(w["swing"]) < 1, F(w)); await glide(2, yaw=70, pitch=0)
    if real:
        await glide(0.55, yaw=70 + 80); m = await W(); await asyncio.sleep(4.5); w = await W(); check(say("turns away from the picture: view and console come along"), m["state"] == "locked" and centred(w), F(w))
    else:
        await glide(5.5, yaw=70 + 80); w = await W(); check(say("looks to the side of the site: the console follows, the site stays"), abs(w["side"]) < 8 and 76 < abs(w["front"]) < 84, F(w) + ", swing %.0f°" % w["swing"])
        await glide(5.5, yaw=70); w = await W(); check(say("looks ahead again: console back in front"), abs(w["side"]) < 5, F(w))
    await wear(yaw=(await J("() => fakeXR.yaw")) + 25); await J("() => { fakeXR.buttons.left[5] = true; }"); await asyncio.sleep(0.6); await J("() => { fakeXR.buttons.left[5] = false; }"); await asyncio.sleep(0.6); w = await W(); check(say("Recentre (Y) still works"), centred(w), F(w))
    await pg.screenshot(path=str(out / (name + ".png"))); await asyncio.sleep(4)      # taking the picture stalls the frames like a break
    if real:
        V = lambda e: J("() => { const v = window.realApi.view(); return " + e + "; }")
        while not 33.5 <= (time.time() - T0 - 1.0) % 44.0 < 34.5: await asyncio.sleep(0.1)      # the mock's scene stays clear for the next 18 s
        await J("async () => { const m = await import('./js/real.js'); window.realApi = m; m.actions.take(); }"); await asyncio.sleep(1.0); await J("() => realApi.actions.enable()"); await asyncio.sleep(0.8); a = await V("v.armed")
        await wear(stick=[0, -1]); await asyncio.sleep(1.2); mv = await V("v.base[0]"); check(say("stick drives while worn"), a and "moving" in mv, "%s, %s" % (a, mv))
        y0 = (await W())["front"]; await glide(3.5, yaw=(await J("() => fakeXR.yaw")) + 80); y1 = (await W())["front"]; check(say("the view never turns while driving"), abs(abs(y1 - y0) - 80) < 3, "%.0f°" % (y1 - y0))
        still = await V("v.armed && v.base[0]"); check(say("and looking aside while driving keeps driving"), "moving" in str(still), still)
        await wear(yaw=(await J("() => fakeXR.yaw")) + 90); await asyncio.sleep(2.5); check(say("tracking jumps while driving, stick held: robot stops and stays stopped"), await V("!v.armed && v.base[0] === 'stationary'") and (await W())["state"] == "locked", await V("v.drive[0]"))
        await wear(stick=[0, 0]); await asyncio.sleep(0.5); await J("() => realApi.actions.enable()"); await asyncio.sleep(0.6); await wear(stick=[0, -1]); await asyncio.sleep(0.9); check(say("stick let go, enabled again: drives"), "moving" in await V("v.base[0]"))
        await wear(pitch=-80); await asyncio.sleep(1.6); check(say("taken off with the stick pushed: robot stopped and drive disabled"), await V("!v.armed && v.base[0] === 'stationary'"), await V("v.base[0] + ', ' + v.drive[0]"))
        await wear(pitch=0, yaw=10); await asyncio.sleep(3); check(say("next person, stick still pushed: the robot does not move"), centred(await W()) and await V("!v.armed && v.base[0] === 'stationary'"), await V("v.drive[0]")); await wear(stick=[0, 0])
    else:
        n = len(sent); await wear(stick=[0, -1]); await asyncio.sleep(1.5); live = SIM.startswith("http://127.0.0.1:8700"); m1 = [s for s in sent[n:] if '"drive"' in s]
        await wear(pitch=-80); await asyncio.sleep(1.5); m = [s for s in sent[n:] if '"drive"' in s]
        if live: check(say("taken off while driving: the simulator robot is told to stop"), len(m1) > 5 and '"a":1' in m1[-1] and '"a":0,"b":0' in m[-1], "%d drive messages, last %s" % (len(m), m[-1][:40] if m else "none"))
        n2 = len([s for s in sent if '"drive"' in s]); await asyncio.sleep(1.0); check(say("nobody wearing it, stick pushed: nothing is sent"), len([s for s in sent if '"drive"' in s]) == n2); await wear(pitch=0, stick=[0, 0]); await asyncio.sleep(2.5)
    await J("() => fakeXR.end()"); await asyncio.sleep(1.0); check(say("the headset ends the session: the entry is offered, one press goes back in"), await pg.is_visible("#enterVR") and await J("() => document.activeElement.id") == "enterVR")
    await J("() => document.activeElement.click()"); await asyncio.sleep(9 if not real else 3.5)
    for _ in range(50):
        w = await W()
        if w["state"] == "locked": break
        await asyncio.sleep(0.1)
    check(say("back in: centred"), await J("() => fakeXR.on()") and centred(w), F(w))
    check(say("no script errors"), not err, "; ".join(err)[:150]); await pg.close()


async def main():
    from playwright.async_api import async_playwright
    start("web", "cd %s && python3 -m http.server 8731 --bind 127.0.0.1" % (DEV / "LiveOpsStaging/web"))
    global T0; T0 = time.time()
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8799" % (ROOT, out / "bridge_centre_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8799 --token-file %s --port 8730" % (ROOT, token)); await asyncio.sleep(3)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--use-fake-ui-for-media-stream"])
        await suite(b, "simulator", SIM, False); await suite(b, "real robot", "http://127.0.0.1:8730/real.html", True); await b.close()
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
