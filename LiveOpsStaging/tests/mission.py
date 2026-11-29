#!/usr/bin/env python3
"""Runs one full unattended mission on a site (autonomous, incident auto-acknowledged) and reports how it went.
   mission.py <site> [max seconds] [autoack seconds]"""
import asyncio, json, math, os, sys, time, aiohttp
INCIDENT = {"adnoc": "PUMP-P14", "civildefence": "GEN-G02", "police": "VEHICLE-A01"}
site = sys.argv[1]; limit = float(sys.argv[2]) if len(sys.argv) > 2 else 420; ack = float(sys.argv[3]) if len(sys.argv) > 3 else 5
async def main():
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            send = lambda **k: ws.send_str(json.dumps(k))
            state = {}; events = []; report = None
            async def pump(seconds, until=None):
                nonlocal report
                end = time.time() + seconds
                while time.time() < end:
                    try: m = await asyncio.wait_for(ws.receive(), 1)
                    except asyncio.TimeoutError: continue
                    if m.type != aiohttp.WSMsgType.TEXT: continue
                    d = json.loads(m.data)
                    if d.get("t") == "state": state.clear(); state.update(d)
                    elif d.get("t") == "event": events.append((time.time(), d["level"], d["text"]))
                    elif d.get("t") == "report": report = d
                    if until and until(): return True
                return False
            await pump(1.5)
            if state.get("site") != site:
                await send(cmd="site", s=site)
                await pump(40, until=lambda: state.get("site") == site)
                await pump(3)
            events.clear()
            await send(cmd="select", s=""); await send(cmd="mode", s="auto"); await pump(0.5)
            await send(cmd="mission", s="restart"); await send(cmd="autoack", a=ack)
            t0 = time.time(); report = None
            last_move = time.time(); last_pos = None; stuck = []; worst_yaw = 0; worst_acc = 0; lowest_fps = 99; last_phase = None
            series = []; seen = {}; alert_seen = []
            while time.time() - t0 < limit:
                await pump(1.0)
                if not state: continue
                a = next((x for x in state.get("assets", []) if x["id"] == INCIDENT[site]), None)
                if a: series.append((time.time() - t0, a["value"], a["s"], a.get("min"), a.get("max"), (state.get("alert") or {}).get("state") if (state.get("alert") or {}).get("active") else ""))
                for d in state.get("vision") or []:
                    if d["kind"] not in seen or d["conf"] > seen[d["kind"]]["conf"]: seen[d["kind"]] = d
                if state["phase"] == "ALERT" and not alert_seen and any(d["kind"] in ("hotspot", "vapour", "smoke") for d in state.get("vision") or []): alert_seen = state["vision"]
                worst_yaw = max(worst_yaw, state.get("peakYaw", 0)); worst_acc = max(worst_acc, state.get("peakAccel", 0)); lowest_fps = min(lowest_fps, state.get("rfps", 99))
                pos = (state["x"], state["z"])
                if state["phase"] != last_phase or state["cp"] != getattr(main, "cp", None): last_phase = state["phase"]; main.cp = state["cp"]; last_move = time.time()
                if last_pos is None or math.hypot(pos[0] - last_pos[0], pos[1] - last_pos[1]) > 0.3: last_pos = pos; last_move = time.time()
                elif state["phase"] in ("TRANSIT", "RETURN") and time.time() - last_move > 15 and not state.get("hold"):
                    stuck.append((round(time.time() - t0), state["phase"], state["cp"], state.get("nav"))); last_move = time.time()
                if report and state["phase"] == "COMPLETE": break
            took = time.time() - t0
            print("site %s · %s after %.0f s · phase %s · %d/%d checkpoints" % (site, "COMPLETE" if report else "NOT complete", took, state.get("phase"), state.get("done", 0), state.get("total", 0)))
            if report: print("report:", json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in report.items() if k not in ("t", "ts")}))
            print("worst per-frame yaw %.1f °/s · linear accel %.2f m/s² · lowest render rate %.0f fps" % (worst_yaw, worst_acc, lowest_fps))
            print("stuck episodes (no progress for 15 s while driving):", stuck or "none")
            for t, level, text in events: print("  %5.0f %-8s %s" % (t - t0, level, text[:120]))
            out = next((t for t, v, st, lo, hi, al in series if st == 1), None)
            alarm = next((t - t0 for t, level, text in events if level == "alert"), None)
            print("incident asset %s: band %s–%s · left the band at %s s · alert at %s s · %s s out of band before the alert" % (
                INCIDENT[site], series[0][3] if series else "?", series[0][4] if series else "?", "%.0f" % out if out is not None else "never",
                "%.0f" % alarm if alarm is not None else "never", "%.0f" % (alarm - out) if out is not None and alarm is not None else "?"))
            import re as _re, statistics as _st
            num = lambda v: float(_re.match(r"[-0-9.]+", v).group(0))
            inband = [(t, num(v)) for t, v, st, lo, hi, al in series if st == 0 and (out is None or t < out)]
            if len(inband) > 20:
                t0b = inband[0][0]
                slope = (inband[-1][1] - inband[0][1]) / max(1e-6, inband[-1][0] - inband[0][0])
                resid = [v - (inband[0][1] + slope * (t - t0b)) for t, v in inband]
                noise = _st.pstdev(resid)
                windows = [b[1] - a[1] for a in inband for b in inband if 59 <= b[0] - a[0] <= 61]
                band = (series[0][4] or 0) - (series[0][3] or 0)
                print("in band: starts %.1f (%.0f %% of the way to the edge) · rise %.2f per minute · smallest rise in any 60 s window %.2f · noise (std) %.2f · 4x noise %.2f · 4 %% of band %.2f" % (
                    inband[0][1], 100 * (inband[0][1] - series[0][3]) / band if band else 0, slope * 60, min(windows) if windows else float("nan"), noise, 4 * noise, .04 * band))
            print("reading every 5 s: " + " · ".join("%.0f s %s%s" % (t, v, "" if st == 0 else " (out)" if st == 1 else " (ALERT)") for t, v, st, lo, hi, al in series[::5]))
            print("detector kinds seen (best each):")
            for k, d in sorted(seen.items()): print("   %-8s %-20s %-36s conf %.2f box %s value %r" % (k, d["id"], d["label"][:36], d["conf"], [round(x, 2) for x in d["box"]], d["value"]))
            print("detections during the alert:", json.dumps(alert_seen))
            import subprocess as _sp
            lines = _sp.run(["grep", "-a", "assistant (guide)", "/data/Raffiq/TatweerXR_Remaster/Staging/logs/gateway.log"], capture_output=True, text=True).stdout.splitlines()
            begin = time.strftime("%H:%M:%S", time.localtime(t0)); end = time.strftime("%H:%M:%S", time.localtime(time.time()))
            print("assistant lines during the mission (from %s):" % begin)
            for l in lines:
                if begin <= l[:8] <= end and ("band" in l or "alert" in l.lower() or "leave" in l): print("   +%3.0f s  %s" % ((lambda h, m, x: h * 3600 + m * 60 + x - (int(begin[:2]) * 3600 + int(begin[3:5]) * 60 + int(begin[6:8])))(int(l[:2]), int(l[3:5]), int(l[6:8])), l[9:200]))
            os.makedirs("/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/phase4", exist_ok=True)
            json.dump({"series": series, "events": [(t - t0, l, x) for t, l, x in events], "report": report}, open("/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/phase4/mission_%s.json" % site, "w"))
            await send(cmd="autoack", a=0); await send(cmd="mode", s="manual")
asyncio.run(main())
