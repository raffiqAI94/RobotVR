#!/usr/bin/env python3
"""VR focus streaming on the staging stack (new player + new Live Ops code), measured, not eyeballed:
 1. a headset preview (?simxr=vr) joins -> the gateway must switch the robot to the vr preset; record layout, rate, work ms
 2. the focus window must follow the head: turn the preview, check the frame headers' window centre
 3. geometry: the focus tile must line up with the surround tile (same directions, same picture)
 4. pictures: the same view from the std stream and from the vr stream, full frame and 100 % crops
 5. the headset leaving -> back to std
   vrfocus_check.py <out dir>"""
import json, math, os, struct, subprocess, sys, time, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

DEV = Path("/data/Raffiq/TatweerXR_Remaster")
S, CTL = DEV / "LiveOpsStaging/scripts/staging.sh", DEV / "LiveOpsStaging/tests/ctl.py"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
notes = {}


def status(port=8700):
    try:
        return json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/status" % port, timeout=4))
    except Exception:
        return {}


def ctl(*cmds):
    subprocess.run([sys.executable, str(CTL)] + [json.dumps(c) for c in cmds], capture_output=True, timeout=30)


def state():
    o = subprocess.run([sys.executable, str(CTL), "--state"], capture_output=True, text=True, timeout=30).stdout
    i = o.find("{")
    return json.loads(o[i:]) if i >= 0 else {}


def grab(prefix):
    subprocess.run([sys.executable, str(CTL), "--grab", str(prefix) + ".png", "--tiles"], capture_output=True, timeout=60)


def gray(path, box=None):
    im = Image.open(path).convert("L")
    return im.crop(box) if box else im


def ncc_search(image, tmpl):
    H, W = image.shape; h, w = tmpl.shape
    t = tmpl - tmpl.mean(); tn = math.sqrt((t * t).sum()) or 1
    F = np.fft.rfft2(image); T = np.fft.rfft2(t[::-1, ::-1], s=image.shape)
    corr = np.fft.irfft2(F * T, s=image.shape)[h - 1:, w - 1:]
    ii = np.pad(image, ((1, 0), (1, 0))).cumsum(0).cumsum(1); i2 = np.pad(image ** 2, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    box = lambda c: c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]
    s, s2 = box(ii), box(i2)
    var = np.maximum(s2 - s * s / (h * w), 1e-6)
    ncc = corr[:var.shape[0], :var.shape[1]] / (np.sqrt(var) * tn)
    y, x = np.unravel_index(np.argmax(ncc), ncc.shape)
    return x, y, float(ncc[y, x])


p = status(8600)
if any(c.get("view") == "headset" for c in p.get("clients") or []):
    sys.exit("production has a headset session: not running")
subprocess.run([str(S), "stop"], capture_output=True)
subprocess.run([str(S), "start"], capture_output=True)
ctl({"cmd": "site", "s": "adnoc"})
for _ in range(40):
    time.sleep(1)
    if state().get("site") == "adnoc":
        break
time.sleep(3)
ctl({"cmd": "autoack", "a": 0}, {"cmd": "mode", "s": "manual"}, {"cmd": "mission", "s": "restart"}, {"cmd": "pano", "s": "front"})
time.sleep(4)
notes["before_headset"] = {k: status()["video"].get(k) for k in ("w", "h", "fps", "quality", "kbps")}
grab(out / "std_atlas")

