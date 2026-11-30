#!/usr/bin/env python3
"""The operator sequence on the SIMULATOR, on both displays (staging stack, loopback 8700):
drive -> point -> select -> inspect -> evidence -> report. Screenshots of the control-room screen and of the headset
preview at each step, the evidence photo, the exported report (HTML + PDF), and a check that the PDF carries that photo.

   workflow.py <out dir>
"""
import asyncio, io, json, math, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import aiohttp
import numpy as np
from PIL import Image

BASE = "http://127.0.0.1:8700"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
notes = {"steps": []}
shots = {"want": None, "done": threading.Event(), "stop": False}


def browser():
    """Both displays, in their own thread: takes a pair of screenshots whenever asked."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        screen = b.new_page(viewport={"width": 1600, "height": 900}); screen.goto(BASE + "/", wait_until="domcontentloaded")
        headset = b.new_page(viewport={"width": 1400, "height": 900}); headset.goto(BASE + "/?simxr=vr&welcome=0", wait_until="domcontentloaded")
        time.sleep(9)
        health = "async () => { const m = await import('/js/net.js'); return { health: m.health(), role: m.store.role, latency: m.store.latency, frame: m.store.frame ? m.store.frame.displayWidth + 'x' + m.store.frame.displayHeight : null, mode: m.store.state && m.store.state.mode }; }"
        shots["ready"] = True
        while not shots["stop"]:
            name = shots["want"]
            if name:
                screen.screenshot(path=str(out / ("%s_screen.png" % name))); headset.screenshot(path=str(out / ("%s_headset.png" % name)))
                shots["info"] = {"screen": screen.evaluate(health), "headset": headset.evaluate(health)}
                shots["want"] = None; shots["done"].set()
            time.sleep(0.1)
        b.close()


async def shot(name):
    shots["done"].clear(); shots["want"] = name
    while not shots["done"].is_set():
        await asyncio.sleep(0.1)
    return shots.get("info")


async def main():
    th = threading.Thread(target=browser, daemon=True); th.start()
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(BASE + "/ws", max_msg_size=0) as ws:
            st, events, snaps, misc = {}, [], [], []

            async def reader():
                async for m in ws:
                    if m.type != aiohttp.WSMsgType.TEXT:
                        continue
                    d = json.loads(m.data); t = d.get("t")
                    if t == "state": st.clear(); st.update(d)
                    elif t == "event": events.append((time.time(), d.get("level"), d.get("text")))
                    elif t == "snapshot": snaps.append(d)
                    elif t in ("report", "report_ready"): misc.append(d)
            task = asyncio.ensure_future(reader())
            send = lambda **k: ws.send_str(json.dumps(k))

            async def drive(sec, a=0.0, b=0.0):
                end = time.time() + sec
                while time.time() < end:
                    await send(cmd="drive", a=a, b=b); await asyncio.sleep(0.066)
            await send(cmd="site", s="adnoc"); await asyncio.sleep(3)
            await send(cmd="autoack", a=0); await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await send(cmd="select", s=""); await send(cmd="pano", s="front")
            while not shots.get("ready"):
                await asyncio.sleep(0.5)
            await asyncio.sleep(3)
            info = await shot("1_start"); p0 = (st["x"], st["z"], st["hdg"])
            notes["steps"].append({"step": "start", "pose": p0, "mode": st["mode"], "displays": info})

            # drive
            await drive(3.0, a=1, b=0.15); await send(cmd="drive", a=0, b=0); await asyncio.sleep(1.5)
            p1 = (st["x"], st["z"], st["hdg"]); info = await shot("2_after_drive")
            notes["steps"].append({"step": "drive 3 s", "moved_m": round(math.hypot(p1[0] - p0[0], p1[1] - p0[1]), 2), "turned_deg": round(abs((p1[2] - p0[2] + 540) % 360 - 180), 1), "displays": info})

            # point -> select: point at assets in view, nearest first, until one opens its card
            picked = None; tried = []
            for a in sorted(st["assets"], key=lambda a: a["d"]):
                if not (abs(a["az"]) < 105 and -45 < a["el"] < 35):
                    continue
                await send(cmd="select", s=""); await send(cmd="pickdir", a=a["az"], b=a["el"]); await asyncio.sleep(0.8)
                card = st.get("card") or {}
                tried.append({"pointed_at": a["id"], "az": round(a["az"], 1), "el": round(a["el"], 1), "d": round(a["d"], 1), "selected": card.get("id") if card.get("open") else None})
                if card.get("open") and card.get("id") == a["id"]:
                    picked = dict(card); break
            info = await shot("3_selected")
            notes["steps"].append({"step": "point -> select", "tried": tried, "card": {k: picked.get(k) for k in ("id", "name", "value", "unit", "state", "d")} if picked else None, "displays": info})

            # inspect
            n = len(events); await send(cmd="inspect"); await asyncio.sleep(7.5)
            card = st.get("card") or {}
            notes["steps"].append({"step": "inspect", "events": [e[2] for e in events[n:]], "card_log": (card.get("log") or [])[:3], "status": st.get("status")})
            # evidence
            n = len(snaps); await send(cmd="snapshot"); await asyncio.sleep(3)
            new = snaps[n:]
            ev = new[-1] if new else {}
            notes["steps"].append({"step": "evidence", "count": len(new), "id": ev.get("id"), "caption": ev.get("caption"), "url": ev.get("url"), "keys": sorted(ev.keys())})
            photo = None
            if ev.get("url"):
                photo = urllib.request.urlopen(BASE + ev["url"], timeout=10).read(); (out / "evidence.jpg").write_bytes(photo)
            info = await shot("4_inspected")
            notes["steps"][-1]["displays"] = info

            # report
            html = urllib.request.urlopen(BASE + "/report/current", timeout=30).read(); (out / "report.html").write_bytes(html)
            pdf = urllib.request.urlopen(BASE + "/report/current.pdf", timeout=120).read(); (out / "report.pdf").write_bytes(pdf)
            text = subprocess.run(["pdftotext", str(out / "report.pdf"), "-"], capture_output=True, text=True).stdout
            (out / "report.txt").write_text(text)
            img_dir = out / "pdf_images"; img_dir.mkdir(exist_ok=True)
            subprocess.run(["pdfimages", "-png", str(out / "report.pdf"), str(img_dir / "img")], capture_output=True)
            best = None
            if photo:
                ref = np.asarray(Image.open(io.BytesIO(photo)).convert("L").resize((64, 36)), np.float32); ref = (ref - ref.mean()) / (ref.std() + 1e-6)
                for f in sorted(img_dir.glob("*.png")):
                    im = Image.open(f)
                    if im.width < 200:
                        continue
                    cur = np.asarray(im.convert("L").resize((64, 36)), np.float32); cur = (cur - cur.mean()) / (cur.std() + 1e-6)
                    score = float((ref * cur).mean())
                    if best is None or score > best[1]:
                        best = (f.name, round(score, 3), "%dx%d" % im.size)
            low = text.lower()
            notes["steps"].append({"step": "report", "html_bytes": len(html), "pdf_bytes": len(pdf), "pdf_pages": text.count("\f"),
                                   "names_evidence_id": bool(ev.get("id")) and ev["id"] in text, "names_selected_asset": bool(picked) and (picked.get("id", "~") in text or picked.get("name", "~") in text),
                                   "names_site": "UAE Oil Refinery" in text, "marks_simulated": any(w in low for w in ("simulat", "digital twin", "training")),
                                   "pdf_image_matching_evidence": best})
            await send(cmd="select", s=""); await send(cmd="drive", a=0, b=0)
            task.cancel()
    shots["stop"] = True; th.join(timeout=10)
    (out / "workflow.json").write_text(json.dumps(notes, indent=1, default=str))
    print(json.dumps(notes, indent=1, default=str))

asyncio.run(main())
