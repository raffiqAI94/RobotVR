#!/usr/bin/env python3
"""Where does the occasional VR shake come from? Staging only.

A headset preview drives the head through realistic phases (still with tremor, slow look-around, glances down at the
cockpit and back up, the robot driving, still again) while a viewer records every frame the gateway sends: its header
(type, number, capture time, body pose, focus-window centre), its arrival time and its size, plus the video itself.
The video is then decoded and every pair of consecutive frames is compared inside the focus tile and the context tile:
with the robot and the window still, the picture must not move at all.

   vrjitter.py <out dir> [--no-restart]
"""
import asyncio, json, math, struct, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import numpy as np

DEV = Path("/data/Raffiq/TatweerXR_Remaster")
S, CTL = DEV / "LiveOpsStaging/scripts/staging.sh", DEV / "LiveOpsStaging/tests/ctl.py"
URL = "http://127.0.0.1:8700"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
restart = "--no-restart" not in sys.argv
status = lambda: json.load(urllib.request.urlopen(URL + "/api/status", timeout=4))
ctl = lambda *c: subprocess.run([sys.executable, str(CTL)] + [json.dumps(x) for x in c], capture_output=True, timeout=30)

if restart:
    subprocess.run([str(S), "stop"], capture_output=True); subprocess.run([str(S), "start"], capture_output=True)
    ctl({"cmd": "site", "s": "adnoc"}); time.sleep(22)
ctl({"cmd": "autoack", "a": 0}, {"cmd": "mode", "s": "manual"}, {"cmd": "mission", "s": "restart"}, {"cmd": "pano", "s": "front"}); time.sleep(4)

frames, states, info, stop, phase = [], [], {}, [False], ["setup"]
stream = open(out / "stream.h264", "wb")
drive = {"on": False}
seen_key = [False]


def viewer():
    import aiohttp

    async def run():
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect(URL + "/ws?view=1", max_msg_size=0) as ws:
                async for m in ws:
                    if stop[0]:
                        break
                    now = time.time()
                    if m.type == aiohttp.WSMsgType.TEXT:
                        d = json.loads(m.data)
                        if d.get("t") == "video":
                            info["video"] = d
                        elif d.get("t") == "state":
                            states.append((now, phase[0], d.get("hdg"), d.get("x"), d.get("z"), d.get("workMs"), d.get("rfps"), d.get("quality")))
                    elif m.type == aiohttp.WSMsgType.BINARY:
                        b = m.data
                        kind, flags = b[0], b[1]
                        if kind not in (1, 2, 3):
                            continue
                        head = 48 if kind == 3 else 40 if kind == 2 else 28
                        number, captured = struct.unpack_from("<Id", b, 4)
                        pan, tilt, fov, hdg, x, z = struct.unpack_from("<ffffff", b, 16) if kind >= 2 else (0,) * 6
                        fa, fe = struct.unpack_from("<ff", b, 40) if kind == 3 else (None, None)
                        frames.append(dict(t=now, ph=phase[0], kind=kind, key=flags & 1, n=number, cap=captured, hdg=hdg, x=x, z=z,
                                           pan=pan, fa=fa, fe=fe, size=len(b) - head, q=(info.get("video") or {}).get("quality")))
                        if flags & 1:
                            seen_key[0] = True
                        if seen_key[0]:
                            stream.write(b[head:])
    asyncio.run(run())