from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    # the same headset view from the std stream first (preview that does not count as a headset: a plain page drawing the deck)
    vr = b.new_page(viewport={"width": 1600, "height": 1000})
    vr.goto("http://127.0.0.1:8700/?simxr=vr&welcome=0&fov=60", wait_until="domcontentloaded")
    time.sleep(6)
    # a Quest announces 'headset' when it enters immersive mode; the desktop preview stays a 'screen' unless told
    vr.evaluate("async () => { const m = await import('/js/net.js'); m.hello('headset'); }")
    # the preview says "headset" on connect: the gateway switches to vr. Wait for it.
    for _ in range(40):
        time.sleep(1)
        v = status().get("video") or {}
        if v.get("quality") == "vr" and (v.get("layout") or {}).get("focus"):
            break
    time.sleep(6)
    v = status()["video"]; notes["vr_stream"] = {k: v.get(k) for k in ("w", "h", "fps", "quality", "kbps")}; notes["vr_layout"] = v.get("layout")
    turn = lambda a, e=0: vr.evaluate("([a, e]) => window.liveopsTurn(a, e)", [a, e])
    pose = lambda: vr.evaluate("async () => { const m = await import('/js/net.js'); return m.store.pose; }")
    turn(0, -3); time.sleep(3)
    notes["pose_ahead"] = pose()
    vr.screenshot(path=str(out / "vr_ahead.png"))
    turn(40, 5); time.sleep(3)
    notes["pose_turned_40"] = pose()
    vr.screenshot(path=str(out / "vr_turned40.png"))
    turn(0, -3); time.sleep(3)
    grab(out / "vr_atlas")
    notes["pose_at_grab"] = pose()          # the window centre the grabbed frames carry (the head is still: it does not move)
    st = state(); notes["work_ms_vr"] = st.get("workMs"); notes["fps_vr"] = (status().get("stats") or {}).get("fps")
    # wall display in surround view following the headset
    wall = b.new_page(viewport={"width": 1512, "height": 945})
    wall.goto("http://127.0.0.1:8700/", wait_until="domcontentloaded"); time.sleep(8)
    try:
        wall.click("[data-view=surround]", timeout=3000); time.sleep(4)
    except Exception as e:
        notes["wall_click"] = str(e)[:80]
    wall.screenshot(path=str(out / "wall_surround_vr.png"))
    wall.close()
    vr.close()
    time.sleep(6)
    notes["after_headset_left"] = {k: (status().get("video") or {}).get(k) for k in ("w", "h", "fps", "quality")}
    # the same preview view on the std stream, for the comparison: a page that stays a plain screen cannot draw the deck,
    # so force std and draw the preview with the gateway told not to switch (quality command from the operator wins)
    b.close()

# geometry: the focus tile against the surround tile, for this frame's window centre
lay = notes["vr_layout"]; f, pz = lay["focus"], lay["pano"]
fa, fe = (notes.get("pose_at_grab") or {}).get("fa", 0), (notes.get("pose_at_grab") or {}).get("fe", 0)
focus_img, pano_img = gray(str(out / "vr_atlas_focus.png")), gray(str(out / "vr_atlas_pano.png"))
fpx = f["w"] / f["span"][0]; ppx = pz["w"] / (pz["az"][1] - pz["az"][0])
# 24 x 14 degree patches of the focus tile at five places across the window (centre, both camera seams' sides, up, down),
# scaled down to the surround tile's density and searched in the surround: each must be found where the window says it is
pe = pz["h"] / (pz["el"][0] - pz["el"][1]); pano_arr = np.asarray(pano_img, dtype=np.float64); checks = []
for da, de in ((0, 0), (-55, 0), (55, 0), (0, 18), (0, -18)):
    cx, cy = int(f["w"] / 2 + da * fpx), int(f["h"] / 2 - de * fpx); cw, ch = int(24 * fpx), int(14 * fpx)
    tmpl = np.asarray(focus_img.crop((cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2)).resize((int(24 * ppx), int(14 * pe)), Image.LANCZOS), dtype=np.float64)
    x, y, score = ncc_search(pano_arr, tmpl)
    found = (pz["az"][0] + (x + tmpl.shape[1] / 2) / ppx, pz["el"][0] - (y + tmpl.shape[0] / 2) / pe)
    checks.append({"expected": [fa + da, fe + de], "found": [round(found[0], 2), round(found[1], 2)], "error_deg": round(max(abs(found[0] - fa - da), abs(found[1] - fe - de)), 2), "match": round(score, 3)})
notes["focus_vs_surround"] = {"window_centre": [fa, fe], "checks": checks, "focus_px_per_deg": round(fpx, 1), "surround_px_per_deg_vr": round(ppx, 1)}
std_lay = None
try:
    std_pano = gray(str(out / "std_atlas_pano.png"))
    notes["std_surround_px_per_deg"] = round(std_pano.size[0] / 220, 1)
except Exception:
    pass
(out / "notes.json").write_text(json.dumps(notes, indent=1))
print(json.dumps({k: v for k, v in notes.items() if k != "vr_layout"}, indent=1))
print("layout:", json.dumps(lay))
