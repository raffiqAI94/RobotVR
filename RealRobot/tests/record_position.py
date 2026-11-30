#!/usr/bin/env python3
"""Stationary detection test, one target position at a time (the robot does not move; the bridge is read-only).
The operator places the soft target and measures its distance from the footprint; this records what the robot's
sensors report for 4 s, through the station on this workstation.

   record_position.py <label> <sector> <measured clearance m> [out dir]
   e.g. record_position.py rear-inside rear 0.40
Appends one row to positions.csv and saves the samples as <label>.json. PASS = the sector is reported occupied when the
measured clearance is under the margin (and not when it is over), and the reported clearance is within 0.10 m.
"""
import asyncio, csv, json, sys, time
from pathlib import Path
import aiohttp

label, sector, measured = sys.argv[1], sys.argv[2], float(sys.argv[3])
out = Path(sys.argv[4] if len(sys.argv) > 4 else "/data/Raffiq/TatweerXR_Remaster/Captures/robot-validation/stationary"); out.mkdir(parents=True, exist_ok=True)

async def main():
    rows = []
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8720/ws", max_msg_size=0) as ws:
            end = time.time() + 4.5
            while time.time() < end:
                m = await ws.receive(timeout=3)
                if m.type == aiohttp.WSMsgType.TEXT:
                    d = json.loads(m.data)
                    if d.get("t") == "status": rows.append(d)
    if not rows:
        print("no status from the robot: is go.sh start running?"); return 1
    z = [r["zone"] for r in rows]; margin = z[-1]["margin"]
    occ = sum(1 for q in z if sector in q["occupied"]) / len(z); unk = sum(1 for q in z if sector in q["unknown"]) / len(z)
    clear = sorted(q["sectors"][sector]["clearance"] for q in z if q["sectors"][sector]["clearance"] is not None)
    reported = clear[len(clear) // 2] if clear else None
    sensor = next((q["sectors"][sector]["source"] for q in reversed(z) if q["sectors"][sector]["source"]), None)
    others = sorted({s for q in z for s in q["occupied"] if s != sector})
    expect = measured <= margin
    ok = unk < 0.1 and (occ > 0.8) == expect and (occ > 0.8 or occ < 0.2) and (reported is None or not expect or abs(reported - measured) <= 0.10)
    st = rows[-1]["robot"]
    row = {"time": time.strftime("%H:%M:%S"), "label": label, "sector": sector, "measured_m": measured, "expected": "occupied" if expect else "clear",
           "reported_occupied_pct": round(100 * occ), "reported_unknown_pct": round(100 * unk), "reported_clearance_m": reported, "sensor": sensor,
           "other_sectors_occupied": " ".join(others), "robot_state": st.get("state"), "robot_stopped": st.get("stopped"), "result": "PASS" if ok else "FAIL"}
    (out / (label + ".json")).write_text(json.dumps({"row": row, "samples": rows}, default=str))
    new = not (out / "positions.csv").exists()
    with open(out / "positions.csv", "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row)); new and w.writeheader(); w.writerow(row)
    print(json.dumps(row, indent=1)); return 0

sys.exit(asyncio.run(main()))
