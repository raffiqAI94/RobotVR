"""Exercise the ordinary loopback simulator, capture its encoded output and reopen operator reports."""
import argparse
import base64
import hashlib
import asyncio
import json
import math
import struct
import subprocess
import time
from pathlib import Path

import aiohttp
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8700"
ROOT = Path(__file__).resolve().parents[2]


class Receiver:
    def __init__(self, ws):
        self.ws = ws
        self.site = {}
        self.state = {}
        self.snaps = []
        self.report = None
        self.units = []
        self.recording = False
        self.frames = []
        self.last = 0

    async def receive(self):
        async for msg in self.ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                d = json.loads(msg.data)
                kind = d.get("t")
                if kind == "site":
                    self.site = d
                elif kind == "state":
                    self.state = d
                elif kind == "report_ready":
                    self.report = d
                elif kind == "snapshot":
                    self.snaps.append(d)
            elif msg.type == aiohttp.WSMsgType.BINARY:
                kind, flags, _, n, stamp = struct.unpack_from("<BBHId", msg.data)
                self.last = n
                if self.recording and (self.units or flags & 1):
                    self.units.append(msg.data[48 if kind == 3 else 40:])
                    self.frames.append((n, stamp))
                await self.ws.send_json({"t": "ack", "n": n, "v": 1})

    async def cmd(self, cmd, **kwargs):
        await self.ws.send_json(dict(cmd=cmd, **kwargs))

    async def until(self, predicate, seconds=20):
        until = time.monotonic() + seconds
        while not predicate():
            if time.monotonic() > until:
                raise TimeoutError("awaited simulator response")
            await asyncio.sleep(.08)

    async def record(self, path, seconds=3, drive=False):
        self.units.clear()
        self.frames.clear()
        self.recording = True
        try:
            await self.until(lambda: bool(self.frames), 12)
            started = time.monotonic()
            while time.monotonic()-started < seconds:
                if drive:
                    await self.cmd("drive", a=.55 if time.monotonic()-started < seconds*.76 else -.35, b=.25)
                await asyncio.sleep(.09)
        finally:
            self.recording = False
            if drive:
                await self.cmd("drive", a=0, b=0)
        frame_count = len(self.frames)
        fps = 1000*(frame_count-1)/max(1,self.frames[-1][1]-self.frames[0][1])
        args = ["ffmpeg","-loglevel","error","-y","-r",f"{fps:.3f}","-f","h264","-i","pipe:0","-c:v","copy","-movflags","+faststart",str(path)]
        await asyncio.to_thread(subprocess.run,args,input=b"".join(self.units),check=True)
        missed = sum(max(0,b[0]-a[0]-1) for a,b in zip(self.frames,self.frames[1:]))
        times = sorted(b[1]-a[1] for a,b in zip(self.frames,self.frames[1:]))
        return {"encodedFrames":frame_count,"effectiveFps":round(fps,2),"sequenceGaps":missed,
                "deliveryIntervalP95ms":round(times[math.ceil(.95*len(times))-1],2),"deliveryIntervalP99ms":round(times[math.ceil(.99*len(times))-1],2)}


async def read_http(session, path):
    async with session.get(BASE+path) as res:
        res.raise_for_status()
        return await res.read()


