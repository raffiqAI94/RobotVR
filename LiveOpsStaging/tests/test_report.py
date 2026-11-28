#!/usr/bin/env python3
"""Mission recorder and inspection report, checked offline against a recorded mission.

    python3 tests/test_report.py [--no-pdf] [--no-png] [--out DIR]

Replays tests/fixtures/mission_adnoc.jsonl through MissionRecorder, checks the record against the robot's own
`report` message, renders the reports as HTML and PDF, and prints where the files are.

The fixture was recorded before the robot sent `vision` and before the gateway sent `insights` (protocol sections 8
and 9). Until a fresh live recording replaces it, this test adds both itself: AI vision detections in every state and
in the detection frame's snapshot, a steady rise of the pump's bearing temperature that leaves its band before the
alarm, and `insights` messages every 2 s from a small stand-in for gateway/insights.py (SyntheticInsights below).

Reports produced (HTML, PDF and one PNG per page unless --no-pdf / --no-png):

    plain       the recording as it is: no vision, no insights, first patrol of the site
    noprevious  the same patrol with vision and insights, as the first patrol of the site
    final       the next patrol of the site, with vision and insights: compared with the one before
    interim     that next patrol at 40 % of its stream, rendered from current() while it runs
    nofindings  a quiet patrol: no alert, every reading inside its band (vision and insights on)
    operator    a spell of manual control: work order from opening to closure, a flag, an operator photograph
                whose picture file is missing
    aborted     the first 60 % of the recording, then a restart (HTML only)
"""
import asyncio
import base64
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gateway"))
import report as R  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "mission_adnoc.jsonl"
DEFAULT_OUT = Path("/tmp/claude-1003/-data-Raffiq/8ee82a0d-199b-42fb-a5a9-58debeb86cbd/scratchpad/report_test")
SNAPSHOTS = R.DEFAULT_SNAPSHOTS
ASSETS = ROOT / "web" / "assets"
HOUR = 3600 * 1000
REAL_INSIGHTS = R._load_insights_engine() is not None      # gateway/insights.py is installed

checks = 0


def check(condition, message):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(message)


def load():
    return [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines() if line.strip()]


def feed(messages, data_dir, limit=None, recorder=None, **options):
    recorder = recorder or R.MissionRecorder(data_dir, strict=True, insights=options.pop("insights", False), **options)
    ready = []
    for message in messages[:limit]:
        done = recorder.observe(copy.deepcopy(message))
        if done:
            ready.append(done)
    return recorder, ready


# ------------------------------------------------------------------------------------------------ synthetic AI data

BANDS = {"MET-M01": (11.5, 12.8), "VALVE-V107": (3.8, 4.6), "HX-E08": (42, 58), "PUMP-P14": (30, 75),
         "TANK-T101": (25, 80), "RACK-P203": (0, 4.5), "DOCK-D01": (24, 27)}       # the ADNOC catalogue's bands

# What the photos E-001 (detection) and E-002 (verification) show, in the ptz picture's 0..1 coordinates.
PUMP_BOX = [0.411, 0.315, 0.615, 0.676]
DETECTION_FRAME = [
    {"id": "PUMP-P14", "kind": "asset", "label": "Transfer pump P-14", "conf": 0.95, "box": PUMP_BOX, "value": "96 °C"},
    {"id": "PUMP-P14", "kind": "hotspot", "label": "Hot spot", "conf": 0.97, "box": [0.50, 0.365, 0.573, 0.495], "value": "96 °C"},
    {"id": "", "kind": "vapour", "label": "Vapour", "conf": 0.91, "box": [0.46, 0.09, 0.63, 0.31], "value": None},
]


class SyntheticInsights:
    """A stand-in for gateway/insights.py, enough to exercise the report: per asset a linear trend over the last 45 s,
    health from the margin to the band edge, a forecast when the trend is clear, an anomaly score, risk and advice."""

    def __init__(self, previous=None):
        self.previous = previous or {}           # {"id": mission id, "values": {asset id: value}}
        self.history = {}

    def observe(self, msg):
        if msg.get("t") == "mission":
            self.history.clear()
        if msg.get("t") != "state":
            return
        for a in msg.get("assets") or []:
            value, unit = R.parse_value(a.get("value"))
            if value is None or a["id"] not in BANDS:
                continue
            h = self.history.setdefault(a["id"], {"label": a["label"], "unit": unit, "points": [], "s": 0})
            h["points"].append((msg["ts"], value))
            h["s"] = a.get("s", 0)
            del h["points"][:-120]

    def snapshot(self, ts):
        rows = []
        for aid, h in self.history.items():
            points = [p for p in h["points"] if p[0] >= ts - 45000]
            if len(points) < 4:
                continue
            lo, hi = BANDS[aid]
            width, value = hi - lo, points[-1][1]
            xs, ys = [(p[0] - points[0][0]) / 1000 for p in points], [p[1] for p in points]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            sxx = sum((x - mx) ** 2 for x in xs) or 1e-9
            slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
            fit = sum((my + slope * (x - mx) - y) ** 2 for x, y in zip(xs, ys))
            total = sum((y - my) ** 2 for y in ys) or 1e-9
            r2 = 1 - fit / total
            clear = r2 >= 0.7 and abs(slope) * 45 > 0.015 * width
            inside = lo <= value <= hi
            forecast = None
            if inside:
                health = round(min(1.0, min(value - lo, hi - value) / width / 0.25) * 100)
                if clear:
                    edge = hi if slope > 0 else lo
                    seconds = (edge - value) / slope
                    if 0 < seconds < 6 * 3600:
                        forecast = {"limit": edge, "which": "max" if slope > 0 else "min", "seconds": round(seconds), "conf": round(min(0.95, r2), 2)}
                        if seconds < 600:
                            health = min(health, int(20 + 60 * seconds / 600))
            else:
                excess = (lo - value if value < lo else value - hi) / width
                health = max(0, round(30 - 60 * excess))
            if h["s"] == 2:
                health = min(health, 5)
            older = ys[:-3] or ys
            anomaly = round(min(1.0, abs(value - sum(older) / len(older)) / (0.2 * width)), 2)
            risk = "critical" if h["s"] == 2 else "high" if health < 35 else "medium" if health < 65 else "low"
            before = self.previous.get("values", {}).get(aid)
            rows.append({"band": {"min": lo, "max": hi, "source": "robot"}, "basis": {"seconds": 45, "points": len(points), "fit": round(max(0.0, r2), 2), "step": False},
                         "id": aid, "label": h["label"], "unit": h["unit"], "value": round(value, 2), "health": health, "risk": risk,
                         "trend": "rising" if clear and slope > 0 else "falling" if clear and slope < 0 else "stable",
                         "rate": round(slope * 60, 3), "per": "min", "forecast": forecast, "anomaly": anomaly,
                         "since": {"mission": self.previous.get("id"), "value": before, "delta": round(value - before, 2)} if before is not None else None,
                         "advice": "Inspect it now; it is heading out of band" if forecast and forecast["seconds"] < 600 else
                                   {"critical": "Keep the response crew on it until the reading is back in band",
                                    "high": "Inspect and raise a work order", "medium": "Watch the trend at the next patrol", "low": "No action"}[risk]})
        order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        rows.sort(key=lambda r: (order[r["risk"]], r["health"]))
        if not rows:
            return None
        top = rows[0]
        summary = ("%s is the main concern (%s risk, health %d)." % (top["label"], top["risk"], top["health"]) if top["risk"] != "low"
                   else "All monitored assets are well inside their bands.")
        site_health = round(0.5 * sum(r["health"] for r in rows) / len(rows) + 0.5 * min(r["health"] for r in rows))
        return {"t": "insights", "ts": ts, "summary": summary, "assets": rows, "ranking": [r["id"] for r in rows], "site_health": site_health}


