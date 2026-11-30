#!/usr/bin/env python3
"""What the operator sees when a feed freezes (SIMULATOR, staging stack only: the processes paused are the staging
encoder and the staging robot node, found through Staging/run/*.pid; production is never signalled).

 A  video frozen, telemetry alive   : the staging encoder is paused for 7 s
 B  robot frozen (video + telemetry): the staging robot node is paused for 7 s while an operator holds the stick

   frozenfeed.py <out dir>
"""
import asyncio, json, os, signal, subprocess, sys, threading, time
from pathlib import Path
import aiohttp

DEV = Path("/data/Raffiq/TatweerXR_Remaster"); BASE = "http://127.0.0.1:8700"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
gateway = int((DEV / "Staging/run/gateway.pid").read_text()); robot = int((DEV / "Staging/run/robot.pid").read_text())
kids = subprocess.run(["pgrep", "-P", str(gateway), "ffmpeg"], capture_output=True, text=True).stdout.split()
assert len(kids) == 1, "staging encoder not found"
encoder = int(kids[0])
assert "8700" in open("/proc/%d/cmdline" % gateway).read().replace("\0", " "), "that gateway is not the staging one"
notes = {"cases": []}
ask = {"want": None, "done": threading.Event(), "stop": False}


def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        screen = b.new_page(viewport={"width": 1600, "height": 900}); screen.goto(BASE + "/", wait_until="domcontentloaded")
        headset = b.new_page(viewport={"width": 1400, "height": 900}); headset.goto(BASE + "/?simxr=vr&welcome=0", wait_until="domcontentloaded")
        time.sleep(9)
        js = ("async () => { const m = await import('/js/net.js'); const now = performance.now(); return { health: m.health(), text: m.HEALTH_TEXT[m.health()] || '',"
              " frame_age_ms: Math.round(now - m.store.frameAt), delay_shown_ms: m.store.latency == null ? null : Math.round(m.store.latency),"
              " state_age_ms: m.store.state ? Math.round(Date.now() - m.store.state.ts) : null, speed_shown: m.store.state ? m.store.state.spd : null }; }")
        ask["ready"] = True
        while not ask["stop"]:
            name = ask["want"]
            if name:
                screen.screenshot(path=str(out / ("%s_screen.png" % name))); headset.screenshot(path=str(out / ("%s_headset.png" % name)))
                ask["info"] = {"screen": screen.evaluate(js), "headset": headset.evaluate(js)}
                ask["want"] = None; ask["done"].set()
            time.sleep(0.05)
        b.close()


async def look(name):
    ask["done"].clear(); ask["want"] = name
    while not ask["done"].is_set():
        await asyncio.sleep(0.05)
    return ask["info"]


async def main():
    th = threading.Thread(target=browser, daemon=True); th.start()
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(BASE + "/ws", max_msg_size=0) as ws:
            st, log = {}, []

            async def reader():
                async for m in ws:
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "state": st.clear(); st.update(d); log.append((time.time(), d["x"], d["z"], d["spd"], d.get("hold")))
            task = asyncio.ensure_future(reader()); send = lambda **k: ws.send_str(json.dumps(k))

            async def drive(sec, a=0.0, b=0.0):
                end = time.time() + sec
                while time.time() < end:
                    await send(cmd="drive", a=a, b=b); await asyncio.sleep(0.066)
            await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await send(cmd="select", s="")
            while not ask.get("ready"):
                await asyncio.sleep(0.5)
            await asyncio.sleep(3)
            before = await look("A0_before")

            # ---- A: the encoder stops delivering pictures; the robot and its telemetry carry on
            os.kill(encoder, signal.SIGSTOP); t0 = time.time()
            try:
                await drive(1.2, a=0.5); at1 = await look("A1_frozen_1s")
                await drive(3.0, a=0.5); at4 = await look("A2_frozen_4s")
                moved_blind = st["spd"]
                await drive(2.0, a=0.5)
            finally:
                os.kill(encoder, signal.SIGCONT)
            frozen_for = time.time() - t0
            await send(cmd="drive", a=0, b=0); await asyncio.sleep(4); after = await look("A3_recovered")
            pts = [p for p in log if p[0] >= t0 and p[0] <= t0 + frozen_for]
            import math
            blind = math.hypot(pts[-1][1] - pts[0][1], pts[-1][2] - pts[0][2]) if len(pts) > 1 else 0
            notes["cases"].append({"case": "A video frozen %.1f s, operator keeps the stick at half" % frozen_for, "before": before, "after_1s": at1, "after_4s": at4, "recovered": after,
                                   "robot_speed_while_blind": moved_blind, "robot_travelled_while_video_frozen_m": round(blind, 2), "hold_during": sorted(set(p[4] for p in pts))})

            # ---- B: the whole robot node freezes with the stick held
            await asyncio.sleep(2); await drive(1.5, a=0.5)
            os.kill(robot, signal.SIGSTOP); t0 = time.time()
            try:
                await drive(4.0, a=0.5); frozen = await look("B1_robot_frozen_4s")
                await drive(3.0, a=0.5)
            finally:
                os.kill(robot, signal.SIGCONT)
            t1 = time.time(); await drive(2.0, a=0.5); await send(cmd="drive", a=0, b=0); await asyncio.sleep(3); back = await look("B2_recovered")
            pts = [p for p in log if p[0] >= t1]
            notes["cases"].append({"case": "B robot node frozen %.1f s with the stick held" % (t1 - t0), "frozen_4s": frozen, "recovered": back,
                                   "first_speed_after_unfreeze": pts[0][3] if pts else None, "hold_after": sorted(set(p[4] for p in pts))})
            task.cancel()
    ask["stop"] = True; th.join(timeout=10)
    (out / "frozenfeed.json").write_text(json.dumps(notes, indent=1)); print(json.dumps(notes, indent=1))

try:
    asyncio.run(main())
finally:
    for pid in (encoder, robot):
        try: os.kill(pid, signal.SIGCONT)
        except ProcessLookupError: pass
