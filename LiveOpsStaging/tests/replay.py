#!/usr/bin/env python3
"""A stand-in for the site: serves the control room and replays a recorded mission with a synthetic camera atlas.

    replay.py [--port 8610] [--fixture tests/fixtures/mission_adnoc.jsonl] [--speed 1]

The video is a test pattern laid out exactly like the real atlas (docs/protocol.md): the pano tile carries an
azimuth/elevation grid so the surround view and the headset sphere can be checked against known angles.
GET /dev/seek?at=0.45[&hold=1]  jumps to that fraction of the mission (and freezes there).
"""
import argparse, asyncio, copy, json, math, struct, subprocess, sys, time
from pathlib import Path
from aiohttp import web, WSMsgType
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = Path.home() / ".local/share/TatweerXR/LiveOps/snapshots"
W, H, FPS = 2880, 1620, 30
LAYOUT = {"pano": {"x": 0, "y": 0, "w": W, "h": H * 2 // 3, "az": [-110, 110], "el": [40, -50]},
          "ptz": {"x": 0, "y": H * 2 // 3, "w": W // 3, "h": H // 3},
          "thermal": {"x": W // 3, "y": H * 2 // 3, "w": W // 3, "h": H // 3},
          "uav": {"x": 2 * W // 3, "y": H * 2 // 3, "w": W // 3, "h": H // 3}}


def atlas_image():
    img = Image.new("RGB", (W, H), (12, 16, 22)); d = ImageDraw.Draw(img)
    font, small = ImageFont.load_default(size=44), ImageFont.load_default(size=26)
    p = LAYOUT["pano"]; az0, az1 = p["az"]; el0, el1 = p["el"]
    X = lambda az: p["x"] + (az - az0) / (az1 - az0) * p["w"]
    Y = lambda el: p["y"] + (el0 - el) / (el0 - el1) * p["h"]
    for y in range(p["h"]):                                   # sky above the horizon, ground below
        el = el0 - y / p["h"] * (el0 - el1)
        d.line([(0, y), (W, y)], fill=(40, 70, 110) if el > 0 else (58, 54, 48))
    for az in range(-110, 111, 10):
        d.line([(X(az), p["y"]), (X(az), p["y"] + p["h"])], fill=(255, 255, 255) if az % 30 == 0 else (150, 160, 170), width=3 if az % 30 == 0 else 1)
        if az % 30 == 0: d.text((X(az) + 8, Y(0) + 8), "%+d" % az, fill=(255, 235, 120), font=font)
    for el in range(-50, 41, 10):
        d.line([(0, Y(el)), (W, Y(el))], fill=(255, 255, 255) if el == 0 else (150, 160, 170), width=4 if el == 0 else 1)
        d.text((X(0) + 8, Y(el) - 34), "%+d" % el, fill=(170, 235, 255), font=small)
    for name, colour in (("ptz", (30, 60, 46)), ("thermal", (70, 30, 60)), ("uav", (30, 44, 74))):
        t = LAYOUT[name]
        d.rectangle([t["x"], t["y"], t["x"] + t["w"] - 1, t["y"] + t["h"] - 1], fill=colour, outline=(255, 255, 255), width=3)
        d.line([t["x"], t["y"], t["x"] + t["w"], t["y"] + t["h"]], fill=(90, 100, 110)); d.line([t["x"] + t["w"], t["y"], t["x"], t["y"] + t["h"]], fill=(90, 100, 110))
        d.text((t["x"] + 30, t["y"] + 24), name.upper() + " TILE", fill=(255, 255, 255), font=font)
        cx, cy = t["x"] + t["w"] // 2, t["y"] + t["h"] // 2
        d.ellipse([cx - 60, cy - 60, cx + 60, cy + 60], outline=(255, 235, 120), width=4)
    return img


def encode(out_dir):
    """One second of the pattern as H.264 access units (Annex B, one AUD per frame)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    png, raw = out_dir / "atlas.png", out_dir / "atlas.h264"
    if not raw.exists():
        atlas_image().save(png)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(png), "-frames:v", str(FPS),
                        "-c:v", "libx264", "-profile:v", "high", "-level", "5.1", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-tune", "zerolatency",
                        "-x264-params", "keyint=%d:aud=1:repeat-headers=1" % FPS, "-f", "h264", str(raw)], check=True)
    data, units, starts = raw.read_bytes(), [], []
    i = data.find(b"\x00\x00\x00\x01\x09")
    while i >= 0:
        starts.append(i); i = data.find(b"\x00\x00\x00\x01\x09", i + 5)
    for a, b in zip(starts, starts[1:] + [len(data)]):
        unit = data[a:b]
        key = b"\x00\x00\x01\x65" in unit or b"\x00\x00\x01\x25" in unit
        units.append((key, unit))
    return units


def project(az, el, pan, tilt, fov):
    """Where a direction lands in the inspection camera (0..1), or None."""
    R = math.pi / 180; p, q, a, e = pan * R, tilt * R, az * R, el * R
    d = [math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)]
    z = d[0] * math.cos(q) * math.sin(p) + d[1] * math.sin(q) + d[2] * math.cos(q) * math.cos(p)
    if z < 0.1: return None
    x = d[0] * math.cos(p) - d[2] * math.sin(p); y = -d[0] * math.sin(q) * math.sin(p) + d[1] * math.cos(q) - d[2] * math.sin(q) * math.cos(p)
    tv = math.tan(fov * R / 2); u, v = 0.5 + x / z / (tv * 16 / 9) / 2, 0.5 - y / z / tv / 2
    return (u, v) if 0 <= u <= 1 and 0 <= v <= 1 else None


def augment(state, pano):
    """Synthetic AI vision and the surround mode, following the contract (docs/protocol.md 7-8)."""
    st = copy.deepcopy(state); st["pano"] = pano; vision = []
    if "vision" in state:            # a recording from a robot that reports its own detections: keep them
        return st
    for a in st.get("assets", []):
        at = project(a["az"], a["el"], st.get("pan", 0), st.get("tilt", -4), st.get("fov", 50))
        if not at or a.get("d", 99) > 45: continue
        half = max(0.04, min(0.3, 2.2 / max(1.0, a["d"]) * 50 / max(10, st.get("fov", 50))))
        conf = round(max(0.55, min(0.98, 0.99 - a["d"] / 120)), 2)
        vision.append({"id": a["id"], "kind": "asset", "label": a["label"], "conf": conf, "value": a["value"],
                       "box": [round(at[0] - half * 0.6, 3), round(at[1] - half, 3), round(at[0] + half * 0.6, 3), round(at[1] + half * 0.9, 3)]})
        alert = st.get("alert") or {}
        if alert.get("active") and alert.get("asset") == a["label"] and alert.get("state") != "RESOLVED":
            vision.append({"id": a["id"] + "-hot", "kind": "hotspot", "label": "Hot spot", "conf": 0.97, "value": alert.get("value"),
                           "box": [round(at[0] - half * 0.2, 3), round(at[1] - half * 0.15, 3), round(at[0] + half * 0.2, 3), round(at[1] + half * 0.25, 3)]})
            vision.append({"id": a["id"] + "-vap", "kind": "vapour", "label": "Vapour plume", "conf": 0.91, "value": None,
                           "box": [round(at[0] - half * 0.5, 3), round(at[1] - half * 1.6, 3), round(at[0] + half * 0.4, 3), round(at[1] - half * 0.4, 3)]})
    st["vision"] = vision
    return st


def insights(state):
    """Synthetic AI insights (docs/protocol.md 9)."""
    out = []
    for i, a in enumerate(state.get("assets", [])):
        value = float((a.get("value") or "0").split()[0]) if a.get("value") else 0
        risk = ["low", "medium", "critical"][a.get("s", 0)]
        health = [92 - i * 2, 48, 18][a.get("s", 0)]
        rising = a["id"].startswith("PUMP") and a.get("s", 0) >= 1
        out.append({"id": a["id"], "label": a["label"], "unit": " ".join((a.get("value") or "").split()[1:]), "value": value, "health": health, "risk": risk,
                    "trend": "rising" if rising else "stable", "rate": 0.42 if rising else 0.01, "per": "min",
                    "forecast": {"limit": 100, "which": "max", "seconds": 420, "conf": 0.78} if rising else None,
                    "anomaly": 0.71 if rising else round(0.05 + 0.1 * a.get("s", 0), 2),
                    "since": {"mission": "ADNOC-20261127-201015", "value": round(value - (3.1 if rising else 0.1), 1), "delta": 3.1 if rising else 0.1},
                    "advice": "Send the robot to re-inspect and open a work order" if a.get("s", 0) else "No action"})
    out.sort(key=lambda r: r["health"])
    worst = out[0] if out else None
    return {"t": "insights", "ts": time.time() * 1000, "assets": out, "ranking": [r["id"] for r in out],
            "summary": ("%s is the highest risk: %s, %s." % (worst["label"], worst["risk"], "rising" if worst["trend"] == "rising" else "steady")) if worst else ""}


class Replay:
    def __init__(self, fixture, speed):
        self.rows = [json.loads(l) for l in open(fixture)]
        self.timed = [r for r in self.rows if r.get("t") in ("state", "event", "snapshot", "report", "mission", "insights")]
        self.real_insights = any(r.get("t") == "insights" for r in self.rows)
        self.site = next(r for r in self.rows if r.get("t") == "site")
        self.clients, self.speed, self.cursor, self.hold, self.frame = set(), speed, 0, False, 0
        self.units = encode(Path(__file__).resolve().parent / "fixtures" / "atlas")
        self.video = {"t": "video", "w": W, "h": H, "fps": FPS, "kbps": 6000, "codec": "avc1.640033", "quality": "std", "layout": LAYOUT, "encoder": "replay"}
        self.chat = 0
        self.pano = "front"

    def stamp(self, row): return row.get("ts") or 0

    async def send(self, ws, payload):
        try: await (ws.send_bytes(payload) if isinstance(payload, bytes) else ws.send_str(json.dumps(payload)))
        except Exception: self.clients.discard(ws)

    async def broadcast(self, payload):
        for ws in list(self.clients): await self.send(ws, payload)

    def history(self):
        """What a control room joining now should already know: events and photos so far, and the latest state."""
        past = self.timed[:self.cursor + 1]
        last_mission = max((i for i, r in enumerate(past) if r["t"] == "mission"), default=-1)
        out = [r for r in past[last_mission + 1:] if r["t"] in ("event", "snapshot", "report")]
        state = next((r for r in reversed(past) if r["t"] == "state"), None)
        return out + ([state] if state else [])

    def emit(self, row):
        return augment(row, self.pano) if row.get("t") == "state" else row

    async def run_states(self):
        while True:
            row = self.timed[self.cursor]
            await self.broadcast(self.emit(row))
            if row.get("t") == "state" and self.cursor % 4 == 0 and not self.real_insights: await self.broadcast(insights(row))
            if self.hold:
                await asyncio.sleep(0.1)
                state = next((r for r in reversed(self.timed[:self.cursor + 1]) if r["t"] == "state"), None)
                if state: await self.broadcast(self.emit(state)); await self.broadcast(next((r for r in reversed(self.timed[:self.cursor + 1]) if r["t"] == "insights"), None) or insights(state))
                continue
            nxt = (self.cursor + 1) % len(self.timed)
            gap = (self.stamp(self.timed[nxt]) - self.stamp(row)) / 1000 if nxt else 3
            self.cursor = nxt
            if nxt == 0: await self.broadcast({"t": "mission", "site": self.site["id"], "ts": time.time() * 1000})
            await asyncio.sleep(max(0.02, min(2.0, gap)) / self.speed)

    async def run_video(self):
        period, n = 1 / FPS, 0
        while True:
            key, unit = self.units[n % len(self.units)]; n += 1; self.frame += 1
            state = next((r for r in reversed(self.timed[:self.cursor + 1]) if r["t"] == "state"), None) or {}
            head = struct.pack("<BBHIdffffff", 2, 1 if key else 0, 0, self.frame, time.time() * 1000, state.get("pan", 0), state.get("tilt", -4), state.get("fov", 50),
                               state.get("hdg", 0), state.get("x", 0), state.get("z", 0))
            await self.broadcast(head + unit)
            if n % FPS == 0: await self.broadcast({"t": "stats", "kbps": 6000, "fps": FPS, "headsets": 0, "immersed": 0, "host": "127.0.0.1", "port": 8610})
            await asyncio.sleep(period)

    async def ws(self, request):
        ws = web.WebSocketResponse(max_msg_size=0); await ws.prepare(request)
        await self.send(ws, {"t": "welcome", "role": "viewer" if "view" in request.query else "operator", "now": time.time() * 1000, "robot": True})
        await self.send(ws, self.site); await self.send(ws, self.video)
        for row in self.history(): await self.send(ws, self.emit(row))
        self.clients.add(ws)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT: continue
            data = json.loads(msg.data)
            if data.get("t") == "ping": await self.send(ws, {"t": "pong", "t0": data.get("t0"), "t1": time.time() * 1000})
            elif data.get("t") == "ask":
                self.chat += 1
                await self.broadcast({"t": "assistant", "id": self.chat, "role": "user", "text": data.get("text", ""), "audio": None, "ms": 0})
                await self.broadcast({"t": "assistant", "id": self.chat, "role": "assistant", "text": "Replay server: the assistant is not connected here. You asked: " + data.get("text", ""), "audio": None, "ms": 0})
            elif data.get("cmd") == "pano":
                self.pano = "full" if data.get("s") == "full" else "front"
                LAYOUT["pano"]["az"] = [-180, 180] if self.pano == "full" else [-110, 110]
                await self.broadcast(self.video)
            elif "cmd" in data: print("command", data, flush=True)
        self.clients.discard(ws)
        return ws

    async def seek(self, request):
        at = float(request.query.get("at", 0)); self.hold = request.query.get("hold", "0") == "1"
        self.cursor = max(0, min(len(self.timed) - 1, int(at * len(self.timed))))
        for ws in list(self.clients):
            await self.send(ws, {"t": "mission", "site": self.site["id"], "ts": time.time() * 1000})
            for row in self.history(): await self.send(ws, row)
        state = next((r for r in reversed(self.timed[:self.cursor + 1]) if r["t"] == "state"), {})
        return web.json_response({"cursor": self.cursor, "of": len(self.timed), "hold": self.hold, "phase": state.get("phase"), "alert": (state.get("alert") or {}).get("state"), "card": (state.get("card") or {}).get("id")})


@web.middleware
async def no_cache(request, handler):
    response = await handler(request)
    response.headers["Cache-Control"] = "no-store"
    return response


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8610); ap.add_argument("--speed", type=float, default=1)
    ap.add_argument("--fixture", default=str(ROOT / "tests/fixtures/mission_adnoc.jsonl"))
    args = ap.parse_args()
    replay = Replay(args.fixture, args.speed)
    app = web.Application(middlewares=[no_cache])
    app.router.add_get("/ws", replay.ws); app.router.add_get("/dev/seek", replay.seek)
    app.router.add_get("/", lambda r: web.FileResponse(ROOT / "web/index.html"))
    app.router.add_get("/api/status", lambda r: web.json_response({"robot": True, "tls": 0}))
    app.router.add_get("/report/current", lambda r: web.Response(text="The report is produced by the real gateway.", content_type="text/plain"))
    if SNAPSHOTS.exists(): app.router.add_static("/snapshots/", SNAPSHOTS)
    app.router.add_static("/", ROOT / "web")
    runner = web.AppRunner(app, access_log=None); await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    print("replay site on http://127.0.0.1:%d  (%d messages, %d video frames)" % (args.port, len(replay.timed), len(replay.units)), flush=True)
    await asyncio.gather(replay.run_states(), replay.run_video())

asyncio.run(main())