def vision_for(state):
    """What the inspection camera's detector would report in this state (protocol section 8)."""
    out, phase, cp = [], state["phase"], state["cp"]
    if phase not in ("INSPECT", "ALERT") or cp >= len(state["assets"]):
        return out
    a = state["assets"][cp]
    alert = state.get("alert") or {}
    if a["id"] == "PUMP-P14" and phase == "ALERT":
        out.append({"id": a["id"], "kind": "asset", "label": a["label"], "conf": 0.95, "box": PUMP_BOX, "value": a["value"]})
        hot = R.parse_value(alert.get("value"))[0] or 0
        if alert.get("state") in ("ACTIVE", "ACKNOWLEDGED", "DISPATCHED", "ON SCENE") and hot > 75:
            out.append(dict(DETECTION_FRAME[1], value=alert["value"], conf=0.97 if hot > 90 else 0.88))
            if alert["state"] != "ON SCENE":
                out.append(dict(DETECTION_FRAME[2]))
        if alert.get("state") == "ON SCENE":
            out.append({"id": "", "kind": "person", "label": "Person", "conf": 0.86, "box": [0.2, 0.4, 0.27, 0.78], "value": None})
        return out
    size = max(0.12, min(0.55, 2.2 / max(a.get("d") or 3, 1.5)))
    cx = 0.5 + max(-0.3, min(0.3, (a.get("az") or 0) / 60))
    cy = 0.5 - max(-0.25, min(0.25, (a.get("el") or 0) / 40))
    conf = round(max(0.55, min(0.96, 0.97 - 0.012 * (a.get("d") or 3))), 2)
    out.append({"id": a["id"], "kind": "asset", "label": a["label"], "conf": conf,
                "box": [round(cx - size * 0.37, 3), round(cy - size / 2, 3), round(cx + size * 0.37, 3), round(cy + size / 2, 3)],
                "value": a["value"] if state.get("scan", 0) > 0.5 else None})
    return out


def _reformat(text, offset):
    value, unit = R.parse_value(text)
    return text if value is None else "%.1f %s" % (value + offset, unit)


def move(message, ms):
    """The same message, ms later (a patrol recorded at another time of day)."""
    message = copy.deepcopy(message)
    for key in ("ts", "now"):
        if isinstance(message.get(key), (int, float)):
            message[key] += ms
    if message.get("t") == "state" and (message.get("alert") or {}).get("since"):
        message["alert"]["since"] += ms
    return message


def enrich(messages, *, move_ms=0, offsets=None, drift=None, pump=(70.0, 0.12), vision=True, insights=True, snapshot_vision=("E-001",), previous=None):
    """The recording as the robot and gateway now send it: readings that evolve (the pump's bearing temperature rises
    from pump[0] at pump[1] °C/s until its alarm), the allowed band with every asset, `vision` in every state,
    `snapshot.vision` for the listed frames, and `insights` every 2 s. `offsets` shifts other assets' readings (another
    day, other values); `drift` makes a reading creep by so much a second."""
    offsets, drift = offsets or {}, drift or {}
    done_at = {}
    start = next(m["ts"] for m in messages if m.get("t") == "mission")
    alarm = next((m["ts"] for m in messages if m.get("t") == "event" and m["level"] == "alert" and m["ts"] > start), None)
    ids = [c["id"] for c in next(m for m in messages if m["t"] == "site")["checkpoints"]]
    labels = {c["id"]: c["label"] for c in next(m for m in messages if m["t"] == "site")["checkpoints"]}
    out = []
    for m in messages:
        m = copy.deepcopy(m)
        kind = m.get("t")
        if kind == "state" and m["ts"] >= start:
            t = (m["ts"] - start) / 1000
            for a in m["assets"]:
                if a["id"] in BANDS:
                    a["min"], a["max"] = float(BANDS[a["id"]][0]), float(BANDS[a["id"]][1])
                if a["id"] == "PUMP-P14" and pump and (alarm is None or m["ts"] < alarm - 300) and m["phase"] != "ALERT":
                    value = pump[0] + pump[1] * t
                    a["value"], a["s"] = "%.1f °C" % value, 1 if value > 75 else 0
                elif a["id"] in offsets or a["id"] in drift:
                    a["value"] = _reformat(a["value"], offsets.get(a["id"], 0) + drift.get(a["id"], 0) * t)
            for i, c in enumerate(m["cps"][:len(ids)]):
                if c.get("s", 0) >= 3:
                    done_at.setdefault(i, t)
                if (ids[i] in offsets or ids[i] in drift) and c.get("v"):
                    c["v"] = _reformat(c["v"], offsets.get(ids[i], 0) + drift.get(ids[i], 0) * done_at.get(i, t))
            if m.get("reading") and m["cp"] < len(ids) and (ids[m["cp"]] in offsets or ids[m["cp"]] in drift) and m["reading"] != "acquiring":
                m["reading"] = _reformat(m["reading"], offsets.get(ids[m["cp"]], 0) + drift.get(ids[m["cp"]], 0) * t)
            if vision:
                m["vision"] = vision_for(m)
        elif kind == "event" and m["ts"] >= start:
            for aid, offset in offsets.items():
                found = re.search(re.escape(labels.get(aid, "~")) + r" · ([^·]*?) (-?\d+(?:\.\d+)?) ", m["text"])
                if found:
                    m["text"] = m["text"][:found.start(2)] + "%.1f" % (float(found.group(2)) + offset) + m["text"][found.end(2):]
        elif kind == "snapshot" and vision and m["id"] in snapshot_vision and m["ts"] >= start:
            m["vision"] = copy.deepcopy(DETECTION_FRAME)
        out.append(m)
    if insights:
        engine, with_insights, next_at = SyntheticInsights(previous), [], start + 2000
        for m in out:
            with_insights.append(m)
            engine.observe(m)
            if m.get("t") == "state" and m["ts"] >= next_at:
                found = engine.snapshot(m["ts"])
                if found:
                    with_insights.append(found)
                next_at = m["ts"] + 2000
        out = with_insights
    return [move(m, move_ms) for m in out] if move_ms else out


class StandInEngine:
    """gateway/insights.py's interface (Insights(data_dir): observe(msg), snapshot()) around SyntheticInsights."""

    def __init__(self, data_dir):
        self.inner, self.ts = SyntheticInsights(), 0

    def observe(self, msg):
        self.ts = max(self.ts, float(msg.get("ts") or 0)) if msg.get("t") == "state" else self.ts
        self.inner.observe(msg)

    def snapshot(self):
        return self.inner.snapshot(self.ts) or {}


# ------------------------------------------------------------------------------------------------ older variants

def shift(message, ms):
    """The message ms later, with the mission clock advanced too (time inserted into a mission)."""
    message = copy.deepcopy(message)
    if "ts" in message:
        message["ts"] += ms
    if message.get("t") == "state":
        message["elapsed"] += ms / 1000
    if message.get("t") == "report":
        message["duration"] += round(ms / 1000)
    return message