async def check(session, receiver, page, sector, folder):
    r = receiver
    folder.mkdir(parents=True,exist_ok=True)
    chooser=page.get_by_role("combobox",name="Simulator Mode sector")
    if sector.startswith("gitex-"):
        await chooser.wait_for(timeout=20000)
        if await chooser.input_value() == sector: await r.cmd("site",s=sector)
        else: await chooser.select_option(sector)
    else:
        await r.cmd("site",s=sector)
    await r.until(lambda: r.site.get("id") == sector and r.state.get("site") == sector,45)
    asset = r.site["checkpoints"][0]["id"]
    await r.cmd("mission",s="restart")
    await asyncio.sleep(.8)
    def pose():
        return {k:r.state.get(k) for k in ("x","z","hdg","pan","tilt","fov","workMs","rfps","elapsed","simTime","simRun")}
    meta={"site":sector,"asset":asset,"route":"Dock, parked motion, manual turn/drive/reverse, select, go to asset, inspect, two photographs, reviewed report.","start":pose()}
    if sector in ("gitex-03","gitex-12"):
        await r.cmd("playback",a=24)
        await r.until(lambda:r.state.get("playback")==24)
        await asyncio.sleep(.7)
        meta["stationaryPlayback"]="Labelled 24x exhibition playback"
    elif sector=="gitex-05":
        await r.until(lambda:r.state.get("simTime",0)>5)
    meta["stationaryStart"]=pose()
    meta["stationary"]=await r.record(folder/"stationary-stream.mp4")
    if sector in ("gitex-03","gitex-12"):
        await r.cmd("playback",a=1)
    meta["drive"]=await r.record(folder/"drive-stream.mp4",drive=True)
    meta["afterDrive"]=pose()
    await r.cmd("select",s=asset)
    await r.until(lambda:(r.state.get("card") or {}).get("id")==asset)
    await r.cmd("goto")
    checkpoint = r.site["checkpoints"][0]
    def remaining():
        return math.hypot(r.state["x"]-checkpoint["x"],r.state["z"]-checkpoint["z"])
    try:
        await r.until(lambda:remaining()<1.2 and abs(r.state.get("spd",0))<.3,38)
    except TimeoutError:
        meta["approach"]="Timed out approaching the authored parking stop"
    meta["distanceToParkingMetres"]=round(remaining(),3)
    meta["viewingRangeMetres"]=(r.state.get("card") or {}).get("dist")
    await asyncio.sleep(2)
    await r.cmd("inspect")
    meta["inspectionWindowStart"]=pose()
    meta["parkedInspection"]=await r.record(folder/"inspection-stream.mp4",seconds=2.8)
    for label in ("early","late"):
        await asyncio.sleep(1.6)
        before=len(r.snaps)
        if sector.startswith("gitex-"):
            await page.locator("#simNote").fill(f"{asset} · timed observation {label}")
            await page.locator("#simCapture").click()
        else:
            await r.cmd("snapshot")
        await r.until(lambda:len(r.snaps)>before)
        shot=r.snaps[-1]
        (folder/(label+".jpg")).write_bytes(await read_http(session,shot["url"]))
        meta[label]={k:v for k,v in shot.items() if k not in ("vision","url")}
    if sector == "gitex-11":
        await r.cmd("select",s="C-02")
        await r.until(lambda:(r.state.get("card") or {}).get("id")=="C-02")
        await asyncio.sleep(1.5)
        await page.locator("#simNote").fill("C-02 · coupling underside and floor follow-up")
        before=len(r.snaps)
        await page.locator("#simCapture").click()
        await r.until(lambda:len(r.snaps)>before)
        shot=r.snaps[-1]
        (folder/"coupling.jpg").write_bytes(await read_http(session,shot["url"]))
        meta["coupling"]=shot["sim"]
    await page.screenshot(path=str(folder/"operator.png"))
    report_path="/report/current"
    if sector.startswith("gitex-"):
        r.report=None
        await page.locator("#simReview").click()
        await r.until(lambda:r.report is not None)
        report_path=r.report["url"]
        meta["reportId"]=r.report["id"]
    html=await read_http(session,report_path)
    (folder/"report.html").write_bytes(html)
    meta["reopenedEvidenceInReport"]=bool(b"data:image/jpeg;base64," in html and meta["late"]["id"].encode() in html)
    if sector.startswith("gitex-"):
        meta["fullFrameBytesReopened"] = all(base64.b64encode((folder/(label+".jpg")).read_bytes()) in html for label in ("early","late"))
        meta["detailCropInReport"] = b"Inspect captured detail" in html
        if not (meta["fullFrameBytesReopened"] and meta["detailCropInReport"]):
            raise ValueError("Archived report does not contain the original image bytes and detail crop")
    meta["end"]=pose()
    raw=json.loads(await read_http(session,"/api/status"))
    meta["reportSHA256"]=hashlib.sha256(html).hexdigest()
    meta["stream"]={k:raw.get(k) for k in ("encoder","video","stats")}
    if sector.startswith("gitex-"):
        await page.goto(BASE+"/?simxr=vr&view=1")
        await page.wait_for_selector("body.sim.headset",timeout=10000)
        await asyncio.sleep(1.8)
        await page.screenshot(path=str(folder/"headset-browser-preview.png"))
        await page.goto(BASE)
    (folder/"receiver.json").write_text(json.dumps(meta,indent=2))
    (folder/"failure.txt").unlink(missing_ok=True)
    print(sector,meta["stationary"],meta["end"],flush=True)


async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("sites",nargs="+")
    args=parser.parse_args()
    async with aiohttp.ClientSession() as s, async_playwright() as p:
        browser=await p.chromium.launch(channel="chrome",headless=True,args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--autoplay-policy=no-user-gesture-required"])
        page=await browser.new_page(viewport={"width":1600,"height":1000})
        await page.goto(BASE)
        async with s.ws_connect(BASE+"/ws",max_msg_size=0) as ws:
            r=Receiver(ws)
            task=asyncio.create_task(r.receive())
            for site in args.sites:
                try:
                    await check(s,r,page,site,args.out/site)
                except Exception as e:
                    print(site,repr(e),flush=True)
                    (args.out/site/"failure.txt").write_text(repr(e))
            await ws.close()
            await task
        await browser.close()


if __name__=="__main__":
    asyncio.run(main())
