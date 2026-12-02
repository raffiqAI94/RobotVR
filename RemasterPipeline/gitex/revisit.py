"""Replay SIM-only resets, run boundaries, duplicate viewers and archived reports on staging."""
import argparse
import asyncio
import base64
import hashlib
import json
import re
import time
from pathlib import Path

import aiohttp
from rehearse import BASE, Receiver, read_http


def photograph_hashes(html):
    # A report also embeds a generated map layer in SVG. Only the evidence images
    # use HTML img tags with JPEG sources.
    pattern = rb'<img\b[^>]*?\bsrc="data:image/jpeg;base64,([A-Za-z0-9+/=]+)"'
    return [hashlib.sha256(base64.b64decode(photo)).hexdigest()
            for photo in re.findall(pattern, html)]


async def state_checks(s, r, folder):
    evidence = []
    for sector in [f"gitex-{n:02d}" for n in (3,11,1,2,4,5,6,7,8,9,10,12)]+["civildefence","police","adnoc"]:
        old=r.state.get("simRun")
        r.site={}
        started=time.monotonic()
        await r.cmd("site",s=sector)
        await r.until(lambda:r.site.get("id")==sector and r.state.get("site")==sector,30)
        result={"sector":sector,"loadSeconds":round(time.monotonic()-started,3),"checkpoints":len(r.site["checkpoints"])}
        if sector.startswith("gitex"):
            await r.cmd("fixture",s="normal")
            run=r.state.get("simRun")
            await r.until(lambda:r.state.get("simRun") not in ("",run,old))
            run=r.state["simRun"]
            await r.cmd("mission",s="pause")
            await r.until(lambda:r.state.get("paused"))
            at=r.state["simTime"]
            await asyncio.sleep(.45)
            result["pausedDelta"]=round(r.state["simTime"]-at,4)
            await r.cmd("mission",s="resume")
            await r.until(lambda:r.state.get("simTime",0)>at+.12)
            # A second connected viewer receives clocks and images without owning the simulator.
            before=r.state["simTime"];real=time.monotonic()
            async with s.ws_connect(BASE+"/ws?view=1") as viewer:
                await asyncio.sleep(.85)
            result["simSecondsPerRealSecondWithSecondViewer"]=round((r.state["simTime"]-before)/(time.monotonic()-real),2)
            await r.cmd("fixture",s="changed")
            await r.until(lambda:r.state.get("simRun")!=run)
            result["resetTime"]=round(r.state["simTime"],3)
            result["ptzSelectionAfterReset"]=r.state.get("ptzOn","")
            record=json.loads((folder/sector/"receiver.json").read_text())
            report=await read_http(s,"/report/"+record["reportId"])
            result["archivedReportRecovered"]=all(
                record[tag]["sim"]["run"].encode() in report and record[tag]["id"].encode() in report for tag in ("early","late"))
            # Export time can change when HTML is rendered again. Compare the archived
            # photographs and detail crops independently of that timestamp.
            original=(folder/sector/"report.html").read_bytes()
            saved_images=photograph_hashes(original)
            reopened_images=photograph_hashes(report)
            result["embeddedJpegCount"]=len(reopened_images)
            result["archivedImageBytesMatch"]=len(saved_images)>=4 and saved_images==reopened_images
            result["archivedReportRecovered"] &= result["archivedImageBytesMatch"]
            result["archivedReportSHA256"]=hashlib.sha256(report).hexdigest()
        evidence.append(result)
        print(sector,result,flush=True)
    return evidence


async def drive_switch(r):
    await r.cmd("site",s="gitex-01")
    await r.until(lambda:r.state.get("site")=="gitex-01")
    # A deflected physical stick continues producing packets through an ordinary sector switch.
    async def deflected():
        while True:
            await r.cmd("drive",a=.8,b=.2)
            await asyncio.sleep(.07)
    sender=asyncio.create_task(deflected())
    try:
        await asyncio.sleep(.4)
        await r.cmd("site",s="gitex-03")
        await r.until(lambda:r.site.get("id")=="gitex-03" and r.state.get("site")=="gitex-03")
        x,z=r.state["x"],r.state["z"]
        await asyncio.sleep(.75)
        drift=((r.state["x"]-x)**2+(r.state["z"]-z)**2)**.5
    finally:
        sender.cancel()
        try: await sender
        except asyncio.CancelledError: pass
        await r.cmd("drive",a=0,b=0)
    return round(drift,5)


async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receivers",type=Path)
    args=parser.parse_args()
    async with aiohttp.ClientSession() as s, s.ws_connect(BASE+"/ws",max_msg_size=0) as ws:
        r=Receiver(ws); consumer=asyncio.create_task(r.receive())
        rows=await state_checks(s,r,args.receivers)
        drift=await drive_switch(r)
        (args.receivers.parent/"revisit.json").write_text(json.dumps({"sites":rows,"deflectedSwitchDriftMetres":drift},indent=2))
        await ws.close()
        await consumer
        if drift>.03 or any(row.get("pausedDelta",0)>.02 or not row.get("archivedReportRecovered",True) or row.get("resetTime",0)>.6 for row in rows):
            raise SystemExit("Rehearsal found a state or evidence regression")


if __name__=="__main__":
    asyncio.run(main())