def variant_no_findings(messages):
    """The same patrol on a day when nothing is wrong: no alert, every reading inside its band."""
    states = [m for m in messages if m["t"] == "state"]
    alert_states = [m for m in states if m["phase"] == "ALERT" and m["ts"] > messages[10]["ts"]]
    cut_from, cut_to = alert_states[0]["ts"], alert_states[-1]["ts"] + 500
    gap = cut_to - cut_from
    blank_alert = next(m["alert"] for m in states if not m["alert"]["active"])
    blank_card = next(m["card"] for m in states if not m["card"]["open"])
    out = []
    for m in messages:
        kind, ts = m.get("t"), m.get("ts", 0)
        if kind == "snapshot" or (kind == "state" and m["phase"] == "ALERT"):
            continue
        if kind == "event" and (m["level"] in ("alert", "ack", "dispatch") or m["text"].startswith("Incident closed")):
            if m["level"] == "alert" and ts > messages[10]["ts"]:
                out.append({"t": "event", "ts": ts, "level": "ok",
                            "text": "Checkpoint 4/6 · Transfer pump P-14 · Bearing temperature 54.0 °C · normal"})
            continue
        m = shift(m, -gap) if ts >= cut_to else copy.deepcopy(m)
        if kind == "event":
            m["text"] = m["text"].replace("Support vibration 5.6 mm/s · out of band · work order recommended", "Support vibration 2.3 mm/s · normal")
            m["text"] = m["text"].replace("2 findings", "0 findings")
            if m["level"] == "warn":
                m["level"] = "ok"
        elif kind == "report":
            m.update({"incident": "", "responseSec": 0.0, "resolveSec": 0.0, "normal": 6, "anomalies": 0, "evidence": 0})
        elif kind == "state":
            m["alert"], m["card"] = copy.deepcopy(blank_alert), copy.deepcopy(blank_card)
            for sensor in m["sensors"]:
                if sensor["label"] == "HC gas":
                    sensor["v"] = min(sensor["v"], 0.5)
                elif sensor["label"] == "H2S":
                    sensor["v"] = min(sensor["v"], 0.3)
                elif sensor["label"] == "Ambient":
                    sensor["v"] = min(sensor["v"], 34.7)
                sensor["warn"] = False
            for asset, (value, unit) in zip(m["assets"], [(None, ""), (None, ""), (None, ""), (54.0, "°C"), (None, ""), (2.3, "mm/s"), (25.2, "V")]):
                asset["s"], asset["o"], asset["sel"] = 0, 0, False
                if value is not None:
                    wobble = (R.parse_value(asset["value"])[0] or 0) % 0.2
                    asset["value"] = "%.1f %s" % (value + round(wobble, 1), unit)
            pump, rack = m["cps"][3], m["cps"][5]
            if pump["s"] >= 4 or (m["cp"] > 3 and pump["s"] < 3) or m["phase"] in ("RETURN", "COMPLETE"):
                pump.update({"s": 3, "v": "54.0 °C"})
            if rack["s"] >= 4:
                rack.update({"s": 3, "v": "2.3 mm/s"})
            if m["phase"] == "INSPECT" and m["cp"] == 3:
                if m["reading"] != "acquiring":
                    m["reading"] = "54.0 °C"
                if m["scan"] > 0.9:
                    pump.update({"s": 3, "v": "54.0 °C"})
                    m["verdict"], m["reading"] = "Within band 30–75 °C", "54.0 °C"
            if m["phase"] == "INSPECT" and m["cp"] == 5:
                if m["reading"] != "acquiring" and m["reading"]:
                    m["reading"] = "2.3 mm/s"
                if m["verdict"].startswith("OUT OF BAND"):
                    m["verdict"] = "Within band 0–4.5 mm/s"
            m["done"] = sum(1 for c in m["cps"][:6] if c["s"] >= 3)
        out.append(m)
    return out


def variant_operator(messages):
    """After the last checkpoint the operator takes over for 21 s: opens a work order on the transfer gallery,
    has it serviced and verified, looks at the charging dock, flags it and photographs it."""
    at = next(i for i, m in enumerate(messages) if m.get("t") == "event" and m["text"].startswith("All checkpoints visited"))
    head, tail = messages[:at + 1], messages[at + 1:]
    base = copy.deepcopy(next(m for m in tail if m["t"] == "state"))
    t0, length = base["ts"], 21000
    rack_card = dict(base["card"], open=True, instrument=True, onRoute=True, id="RACK-P203", label="Transfer gallery P-203",
                     metric="Support vibration", unit="mm/s", value="5.6 mm/s", band="0–4.5 mm/s", statusText="OUT OF BAND",
                     check="Compare the vibration trend with the marked support reference.", task="Simulate correction of the support alignment.",
                     status=1, order=0, orderId="", orderText="No work order", v=5.6, min=0.0, max=4.5, trend=[], log=[])
    dock_card = dict(rack_card, onRoute=False, id="DOCK-D01", label="Rover charging dock", metric="Charging voltage", unit="V", value="23.2 V",
                     band="24–27 V", check="Compare dock output and nominal charging range.", task="Simulate servicing the charging contact.", v=23.2, min=24.0, max=27.0)

    def tweak(state, t):
        """State of the world t ms into the manual spell (and after it, t >= length)."""
        state["cps"][5] = {"s": 5, "v": "2.3 mm/s"} if t >= 18000 else state["cps"][5]
        rack, dock = state["assets"][5], state["assets"][6]
        rack["o"] = 4 if t >= 18000 else 3 if t >= 14000 else 2 if t >= 5000 else 1 if t >= 3000 else 0
        if t >= 14000:
            rack["value"], rack["s"] = "2.3 mm/s", 0
        dock["flag"] = t >= 9000
        for asset in state["assets"]:
            asset["sel"] = False
        if 2000 <= t < 8000 or 14000 <= t < 19500:
            state["card"] = dict(rack_card, order=rack["o"], orderId="WO-002" if rack["o"] else "", value=rack["value"], status=rack["s"],
                                 statusText="NORMAL" if rack["s"] == 0 else "OUT OF BAND", v=R.parse_value(rack["value"])[0])
            rack["sel"] = True
        elif 8000 <= t < 14000:
            state["card"] = dict(dock_card, flagged=dock["flag"])
            dock["sel"] = True
        return state

    block = []
    for t in range(0, length, 500):
        state = copy.deepcopy(base)
        state.update({"ts": t0 + t, "elapsed": base["elapsed"] + t / 1000, "n": base["n"] + t // 16, "phase": "RETURN", "spd": 0.0,
                      "mode": "MANUAL" if 1000 <= t < 20000 else "AUTO",
                      "status": "Manual control · drive back to the dock, or switch to autonomous" if 1000 <= t < 20000 else base["status"]})
        block.append(tweak(state, t))
    event = lambda t, level, text: {"t": "event", "ts": t0 + t, "level": level, "text": text}
    block += [
        event(1000, "info", "Operator took manual control of TATWEER ROVER R-01"),
        event(3000, "ack", "WO-002 opened · Transfer gallery P-203 · Compare the vibration trend with the marked support reference."),
        event(5000, "dispatch", "WO-002 · service started · Transfer gallery P-203 · Simulate correction of the support alignment."),
        event(9000, "warn", "Flagged for follow-up · Rover charging dock"),
        {"t": "snapshot", "id": "E-003", "ts": t0 + 10000, "caption": "Rover charging dock · 23.2 V", "alert": "", "url": "/snapshots/20261127-185020_E-003.jpg"},
        event(10001, "evidence", "Evidence E-003 captured · Rover charging dock · 23.2 V"),
        event(11000, "info", "Camera source · robot thermal"),
        event(14000, "dispatch", "WO-002 · service complete · Transfer gallery P-203 · send the robot to verify"),
        event(18000, "ok", "WO-002 closed · Transfer gallery P-203 verified at 2.3 mm/s"),
        {"t": "snapshot", "id": "E-004", "ts": t0 + 18040, "caption": "Verification · Transfer gallery P-203 · 2.3 mm/s", "alert": "", "url": "/snapshots/20261127-184911_E-002.jpg"},
        event(20000, "info", "Autonomous patrol engaged"),
    ]
    block.sort(key=lambda m: (m["ts"], m["t"] != "event" and m["t"] != "snapshot"))
    rest = []
    for m in tail:
        m = shift(m, length)
        if m["t"] == "state":
            tweak(m, length + 1)
            m["card"] = copy.deepcopy(base["card"])
        elif m["t"] == "report":
            m["evidence"] = 4
        rest.append(m)
    return head + block + rest