from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    vr = br.new_page(viewport={"width": 1200, "height": 800})
    vr.goto(URL + "/?simxr=vr&welcome=0", wait_until="domcontentloaded"); time.sleep(8)
    vr.evaluate("async () => { const m = await import('/js/net.js'); m.hello('headset'); }")
    for _ in range(30):
        time.sleep(1)
        v = status()["video"]
        if v.get("quality") == "vr" and (v.get("layout") or {}).get("focus"):
            break
    time.sleep(5)
    th = threading.Thread(target=viewer, daemon=True); th.start(); time.sleep(2)
    turn = lambda a, e: vr.evaluate("([a, e]) => window.liveopsTurn(a, e)", [a, e])
    rng = np.random.default_rng(7)
    marks = []

    drive_js = "async ([a, b]) => { const m = await import('/js/net.js'); m.send('drive', { a, b }); }"

    def run_phase(name, seconds, head):
        phase[0] = name; t0 = time.time(); marks.append((name, t0))
        while time.time() - t0 < seconds:
            a, e = head(time.time() - t0)
            turn(a, e)
            if drive["on"]:
                vr.evaluate(drive_js, [drive["a"], drive["b"]])   # from the operator page (a viewer cannot drive)
            time.sleep(0.05)
        if name == "drive":
            vr.evaluate(drive_js, [0, 0])

    tremor = lambda: (rng.normal(0, .3), rng.normal(0, .3))
    run_phase("still", 10, lambda t: (0 + tremor()[0], -4 + tremor()[1]))
    run_phase("look", 20, lambda t: (55 * math.sin(2 * math.pi * t / 10) + tremor()[0], -4 + 3 * math.sin(2 * math.pi * t / 7)))
    run_phase("glance", 12, lambda t: (10 + tremor()[0], (-35 if int(t / 2.5) % 2 else 0) + tremor()[1]))
    drive.update(on=True, a=0.6, b=0.25)
    run_phase("drive", 8, lambda t: (0 + tremor()[0], -4 + tremor()[1]))
    drive.update(on=False)
    run_phase("settle", 3, lambda t: (0 + tremor()[0], -4 + tremor()[1]))
    run_phase("still2", 10, lambda t: (0 + tremor()[0], -4 + tremor()[1]))
    stop[0] = True; time.sleep(1)
    pairing_seen = status().get("pairing")
    br.close()
stream.close()
if restart:
    subprocess.run([str(S), "stop"], capture_output=True)

# ------------------------------------------------------------------ analysis
lay = (info.get("video") or {}).get("layout") or {}
res = {"layout": lay, "frames": len(frames)}
vrf = [f for f in frames if f["q"] == "vr"]
res["types_on_vr"] = {k: sum(1 for f in vrf if f["kind"] == k) for k in (1, 2, 3)}
res["untagged_on_vr"] = [dict(n=f["n"], ph=f["ph"]) for f in vrf if f["fa"] is None][:20]
nums = [f["n"] for f in frames]
res["number_gaps"] = [(a, b) for a, b in zip(nums, nums[1:]) if b != a + 1][:20]
cap = np.diff([f["cap"] for f in frames]); arr = np.diff([f["t"] for f in frames]) * 1000
pct = lambda v: {p: round(float(np.percentile(v, p)), 1) for p in (5, 50, 95, 99)} | {"max": round(float(v.max()), 1)} if len(v) else {}
res["capture_interval_ms"] = pct(cap); res["arrival_interval_ms"] = pct(arr)
res["capture_gaps_over_45ms"] = int((cap > 45).sum())
# focus window moves
moves = []
for a, b in zip(frames, frames[1:]):
    if a["fa"] is not None and b["fa"] is not None and (a["fa"] != b["fa"] or a["fe"] != b["fe"]):
        moves.append(dict(n=b["n"], ph=b["ph"], frm=(a["fa"], a["fe"]), to=(b["fa"], b["fe"])))
res["window_moves"] = moves
res["window_moves_per_phase"] = {p: sum(1 for m in moves if m["ph"] == p) for p in ("still", "look", "glance", "drive", "settle", "still2")}
# robot pose while still
for p in ("still", "still2"):
    part = [f for f in frames if f["ph"] == p]
    if part:
        res["pose_spread_" + p] = {k: round(float(np.ptp([f[k] for f in part])), 4) for k in ("hdg", "x", "z", "pan")}
res["work_ms"] = pct(np.array([s[5] for s in states if s[5] is not None]))
res["robot_fps"] = sorted(set(s[6] for s in states if s[6] is not None))
# frame size around window moves (does a move cost quality?)
idx = {f["n"]: i for i, f in enumerate(frames)}
res["size_kb_median"] = round(float(np.median([f["size"] for f in vrf])) / 1024, 1) if vrf else None
res["size_kb_at_moves"] = [[round(frames[idx[m["n"]] + k]["size"] / 1024, 1) for k in range(-1, 4) if 0 <= idx[m["n"]] + k < len(frames)] for m in moves[:8]]

# picture motion between consecutive frames
import av


