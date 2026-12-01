#!/usr/bin/env python3
"""The outsiders' screen with the simulator, on the STAGING stack (http://127.0.0.1:8700 only).   mirror_staging.py <out dir>"""
import asyncio, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); out = Path(sys.argv[1]).resolve(); out.mkdir(parents=True, exist_ok=True); base = "http://127.0.0.1:8700/"; checks = []
def check(n, ok, d=""): checks.append(bool(ok)); print("%-4s %-84s %s" % ("ok" if ok else "FAIL", n, d), flush=True)
def differ(a, b):
    from PIL import Image, ImageChops
    import numpy as np
    d = np.asarray(ImageChops.difference(Image.open(a).convert("RGB"), Image.open(b).convert("RGB"))).max(2); return float((d > 48).mean())
async def main():
    import aiohttp
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"]); err = []
        async def page(u, w=960, h=540): p = await b.new_page(viewport={"width": w, "height": h}); p.on("pageerror", lambda e: err.append(str(e))); await p.goto(base + u); return p
        tv = await page("mirror.html", 1280, 720); hs = await page("?simxr=vr&welcome=0&share=1&fov=100"); await asyncio.sleep(9); tw = await page("?view=1&mirror=1&fov=100"); await asyncio.sleep(7); P, V = hs.evaluate, tw.evaluate
        check("the screen shows the simulator by itself", await tv.evaluate("() => document.getElementById('wait').hidden") and "simulated" in await tv.inner_text("#what"), await tv.inner_text("#what"))
        async def same(name, limit=0.06):
            await asyncio.sleep(2.5); best = 1.0
            for _ in range(8):
                await asyncio.gather(hs.screenshot(path=str(out / (name + "_headset.png"))), tw.screenshot(path=str(out / (name + "_screen.png")))); best = min(best, differ(out / (name + "_headset.png"), out / (name + "_screen.png")))
                if best < 0.02: break
                await asyncio.sleep(0.4)
            check("same picture: " + name, best < limit, "%.2f %% differs" % (100 * best))
        await same("straight"); await P("() => liveopsTurn(0, -25)"); await same("panels"); await P("() => liveopsTurn(40, -20)"); await same("right"); await P("() => liveopsTurn(0, -20)")
        await P("() => { liveopsDeck.menu = true; }"); await same("menu"); await P("() => { liveopsDeck.menu = false; liveopsDeck.cycleSource('thermal'); }"); await same("thermal"); await P("() => { liveopsDeck.missionTab = 'log'; liveopsDeck.slots.map.open = false; liveopsDeck.slots.context.scale = 1.4; liveopsDeck.layout(); }"); await same("mission_log_map_closed_asset_larger"); await P("() => { liveopsDeck.resetLayout(); }"); 
        st = lambda: P("async () => { const n = await import('./js/net.js'); const s = n.store.state; return [s.mode, !!s.paused, (s.assets || []).filter(a => a.sel).map(a => a.id).join(), n.store.assistant.log.length]; }")
        await asyncio.sleep(2); s0 = await st()
        async with aiohttp.ClientSession() as ses:
            async with ses.ws_connect(base + "ws?view=1&mirror=1", max_msg_size=0) as w:
                for m in ({"cmd": "mission", "s": "pause"}, {"cmd": "mode", "s": "manual"}, {"cmd": "select", "s": "x"}, {"cmd": "drive", "a": 1, "b": 0}, {"t": "ask", "text": "stop the robot", "src": "text"}, {"t": "head", "a": 90, "b": 0}, {"t": "guide", "on": False}): await w.send_str(json.dumps(m))
                await w.send_bytes(b"\x03" + b"\0" * 64); await asyncio.sleep(3)
            async with ses.get(base + "api/status") as r: pass
        s1 = await st(); check("through the screen's door nothing reaches the robot or the assistant", s0[:3] == s1[:3] and s0[3] == s1[3], "%s -> %s" % (s0, s1))
        await V("async () => { const n = await import('./js/net.js'); n.send('mission', { s: 'pause' }); n.tell({ t: 'ask', text: 'pause', src: 'text' }); n.act('stop'); }"); await tw.keyboard.press("Space"); await asyncio.sleep(2); s2 = await st(); check("nor from the screen's own page", s1[:3] == s2[:3] and s1[3] == s2[3], str(s2))
        # changing to the physical robot and back, as from the headset's menu: the screen follows
        await hs.close(); hs = await page("real.html?simxr=1&welcome=0&share=1"); t = time.time()
        while time.time() - t < 20 and "physical" not in await tv.inner_text("#what"): await asyncio.sleep(0.2)
        await asyncio.sleep(3); check("the operator changes to the physical robot: the screen follows", "physical" in await tv.inner_text("#what"), "after %.1f s" % (time.time() - t)); await hs.close(); hs = await page("?simxr=vr&welcome=0&share=1"); t = time.time()
        while time.time() - t < 20 and "simulated" not in await tv.inner_text("#what"): await asyncio.sleep(0.2)
        await asyncio.sleep(7); check("and back to the simulator", "simulated" in await tv.inner_text("#what") and await tv.evaluate("() => document.getElementById('wait').hidden")); await hs.evaluate("() => liveopsTurn(0, -16)"); await asyncio.sleep(3); await tv.screenshot(path=str(out / "tv_sim.png")); check("no script errors", not err, "; ".join(err)[:140]); await b.close()
asyncio.run(main()); print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