# ------------------------------------------------------------------------------------------------ checks

def check_record(mission, fixture, pump_changes=(1, 2, 0)):
    report = next(m for m in fixture if m["t"] == "report")
    site = next(m for m in fixture if m["t"] == "site")
    last_event = [m for m in fixture if m["t"] == "event"][-1]
    summary = mission["summary"]

    check(mission["status"] == "complete", "mission should be complete")
    check(re.fullmatch(r"ADNOC-\d{8}-\d{6}", mission["id"]), "id format: " + mission["id"])
    check(mission["site"]["name"] == report["site"] and mission["mission"] == report["mission"] and mission["robot"] == report["robot"], "names")

    # every checkpoint of the route, in route order, with a result
    route = [c for c in mission["checkpoints"] if c["on_route"]]
    check([c["id"] for c in route] == [c["id"] for c in site["checkpoints"]], "checkpoints in route order")
    check(len(route) == report["checkpoints"], "checkpoint count")
    for c in route:
        check(c["results"] and c["results"][0]["ts"], "checkpoint %s has a timed result" % c["id"])
        check(c["results"][0]["reading"], "checkpoint %s has a reading" % c["id"])
        asset = next(a for a in mission["assets"] if a["id"] == c["id"])
        check(asset["band"] and asset["band"]["max"] > asset["band"]["min"], "checkpoint %s has its allowed band" % c["id"])
    times = [c["results"][0]["ts"] for c in route]
    check(times == sorted(times), "checkpoints were inspected in route order")

    # the robot's own totals
    check(summary["checkpoints_total"] == report["checkpoints"], "total")
    check(summary["checkpoints_normal"] == report["normal"], "normal: %s vs %s" % (summary["checkpoints_normal"], report["normal"]))
    check(summary["checkpoint_findings"] == report["anomalies"], "anomalies")
    check(len(mission["evidence"]) == report["evidence"], "evidence: %d vs %d" % (len(mission["evidence"]), report["evidence"]))
    check(mission["duration_s"] == report["duration"], "duration")
    check(mission["distance_m"] == report["distance"], "distance")
    check(abs(mission["battery"]["end"] - report["battery"]) < 0.01, "battery at the end")
    check(abs((mission["ended"] - mission["started"]) / 1000 - report["duration"]) < 1.5, "start and end agree with the duration")
    check(95 < mission["battery"]["start"] <= 96, "battery at the start")
    check(mission["events"][-1]["text"] == last_event["text"], "the closing event is in the log")
    check(all(a["ts"] <= b["ts"] for a, b in zip(mission["events"], mission["events"][1:])), "log in time order")
    check(all(e["ts"] >= mission["started"] - 1000 for e in mission["events"]), "no event of an earlier mission leaked in")

    # alert timeline
    check(len(mission["alerts"]) == 1, "one alert")
    alert = mission["alerts"][0]
    check(alert["title"] == report["incident"], "alert title")
    check(list(alert["steps"]) and set(alert["steps"]) == set(R.ALERT_ORDER), "all five steps recorded: %s" % list(alert["steps"]))
    stamps = [alert["steps"][key]["ts"] for key in R.ALERT_ORDER]
    check(stamps == sorted(stamps) and len(set(stamps)) == 5, "alert timeline ordered")
    check(all(alert["steps"][key]["source"] == "event" for key in R.ALERT_ORDER), "alert steps timed by their events")
    check(alert["response_s"] == report["responseSec"], "response time")
    check(abs((stamps[1] - stamps[0]) / 1000 - report["responseSec"]) < 0.2, "acknowledged step agrees with the response time")
    check(round((stamps[4] - stamps[0]) / 1000) == report["resolveSec"], "resolve time")
    check(summary["response_s"] == report["responseSec"] and round(summary["resolve_s"]) == report["resolveSec"], "summary times")
    check(alert["steps"]["acknowledged"]["by"] == "auto" and alert["steps"]["dispatched"]["by"] == "auto", "automatic response recognised")
    check(alert["detected_value"] == "96 °C" and alert["final_value"] == "54 °C" and alert["limit"] == "75 °C", "alert readings")
    check(alert["asset_id"] == "PUMP-P14", "alert asset")

    # findings, work orders, assets, control
    findings = R.mission_findings(mission)
    check([f["asset_id"] for f in findings] == ["PUMP-P14", "RACK-P203", "DOCK-D01"], "findings by severity: %s" % [f["asset_id"] for f in findings])
    check([f["status"] for f in findings] == ["resolved", "out_of_band", "out_of_band"], "finding status")
    check(summary["outcome"] == "Completed — 1 incident resolved, 2 readings out of band", summary["outcome"])
    check(len(mission["work_orders"]) == 1 and mission["work_orders"][0]["id"] == "WO-001" and mission["work_orders"][0]["state"] == 4
          and not mission["work_orders"][0]["id_inferred"], "incident work order")
    check(len(mission["assets"]) == 7 and sum(1 for a in mission["assets"] if not a["on_route"]) == 1, "seven assets, one off route")
    for asset in mission["assets"]:
        check(2 <= len(asset["trend"]) <= 160, "trend of %s is down-sampled: %d points" % (asset["id"], len(asset["trend"])))
    pump = next(a for a in mission["assets"] if a["id"] == "PUMP-P14")
    check(tuple(c["to"] for c in pump["status_changes"]) == tuple(pump_changes), "pump status changes: %s" % [c["to"] for c in pump["status_changes"]])
    check(pump["max"] >= 96 and pump["min"] <= 54.5, "pump range")
    check(mission["control"]["manual_s"] == 0 and mission["control"]["auto_s"] > 140, "autonomous throughout")
    check(len(mission["evidence"]) == 2 and all(e["asset_id"] == "PUMP-P14" and e["auto"] for e in mission["evidence"]), "evidence linked to the pump")
    check(60 < len(mission["track"]) < 400, "track down-sampled: %d points" % len(mission["track"]))
    size = len(json.dumps(mission))
    check(size < 160_000, "the record stays small: %d bytes" % size)


SECTIONS = ("Executive summary", "Findings", "Prioritised action plan", "Inspection results by checkpoint", "AI insights and early warning",
            "Since last patrol", "Maintenance work orders", "Asset condition overview", "Evidence", "Mission log", "Sign-off")


