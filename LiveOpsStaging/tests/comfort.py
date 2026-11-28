#!/usr/bin/env python3
"""Measures how the robot body moves, as the operator in the headset feels it.
   comfort.py manual <out.json>      scripted stick inputs from the dock (forward, release, turns, turn while driving)
   comfort.py auto <out.json> [s]    the autonomous patrol for s seconds (default 75)
   comfort.py report <file.json>     prints the numbers for a recording
Heading and position come from the robot state (10 a second); a build that reports per-frame peaks (peakYaw,
peakYawAccel, peakAccel) adds those."""
import asyncio, json, math, sys, time, aiohttp

URL = "http://127.0.0.1:8700/ws"

async def record(kind, seconds, script):
    rows, marks = [], []
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(URL, max_msg_size=0) as ws:
            async def reader():
                async for m in ws:
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "state":
                            d.pop("assets", None); d.pop("card", None); d.pop("cps", None); d.pop("sensors", None)
                            d["_rx"] = time.time(); rows.append(d)
            task = asyncio.ensure_future(reader())
            send = lambda **k: ws.send_str(json.dumps(k))
            async def hold(sec, fwd=0.0, turn=0.0, label=None):
                if label: marks.append((time.time(), label))
                end = time.time() + sec
                while time.time() < end:
                    if fwd or turn: await send(cmd="drive", a=fwd, b=turn)
                    await asyncio.sleep(0.066)
                if fwd or turn: await send(cmd="drive", a=0, b=0)
            await script(send, hold)
            await asyncio.sleep(seconds)
            task.cancel()
    return {"kind": kind, "rows": rows, "marks": marks}

async def manual_script(send, hold):
    await send(cmd="mode", s="manual"); await send(cmd="mission", s="restart"); await asyncio.sleep(3)
    await hold(3.0, fwd=1, label="forward full 3 s")
    await hold(3.0, label="released")
    await hold(3.0, turn=1, label="turn right full 3 s")
    await hold(2.5, label="released")
    await hold(1.2, turn=-1, label="turn left full 1.2 s")
    await hold(2.5, label="released")
    await hold(3.0, fwd=1, turn=0.6, label="forward + right 3 s")
    await hold(1.0, label="released")

async def auto_script(send, hold):
    await send(cmd="mode", s="auto"); await send(cmd="mission", s="restart")

def analyse(rec):
    rows = rec["rows"]
    t = [r["ts"] / 1000 for r in rows]
    out = []
    rates, accels, along = [], [], []
    for i in range(1, len(rows)):
        dt = t[i] - t[i - 1]
        if dt <= 0.02 or dt > 0.3: continue
        dh = (rows[i]["hdg"] - rows[i - 1]["hdg"] + 540) % 360 - 180
        dx, dz = rows[i]["x"] - rows[i - 1]["x"], rows[i]["z"] - rows[i - 1]["z"]
        if math.hypot(dx, dz) > 1.0: continue   # teleport
        h = math.radians(rows[i]["hdg"])
        rates.append((t[i], dh / dt)); along.append((t[i], (dx * math.sin(h) + dz * math.cos(h)) / dt))
    for i in range(1, len(rates)):
        dt = rates[i][0] - rates[i - 1][0]
        if 0.02 < dt < 0.3: accels.append((rates[i][0], (rates[i][1] - rates[i - 1][1]) / dt))
    lin = []
    for i in range(1, len(along)):
        dt = along[i][0] - along[i - 1][0]
        if 0.02 < dt < 0.3: lin.append((along[i][0], (along[i][1] - along[i - 1][1]) / dt))
    big = lambda xs: max((abs(v) for _, v in xs), default=0)
    out.append("states %d over %.0f s" % (len(rows), t[-1] - t[0] if t else 0))
    out.append("yaw rate (10 Hz)        max %.1f °/s" % big(rates))
    out.append("yaw accel (10 Hz)       max %.0f °/s²  · samples above 150 °/s²: %d, above 300: %d" % (big(accels), sum(1 for _, v in accels if abs(v) > 150), sum(1 for _, v in accels if abs(v) > 300)))
    out.append("speed along nose (10 Hz) max %.2f m/s · accel max %.2f m/s² · decel max %.2f m/s²" % (big(along), max((v for _, v in lin), default=0), -min((v for _, v in lin), default=0)))
    if rows and "peakYaw" in rows[0]:
        out.append("per-frame peaks          yaw %.1f °/s · yaw accel %.0f °/s² · linear accel %.2f m/s²" % (
            max(r.get("peakYaw", 0) for r in rows), max(r.get("peakYawAccel", 0) for r in rows), max(r.get("peakAccel", 0) for r in rows)))
    # what happens after each release: overshoot of the heading, distance and time to rest
    marks = rec["marks"]
    for j, (mt, label) in enumerate(marks):
        if label != "released": continue
        seg = [r for r in rows if mt <= r["_rx"] <= mt + 2.5]
        if len(seg) < 3: continue
        h0 = seg[0]["hdg"]; total = 0; rest_t = None
        for k in range(1, len(seg)):
            total += (seg[k]["hdg"] - seg[k - 1]["hdg"] + 540) % 360 - 180
        moved = math.hypot(seg[-1]["x"] - seg[0]["x"], seg[-1]["z"] - seg[0]["z"])
        for k in range(1, len(seg)):
            if abs((seg[k]["hdg"] - seg[k - 1]["hdg"] + 540) % 360 - 180) < .2 and math.hypot(seg[k]["x"] - seg[k - 1]["x"], seg[k]["z"] - seg[k - 1]["z"]) < .01:
                rest_t = seg[k]["_rx"] - mt; break
        out.append("after '%s' released: heading kept turning %.1f°, travelled %.2f m, at rest after %s" % (marks[j - 1][1], total, moved, "%.2f s" % rest_t if rest_t else ">2.5 s"))
    return out

def main():
    mode, path = sys.argv[1], sys.argv[2]
    if mode == "report":
        rec = json.load(open(path))
    else:
        secs = float(sys.argv[3]) if len(sys.argv) > 3 else (75 if mode == "auto" else 2)
        rec = asyncio.run(record(mode, secs, manual_script if mode == "manual" else auto_script))
        json.dump(rec, open(path, "w"))
    print("\n".join(analyse(rec)))

main()