def shift(a, b):
    """Global translation b relative to a, in pixels (phase correlation with sub-pixel peak), and the peak strength."""
    A, B = np.fft.rfft2(a), np.fft.rfft2(b)
    R = A * np.conj(B); R /= np.abs(R) + 1e-9
    r = np.fft.irfft2(R, a.shape)
    i = np.unravel_index(np.argmax(r), r.shape)
    def sub(axis):
        n = r.shape[axis]; c = i[axis]
        idx_m = list(i); idx_m[axis] = (c - 1) % n; idx_p = list(i); idx_p[axis] = (c + 1) % n
        y0, y1, y2 = r[tuple(idx_m)], r[i], r[tuple(idx_p)]
        d = (y0 - y2) / (2 * (y0 - 2 * y1 + y2) + 1e-12)
        v = c + d
        return v - n if v > n / 2 else v
    return sub(1), sub(0), float(r[i])


def crop(img, t, shrink):
    if not t:
        return None
    x, y, w, h = t["x"], t["y"], t["w"], t["h"]
    part = img[y + 8:y + h - 8, x + 8:x + w - 8].astype(np.float32)
    if shrink > 1:
        hh, ww = part.shape[0] // shrink * shrink, part.shape[1] // shrink * shrink
        part = part[:hh, :ww].reshape(hh // shrink, shrink, ww // shrink, shrink).mean(axis=(1, 3))
    win = np.outer(np.hanning(part.shape[0]), np.hanning(part.shape[1])).astype(np.float32)
    return (part - part.mean()) * win


first_key = next(i for i, f in enumerate(frames) if f["key"])
container = av.open(str(out / "stream.h264"), format="h264")
container.streams.video[0].thread_type = "AUTO"
prev, rows = None, []
for k, vf in enumerate(container.decode(video=0)):
    i = k + first_key          # decoding starts at the first keyframe in the file only if the file begins with one
    if i >= len(frames):
        break
    y = vf.to_ndarray(format="gray")
    cur = {"focus": crop(y, lay.get("focus"), 2), "pano": crop(y, lay.get("pano"), 1)}
    if prev is not None:
        f0, f1 = frames[i - 1], frames[i]
        row = dict(n=f1["n"], ph=f1["ph"], moved_window=(f0["fa"], f0["fe"]) != (f1["fa"], f1["fe"]),
                   moved_robot=abs(f0["hdg"] - f1["hdg"]) > .005 or abs(f0["x"] - f1["x"]) > .0005 or abs(f0["z"] - f1["z"]) > .0005)
        for name in ("focus", "pano"):
            if cur[name] is not None and prev[name] is not None:
                dx, dy, peak = shift(prev[name], cur[name])
                row[name] = (round(dx, 3), round(dy, 3), round(peak, 3))
        rows.append(row)
    prev = cur
container.close()
(out / "rows.json").write_text(json.dumps(rows))
# A still picture: robot and window both unmoved between the two frames. Shift in focus-tile pixels (x2 for the full tile).
still = [r for r in rows if not r["moved_window"] and not r["moved_robot"] and "focus" in r]
mag = lambda v: math.hypot(v[0], v[1])
res["still_pairs"] = len(still)
res["still_focus_shift_px"] = pct(np.array([mag(r["focus"]) * 2 for r in still]))
res["still_pano_shift_px"] = pct(np.array([mag(r["pano"]) for r in still if "pano" in r]))
res["still_pairs_shifted_over_0.5px"] = [dict(n=r["n"], ph=r["ph"], focus=r["focus"], pano=r.get("pano")) for r in still
                                         if mag(r["focus"]) * 2 > .5 or ("pano" in r and mag(r["pano"]) > .5)][:30]
res["gateway_pairing"] = pairing_seen
moving = [r for r in rows if r["moved_robot"] and "pano" in r and "focus" in r]
res["moving_pairs"] = len(moving)
if moving:
    # With the robot moving, the context tile and the focus tile should both move every frame; a tile that stands
    # still on alternate frames refreshes at half rate.
    res["moving_focus_still_frames"] = sum(1 for r in moving if mag(r["focus"]) < .05)
    res["moving_pano_still_frames"] = sum(1 for r in moving if mag(r["pano"]) < .05)
    res["moving_sample"] = [(r["n"], r["focus"], r["pano"]) for r in moving[20:36]]
(out / "frames.json").write_text(json.dumps(frames))
(out / "result.json").write_text(json.dumps(res, indent=1, default=str))
print(json.dumps(res, indent=1, default=str))