def check_html(html, mission, expect_pictures=True):
    check("Digital twin demonstration — simulated site and readings" in html, "digital twin line")
    check("Robotic Inspection Report" in html and mission["id"] in html, "title and id")
    check(not re.search(r'(?:src|href)\s*=\s*["\'](?!data:)[^"\'#]', html), "no external resources")
    check("<script" not in html and "<link" not in html, "no scripts or linked style sheets")
    for c in mission["checkpoints"]:
        if c["on_route"]:
            check(c["id"] in html and c["label"] in html, "checkpoint %s in the report" % c["id"])
    for heading in SECTIONS:
        check(">%s</h2>" % heading in html, "section: " + heading)
    numbers = [int(n) for n in re.findall(r'<h2><span class="n">(\d+)</span>', html)]
    check(numbers == list(range(1, len(numbers) + 1)), "sections numbered in order: %s" % numbers)
    check("Prepared by" in html and "Reviewed by" in html, "sign-off block")
    check(not re.search(r">\s*(None|nan|inf)\s*<", html) and "{{" not in html, "no unrendered or empty values")
    if expect_pictures and all((SNAPSHOTS / e["file"]).exists() for e in mission["evidence"] if e.get("file")):
        check(html.count("data:image/jpeg;base64,") >= len(mission["evidence"]), "evidence pictures embedded")


def pdf_text(path):
    if not shutil.which("pdftotext"):
        return None
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout


def to_png(pdf, out_dir):
    if not shutil.which("pdftoppm"):
        return []
    for old in out_dir.glob(pdf.stem + "-p-*.png"):
        old.unlink()
    subprocess.run(["pdftoppm", "-r", "110", "-png", str(pdf), str(out_dir / (pdf.stem + "-p"))], check=True)
    return sorted(out_dir.glob(pdf.stem + "-p-*.png"))


async def produce(name, mission, out, make_pdf, make_png):
    html = R.render_html(mission, SNAPSHOTS, ASSETS)
    html_path = out / (name + ".html")
    html_path.write_text(html, encoding="utf-8")
    paths = [html_path]
    if make_pdf:
        pdf_path = await R.render_pdf(mission, out / (name + ".pdf"), SNAPSHOTS, ASSETS, html=html, force=True)
        check(pdf_path.stat().st_size > 20_000 and pdf_path.read_bytes()[:5] == b"%PDF-", name + ": a PDF was written")
        text = pdf_text(pdf_path)
        if text is not None:
            pages = text.count("\f")
            check("Page 1 of %d" % pages in text, "%s: page x of y in the footer (%d pages)" % (name, pages))
            check(text.count(mission["id"]) >= pages, name + ": mission id in the running footer of every page")
            check("Robotic Inspection Report" in text and "Sign-off" in text, name + ": first and last section printed")
        paths.append(pdf_path)
        if make_png:
            paths += to_png(pdf_path, out)
    return html, paths


def as_found(mission):
    return {aid: a["found"] for aid, a in R._previous_summary(mission)["assets"].items() if a["found"] is not None}


# ------------------------------------------------------------------------------------------------ the test

