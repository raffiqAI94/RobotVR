#!/usr/bin/env python3
"""Exercise the moving-cart fixture in an isolated GITEX simulator gateway."""
import argparse
import asyncio
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

SECTORS = ("front", "rear", "left", "right")
def compact(state):
    return {key: state.get(key) for key in ("site", "simRun", "simTime", "hdg", "aimAz", "x", "z", "spd", "proximityHold",
                                             "proximityValid", "proximitySector", "clearances")}

async def run(ws, results):
    async def command(name, **fields): await ws.send_json({"cmd": name, **fields})
    async def safety(action): await command("simSafety", s=action)
    async def state(predicate, timeout=12):
        async def read():
            async for packet in ws:
                if packet.type != aiohttp.WSMsgType.TEXT: continue
                record=json.loads(packet.data)
                if record.get("t")=="state" and record.get("site")=="gitex-01" and predicate(record): return record
            raise EOFError("Simulator disconnected")
        return await asyncio.wait_for(read(), timeout)

    await command("site",s="gitex-01")
    await state(lambda d: len(d.get("clearances",[]))==4, 45)
    await command("mode", s="manual")
    await command("drive", a=0, b=0)
    await safety("off")
    await safety("restore")
    await safety("release")
    await state(lambda d:d["proximityValid"] and not d["proximityHold"])
    try:
        for index,side in enumerate(SECTORS):
            # In all four passes the PTZ points away from the side that will be occupied.
            pan = -80 if side in ("front","right") else 80
            await command("aim", a=pan,b=0)
            await state(lambda d: abs(d["aimAz"]-pan)<12, 10)
            await safety(side)
            detected=await state(lambda d: d["proximitySector"]==side and d["proximityHold"] and
                                 0<=d["clearances"][index]<=.5001)
            await safety("release")
            await command("drive",a=.9,b=0)
            held=await state(lambda d: d["simTime"]>detected["simTime"]+.65 and d["proximityHold"])
            drift=math.hypot(held["x"]-detected["x"],held["z"]-detected["z"])
            if drift>.04: raise AssertionError(f"{side} moved {drift:.3f} m during occupancy")
            await command("drive",a=0,b=0)
            cleared=await state(lambda d: d["simTime"]>detected["simTime"]+.7 and d["proximityHold"] and
                                all(v<0 or v>.5 for v in d["clearances"]))
            await safety("release")
            released=await state(lambda d:d["proximityValid"] and not d["proximityHold"])
            results["passes"].append({"sector":side,"occupied":compact(detected),"holdWhileCommanded":compact(held),
                                      "displacementM":drift,"clearStillLatched":compact(cleared),"released":compact(released)})
            await safety("off")
        await safety("lost")
        lost=await state(lambda d:not d["proximityValid"] and d["proximityHold"])
        await safety("release")
        stay=await state(lambda d:d["simTime"]>lost["simTime"]+.3 and d["proximityHold"])
        await safety("restore")
        recovered=await state(lambda d:d["proximityValid"] and d["proximityHold"])
        await safety("release")
        released=await state(lambda d:d["proximityValid"] and not d["proximityHold"])
        results["dataLoss"]={k:compact(v) for k,v in (("loss",lost),("releaseDenied",stay),("restoredLatched",recovered),("released",released))}
        results["result"]="pass"
    finally:
        await command("drive",a=0,b=0)
        await safety("off");await safety("restore");await safety("release")

async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8700);parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.port in (8600,8643) or args.port<1024:parser.error("Use an isolated simulator gateway loopback port.")
    results={"utc":datetime.now(timezone.utc).isoformat(),"mode":"SIM","passes":[],"result":"incomplete"}
    try:
        async with aiohttp.ClientSession() as client:
            async with client.ws_connect(f"http://127.0.0.1:{args.port}/ws",max_msg_size=0) as ws: await run(ws,results)
    except Exception as exc:
        results["error"]=f"{type(exc).__name__}: {exc}";raise
    finally:
        args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(results,indent=2)+"\n")
    print(f"{len(results['passes'])} moving-cart sectors and sensor-loss recovery passed")

if __name__=="__main__":asyncio.run(main())