async def main(argv):
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else DEFAULT_OUT
    make_pdf, make_png = "--no-pdf" not in argv, "--no-png" not in argv
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("data*")):
        shutil.rmtree(old, ignore_errors=True)
    fixture = load()
    produced, timings = {}, {}

    # 1 · the recording as it is: no vision, no insights, first patrol of the site
    recorder, ready = feed(fixture, out / "data")
    check(len(ready) == 1, "exactly one mission completes in the fixture, got %d" % len(ready))
    done = ready[0]
    check(done["t"] == "report_ready" and done["url"] == "/report/" + done["id"] and done["pdf"] == done["url"] + ".pdf", "report_ready shape")
    check(recorder.current() is None, "nothing in progress after completion")
    listing = recorder.list_missions()
    check(len(listing) == 1 and set(listing[0]) == {"id", "site", "started", "ended", "status", "findings"}, "mission list: %s" % listing)
    check(listing[0]["id"] == done["id"] and listing[0]["status"] == "complete" and listing[0]["findings"] == 3, "mission list row")
    stored = json.loads((out / "data" / "missions" / (done["id"] + ".json")).read_text(encoding="utf-8"))
    check(stored == recorder.get(done["id"]), "the stored record is the one in memory")
    check(done["summary"] == stored["summary"], "report_ready carries the stored summary")
    check_record(stored, fixture)
    check(stored["insights"] is None and stored["previous"] is None and stored["vision"] == {}, "no AI data, no earlier patrol")
    check(stored["summary"]["early_warning_s"] is None and stored["summary"]["highest_risk"] is None and stored["summary"]["previous"] is None, "summary without AI")
    check(R.MissionRecorder(out / "data", insights=False).list_missions() == listing, "a new recorder lists the stored mission")
    R.USE_INSIGHTS_MODULE = False          # as on a workstation without gateway/insights.py
    t = time.perf_counter()
    html, produced["plain"] = await produce(done["id"] + "-plain", stored, out, make_pdf, make_png)
    timings["first PDF, Chrome started"] = (time.perf_counter() - t) * 1000
    check_html(html, stored)
    for text in ("Completed — 1 incident resolved, 2 readings out of band", "WO-001", "18:48:38", "Maintenance crew M-2", "5.0 s",
                 "No AI insights were received during this mission", "No AI vision data was received", "This is the first recorded patrol of ADNOC Refinery"):
        check(text in html, "plain report mentions " + text)
    R.USE_INSIGHTS_MODULE = True
    if REAL_INSIGHTS:
        # gateway/insights.py is installed: the AI section of a record without insights is computed from its readings
        derived = R.insights_from_record(stored)
        check(derived and derived["source"] == "report" and len(derived["assets"]) == 7 and derived["count"] > 20, "insights computed from the record")
        check(stored["insights"] is None, "the record itself is not changed")
        check(not R.early_warnings(R.with_insights(stored)), "an asset out of band from the start was not 'warned' about")
        html, produced["plain, AI computed from the record"] = await produce(done["id"] + "-plain-derived", stored, out, make_pdf, make_png)
        check_html(html, stored)
        check("run for this report on the readings kept with the mission" in html and "site health" in html, "derived insights are labelled as such")
    plan = R.action_plan(stored)
    check([(a["asset_id"], a["priority"], a["owner"]) for a in plan] == [("PUMP-P14", "P2", "Maintenance crew M-2"), ("RACK-P203", "P2", "Maintenance"),
                                                                        ("DOCK-D01", "P2", "Operations")], "plan without AI: %s" % [(a["asset_id"], a["priority"], a["owner"]) for a in plan])
    check([a["ref"] for a in plan] == ["A1", "A2", "A3"] and all(a["status"] == "Open" for a in plan), "plan references")

    # 2 · the same patrol with vision and insights, two hours earlier: the first patrol of the site in its history
    history = out / "data_history"
    first_msgs = enrich(fixture, move_ms=-2 * HOUR, offsets={"HX-E08": -0.9, "TANK-T101": 2.8, "RACK-P203": -0.5, "DOCK-D01": 0.2}, pump=(66.0, 0.08))
    recorder, ready = feed(first_msgs, history)
    check(len(ready) == 1, "the earlier patrol completes")
    first = recorder.get(ready[0]["id"])
    check(first["id"] == "ADNOC-20261127-164747" and first["previous"] is None, "the earlier patrol has no previous one: %s" % first["id"])
    check(first["insights"]["source"] == "gateway" and first["insights"]["count"] > 50, "insights kept: %s" % first["insights"]["count"])
    html, produced["noprevious"] = await produce(first["id"] + "-noprevious", first, out, make_pdf, make_png)
    check_html(html, first)
    check("This is the first recorded patrol of ADNOC Refinery" in html and "Warned" in html, "first patrol: no comparison, an early warning")

    # 3 · the next patrol of the site, compared with that one
    msgs = enrich(fixture, drift={"TANK-T101": 0.05}, previous={"id": first["id"], "values": as_found(first)})
    recorder, ready = feed(msgs, history)
    check(len(ready) == 1, "the next patrol completes")
    final = recorder.get(ready[0]["id"])
    check_record(final, fixture, pump_changes=(0, 1, 2, 0))
    check(final["previous"]["id"] == first["id"] and final["previous"]["status"] == "complete", "compared with the earlier patrol")
    pump_ins = final["insights"]["assets"]["PUMP-P14"]
    warn = pump_ins["warning"]
    alarm_ts = final["alerts"][0]["steps"]["detected"]["ts"]
    check(warn and warn["basis"] == "forecast" and warn["forecast"]["limit"] == 75, "the pump's rise was forecast: %s" % warn)
    warnings = R.early_warnings(final)
    check(len(warnings) == 1 and warnings[0]["kind"] == "alarm" and warnings[0]["asset_id"] == "PUMP-P14", "one early warning: %s" % warnings)
    lead = warnings[0]["lead_s"]
    check(40 <= lead <= 52 and abs(lead - (alarm_ts - warn["ts"]) / 1000) < 0.01, "warned %.1f s before the alarm" % lead)
    check(warnings[0]["exit_ts"] and warn["ts"] < warnings[0]["exit_ts"] < alarm_ts, "the reading left its band between warning and alarm")
    check(final["summary"]["early_warning_s"] == round(lead, 1), "early warning in the summary")
    check(pump_ins["risk_changes"] and pump_ins["risk_changes"][-1]["to"] == "low" and pump_ins["max_risk"]["risk"] == "critical", "pump risk history")
    check(all(len(r["series"]) <= 91 for r in final["insights"]["assets"].values()), "insight history down-sampled")
    detections = final["vision"]["detections"]
    check(detections["hotspot|PUMP-P14"]["conf_max"] == 0.97 and detections["hotspot|PUMP-P14"]["value"] == "96 °C", "hot spot seen with its reading")
    check("vapour|Vapour" in detections and final["vision"]["frames"] > 200, "vapour seen; every state sampled")
    shots = {e["id"]: e for e in final["evidence"]}
    check(shots["E-001"]["vision_source"] == "snapshot" and len(shots["E-001"]["vision"]) == 3, "detections sent with the detection frame")
    check(shots["E-002"]["vision_source"] == "state" and shots["E-002"]["vision"][0]["id"] == "PUMP-P14", "the verification frame takes the state's detections")
    since = R.since_last(final)
    rows = {r["id"]: r for r in since["rows"]}
    check(abs(rows["RACK-P203"]["delta"] - 0.5) < 1e-6 and 2.5 < rows["TANK-T101"]["delta"] < 4.5 and abs(rows["PUMP-P14"]["delta"]) < 1e-6,
          "changes since the earlier patrol: %s" % {k: r["delta"] for k, r in rows.items()})
    check(since["biggest"]["id"] == "RACK-P203" and rows["DOCK-D01"]["how"] == "monitored", "largest change: %s" % since["biggest"]["id"])
    check(final["summary"]["previous"] == {"id": first["id"], "findings": 3, "response_s": 5.0}, "previous in the summary: %s" % final["summary"]["previous"])
    plan = R.action_plan(final)
    check([(a["asset_id"], a["priority"], a["basis"]) for a in plan] == [("TANK-T101", "P1", "insights"), ("PUMP-P14", "P2", "incident"), ("RACK-P203", "P2", "finding"),
                                                                        ("DOCK-D01", "P2", "finding")], "plan: %s" % [(a["asset_id"], a["priority"], a["basis"]) for a in plan])
    check("forecast to reach 80 % in" in plan[0]["action"] and plan[0]["owner"] == "Operations", "an action from the AI forecast alone: %s" % plan[0]["action"])
    check(final["summary"]["actions"] == {"P1": 1, "P2": 3, "P3": 0} and final["summary"]["highest_risk"]["risk"] == "high", "plan and risk in the summary: %s" % final["summary"])
    dock = next(a for a in final["assets"] if a["id"] == "DOCK-D01")
    check(dock["band"] and dock["band"]["text"] == "24–27 V", "the off-route asset's band, now sent by the robot: %s" % dock["band"])
    check(final["insights"]["site_health"] is not None and final["insights"]["min_site_health"]["value"] <= final["insights"]["site_health"], "site health kept")
    R._PICTURES.clear()
    R._HTML_CACHE.clear()
    R._env = None
    t = time.perf_counter()
    html = R.render_html(final, SNAPSHOTS, ASSETS)
    timings["HTML, cold (template compiled, pictures scaled)"] = (time.perf_counter() - t) * 1000
    R._HTML_CACHE.clear()
    t = time.perf_counter()
    html = R.render_html(final, SNAPSHOTS, ASSETS)
    timings["HTML, warm (pictures already scaled)"] = (time.perf_counter() - t) * 1000
    t = time.perf_counter()
    check(R.render_html(final, SNAPSHOTS, ASSETS) is html, "an unchanged mission is not rendered twice")
    timings["HTML, unchanged mission (cache)"] = (time.perf_counter() - t) * 1000
    html, produced["final"] = await produce(final["id"], final, out, make_pdf, make_png)
    check_html(html, final)
    for text in ("AI vision: hot spot 0.97, vapour 0.91, Transfer pump P-14 0.95", "Warned 4", "before the alarm", "Compared with the previous patrol on 27 November, 16:47",
                 "the largest change since the last patrol was Transfer gallery P-203 support vibration, up 0.5 mm/s", "Original frame unaltered",
                 'class="boxes"', "Hot spot 0.97 · 96 °C", "Dashed: the AI forecast", "AI early warning", "Prioritised action plan", "A1", "Maintenance crew M-2"):
        check(text in html, "final report mentions " + text)

    # what counts as an early warning: a forecast, or the risk rising from a lower level; not an asset rated high from the start
    def assessed(risks, forecast=None):
        probe = copy.deepcopy(final)
        probe["insights"] = None
        for n, risk in enumerate(risks):
            R._take_insights(probe, {"ts": probe["started"] + 10000 + n * 4000, "assets": [
                {"id": "PUMP-P14", "label": "Transfer pump P-14", "unit": "°C", "value": 70 + n, "health": 50 - 10 * n, "risk": risk, "trend": "rising",
                 "rate": 6.0, "per": "min", "forecast": forecast, "anomaly": 0.1}], "ranking": ["PUMP-P14"]}, "gateway")
        return probe
    raised = R.early_warnings(assessed(["low", "medium", "high"]))
    check(len(raised) == 1 and raised[0]["basis"] == "risk" and raised[0]["from"] == "medium" and 30 < raised[0]["lead_s"] < 35, "risk raised before the alarm: %s" % raised)
    check(not R.early_warnings(assessed(["high", "high", "critical"])), "rated high from the first assessment: not an early warning")
    check(not R.early_warnings(assessed(["low", "low"], forecast={"limit": 75, "which": "max", "seconds": 120, "conf": 0.3})), "a forecast of low confidence does not warn")
    check(len(R.early_warnings(assessed(["low", "low"], forecast={"limit": 75, "which": "max", "seconds": 120, "conf": 0.7}))) == 1, "a confident forecast does")
    older = assessed(["low", "medium", "high"])
    del older["insights"]["assets"]["PUMP-P14"]["warning"]["from"]          # as written by the first schema-2 recorder
    check(len(R.early_warnings(older)) == 1 and R.early_warnings(older)[0]["from"] == "medium", "older records: the risk history tells where it rose from")
    html = R.render_html(assessed(["low", "medium", "high"]), SNAPSHOTS, ASSETS)
    check("raised the risk on Transfer pump P-14 from medium to high" in html and "The AI insights raised the risk on Transfer pump P-14 to high" in html, "risk-based warning worded as such")

    # 4 · caching and render times
    if make_pdf:
        path = out / (final["id"] + ".pdf")
        R._HTML_CACHE.clear()
        await R.close_browser()
        t = time.perf_counter()
        await R.render_pdf(final, path, SNAPSHOTS, ASSETS, force=True)
        timings["PDF, cold (Chrome start, HTML and print)"] = (time.perf_counter() - t) * 1000
        cold = R.render_stats(final["id"])
        check(not cold["cached"] and cold["pdf_ms"] > 0, "cold render: %s" % cold)
        stamp = path.stat().st_mtime_ns
        t = time.perf_counter()
        await R.render_pdf(final, path, SNAPSHOTS, ASSETS)
        timings["PDF, unchanged mission (cache)"] = (time.perf_counter() - t) * 1000
        check(R.render_stats(final["id"])["cached"] and path.stat().st_mtime_ns == stamp, "an unchanged mission's PDF is served from the cache")
        t = time.perf_counter()
        await R.render_pdf(final, path, SNAPSHOTS, ASSETS, force=True)
        timings["PDF, warm (Chrome running, HTML cached)"] = (time.perf_counter() - t) * 1000
        changed = copy.deepcopy(final)
        changed["flags"].append({"ts": changed["ended"] + 5000, "label": "Valve manifold V-107", "on": True, "asset_id": "VALVE-V107"})
        t = time.perf_counter()
        await R.render_pdf(changed, path, SNAPSHOTS, ASSETS)
        timings["PDF, changed mission (HTML and print)"] = (time.perf_counter() - t) * 1000
        check(not R.render_stats(final["id"])["cached"] and path.stat().st_mtime_ns != stamp, "a changed mission is rendered again")
        meta = json.loads(path.with_name(path.name + ".json").read_text())
        check(meta["version"] == R.mission_version(changed, SNAPSHOTS, ASSETS) and meta["total_ms"] > 0, "the sidecar names the version and the time")
        results = await asyncio.gather(*[R.render_pdf(final, out / "concurrent.pdf", SNAPSHOTS, ASSETS) for _ in range(3)])
        check(len(set(results)) == 1 and (out / "concurrent.pdf").exists(), "simultaneous requests share one render")

    # 5 · interim: that patrol at 40 % of its stream, with the earlier patrol on record
    interim_dir = out / "data_interim"
    shutil.copytree(history, interim_dir)
    (interim_dir / "missions" / (final["id"] + ".json")).unlink()
    cut = int(len(msgs) * 0.4)
    recorder, ready = feed(msgs, interim_dir, limit=cut)
    check(not ready, "no mission completes in the first 40 %")
    interim = recorder.current()
    check(interim and interim["status"] == "in_progress" and interim["ended"] is None, "a mission is in progress")
    check(recorder.list_missions()[0]["status"] == "in_progress" and recorder.list_missions()[0]["ended"] is None, "listed as in progress")
    check(interim["summary"]["checkpoints_done"] == 4 and interim["alerts"][0]["state"] == "ACKNOWLEDGED", "interim state: %s" % interim["summary"])
    check(interim["previous"]["id"] == first["id"], "the interim report compares with the earlier patrol")
    plan = R.action_plan(interim)
    check(plan[0]["priority"] == "P1" and plan[0]["asset_id"] == "PUMP-P14" and plan[0]["status"] == "Acknowledged", "open incident first: %s" % plan[0])
    html, produced["interim"] = await produce(interim["id"] + "-interim", interim, out, make_pdf, make_png)
    check_html(html, interim)
    check("Interim" in html and "In progress — 4 of 6 checkpoints inspected" in html and "the highest risk is Transfer pump P-14 (critical" in html, "interim wording")
    recorder.flush()
    again = R.MissionRecorder(interim_dir, strict=True, insights=False)      # the gateway restarts in the middle of the mission
    for message in [msgs[1]] + msgs[cut:]:
        last = again.observe(copy.deepcopy(message)) or None
        ready += [last] if last else []
    check(len(ready) == 1 and ready[0]["id"] == interim["id"], "a restarted recorder resumes the same mission")
    resumed = again.get(interim["id"])
    check(resumed["summary"]["checkpoints_done"] == 6 and resumed["previous"]["id"] == first["id"], "and finishes it as one record")

    # 6 · the interim report at any moment of the stream
    recorder = R.MissionRecorder(out / "data_moments", strict=True, insights=False)
    shutil.copytree(history / "missions", out / "data_moments" / "missions", dirs_exist_ok=True)
    (out / "data_moments" / "missions" / (final["id"] + ".json")).unlink()
    renders, slowest, total = 0, 0.0, 0.0
    for n, message in enumerate(msgs):
        recorder.observe(copy.deepcopy(message))
        if n % 9 == 0 or message.get("t") in ("mission", "report", "snapshot"):
            current = recorder.current()
            if current:
                t = time.perf_counter()
                html = R.render_html(current, SNAPSHOTS, ASSETS)
                spent = (time.perf_counter() - t) * 1000
                slowest, total, renders = max(slowest, spent), total + spent, renders + 1
                check("Digital twin demonstration" in html and "Sign-off" in html, "interim report at message %d" % n)
    check(renders > 30, "interim rendered at %d moments" % renders)
    bare = R.MissionRecorder(out / "data_bare", strict=True, insights=False)      # and with nothing but the robot's stream
    for n, message in enumerate(fixture):
        bare.observe(copy.deepcopy(message))
        current = bare.current()
        if current and n % 12 == 0:
            html = R.render_html(current, SNAPSHOTS, ASSETS)
            check("Digital twin demonstration" in html and "Sign-off" in html and ">None<" not in html, "bare interim report at message %d" % n)
    timings["interim HTML, mean over %d moments" % renders] = total / renders
    timings["interim HTML, slowest moment"] = slowest

    # 7 · a quiet patrol: no alert, every reading inside its band, vision and insights on
    quiet = enrich(variant_no_findings(fixture), pump=None)
    recorder, ready = feed(quiet, out / "data_nofindings")
    check(len(ready) == 1, "the quiet mission completes")
    mission = recorder.get(ready[0]["id"])
    check(mission["summary"]["findings"] == 0 and not mission["alerts"] and not mission["work_orders"], "no findings: %s" % mission["summary"])
    check(mission["summary"]["outcome"] == "Completed — no findings" and mission["summary"]["checkpoints_normal"] == 6, mission["summary"]["outcome"])
    check(not R.early_warnings(mission) and not R.action_plan(mission), "no warning, no action")
    html, produced["nofindings"] = await produce(mission["id"] + "-nofindings", mission, out, make_pdf, make_png)
    check_html(html, mission)
    check("No findings." in html and "Incident record" not in html and "No work orders were raised" in html and "No actions are required" in html
          and "No early warning" in html, "empty sections say so")

    # 8 · operator in the loop (no vision, no insights)
    busy = variant_operator(fixture)
    recorder, ready = feed(busy, out / "data_operator")
    check(len(ready) == 1, "the operator mission completes")
    mission = recorder.get(ready[0]["id"])
    orders = {wo["id"]: wo for wo in mission["work_orders"]}
    check(set(orders) == {"WO-001", "WO-002"} and orders["WO-002"]["state"] == 4, "work orders: %s" % list(orders))
    check([s["key"] for s in sorted(orders["WO-002"]["steps"], key=lambda s: s["ts"])] == ["opened", "service_started", "service_complete", "closed"], "work order steps")
    check(orders["WO-002"]["asset_id"] == "RACK-P203" and orders["WO-002"]["origin"] == "control room", "work order asset and origin")
    check(mission["control"]["manual_s"] > 15 and len(mission["control"]["segments"]) == 3, "manual spell recorded: %s" % mission["control"])
    dock = next(a for a in mission["assets"] if a["id"] == "DOCK-D01")
    check(dock["flagged"] and dock["band"] and dock["band"]["text"] == "24–27 V", "dock flagged, band learnt from the card")
    shots = {e["id"]: e for e in mission["evidence"]}
    check(len(shots) == 4 and not shots["E-003"]["auto"] and shots["E-004"]["auto"] and shots["E-003"]["asset_id"] == "DOCK-D01", "operator photograph recognised")
    findings = R.mission_findings(mission)
    check([(f["asset_id"], f["status"]) for f in findings] == [("PUMP-P14", "resolved"), ("DOCK-D01", "out_of_band"), ("RACK-P203", "resolved")],
          "findings: %s" % [(f["asset_id"], f["status"]) for f in findings])
    check([(a["asset_id"], a["priority"]) for a in R.action_plan(mission)] == [("PUMP-P14", "P2"), ("DOCK-D01", "P2"), ("RACK-P203", "P3")], "plan with a corrected reading")
    rack = next(c for c in mission["checkpoints"] if c["id"] == "RACK-P203")
    check([r["state"] for r in rack["results"]] == [6, 5], "gallery found out of band, then verified")
    html, produced["operator"] = await produce(mission["id"] + "-operator", mission, out, make_pdf, make_png)
    check_html(html, mission, expect_pictures=False)
    check("Image file not available" in html and "WO-002" in html and "Control mode over the mission" in html, "operator report content")

    # 9 · a mission cut short by a restart, and a picture that arrives straight from the robot (base64, no url)
    cut = int(len(fixture) * 0.6)
    recorder, ready = feed(fixture, out / "data_aborted", limit=cut)
    aborted_id = recorder.current()["id"]
    stamp = max(m["ts"] for m in fixture[:cut] if "ts" in m)
    recorder.observe({"t": "snapshot", "id": "E-009", "ts": stamp + 200, "caption": "Storage vessel T-101 · 67.9 %", "alert": "",
                      "jpg": base64.b64encode(b"\xff\xd8\xff\xd9").decode(), "vision": [{"kind": "gauge", "id": "TANK-T101", "label": "Level gauge", "conf": 1.4, "box": [0.5, 0.5, 0.2, 0.1]}]})
    check(recorder.observe({"t": "mission", "site": "adnoc", "ts": stamp + 1000}) is None and not ready, "a restart completes nothing")
    listing = recorder.list_missions()
    check([row["status"] for row in listing] == ["in_progress", "aborted"] and listing[1]["id"] == aborted_id, "restart: %s" % listing)
    mission = recorder.get(aborted_id)
    check(mission["end_reason"] == "a new mission was started" and mission["summary"]["outcome"].startswith("Interrupted — 4 of 6"), mission["summary"]["outcome"])
    shot = mission["evidence"][-1]
    check(shot["id"] == "E-009" and shot["path"] and Path(shot["path"]).read_bytes() == b"\xff\xd8\xff\xd9" and shot["asset_id"] == "TANK-T101", "own copy of a raw picture")
    check(shot["vision"][0]["conf"] == 1.0 and shot["vision"][0]["box"] == [0.2, 0.1, 0.5, 0.5], "detections cleaned: %s" % shot["vision"])
    html = R.render_html(mission, SNAPSHOTS, ASSETS)
    (out / (aborted_id + "-aborted.html")).write_text(html, encoding="utf-8")
    produced["aborted"] = [out / (aborted_id + "-aborted.html")]
    check("Incomplete · mission interrupted" in html and "Not inspected" in html, "interrupted wording")

    # 10 · the recorder's own insights: gateway/insights.py's interface, used while the gateway sends none
    recorder, ready = feed(enrich(fixture, insights=False), out / "data_engine", insights=StandInEngine)
    mission = recorder.get(ready[0]["id"])
    check(mission["insights"]["source"] == "recorder" and R.early_warnings(mission), "insights computed by the recorder")
    recorder = R.MissionRecorder(out / "data_switch", strict=True, insights=StandInEngine)
    mixed = enrich(fixture)
    switch_at = next(i for i, m in enumerate(mixed) if m.get("t") == "insights" and m["ts"] > mixed[10]["ts"] + 30000)
    feed([m for m in mixed[:switch_at] if m.get("t") != "insights"] + mixed[switch_at:], None, recorder=recorder)
    mission = recorder.get(recorder.list_missions()[0]["id"])
    check(mission["insights"]["source"] == "gateway" and recorder._engine is None, "the gateway's insights replace the recorder's own")
    if REAL_INSIGHTS:
        # the real module, run live by the recorder on a stream without insights messages (a gateway that sends none)
        recorder, ready = feed(enrich(fixture, insights=False, drift={"TANK-T101": 0.05}), out / "data_real", insights="auto")
        mission = recorder.get(ready[0]["id"])
        ins = mission["insights"]
        check(ins and ins["source"] == "recorder" and len(ins["assets"]) == 7 and ins["site_health"] is not None, "gateway/insights.py run live by the recorder")
        check(all(r["last"]["risk"] in R.RISKS and r["last"]["health"] is not None for r in ins["assets"].values()), "its assessments are complete")
        html, produced["insights.py live in the recorder"] = await produce(mission["id"] + "-insightspy", mission, out, make_pdf, make_png)
        check_html(html, mission)
        check("run live on the mission" in html, "labelled as the recorder's own run")
        print("gateway/insights.py found: %d assessments kept; early warnings %s" % (ins["count"], [(w["kind"], round(w["lead_s"], 1), w["basis"]) for w in R.early_warnings(mission)]))
    else:
        print("gateway/insights.py is not installed: its paths were tested with a stand-in engine only")

    await R.close_browser()
    print("%d checks passed" % checks)
    print("\nrender times")
    for name, ms in timings.items():
        print("  %-50s %7.0f ms" % (name, ms))
    for name, paths in produced.items():
        print("\n%s" % name)
        for path in paths:
            print("  %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv)))
