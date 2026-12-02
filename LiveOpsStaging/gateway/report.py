#!/usr/bin/env python3
"""Tatweer Live Ops — mission recording and the structured inspection report.

Three public pieces, all independent of the gateway's networking code:

    MissionRecorder(data_dir)      feed it every robot message with observe(); it keeps what a report needs and
                                   persists each mission as <data_dir>/missions/<id>.json
    render_html(mission, ...)      one self-contained HTML page (inline CSS, images as data URIs)
    render_pdf(mission, out, ...)  the same page printed to A4 by Chromium (Playwright)

The recorder stores facts (what was read, when, by whom). Everything that is wording or presentation — the summary
sentences, the findings table, gauges and sparklines — is derived at render time by build_view(), so an interim
report of a mission in progress and the final report come from the same code.

AI and history (protocol sections 8 and 9):
    vision      state.vision is summarised per detected object; snapshot.vision is kept with each evidence frame and
                drawn over the photo in the report (the photo itself stays the original)
    insights    `insights` messages passed to observe() are kept per asset (last assessment, short history, risk
                changes, first early warning). When the gateway sends none, gateway/insights.py is used if it can be
                imported: live by the recorder, or at render time on the readings stored with the mission
                (insights_from_record). Without it the report says the AI insights are not available.
    previous    every mission keeps a summary of the site's previous patrol (since_last() compares the two)
    derived     early_warnings(m), action_plan(m), since_last(m), mission_summary(m)

Rendering is cached per mission version (mission_version()): render_html() keeps its last results, render_pdf()
re-prints only when the mission, this module, the template or an embedded picture changed, and one headless Chrome is
shared between PDFs. render_stats() gives the timings.

Command line (handy for checking a recording):
    report.py <messages.jsonl | mission.json> <out_dir> [--pdf]
"""
from __future__ import annotations

import asyncio
import base64
import copy
import datetime as _dt
import hashlib
import io
import json
import logging
import math
import os
import re
import sys
import time
from pathlib import Path

log = logging.getLogger("liveops.report")

SCHEMA = 2                 # 2: vision, insights and the previous patrol are kept with the mission (1 still loads)
HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "templates"
DEFAULT_SNAPSHOTS = Path.home() / ".local/share/TatweerXR/LiveOps/snapshots"
DEFAULT_ASSETS = HERE.parent / "web" / "assets"
ACCENT = "#1cabe6"

# Checkpoint state on the wire (SiteData.cs · CheckpointState.s)
CP_PENDING, CP_EN_ROUTE, CP_SCANNING, CP_NORMAL, CP_CRITICAL, CP_RESOLVED, CP_OUT_OF_BAND = range(7)
# Work order step on the wire (RobotSite.Assets.cs · Asset.order)
ORDER_TEXT = ["No work order", "Diagnosed · service required", "Service in progress",
              "Serviced · awaiting robot verification", "Verified · work order closed"]
ALERT_STEPS = [("ACTIVE", "detected"), ("ACKNOWLEDGED", "acknowledged"), ("DISPATCHED", "dispatched"),
               ("ON SCENE", "on_scene"), ("RESOLVED", "resolved")]
ALERT_STEP_OF = dict(ALERT_STEPS)
ALERT_ORDER = [key for _, key in ALERT_STEPS]

RISKS = ["low", "medium", "high", "critical"]
WARN_HORIZON_S = 15 * 60   # a forecast to a band edge within this time counts as an early warning
HAZARDS = ("hotspot", "vapour", "smoke")
VISION_NAMES = {"hotspot": "Hot spot", "vapour": "Vapour", "smoke": "Smoke", "person": "Person", "vehicle": "Vehicle",
                "gauge": "Gauge", "asset": "Asset"}
VISION_ORDER = {"hotspot": 0, "vapour": 1, "smoke": 2, "gauge": 3, "asset": 4, "person": 5, "vehicle": 6}


def _load_insights_engine():
    """gateway/insights.py (protocol section 9), when it is installed. Without it the report says the AI insights are not
    available, unless the gateway passes its `insights` messages to the recorder."""
    try:
        from insights import Insights      # noqa: WPS433 (optional module, looked up at run time)
        return Insights
    except Exception:                      # absent, or broken: the report never depends on it
        return None


_NUM = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(.*?)\s*$")
_BAND = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[–—-]\s*(-?\d+(?:\.\d+)?)\s*(.*?)\s*$")
_WO = re.compile(r"WO-(\d+)")


# ------------------------------------------------------------------------------------------------ small helpers

def parse_value(text):
    """'12.1 V' -> (12.1, 'V'); anything that does not start with a number -> (None, '')."""
    m = _NUM.match(text or "")
    if not m:
        return None, ""
    return float(m.group(1)), m.group(2)


def parse_band(text):
    """'11.5–12.8 V' -> {'min': 11.5, 'max': 12.8, 'unit': 'V', 'text': '11.5–12.8 V'} or None."""
    m = _BAND.match(text or "")
    if not m:
        return None
    lo, hi = float(m.group(1)), float(m.group(2))
    if lo > hi:
        lo, hi = hi, lo
    return {"min": lo, "max": hi, "unit": m.group(3), "text": text.strip()}


def _num_text(value):
    return ("%.1f" % value).rstrip("0").rstrip(".") if value is not None else ""


def _band_from_numbers(lo, hi, unit):
    return {"min": float(lo), "max": float(hi), "unit": unit or "",
            "text": "%s–%s %s" % (_num_text(float(lo)), _num_text(float(hi)), unit or "")}


def _atomic_write(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _tz_for(ms):
    """UTC offset of this machine's local time at the given moment, stored with the mission so a report always
    shows the times the control room saw, wherever it is rendered."""
    offset = _dt.datetime.fromtimestamp(ms / 1000).astimezone().utcoffset() or _dt.timedelta(0)
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return {"offset_min": minutes, "label": "UTC%s%02d:%02d" % (sign, abs(minutes) // 60, abs(minutes) % 60)}


def _local(ms, tz):
    return _dt.datetime.fromtimestamp(ms / 1000, _dt.timezone(_dt.timedelta(minutes=(tz or {}).get("offset_min", 0))))


def _iso(ms, tz):
    return _local(ms, tz).isoformat(timespec="seconds") if ms else None


def _number(value, lo=None, hi=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value in (float("inf"), float("-inf")):
        return None
    value = float(value)
    if lo is not None:
        value = max(lo, value)
    if hi is not None:
        value = min(hi, value)
    return value


def _clean_vision(items):
    """protocol section 8: [{"id","kind","label","conf","box":[u0,v0,u1,v1],"value"}]. None when the field is absent."""
    if not isinstance(items, list):
        return None
    out = []
    for d in items[:20]:
        if not isinstance(d, dict):
            continue
        box = d.get("box")
        if isinstance(box, (list, tuple)) and len(box) == 4 and all(_number(b) is not None for b in box):
            u0, v0, u1, v1 = (_number(b, 0.0, 1.0) for b in box)
            box = [round(min(u0, u1), 4), round(min(v0, v1), 4), round(max(u0, u1), 4), round(max(v0, v1), 4)]
            if box[2] - box[0] < 0.002 or box[3] - box[1] < 0.002:
                box = None
        else:
            box = None
        kind = re.sub(r"[^a-z]", "", str(d.get("kind") or "object").lower())[:16] or "object"
        ident = str(d.get("id") or "")[:40]
        value = d.get("value")
        out.append({"kind": kind, "id": ident, "label": str(d.get("label") or ident or VISION_NAMES.get(kind, kind))[:60],
                    "conf": round(_number(d.get("conf"), 0.0, 1.0) or 0.0, 3), "box": box,
                    "value": str(value)[:24] if value not in (None, "") else None})
    return out


def _asset_of(m, ident, label):
    """The asset a detection belongs to: by id, by label, or by an id that ends with the asset's (GAUGE-MET-M01)."""
    for a in m["assets"]:
        if ident and a["id"] == ident:
            return a["id"]
    for a in m["assets"]:
        if label and a["label"] and (a["label"] == label or a["label"] in label):
            return a["id"]
    for a in m["assets"]:
        if ident and a["id"] and ident.endswith("-" + a["id"]):
            return a["id"]
    return ""


def _clean_insight(a):
    """One asset of an `insights` message (protocol section 9), with every field checked."""
    if not isinstance(a, dict) or not a.get("id"):
        return None
    fc = a.get("forecast")
    if isinstance(fc, dict) and _number(fc.get("seconds")) is not None:
        fc = {"limit": _number(fc.get("limit")), "which": "min" if fc.get("which") == "min" else "max",
              "seconds": max(0.0, _number(fc.get("seconds"))), "conf": _number(fc.get("conf"), 0.0, 1.0)}
    else:
        fc = None
    since = a.get("since")
    if isinstance(since, dict):
        since = {"mission": str(since.get("mission") or "")[:40], "value": _number(since.get("value")), "delta": _number(since.get("delta"))}
    else:
        since = None
    health = _number(a.get("health"), 0.0, 100.0)
    risk = str(a.get("risk") or "").lower()
    band = a.get("band")                   # insights.py adds the band it works with and where it learnt it
    if isinstance(band, dict) and (_number(band.get("min")) is not None or _number(band.get("max")) is not None):
        band = {"min": _number(band.get("min")), "max": _number(band.get("max")), "source": str(band.get("source") or "")[:24]}
    else:
        band = None
    basis = a.get("basis")                 # ... and what the trend was fitted on
    if isinstance(basis, dict):
        basis = {"seconds": _number(basis.get("seconds")), "points": _number(basis.get("points")), "fit": _number(basis.get("fit")),
                 "step": bool(basis.get("step"))}
    else:
        basis = None
    return {"id": str(a["id"])[:40], "label": str(a.get("label") or a["id"])[:60], "unit": str(a.get("unit") or "")[:12],
            "value": _number(a.get("value")), "health": round(health) if health is not None else None,
            "risk": risk if risk in RISKS else None, "trend": str(a.get("trend") or "")[:12].lower(),
            "rate": _number(a.get("rate")), "per": str(a.get("per") or "min")[:6], "forecast": fc,
            "anomaly": _number(a.get("anomaly"), 0.0, 1.0), "since": since, "advice": str(a.get("advice") or "")[:200],
            "band": band, "basis": basis}


def _take_insights(m, msg, source, fill_bands=True):
    """Add one `insights` message (protocol section 9) to a mission record. Kept: the last assessment of each asset,
    a short history, risk changes, the extremes, and the first early warning. A warning is a forecast to a band edge
    within WARN_HORIZON_S (with a confidence of 0.5 or more when one is given), or the risk rising to high or critical
    from a lower level; an asset already rated high at its first assessment has not been warned about.
    Returns True when something worth saving at once changed."""
    if not isinstance(msg.get("assets"), list):
        return False
    ts = float(msg.get("ts") or m["updated"])
    if ts < m["started"] - 1000:
        return False
    ins = m.get("insights")
    if ins is None:
        ins = m["insights"] = {"source": source, "count": 0, "first": ts, "last": ts, "summary": "", "ranking": [], "assets": {},
                               "site_health": None, "min_site_health": None}
    changed = False
    ins["count"] += 1
    ins["last"] = ts
    ins["summary"] = str(msg.get("summary") or "")[:400]
    ins["ranking"] = [str(x)[:40] for x in (msg.get("ranking") or [])][:40]
    site_health = _number(msg.get("site_health"), 0.0, 100.0)
    if site_health is not None:
        ins["site_health"] = round(site_health)
        if ins.get("min_site_health") is None or site_health < ins["min_site_health"]["value"]:
            ins["min_site_health"] = {"ts": ts, "value": round(site_health)}
    t = round((ts - m["started"]) / 1000, 1)
    by_id = {a["id"]: a for a in m["assets"]}
    for raw in msg["assets"][:40]:
        a = _clean_insight(raw)
        if a is None:
            continue
        rec = ins["assets"].get(a["id"])
        if rec is None:
            rec = ins["assets"][a["id"]] = {"id": a["id"], "label": a["label"], "unit": a["unit"], "series": [], "every": 2.0,
                                            "risk": None, "risk_changes": [], "warning": None, "forecast_first": None,
                                            "min_health": None, "max_anomaly": None, "max_risk": None}
        rec["label"], rec["unit"] = a["label"] or rec["label"], a["unit"] or rec["unit"]
        rec["last"], rec["last_ts"] = a, ts
        asset = by_id.get(a["id"])
        band = a["band"]
        if fill_bands and asset is not None and asset.get("band") is None and band and band["min"] is not None and band["max"] is not None \
                and band["max"] > band["min"] and band["source"] != "alert":
            asset["band"] = dict(_band_from_numbers(band["min"], band["max"], asset.get("unit") or a["unit"]), source="insights")
            changed = True
        fc = a["forecast"]
        series = rec["series"]
        if not series or t - series[-1][0] >= rec["every"]:
            series.append([t, a["health"], RISKS.index(a["risk"]) if a["risk"] in RISKS else None, a["value"], a["rate"], a["anomaly"],
                           fc["seconds"] if fc else None])
            if len(series) > 90:
                del series[1:-1:2]
                rec["every"] *= 2
        before = rec["risk"]
        if a["risk"] and a["risk"] != before:
            rec["risk_changes"].append({"ts": ts, "from": before, "to": a["risk"], "health": a["health"], "value": a["value"]})
            del rec["risk_changes"][1:-39]
            rec["risk"] = a["risk"]
            changed = True
        if a["health"] is not None and (rec["min_health"] is None or a["health"] < rec["min_health"]["value"]):
            rec["min_health"] = {"ts": ts, "value": a["health"]}
        if a["anomaly"] is not None and (rec["max_anomaly"] is None or a["anomaly"] > rec["max_anomaly"]["value"]):
            rec["max_anomaly"] = {"ts": ts, "value": a["anomaly"]}
        if a["risk"] in RISKS and (rec["max_risk"] is None or RISKS.index(a["risk"]) > RISKS.index(rec["max_risk"]["risk"])):
            rec["max_risk"] = {"ts": ts, "risk": a["risk"]}
        soon = fc is not None and fc["seconds"] <= WARN_HORIZON_S and (fc["conf"] is None or fc["conf"] >= 0.5)
        raised = a["risk"] in ("high", "critical") and before in ("low", "medium")
        if soon and rec["forecast_first"] is None:
            rec["forecast_first"] = {"ts": ts, "value": a["value"], "rate": a["rate"], "per": a["per"], "forecast": fc}
        if rec["warning"] is None and (soon or raised):
            rec["warning"] = {"ts": ts, "basis": "forecast" if soon else "risk", "risk": a["risk"], "health": a["health"],
                              "value": a["value"], "rate": a["rate"], "per": a["per"], "forecast": fc, "from": before,
                              "outside": bool((asset or {}).get("status"))}
            changed = True
    return changed


def _as_found(m, rec):
    """An asset's reading as the robot found it: its first inspection result on the route, otherwise (off the route)
    the first value monitored in the mission. (value, text, how) or (None, "", "") when not inspected yet."""
    cp = m["checkpoints"][rec["index"]] if rec["index"] < len(m["checkpoints"]) else None
    if cp and cp.get("results"):
        text = cp["results"][0]["reading"]
        return parse_value(text)[0], text, "inspection"
    if rec.get("on_route"):
        return None, "", ""
    first = rec.get("first") or {}
    return first.get("value"), first.get("text") or "", "monitored"


def _previous_summary(old):
    """What the next patrol is compared with: per asset the reading as found and the status at the end, and the
    mission's findings and alert response."""
    findings = mission_findings(old)
    alert = old["alerts"][0] if old.get("alerts") else None
    resolve = None
    if alert and "resolved" in alert["steps"] and "detected" in alert["steps"]:
        resolve = round((alert["steps"]["resolved"]["ts"] - alert["steps"]["detected"]["ts"]) / 1000, 1)
    counts = _route_counts(old)
    assets = {}
    for rec in old.get("assets") or []:
        value, text, how = _as_found(old, rec)
        last = rec.get("last") or {}
        # An incident is measured in its own unit (a generator's enclosure temperature, not its starter voltage).
        found_unit, found_metric = (parse_value(text)[1] if text else "") or rec.get("unit") or "", rec.get("metric") or ""
        if found_unit != (rec.get("unit") or found_unit):
            found_metric = next((al.get("metric") for al in old.get("alerts") or [] if al.get("asset_id") == rec["id"] and al.get("metric")), "") or "Incident reading"
        assets[rec["id"]] = {"label": rec["label"], "metric": rec.get("metric") or "", "unit": rec.get("unit") or "",
                             "found_unit": found_unit, "found_metric": found_metric,
                             "band": rec.get("band"), "found": value, "found_text": text, "how": how,
                             "last": last.get("value"), "last_text": last.get("text") or "", "status": rec.get("status") or 0}
    return {"id": old["id"], "started": old["started"], "ended": old.get("ended"), "status": old["status"], "tz": old.get("tz"),
            "duration_s": old.get("duration_s") if old.get("duration_s") is not None else old.get("elapsed_s"),
            "distance_m": old.get("distance_m"), "checkpoints_done": counts["done"], "checkpoints_total": counts["total"],
            "findings": len(findings), "finding_list": [{"asset_id": f["asset_id"], "asset": f["asset"], "kind": f["kind"],
                                                         "status": f["status"], "severity": f["severity"]} for f in findings],
            "alerts": len(old.get("alerts") or []), "response_s": alert["response_s"] if alert else None, "resolve_s": resolve,
            "assets": assets}


# ------------------------------------------------------------------------------------------------ the recorder

class MissionRecorder:
    """Follows the robot's message stream and keeps one compact record per mission.

    observe(msg) must be called for every robot message (site, mission, state, event, snapshot, report). It returns
    None, except for the one call on which a mission has just completed: then it returns the dict to broadcast as
    `report_ready` (docs/protocol.md section 5).

    State samples are not stored. From them the recorder keeps: the result of every checkpoint, a down-sampled trend
    per asset, status and work-order changes, the alert timeline, the robot's track, time under each control mode,
    environmental sensor ranges, battery, distance and duration; what the AI vision detected (state.vision) and the
    detections at each evidence capture (snapshot.vision); the AI insights (protocol section 9) as their last value per
    asset, a short history, risk changes and the first early warning; and a summary of the previous patrol of the site.

    AI insights come from `insights` messages passed to observe() (the gateway's own service). When none arrive and
    gateway/insights.py can be imported, the recorder runs that module on the same stream itself (`insights="auto"`);
    `insights=False` never does, `insights=<class>` uses that class.
    """

    def __init__(self, data_dir, *, trend_points=160, strict=False, insights="auto"):
        self.data_dir = Path(data_dir)
        self.missions_dir = self.data_dir / "missions"
        self.missions_dir.mkdir(parents=True, exist_ok=True)
        self.trend_points = max(16, int(trend_points))
        self.strict = strict            # tests: let exceptions out. The gateway keeps the default and never sees one.
        self._site = None               # last `site` message (map picture removed)
        self._m = None                  # the mission in progress
        self._w = {}                    # working values for it that are not part of the record
        self._last = None               # the mission that completed most recently: follow-up actions still land on it
        self._pending = []              # events and snapshots seen while no mission is open (late join)
        self._dirty = False
        self._saved_at = 0.0
        self._list_cache = {}
        self._vision_seen = []          # (ts, detections) of the last state samples: evidence without its own detections
        self._external_insights = None  # ts of the last `insights` message from the gateway
        self._engine, self._engine_at = None, 0.0
        engine = _load_insights_engine() if insights == "auto" else (insights or None)
        if engine is not None:
            try:
                self._engine = engine(self.data_dir)
            except Exception:
                log.exception("insights engine could not start: the report will say AI insights are not available")

    # ---------------------------------------------------------------- public

    def observe(self, msg: dict):
        try:
            kind = msg.get("t")
            if kind == "insights":
                self._external_insights = float(msg.get("ts") or time.time() * 1000)
                self._engine = None           # the gateway runs the service: no second computation here
                self._on_insights(msg, "gateway")
                return None
            self._feed_engine(msg)
            if kind == "state":
                return self._on_state(msg)
            if kind == "event":
                self._on_event(msg)
            elif kind == "snapshot":
                self._on_snapshot(msg)
            elif kind == "site":
                self._on_site(msg)
            elif kind == "mission":
                self._on_mission(msg)
            elif kind == "report":
                return self._on_report(msg)
        except Exception:
            if self.strict:
                raise
            log.exception("mission recorder could not process a %s message", msg.get("t") if isinstance(msg, dict) else "?")
        return None

    def current(self):
        """The mission in progress as a self-contained record (a copy), or None. Render it for an interim report."""
        if not self._m:
            return None
        m = copy.deepcopy(self._m)
        self._upgrade(m)
        m["summary"] = mission_summary(m)
        return m

    def get(self, mission_id):
        """Any mission by id: the one in progress, the one just completed, or one from disk. None if unknown."""
        if self._m and self._m["id"] == mission_id:
            return self.current()
        if self._last and self._last["id"] == mission_id:
            m = copy.deepcopy(self._last)
            return self._upgrade(m)
        if not re.fullmatch(r"[A-Za-z0-9_-]+", mission_id or ""):
            return None
        path = self.missions_dir / (mission_id + ".json")
        try:
            return self._upgrade(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None

    def _upgrade(self, m):
        """Records written before schema 2 have no vision, insights or previous patrol: add what can still be known."""
        m.setdefault("vision", {})
        m.setdefault("insights", None)
        if "previous" not in m:
            m["previous"] = self._previous_for(m)
        return m

    def list_missions(self):
        """Recorded missions, newest first: [{"id","site","started","ended","status","findings"}] (protocol section 5).
        `started`/`ended` are ISO 8601 local times with offset (`ended` is null while in progress); `status` is
        "in_progress", "complete" or "aborted"; `findings` is the number of findings in the report."""
        rows = {}
        for path in self.missions_dir.glob("*.json"):
            try:
                stamp = path.stat().st_mtime_ns
                cached = self._list_cache.get(path.name)
                if not cached or cached[0] != stamp:
                    cached = (stamp, self._row(json.loads(path.read_text(encoding="utf-8"))))
                    self._list_cache[path.name] = cached
                rows[cached[1]["id"]] = cached[1]
            except (OSError, ValueError, KeyError):
                continue
        for live in (self._last, self._m):
            if live:
                rows[live["id"]] = self._row(dict(live, summary=mission_summary(live)))
        return [dict(r) for r in sorted(rows.values(), key=lambda r: (r["started"] or "", r["id"]), reverse=True)]

    def flush(self):
        """Write the mission in progress to disk now (the recorder also does this by itself every few seconds)."""
        if self._m:
            self._save(self._m)

    # ---------------------------------------------------------------- mission boundaries

    def _on_site(self, msg):
        site = {k: v for k, v in msg.items() if k != "map"}
        picture = None
        if isinstance(msg.get("map"), dict):
            site["map"] = {k: v for k, v in msg["map"].items() if k != "jpg"}
            picture = self._store_map(msg.get("id"), msg["map"].get("jpg"))
            if picture:
                site["map"]["image"] = picture
        changed = self._site is None or self._site.get("id") != site.get("id")
        self._site = site
        if self._m and self._m["site"]["id"] != site.get("id"):
            self._abort("site changed to " + str(site.get("name") or site.get("id")), msg.get("ts"))
        elif self._m:
            self._apply_site(self._m)     # same site again (robot node reconnected): the mission carries on
        if changed:
            self._last = None
            self._pending.clear()

    def _on_mission(self, msg):
        if self._m:
            self._abort("a new mission was started", msg.get("ts"))
        self._last = None
        self._pending.clear()
        ts = float(msg.get("ts") or time.time() * 1000)
        self._begin(str(msg.get("site") or (self._site or {}).get("id") or "site"), ts, "mission", msg.get("simRun"))

    def _begin(self, site_id, start_ms, source, sim_run=None):
        tz = _tz_for(start_ms)
        if source != "mission":
            resumed = self._resume(site_id, start_ms)
            if resumed:
                return resumed
        stamp = _local(start_ms, tz).strftime("%Y%m%d-%H%M%S")
        prefix = re.sub(r"[^A-Za-z0-9]", "", site_id).upper() or "SITE"
        mission_id = "%s-%s" % (prefix, stamp)
        n = 2
        while (self.missions_dir / (mission_id + ".json")).exists():
            mission_id = "%s-%s-%d" % (prefix, stamp, n)
            n += 1
        m = {
            "schema": SCHEMA, "id": mission_id, "status": "in_progress", "start_source": source,
            "site": {"id": site_id, "name": site_id.upper(), "tagline": "", "scene": ""},
            "mission": "", "robot": "", "tz": tz,
            "started": start_ms, "ended": None, "updated": start_ms, "observed_from": None,
            "elapsed_s": 0.0, "duration_s": None, "distance_m": 0.0, "battery": {"start": None, "end": None},
            "phase": "", "status_text": "", "end_reason": "",
            "control": {"auto_s": 0.0, "manual_s": 0.0, "paused_s": 0.0, "segments": []},
            "route_total": 0, "checkpoints": [], "assets": [], "alerts": [], "work_orders": [], "evidence": [],
            "events": [], "events_dropped": 0, "sensors": [], "flags": [], "track": [], "map": None, "report": None,
            "vision": {}, "insights": None, "previous": None,
        }
        self._m, self._w = m, self._fresh_working()
        self._apply_site(m)
        self._close_stale(mission_id)
        if sim_run:
            m["sim_run"] = sim_run
        m["previous"] = self._previous_for(m)
        for kind, item in self._pending:          # late join: what the gateway replayed before the first state
            if float(item.get("ts") or 0) >= start_ms - 2000:
                (self._on_event if kind == "event" else self._on_snapshot)(item)
        self._pending.clear()
        self._dirty = True
        return m

    @staticmethod
    def _fresh_working():
        return {"last_ts": None, "first_ts": None, "mode": None, "hints": {}, "wo_max": 0, "elapsed": None,
                "cp_seen": False, "manual_shots": set()}

    def _apply_site(self, m):
        site = self._site
        if not site or site.get("id") != m["site"]["id"]:
            return
        m["site"].update({"name": site.get("name") or m["site"]["name"], "tagline": site.get("tagline") or "",
                          "scene": site.get("scene") or "", "response": site.get("response") or ""})
        m["mission"] = site.get("mission") or m["mission"]
        m["robot"] = site.get("robot") or m["robot"]
        info = site.get("checkpoints") or []
        m["route_total"] = max(m["route_total"], len(info))
        for i, c in enumerate(info):
            cp = self._checkpoint(m, i)
            cp.update({"id": c.get("id") or cp["id"], "label": c.get("label") or cp["label"],
                       "metric": c.get("metric") or cp["metric"], "unit": c.get("unit") or cp["unit"],
                       "x": c.get("x"), "z": c.get("z"), "on_route": True})
        area = dict(site.get("map") or {})
        if "dockX" in site:
            area["dock"] = [site.get("dockX"), site.get("dockZ")]
        m["map"] = area or m["map"]

    @staticmethod
    def _checkpoint(m, i):
        while len(m["checkpoints"]) <= i:
            m["checkpoints"].append({"index": len(m["checkpoints"]), "id": "", "label": "", "metric": "", "unit": "",
                                     "x": None, "z": None, "on_route": False, "state": 0, "reading": "", "results": []})
        return m["checkpoints"][i]

    def _resume(self, site_id, start_ms):
        """The gateway restarted while a mission was running: pick its record up again instead of starting a second one."""
        for path in sorted(self.missions_dir.glob("*.json"), reverse=True):
            try:
                old = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if old.get("status") == "in_progress" and old.get("site", {}).get("id") == site_id \
                    and abs(float(old.get("started") or 0) - start_ms) < 3000 and old.get("schema") in (1, SCHEMA):
                old["schema"] = SCHEMA
                self._m, self._w = self._upgrade(old), self._fresh_working()
                self._w["wo_max"] = max([int(n) for wo in old["work_orders"] for n in _WO.findall(wo.get("id") or "")] or [0])
                self._w["cp_seen"] = True
                self._apply_site(old)
                self._pending.clear()
                log.info("resumed the record of mission %s", old["id"])
                return old
        return None

    def _close_stale(self, keep_id):
        """Records still marked in progress belong to missions this recorder never saw the end of."""
        for path in self.missions_dir.glob("*.json"):
            if path.stem == keep_id:
                continue
            try:
                old = json.loads(path.read_text(encoding="utf-8"))
                if old.get("status") != "in_progress":
                    continue
                old["status"], old["ended"] = "aborted", old.get("updated")
                old["duration_s"] = old.get("duration_s") if old.get("duration_s") is not None else old.get("elapsed_s")
                old["end_reason"] = "recording stopped before the mission ended"
                old["summary"] = mission_summary(old)
                _atomic_write(path, json.dumps(old, ensure_ascii=False, separators=(",", ":")))
            except (OSError, ValueError):
                continue

    def _abort(self, reason, ts=None):
        m = self._m
        self._m, self._w = None, {}
        if not m:
            return
        seen = m["updated"] - (m["observed_from"] or m["updated"])
        substance = any(c["results"] for c in m["checkpoints"]) or m["alerts"]
        path = self.missions_dir / (m["id"] + ".json")
        if seen < 10000 or not substance:
            # Hardly anything was seen of it (for example the tail of a mission replayed to a late joiner): no record.
            try:
                path.unlink()
            except OSError:
                pass
            return
        m["status"], m["end_reason"] = "aborted", reason
        m["ended"] = m["updated"]
        m["duration_s"] = m["elapsed_s"]
        self._end_segment(m, m["ended"])
        self._save(m)

    def _finish(self, m, ended_ms, report=None):
        m["status"], m["end_reason"] = "complete", "docked"
        m["ended"] = ended_ms
        m["duration_s"] = m["elapsed_s"]
        self._end_segment(m, ended_ms)
        if report:
            self._apply_report(m, report)
        self._last, self._m, self._w = m, None, {"hints": {}, "wo_max": self._w.get("wo_max", 0),
                                                 "manual_shots": self._w.get("manual_shots", set()), "mode": self._w.get("mode")}
        self._save(m)
        return {"t": "report_ready", "id": m["id"], "url": "/report/" + m["id"], "pdf": "/report/" + m["id"] + ".pdf",
                "summary": m["summary"]}

    @staticmethod
    def _apply_report(m, report):
        m["report"] = {k: v for k, v in report.items() if k != "t"}
        if report.get("ts"):
            m["ended"] = float(report["ts"])
        for key, field in (("duration", "duration_s"), ("distance", "distance_m")):
            if isinstance(report.get(key), (int, float)):
                m[field] = float(report[key])
        if isinstance(report.get("battery"), (int, float)):
            m["battery"]["end"] = float(report["battery"])
        m["site"]["name"] = report.get("site") or m["site"]["name"]
        m["mission"] = report.get("mission") or m["mission"]
        m["robot"] = report.get("robot") or m["robot"]

    def _on_report(self, msg):
        if self._m:
            return self._finish(self._m, float(msg.get("ts") or self._m["updated"]), msg)
        last = self._last
        if last and last["status"] == "complete" and not last.get("report") \
                and abs(float(msg.get("ts") or 0) - (last["ended"] or 0)) < 15000:
            self._apply_report(last, msg)      # the COMPLETE state overtook the report message
            self._save(last)
        return None

    # ---------------------------------------------------------------- state samples

    def _on_state(self, msg):
        ts = float(msg.get("ts") or time.time() * 1000)
        phase = msg.get("phase") or ""
        seen = _clean_vision(msg.get("vision"))
        if seen is not None:
            self._vision_seen.append((ts, seen))
            del self._vision_seen[:-30]
        m = self._m
        if m and msg.get("site") and msg["site"] != m["site"]["id"]:
            self._abort("site changed", ts)
            m = None
        if m and self._w.get("elapsed") is not None and float(msg.get("elapsed") or 0) < self._w["elapsed"] - 5 \
                and phase not in ("COMPLETE", "STANDBY"):
            self._abort("a new mission was started", ts)       # the `mission` message was missed
            m = None
        if not m:
            if phase in ("COMPLETE", "STANDBY", ""):
                if self._last and phase == "COMPLETE" and msg.get("site") == self._last["site"]["id"]:
                    self._follow_up(self._last, msg, ts)
                return None
            # Joined a mission that is already running: its start follows from the elapsed time.
            m = self._begin(str(msg.get("site") or "site"), ts - float(msg.get("elapsed") or 0) * 1000, "state", msg.get("simRun"))
        w = self._w
        if w["first_ts"] is None:
            w["first_ts"] = ts
            if m["observed_from"] is None:
                m["observed_from"] = ts
        step = min(max(ts - w["last_ts"], 0), 2000) / 1000 if w["last_ts"] else 0.0
        w["last_ts"] = ts
        m["updated"] = ts
        w["elapsed"] = float(msg.get("elapsed") or 0)
        m["elapsed_s"] = round(w["elapsed"], 1)
        m["distance_m"] = round(float(msg.get("dist") or 0), 1)
        m["phase"], m["status_text"] = phase, msg.get("status") or ""

        mode = "manual" if msg.get("mode") == "MANUAL" else "auto"
        control = m["control"]
        control[mode + "_s"] = round(control[mode + "_s"] + step, 2)
        if msg.get("paused"):
            control["paused_s"] = round(control["paused_s"] + step, 2)
        if mode != w["mode"]:
            self._end_segment(m, ts)
            control["segments"].append({"mode": mode, "from": ts, "to": None})
            w["mode"] = mode

        batt = msg.get("batt")
        if isinstance(batt, (int, float)):
            if m["battery"]["start"] is None:
                m["battery"]["start"] = round(float(batt), 2)
            m["battery"]["end"] = round(float(batt), 2)

        x, z = msg.get("x"), msg.get("z")
        if isinstance(x, (int, float)) and isinstance(z, (int, float)):
            track = m["track"]
            if not track or math.hypot(x - track[-1][0], z - track[-1][1]) >= 0.6:
                track.append([round(x, 2), round(z, 2)])
                if len(track) > 1500:
                    del track[1::2]

        total = int(msg.get("total") or msg.get("route") or m["route_total"] or 0)
        m["route_total"] = max(m["route_total"], total)
        assets = msg.get("assets") or []
        for i, a in enumerate(assets):
            self._asset(m, i, a, ts, int(msg.get("route") or total))
        self._band_from_verdict(m, msg)
        self._card(m, msg.get("card") or {}, ts)
        self._checkpoints(m, msg, ts, mode)
        self._alert(m, msg.get("alert") or {}, msg, ts)
        self._sensors(m, msg.get("sensors") or [], ts, step)
        if seen is not None:
            self._vision(m, seen, ts)
        self._engine_tick(ts)

        if phase == "COMPLETE":
            return self._finish(m, ts)          # no report message arrived: close on the docked state
        if self._dirty or time.monotonic() - self._saved_at > 5:
            if time.monotonic() - self._saved_at > 2:
                self._save(m)
        return None

    @staticmethod
    def _end_segment(m, ts):
        segments = m["control"]["segments"]
        if segments and segments[-1]["to"] is None:
            segments[-1]["to"] = ts

    def _asset(self, m, i, a, ts, route):
        while len(m["assets"]) <= i:
            m["assets"].append({"index": len(m["assets"]), "id": "", "label": "", "on_route": False, "metric": "", "unit": "",
                                "band": None, "x": None, "z": None, "first": None, "last": None, "min": None, "max": None,
                                "status": None, "worst": 0, "status_changes": [], "out_of_band_s": 0.0, "order": 0,
                                "flagged": False, "trend": [], "trend_every": 1.0, "check": "", "task": ""})
        rec = m["assets"][i]
        new = rec["status"] is None
        if new:
            rec.update({"id": a.get("id") or "", "label": a.get("label") or "", "on_route": i < route})
            if i < len(m["checkpoints"]):
                rec["metric"], rec["unit"] = m["checkpoints"][i]["metric"], m["checkpoints"][i]["unit"]
        rec["x"], rec["z"] = a.get("x"), a.get("z")
        text = a.get("value") or ""
        value, unit = parse_value(text)
        if not rec["unit"] and unit:
            rec["unit"] = unit
        # Forward compatible: if the robot ever sends the catalogue band with the asset list, use it.
        if rec["band"] is None and isinstance(a.get("min"), (int, float)) and isinstance(a.get("max"), (int, float)) and a["max"] > a["min"]:
            rec["band"] = _band_from_numbers(a["min"], a["max"], a.get("unit") or rec["unit"])
        if a.get("metric") and not rec["metric"]:
            rec["metric"] = a["metric"]

        status = int(a.get("s") or 0)
        t = round((ts - m["started"]) / 1000, 1)
        changed = status != rec["status"]
        if changed:
            rec["status_changes"].append({"ts": ts, "from": rec["status"], "to": status, "text": text})
            if len(rec["status_changes"]) > 60:
                del rec["status_changes"][1]
            if not new:
                self._dirty = True
        if rec["last"] and rec["status"]:
            rec["out_of_band_s"] = round(rec["out_of_band_s"] + min(max(ts - rec["last"]["ts"], 0), 2000) / 1000, 2)
        rec["status"], rec["worst"] = status, max(rec["worst"], status)
        sample = {"ts": ts, "text": text, "value": value}
        if rec["first"] is None:
            rec["first"] = dict(sample, status=status)
        rec["last"] = sample
        if value is not None and unit == rec["unit"]:
            rec["min"] = value if rec["min"] is None else min(rec["min"], value)
            rec["max"] = value if rec["max"] is None else max(rec["max"], value)
            trend = rec["trend"]
            if not trend or changed or t - trend[-1][0] >= rec["trend_every"]:
                trend.append([t, value])
                if len(trend) > self.trend_points:       # halve the resolution, keep the whole mission
                    del trend[1:-1:2]
                    rec["trend_every"] *= 2

        if bool(a.get("flag")) != rec["flagged"]:
            rec["flagged"] = bool(a.get("flag"))
            self._flag(m, rec["label"], rec["flagged"], ts, rec["id"])
        order = int(a.get("o") or 0)
        if order != rec["order"]:
            self._order_changed(m, rec, rec["order"], order, ts)
            rec["order"] = order

    def _band_from_verdict(self, m, msg):
        verdict = msg.get("verdict") or ""
        if msg.get("phase") != "INSPECT":
            return
        if verdict.startswith("Within band "):
            band = parse_band(verdict[len("Within band "):])
        elif verdict.startswith("OUT OF BAND "):
            band = parse_band(verdict[len("OUT OF BAND "):].split(" · ")[0])
        else:
            return
        i = int(msg.get("cp") or 0)
        if band and i < len(m["assets"]) and m["assets"][i]["band"] is None:
            m["assets"][i]["band"] = band

    def _card(self, m, card, ts):
        """The asset card describes the asset the operator has selected: its band, maintenance texts and work order."""
        if not card.get("open") or not card.get("instrument") or not card.get("id"):
            return
        rec = next((a for a in m["assets"] if a["id"] == card["id"]), None)
        if not rec:
            return
        critical = card.get("statusText") == "CRITICAL"       # under an alert the card shows the incident's own limit
        if not critical:
            if card.get("metric") and not rec["metric"]:
                rec["metric"] = card["metric"]
            if card.get("unit") and not rec["unit"]:
                rec["unit"] = card["unit"]
            lo, hi = card.get("min"), card.get("max")
            if rec["band"] is None and isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo:
                rec["band"] = parse_band(card.get("band") or "") or _band_from_numbers(lo, hi, card.get("unit") or rec["unit"])
        rec["check"] = card.get("check") or rec["check"]
        rec["task"] = card.get("task") or rec["task"]
        order_id = card.get("orderId") or ""
        if order_id:
            self._w["wo_max"] = max([self._w.get("wo_max", 0)] + [int(n) for n in _WO.findall(order_id)])
            mine = [wo for wo in m["work_orders"] if wo["asset_id"] == rec["id"]]
            if mine and mine[-1].get("id_inferred") and not any(wo["id"] == order_id for wo in mine[:-1]):
                if mine[-1]["id"] != order_id or mine[-1]["id_inferred"]:
                    mine[-1]["id"], mine[-1]["id_inferred"] = order_id, False
                    self._dirty = True

    def _checkpoints(self, m, msg, ts, mode):
        w = self._w
        first_sample = not w.get("cp_seen")
        w["cp_seen"] = True
        for i, c in enumerate(msg.get("cps") or []):
            cp = self._checkpoint(m, i)
            if not cp["id"] and i < len(m["assets"]):
                a = m["assets"][i]
                cp.update({"id": a["id"], "label": a["label"], "metric": a["metric"], "unit": a["unit"], "on_route": a["on_route"]})
            state, reading = int(c.get("s") or 0), c.get("v") or ""
            if state == cp["state"] and reading == cp["reading"]:
                continue
            if state >= CP_NORMAL:
                last = cp["results"][-1] if cp["results"] else None
                if not last or last["state"] != state or last["reading"] != reading:
                    when = None if first_sample and m["start_source"] != "mission" else self._hint(("cp", i), ts)
                    if when is not None and state == CP_CRITICAL:
                        when = self._hint(("alert", "detected"), when, keep=True)
                    elif when is not None and state == CP_RESOLVED:
                        when = self._hint(("alert", "resolved"), when, keep=True)
                    result = {"ts": when, "state": state, "reading": reading, "mode": mode}
                    if isinstance(msg.get("x"), (int, float)) and isinstance(msg.get("z"), (int, float)) and when is not None:
                        result["at"] = [round(msg["x"], 2), round(msg["z"], 2)]      # where the robot stood
                    cp["results"].append(result)
                    self._dirty = True
            cp["state"], cp["reading"] = state, reading

    def _hint(self, key, fallback, keep=False):
        """Events carry the exact moment something happened and arrive just before the state that shows it."""
        hints = self._w.get("hints", {})
        when = hints.get(key) if keep else hints.pop(key, None)
        return when if when is not None and abs(fallback - when) < 6000 else fallback

    def _alert(self, m, a, msg, ts):
        if not a.get("active") or not a.get("id"):
            return
        al = next((x for x in m["alerts"] if x["id"] == a["id"]), None)
        if al is None:
            al = next((x for x in m["alerts"] if x["id"] is None), None)     # opened by its ALERT event a moment ago
        if al is None:
            al = self._new_alert(m)
        if al["id"] is None or not al["asset_label"]:
            al["id"] = a["id"]
            index = int(msg.get("cp") or 0)
            match = next((x for x in m["assets"] if x["label"] == a.get("asset")), None)
            if not match and index < len(m["assets"]):
                match = m["assets"][index]
            al.update({"asset_label": a.get("asset") or "", "asset_id": match["id"] if match else "",
                       "since": float(a.get("since") or ts)})
            al["sensors"] = [{"label": s.get("label"), "unit": s.get("unit"), "v": s.get("v"), "warn": bool(s.get("warn"))}
                             for s in (msg.get("sensors") or [])]
        for key in ("severity", "title", "detail", "metric", "limit", "response", "crew"):
            if a.get(key):
                al[key] = a[key]
        if a.get("note"):
            al["note"] = a["note"]
        value, unit = parse_value(a.get("value") or "")
        state = a.get("state") or ""
        if al["detected_value"] is None and a.get("value"):
            al["detected_value"] = a["value"]
        if value is not None:
            if state != "RESOLVED":
                al["peak"] = value if al["peak"] is None else max(al["peak"], value)
            al["unit"] = unit
            t = round((ts - al["since"]) / 1000, 1) if al.get("since") else 0.0
            trend = al["trend"]
            if (state != "RESOLVED" or not al.get("trend_closed")) and (not trend or t - trend[-1][0] >= al["trend_every"] or state != al["state"]):
                trend.append([t, value])
                if len(trend) > self.trend_points:
                    del trend[1:-1:2]
                    al["trend_every"] *= 2
            if state == "RESOLVED":
                al["trend_closed"] = True
        if isinstance(a.get("responseSec"), (int, float)) and a["responseSec"] > 0:
            al["response_s"] = round(float(a["responseSec"]), 1)
        al["evidence_count"] = int(a.get("evidence") or 0)
        if state and state != al["state"]:
            key = ALERT_STEP_OF.get(state)
            if key:
                when = float(a["since"]) if key == "detected" and a.get("since") else ts
                self._alert_step(al, key, when, source="state")
                if key == "resolved":
                    al["final_value"] = a.get("value") or al.get("final_value")
            al["state"] = state
            self._dirty = True
        elif state == "RESOLVED" and not al.get("final_value"):
            al["final_value"] = a.get("value")

    def _new_alert(self, m):
        al = {"id": None, "state": "", "severity": "CRITICAL", "title": "", "detail": "", "asset_label": "", "asset_id": "",
              "metric": "", "limit": "", "unit": "", "response": "", "crew": "", "note": "", "since": None,
              "detected_value": None, "final_value": None, "peak": None, "response_s": None, "evidence_count": 0,
              "steps": {}, "sensors": [], "trend": [], "trend_every": 0.5}
        m["alerts"].append(al)
        return al

    @staticmethod
    def _alert_step(al, key, ts, source, by=None, text=None):
        step = al["steps"].get(key)
        if step is None:
            step = al["steps"][key] = {"ts": ts, "source": source, "by": by, "text": text}
        elif source == "event":                 # an event's timestamp is exact; a state sample is up to a tick late
            step.update({"ts": ts, "source": "event"})
        if by:
            step["by"] = by
        if text:
            step["text"] = text

    def _sensors(self, m, sensors, ts, step):
        for i, s in enumerate(sensors):
            while len(m["sensors"]) <= i:
                m["sensors"].append({"label": "", "unit": "", "min": None, "max": None, "last": None, "peak_ts": None,
                                     "warn_s": 0.0, "warn_first": None})
            rec, v = m["sensors"][i], s.get("v")
            rec["label"], rec["unit"] = s.get("label") or rec["label"], s.get("unit") or rec["unit"]
            if not isinstance(v, (int, float)):
                continue
            v = round(float(v), 2)
            rec["last"] = v
            rec["min"] = v if rec["min"] is None else min(rec["min"], v)
            if rec["max"] is None or v > rec["max"]:
                rec["max"], rec["peak_ts"] = v, ts
            if s.get("warn"):
                rec["warn_s"] = round(rec["warn_s"] + step, 2)
                if rec["warn_first"] is None:
                    rec["warn_first"] = ts
                    self._dirty = True

    def _follow_up(self, m, msg, ts):
        """After docking the control room may still open or close work orders. Those land on the completed mission:
        work-order steps, asset status and flags are kept current; route results, trends and totals stay frozen."""
        before = json.dumps([m["work_orders"], m["flags"]], sort_keys=True)
        for i, a in enumerate(msg.get("assets") or []):
            if i >= len(m["assets"]):
                break
            rec = m["assets"][i]
            order = int(a.get("o") or 0)
            if order != rec["order"]:
                self._order_changed(m, rec, rec["order"], order, ts)
                rec["order"] = order
            if bool(a.get("flag")) != rec["flagged"]:
                rec["flagged"] = bool(a.get("flag"))
                self._flag(m, rec["label"], rec["flagged"], ts, rec["id"])
        self._card(m, msg.get("card") or {}, ts)
        for i, c in enumerate(msg.get("cps") or []):
            if i < len(m["checkpoints"]):
                cp, state = m["checkpoints"][i], int(c.get("s") or 0)
                if state == CP_RESOLVED and cp["state"] == CP_OUT_OF_BAND:      # verified after service
                    cp["results"].append({"ts": self._hint(("cp", i), ts), "state": state, "reading": c.get("v") or "", "mode": "manual"})
                    cp["state"], cp["reading"] = state, c.get("v") or ""
        if self._dirty or before != json.dumps([m["work_orders"], m["flags"]], sort_keys=True):
            self._save(m)

    # ---------------------------------------------------------------- work orders and flags

    def _order_changed(self, m, rec, previous, order, ts):
        mine = [wo for wo in m["work_orders"] if wo["asset_id"] == rec["id"]]
        wo = mine[-1] if mine else None
        if order == 0 or (wo and wo["state"] == order):
            return
        if wo is None or wo["state"] == 4:
            incident = next((al for al in reversed(m["alerts"]) if al["asset_id"] == rec["id"]), None) if previous == 0 and order == 4 else None
            wo = self._new_order(m, None, rec, "incident" if incident else "control room")
            if incident:
                wo["alert_id"] = incident["id"]
        if previous == 3 and order == 1:
            wo["steps"].append({"ts": ts, "key": "verify_failed", "text": "Verification reading still out of band · returned for service"})
        key = {1: "opened", 2: "service_started", 3: "service_complete", 4: "closed"}[order]
        if previous == 3 and order == 1:
            pass                                 # back to service after a failed verification: noted above
        elif not any(s["key"] == key for s in wo["steps"]):
            when = self._hint(("alert", "resolved"), ts, keep=True) if wo["origin"] == "incident" else ts
            wo["steps"].append({"ts": when, "key": key, "text": ""})
        wo["state"] = order
        self._dirty = True

    def _new_order(self, m, order_id, rec, origin):
        w = self._w
        inferred = order_id is None
        if inferred:
            # Ids are issued in sequence from WO-001 for each mission; when no event or card names one, count on.
            order_id = "WO-%03d" % (w.get("wo_max", 0) + 1)
        w["wo_max"] = max([w.get("wo_max", 0)] + [int(n) for n in _WO.findall(order_id)])
        wo = {"id": order_id, "id_inferred": inferred, "asset_id": rec["id"] if rec else "", "label": rec["label"] if rec else "",
              "origin": origin, "alert_id": None, "state": 0, "steps": []}
        m["work_orders"].append(wo)
        return wo

    def _order_event(self, m, order_id, label, key, state, ts, text):
        rec = next((a for a in m["assets"] if a["label"] == label), None)
        wo = next((x for x in reversed(m["work_orders"]) if x["id"] == order_id and (not rec or x["asset_id"] == rec["id"])), None)
        if wo is None:
            wo = self._new_order(m, order_id, rec, "control room")
            wo["label"] = wo["label"] or label
        existing = next((s for s in wo["steps"] if s["key"] == key), None)
        if existing:
            existing.update({"ts": ts, "text": text or existing["text"]})
        else:
            wo["steps"].append({"ts": ts, "key": key, "text": text})
        wo["state"] = state
        self._dirty = True

    @staticmethod
    def _flag(m, label, on, ts, asset_id=""):
        last = next((f for f in reversed(m["flags"]) if f["label"] == label), None)
        if last and last["on"] == on and abs(ts - last["ts"]) < 6000:
            last["asset_id"] = last["asset_id"] or asset_id
            return
        m["flags"].append({"ts": ts, "label": label, "on": on, "asset_id": asset_id})

    # ---------------------------------------------------------------- events and evidence

    def _target(self, ts):
        if self._m:
            return self._m
        last = self._last
        if last and ts <= (last["ended"] or 0) + 1800 * 1000:
            return last
        return None

    def _on_event(self, msg):
        ts = float(msg.get("ts") or time.time() * 1000)
        text, level = str(msg.get("text") or ""), str(msg.get("level") or "info")
        m = self._target(ts)
        if m is None:
            self._pending.append(("event", msg))
            del self._pending[:-200]
            return
        if any(e["ts"] == ts and e["text"] == text for e in m["events"][-20:]):
            return
        if len(m["events"]) >= 600:
            m["events_dropped"] += 1
            return
        event = {"ts": ts, "level": level, "text": text, "mode": self._w.get("mode")}
        if m["status"] == "complete" and ts > (m["ended"] or 0) + 1500:
            event["after"] = True          # follow-up after the robot docked
        m["events"].append(event)
        self._dirty = True
        self._interpret(m, ts, level, text)
        if m["status"] == "complete":
            self._save(m)

    def _interpret(self, m, ts, level, text):
        hints = self._w.setdefault("hints", {})
        found = re.match(r"^(?:Checkpoint (\d+)/\d+|Asset check) · (.+?) · .* · (normal|out of band · work order recommended)$", text)
        if found:
            index = int(found.group(1)) - 1 if found.group(1) else next((a["index"] for a in m["assets"] if a["label"] == found.group(2)), None)
            if index is not None:
                hints[("cp", index)] = ts
            return
        found = re.match(r"^ALERT · (.*) · (\S.*?) \(limit (.*)\)$", text)
        if found and level == "alert":
            hints[("alert", "detected")] = ts
            al = next((x for x in m["alerts"] if x["id"] is None), None) or self._new_alert(m)
            al.update({"title": found.group(1), "limit": found.group(3), "detected_value": found.group(2), "since": ts})
            self._alert_step(al, "detected", ts, "event", by="robot")
            return
        al = next((x for x in reversed(m["alerts"]) if x["state"] != "RESOLVED"), None)
        found = re.match(r"^Alert (auto-acknowledged|acknowledged by control room) · response time ([\d.]+) s", text)
        if found and al:
            self._alert_step(al, "acknowledged", ts, "event", by="auto" if found.group(1).startswith("auto") else "control room")
            al["response_s"] = float(found.group(2))
            return
        if level == "dispatch" and al:
            found = re.match(r"^(.+) dispatched · ETA (\d+) s$", text)
            if found:
                ack = al["steps"].get("acknowledged")
                if ack is None:                     # dispatch straight from an active alert acknowledges it too
                    self._alert_step(al, "acknowledged", ts, "event", by="control room")
                    ack = al["steps"]["acknowledged"]
                # The robot dispatches by itself 5 s after an automatic acknowledgement, never otherwise.
                auto = ack.get("by") == "auto" and ts - ack["ts"] >= 4800
                self._alert_step(al, "dispatched", ts, "event", by="auto" if auto else "control room")
                m["events"][-1]["by"] = "auto" if auto else "control room"
                al["crew"], al["eta_s"] = al["crew"] or found.group(1), int(found.group(2))
                return
            found = re.match(r"^(.+) on scene · (.*)$", text)
            if found:
                self._alert_step(al, "on_scene", ts, "event", by="crew", text=found.group(2))
                al["note"] = al["note"] or found.group(2)
                return
        found = re.match(r"^Incident closed · (.+) verified at (.+) · patrol resumes$", text)
        if found and al:
            hints[("alert", "resolved")] = ts
            self._alert_step(al, "resolved", ts, "event", by="robot")
            al["final_value"] = found.group(2)
            return
        found = re.match(r"^(WO-\d+) opened · (.+?) · (.*)$", text)
        if found:
            return self._order_event(m, found.group(1), found.group(2), "opened", 1, ts, found.group(3))
        found = re.match(r"^(WO-\d+) · service started · (.+?) · (.*)$", text)
        if found:
            return self._order_event(m, found.group(1), found.group(2), "service_started", 2, ts, found.group(3))
        found = re.match(r"^(WO-\d+) · service complete · (.+?) · ", text)
        if found:
            return self._order_event(m, found.group(1), found.group(2), "service_complete", 3, ts, "")
        found = re.match(r"^(WO-\d+) closed · (.+) verified at (.+)$", text)
        if found:
            rec = next((a for a in m["assets"] if a["label"] == found.group(2)), None)
            if rec:
                hints[("cp", rec["index"])] = ts
            return self._order_event(m, found.group(1), found.group(2), "closed", 4, ts, "Verified by robot at " + found.group(3))
        found = re.match(r"^(Flagged for follow-up|Flag cleared) · (.+)$", text)
        if found:
            rec = next((a for a in m["assets"] if a["label"] == found.group(2)), None)
            return self._flag(m, found.group(2), found.group(1).startswith("Flagged"), ts, rec["id"] if rec else "")
        found = re.match(r"^Evidence (E-\d+) captured · ", text)
        if found:
            self._w.setdefault("manual_shots", set()).add(found.group(1))
            for shot in m["evidence"]:
                if shot["id"] == found.group(1):
                    shot["auto"] = False

    def _originating_run(self, context, candidate):
        if candidate and candidate.get("sim_run") == context["run"]:
            return candidate
        if self._last and self._last.get("sim_run") == context["run"]:
            return self._last
        # A delayed gateway replay may arrive after another sector was opened.
        prefix = re.sub(r"[^A-Za-z0-9]", "", context.get("site", "")).upper()
        for path in sorted(self.missions_dir.glob(prefix+"-*.json"), reverse=True):
            mission=self.get(path.stem)
            if mission and mission.get("sim_run")==context["run"]:
                return mission
        return None

    def _on_snapshot(self, msg):
        ts = float(msg.get("ts") or time.time() * 1000)
        m = self._target(ts)
        context = msg.get("sim") or {}
        if context.get("run") and m and m.get("sim_run"):
            m = self._originating_run(context,m)
        if m is None:
            self._pending.append(("snapshot", msg))
            del self._pending[:-200]
            return
        shot_id = str(msg.get("id") or "E-%03d" % (len(m["evidence"]) + 1))
        if any(s["id"] == shot_id and abs(s["ts"] - ts) < 1000 for s in m["evidence"]):
            return
        caption = str(msg.get("caption") or "")
        shot = {"id": shot_id, "ts": ts, "caption": caption, "alert": msg.get("alert") or "", "file": None, "path": None,
                "asset_id": "", "auto": shot_id not in self._w.get("manual_shots", set())}
        if msg.get("url"):                          # as broadcast by the gateway: the picture is in its snapshots folder
            shot["file"] = str(msg["url"]).rsplit("/", 1)[-1]
        elif msg.get("jpg"):                        # straight from the robot: keep our own copy
            try:
                folder = self.data_dir / "evidence" / m["id"]
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / (re.sub(r"[^A-Za-z0-9_-]", "", shot_id) + ".jpg")
                target.write_bytes(base64.b64decode(msg["jpg"]))
                shot["path"] = str(target)
            except (OSError, ValueError):
                log.exception("could not store evidence %s", shot_id)
        labels = sorted(((a["label"], a["id"]) for a in m["assets"] if a["label"]), key=lambda p: -len(p[0]))
        shot["asset_id"] = next((aid for label, aid in labels if label in caption), "")
        context = msg.get("sim")
        if isinstance(context, dict) and context.get("run") and context.get("source") == "Simulator Mode":
            shot["sim"] = dict(context)
            shot["asset_id"] = context.get("asset") or shot["asset_id"]
        detections = _clean_vision(msg.get("vision"))
        if detections is not None:
            shot["vision"], shot["vision_source"] = detections, "snapshot"
        else:
            # The note forwarded by the gateway may not carry the detections: take those of the state sample at capture.
            near = [(abs(seen_ts - ts), found) for seen_ts, found in self._vision_seen if seen_ts <= ts + 300 and ts - seen_ts < 1500]
            if near:
                shot["vision"], shot["vision_source"] = min(near, key=lambda pair: pair[0])[1], "state"
        m["evidence"].append(shot)
        self._dirty = True
        if m is not self._m or m["status"] == "complete":
            self._save(m)

    def _store_map(self, site_id, jpg):
        """Keep the site's overhead picture next to the missions (one file per site, not one copy per mission)."""
        if not isinstance(jpg, str) or len(jpg) < 2000 or jpg.endswith("..."):
            return None
        try:
            data = base64.b64decode(jpg, validate=True)
            if data[:2] != b"\xff\xd8":
                return None
            folder = self.data_dir / "maps"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / (re.sub(r"[^A-Za-z0-9_-]", "", str(site_id or "site")) + ".jpg")
            if not path.exists() or path.stat().st_size != len(data):
                path.write_bytes(data)
            return str(path)
        except (OSError, ValueError):
            return None

    # ---------------------------------------------------------------- AI vision and insights

    @staticmethod
    def _asset_for(m, ident, label):
        return _asset_of(m, ident, label)

    def _vision(self, m, detections, ts):
        """What the detector saw over the mission: one entry per kind and object, with its best confidence."""
        store = m.setdefault("vision", {})
        found = store.setdefault("detections", {})
        store["frames"] = store.get("frames", 0) + 1
        if detections:
            store["with_detections"] = store.get("with_detections", 0) + 1
        for d in detections:
            key = d["kind"] + "|" + (d["id"] or d["label"])
            rec = found.get(key)
            if rec is None:
                if len(found) >= 60:
                    continue
                rec = found[key] = {"kind": d["kind"], "id": d["id"], "label": d["label"], "asset_id": self._asset_for(m, d["id"], d["label"]),
                                    "first": ts, "last": ts, "frames": 0, "conf_max": 0.0, "conf_sum": 0.0, "best_ts": ts, "value": None}
                self._dirty = True
            rec["last"], rec["frames"] = ts, rec["frames"] + 1
            rec["conf_sum"] = round(rec["conf_sum"] + d["conf"], 3)
            if d["conf"] > rec["conf_max"]:
                rec["conf_max"], rec["best_ts"] = d["conf"], ts
                if d["value"]:
                    rec["value"] = d["value"]
            elif d["value"] and not rec["value"]:
                rec["value"] = d["value"]

    def _feed_engine(self, msg):
        """The recorder's own insights service (only while the gateway sends none)."""
        if self._engine is None:
            return
        try:
            self._engine.observe(msg)
        except Exception:
            log.exception("insights engine failed: AI insights stop for this run")
            self._engine = None

    def _engine_tick(self, ts):
        if self._engine is None or ts - self._engine_at < 2000:
            return
        self._engine_at = ts
        try:
            found = self._engine.snapshot()
        except Exception:
            log.exception("insights engine failed: AI insights stop for this run")
            self._engine = None
            return
        if isinstance(found, dict) and found.get("assets"):
            self._on_insights(dict(found, ts=found.get("ts") or ts), "recorder")

    def _on_insights(self, msg, source):
        """An `insights` message from the gateway's service ("gateway") or from the recorder's own engine ("recorder").
        The gateway's replaces the recorder's own as soon as it arrives."""
        m = self._m
        if not m:
            return
        ins = m.get("insights")
        if ins and ins.get("source") == "gateway" and source == "recorder":
            return
        if ins and ins.get("source") == "recorder" and source == "gateway":
            m["insights"] = None
        if _take_insights(m, msg, source):
            self._dirty = True

    def _previous_for(self, m):
        """The patrol of the same site before this one: the most recent completed mission (or, when none completed, the
        most recent interrupted one with results), summarised for the 'since last patrol' comparison."""
        site, started = m["site"]["id"], m["started"]
        best = None
        for path in self.missions_dir.glob("*.json"):
            if path.stem == m["id"]:
                continue
            try:
                old = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if old.get("site", {}).get("id") != site or float(old.get("started") or 0) >= started:
                continue
            if old.get("status") not in ("complete", "aborted") or not any(c.get("results") for c in old.get("checkpoints") or []):
                continue
            rank = (old["status"] == "complete", float(old["started"]))
            if best is None or rank > best[0]:
                best = (rank, old)
        return _previous_summary(best[1]) if best else None

    # ---------------------------------------------------------------- persistence

    def _save(self, m):
        m["summary"] = mission_summary(m)
        _atomic_write(self.missions_dir / (m["id"] + ".json"), json.dumps(m, ensure_ascii=False, separators=(",", ":")))
        self._dirty = False
        self._saved_at = time.monotonic()

    @staticmethod
    def _row(m):
        summary = m.get("summary") or mission_summary(m)
        return {"id": m["id"], "site": m["site"]["name"], "started": _iso(m["started"], m.get("tz")),
                "ended": _iso(m["ended"], m.get("tz")), "status": m["status"], "findings": summary["findings"]}


# ------------------------------------------------------------------------------------------------ findings

def _split_title(title, asset_label=""):
    """'Transfer pump P-14 · bearing over-temperature' -> ('Transfer pump P-14', 'bearing over-temperature')."""
    parts = [p.strip() for p in (title or "").split(" · ") if p.strip()]
    if len(parts) >= 2:
        return parts[0], " · ".join(parts[1:])
    return asset_label, (parts[0] if parts else "")


def _cap(text):
    return text[:1].upper() + text[1:] if text else text


def mission_findings(m):
    """Everything the asset owner has to know about, most severe first. Each finding is a plain dict; the report
    table and the summary are both written from this list.

    rank 0  critical incident, open            rank 2  out of band at an inspection (open)
    rank 1  critical incident, resolved        rank 3  out of band on a monitored asset that was not inspected
    rank 4  out of band, corrected and verified    rank 5  flagged for follow-up by the control room
    """
    findings, covered = [], set()
    assets = {a["id"]: a for a in m["assets"]}
    orders = {}
    for wo in m["work_orders"]:
        orders[wo["asset_id"]] = wo            # the latest order per asset

    for al in m["alerts"]:
        resolved = al["state"] == "RESOLVED"
        asset_label, what = _split_title(al["title"], al["asset_label"])
        rec = assets.get(al["asset_id"])
        covered.add(al["asset_id"])
        wo = orders.get(al["asset_id"])
        findings.append({
            "kind": "incident", "rank": 1 if resolved else 0, "severity": "Critical", "status": "resolved" if resolved else "critical",
            "asset_id": al["asset_id"], "asset": al["asset_label"] or asset_label, "finding": _cap(what) or "Critical alert",
            "parameter": al["metric"], "measured": al["detected_value"] or "", "allowed": ("limit " + al["limit"]) if al["limit"] else "",
            "final": al.get("final_value") if resolved else None, "alert": al, "order": wo, "task": rec["task"] if rec else "",
        })

    for cp in m["checkpoints"]:
        first_bad = next((r for r in cp["results"] if r["state"] == CP_OUT_OF_BAND), None)
        if not first_bad or cp["id"] in covered:
            continue
        rec = assets.get(cp["id"]) or {}
        fixed = cp["state"] in (CP_RESOLVED, CP_NORMAL) and cp["results"][-1] is not first_bad
        covered.add(cp["id"])
        findings.append({
            "kind": "inspection", "rank": 4 if fixed else 2, "severity": "Out of band", "status": "resolved" if fixed else "out_of_band",
            "asset_id": cp["id"], "asset": cp["label"], "finding": (cp["metric"] or "Reading") + " outside the allowed band",
            "parameter": cp["metric"], "measured": first_bad["reading"], "allowed": (rec.get("band") or {}).get("text", ""),
            "final": cp["results"][-1]["reading"] if fixed else None, "alert": None, "order": orders.get(cp["id"]),
            "task": rec.get("task", ""), "on_route": cp["on_route"], "ts": first_bad["ts"],
        })

    for rec in m["assets"]:
        if rec["id"] in covered or not rec["worst"]:
            continue
        # Short excursions that came back by themselves are not findings; a reading that stays out is.
        if not rec["status"] and rec["out_of_band_s"] < 10:
            continue
        cp = m["checkpoints"][rec["index"]] if rec["index"] < len(m["checkpoints"]) else None
        pending = bool(rec["on_route"] and cp and cp["state"] < CP_NORMAL and m["status"] == "in_progress")
        worst = max((c for c in rec["status_changes"] if c["to"]), key=lambda c: c["to"], default=None)
        covered.add(rec["id"])
        findings.append({
            "kind": "monitoring", "rank": 3, "severity": "Out of band", "status": "out_of_band" if rec["status"] else "normal",
            "asset_id": rec["id"], "asset": rec["label"],
            "finding": "Monitored reading outside the allowed band" + (" · inspection pending" if pending else " · not inspected on this mission"),
            "parameter": rec["metric"], "measured": (rec["last"]["text"] if rec["status"] else (worst or {}).get("text", "")),
            "allowed": (rec.get("band") or {}).get("text", ""), "final": None, "alert": None, "order": orders.get(rec["id"]),
            "task": rec.get("task", ""), "on_route": rec["on_route"], "pending": pending,
        })

    flagged = {}
    for f in m["flags"]:
        flagged[f["label"]] = f
    for label, f in flagged.items():
        if not f["on"]:
            continue
        existing = next((x for x in findings if x["asset"] == label), None)
        if existing:
            existing["flagged"] = True
            continue
        findings.append({
            "kind": "flag", "rank": 5, "severity": "Observation", "status": "flagged", "asset_id": f.get("asset_id") or "",
            "asset": label, "finding": "Flagged for follow-up by the control room", "parameter": "", "measured": "", "allowed": "",
            "final": None, "alert": None, "order": orders.get(f.get("asset_id") or "-"), "task": "", "ts": f["ts"],
        })
    findings.sort(key=lambda f: f["rank"])
    return findings


def _route_counts(m):
    route = [c for c in m["checkpoints"] if c["on_route"]]
    total = max(m.get("route_total") or 0, len(route))
    return {
        "total": total,
        "done": sum(1 for c in route if c["state"] >= CP_NORMAL),
        "normal": sum(1 for c in route if c["state"] == CP_NORMAL),
        "anomalies": sum(1 for c in route if c["state"] >= CP_CRITICAL),
    }


def mission_summary(m):
    """The small dict that travels in `report_ready` and backs GET /api/missions."""
    findings = mission_findings(m)
    counts = _route_counts(m)
    alert = m["alerts"][0] if m["alerts"] else None
    resolve = None
    if alert and "resolved" in alert["steps"] and "detected" in alert["steps"]:
        resolve = round((alert["steps"]["resolved"]["ts"] - alert["steps"]["detected"]["ts"]) / 1000, 1)
    return {
        "site": m["site"]["name"], "mission": m["mission"], "robot": m["robot"], "status": m["status"],
        "outcome": _outcome(m, findings, counts),
        "checkpoints_done": counts["done"], "checkpoints_total": counts["total"],
        "checkpoints_normal": counts["normal"], "checkpoint_findings": counts["anomalies"],
        "findings": len(findings),
        "critical": sum(1 for f in findings if f["kind"] == "incident"),
        "out_of_band": sum(1 for f in findings if f["kind"] in ("inspection", "monitoring")),
        "open": sum(1 for f in findings if f["status"] in ("critical", "out_of_band", "flagged")),
        "incidents": len(m["alerts"]), "response_s": alert["response_s"] if alert else None, "resolve_s": resolve,
        "duration_s": m["duration_s"] if m["duration_s"] is not None else m["elapsed_s"],
        "distance_m": m["distance_m"], "evidence": len(m["evidence"]), "assets": len(m["assets"]),
        **_ai_summary(m, findings),
    }


# ------------------------------------------------------------------------------------------------ AI insights, history, plan

def _insight_assets(m):
    return ((m.get("insights") or {}).get("assets")) or {}


def _warning_of(rec):
    """An asset's early warning, or None. A risk-based one counts only when the risk rose from a lower level."""
    warning = (rec or {}).get("warning")
    if not warning or warning["basis"] != "risk" or warning.get("from") in ("low", "medium"):
        return warning
    change = next((c for c in rec.get("risk_changes") or [] if c["ts"] == warning["ts"]), None)
    if change and change.get("from") in ("low", "medium"):
        return dict(warning, **{"from": change["from"]})
    return None


def early_warnings(m):
    """Where the AI insights warned ahead of an event: before each alarm, and before a reading left its band without
    an alarm. A warning (see _take_insights) is a forecast to a band edge, or the risk rising to high or critical from
    a lower level; an asset that was already rated high at its first assessment was not warned about."""
    recs, assets = _insight_assets(m), {a["id"]: a for a in m["assets"]}
    out, covered = [], set()
    for al in m["alerts"]:
        rec, asset = recs.get(al["asset_id"]), assets.get(al["asset_id"])
        detected = (al["steps"].get("detected") or {}).get("ts") or al.get("since")
        warning = _warning_of(rec)
        if not warning or not detected or warning["ts"] >= detected:
            continue
        covered.add(al["asset_id"])
        # "left its band" only when the monitored reading went out of band by itself, before the alarm at inspection
        exit_ts = next((c["ts"] for c in (asset or {}).get("status_changes", [])
                        if c["from"] == 0 and c["to"] == 1 and m["started"] < c["ts"] < detected - 500), None)
        out.append(dict(warning, kind="alarm", asset_id=al["asset_id"], label=al["asset_label"] or (asset or {}).get("label", ""),
                        metric=al.get("metric") or (asset or {}).get("metric", ""), event_ts=detected, lead_s=(detected - warning["ts"]) / 1000,
                        exit_ts=exit_ts, unit=(rec or {}).get("unit", "")))
    for asset in m["assets"]:
        rec = recs.get(asset["id"])
        if asset["id"] in covered or not rec or not rec.get("warning") or rec["warning"]["basis"] != "forecast":
            continue                       # without an alarm only a forecast counts: the band exit is the event itself
        exit_ts = next((c["ts"] for c in asset["status_changes"] if c["from"] == 0 and c["to"] == 1 and c["ts"] > rec["warning"]["ts"]), None)
        if exit_ts:
            out.append(dict(rec["warning"], kind="band", asset_id=asset["id"], label=asset["label"], metric=asset.get("metric", ""),
                            event_ts=exit_ts, lead_s=(exit_ts - rec["warning"]["ts"]) / 1000, exit_ts=exit_ts, unit=rec.get("unit", "")))
    return sorted(out, key=lambda w: w["event_ts"])


USE_INSIGHTS_MODULE = True      # False: never compute missing insights with gateway/insights.py (the report says "not available")
_DERIVED = {}                   # (mission id, updated, readings) -> insights computed from the record


def insights_from_record(m, engine=None):
    """The AI insights of a mission that has none on record (recorded before the service existed, or while it was not
    running), computed by gateway/insights.py from the readings kept with the mission: the stored per-asset trends,
    statuses and alert are replayed to a fresh Insights instance as state messages, and its snapshots are taken in
    the same way as live ones. The trends are down-sampled, so this is coarser than a live assessment.
    None when the module is not installed, fails, or the record has no readings."""
    if not m.get("assets"):
        return None
    key = (m["id"], m.get("updated"), sum(len(a.get("trend") or []) for a in m["assets"]))
    if engine is None and key in _DERIVED:
        return copy.deepcopy(_DERIVED[key])
    factory = engine or _load_insights_engine()
    if factory is None:
        return None
    times = sorted({p[0] for a in m["assets"] for p in a.get("trend") or []})
    if len(times) < 4:
        return None
    try:
        import tempfile
        service = factory(Path(tempfile.gettempdir()) / "liveops-report-no-history")     # comparisons with earlier patrols are the report's own
        work = {"id": m["id"], "started": m["started"], "updated": m["updated"], "assets": m["assets"], "insights": None}
        cursors = [0] * len(m["assets"])
        taken, every = -1e9, max(2.0, (times[-1] - times[0]) / 120.0)
        service.observe({"t": "site", "id": m["site"]["id"]})
        service.observe({"t": "mission", "site": m["site"]["id"], "ts": m["started"]})
        for t in times:
            ts = m["started"] + t * 1000
            rows = []
            for i, a in enumerate(m["assets"]):
                trend = a.get("trend") or []
                while cursors[i] + 1 < len(trend) and trend[cursors[i] + 1][0] <= t:
                    cursors[i] += 1
                if not trend or trend[cursors[i]][0] > t:
                    continue
                status = 0
                for change in a.get("status_changes") or []:
                    if change["ts"] <= ts + 500:
                        status = change["to"] or 0
                row = {"id": a["id"], "label": a["label"], "value": "%.1f %s" % (trend[cursors[i]][1], a.get("unit") or ""), "s": status, "o": 0}
                if a.get("band"):
                    row["min"], row["max"] = a["band"]["min"], a["band"]["max"]
                rows.append(row)
            alert = {"active": False}
            for al in m.get("alerts") or []:
                begun = (al["steps"].get("detected") or {}).get("ts") or al.get("since")
                done = (al["steps"].get("resolved") or {}).get("ts")
                if begun and begun <= ts and (done is None or ts < done):
                    alert = {"active": True, "state": "ACTIVE", "asset": al.get("asset_label"), "limit": al.get("limit")}
            service.observe({"t": "state", "ts": ts, "site": m["site"]["id"], "elapsed": t, "assets": rows, "alert": alert, "card": {}, "verdict": ""})
            if t - taken >= every:
                taken = t
                found = service.snapshot()
                if isinstance(found, dict) and found.get("assets"):
                    _take_insights(work, dict(found, ts=ts), "report", fill_bands=False)
        derived = work["insights"]
    except Exception:
        log.exception("AI insights could not be computed from the record of %s", m.get("id"))
        return None
    if engine is None and derived:
        if len(_DERIVED) > 16:
            _DERIVED.clear()
        _DERIVED[key] = copy.deepcopy(derived)
    return derived


def with_insights(m):
    """The mission with AI insights: its own when it has them, else computed from its record (see insights_from_record)
    when gateway/insights.py is installed. The record itself is not changed."""
    if _insight_assets(m) or not USE_INSIGHTS_MODULE:
        return m
    derived = insights_from_record(m)
    return dict(m, insights=derived) if derived else m


def _ranked_insights(m):
    """The last assessment of every asset, most at risk first (the service's ranking, then health)."""
    ins = m.get("insights") or {}
    recs = _insight_assets(m)
    order = {aid: i for i, aid in enumerate(ins.get("ranking") or [])}
    rows = [rec for rec in recs.values() if rec.get("last")]
    rows.sort(key=lambda r: (order.get(r["id"], 999), -(RISKS.index(r["last"]["risk"]) if r["last"]["risk"] in RISKS else -1),
                             r["last"]["health"] if r["last"]["health"] is not None else 101))
    return rows


def since_last(m):
    """This mission against the previous patrol of the site (m["previous"]): mission totals and the per-asset change
    of the reading as found. None when there is no earlier patrol."""
    prev = m.get("previous")
    if not prev:
        return None
    now = _previous_summary(m)
    rows = []
    for rec in m["assets"]:
        a, p = now["assets"].get(rec["id"]), prev["assets"].get(rec["id"])
        if not a:
            continue
        unit_now = a.get("found_unit") or a["unit"]
        unit_then = ((p.get("found_unit") or parse_value(p.get("found_text"))[1] or p.get("unit")) if p else "") or ""
        row = {"id": rec["id"], "label": rec["label"], "unit": unit_now if a["found"] is not None else unit_then,
               "metric": (a.get("found_metric") if a["found"] is not None else "") or a["metric"] or (p or {}).get("found_metric") or (p or {}).get("metric", ""),
               "then": p["found"] if p else None, "then_text": p["found_text"] if p else "", "now": a["found"], "now_text": a["found_text"],
               "how": a["how"] or (p or {}).get("how", ""), "status_then": p["status"] if p else None, "status_now": a["status"],
               "delta": None, "weight": 0.0, "known": bool(p)}
        if p and a["found"] is not None and p["found"] is not None and (not unit_then or unit_then == unit_now):
            row["delta"] = round(a["found"] - p["found"], 3)
            band = rec.get("band") or p.get("band")
            scale = (band["max"] - band["min"]) if band and band["max"] > band["min"] else max(abs(p["found"]), 1.0)
            row["weight"] = abs(row["delta"]) / scale
        rows.append(row)
    now_names = {f["asset_id"] or f["asset"]: f for f in now["finding_list"]}
    then_names = {f["asset_id"] or f["asset"]: f for f in prev["finding_list"]}
    moved = [r for r in rows if r["delta"] is not None and r["weight"] >= 0.02]
    return {"previous": prev, "now": now, "rows": rows,
            "new": [f for key, f in now_names.items() if key not in then_names],
            "cleared": [f for key, f in then_names.items() if key not in now_names],
            "biggest": max(moved, key=lambda r: r["weight"]) if moved else None}


def _crew(m):
    """Who responds on this site: the crew named by the alert, else the site's response text ('Dispatch fire crew')."""
    for al in m["alerts"]:
        if al.get("crew"):
            return al["crew"]
    response = (m["site"].get("response") or "").strip()
    response = re.sub(r"^dispatch\s+", "", response, flags=re.I)
    return _cap(response) if response else "Response crew"


def _plain_task(text):
    """The catalogue's task texts are written for the simulator ('Simulate servicing the bearing assembly.')."""
    text = (text or "").strip().rstrip(".")
    text = re.sub(r"^Simulate\s+", "", text)
    text = re.sub(r"\b(simulated|in the simulator)\s*", "", text).strip()
    return _cap(text)


PRIORITY_TEXT = {"P1": "Immediate", "P2": "Within 24 h", "P3": "Next maintenance"}


def action_plan(m, findings=None):
    """Prioritised actions from the findings and the AI insights. P1 immediate, P2 within 24 hours, P3 at the next
    planned maintenance. Owner roles: the site's response crew for incidents, Maintenance for work on an instrument,
    Operations for inspections, monitoring and follow-up flags.

    P1  an open incident; an asset the AI rates critical while its reading is still moving further out of band; a
        confident forecast (0.6 or more) that a reading leaves its band within 10 minutes
    P2  a reading out of band, the follow-up of a resolved incident, high or critical AI risk, a forecast within the hour
    P3  medium AI risk, a corrected reading to confirm at the next patrol, a follow-up flag"""
    findings = mission_findings(m) if findings is None else findings
    recs = _insight_assets(m)
    assets = {a["id"]: a for a in m["assets"]}
    crew = _crew(m)
    items, covered = [], set()

    def risk_of(asset_id):
        last = (recs.get(asset_id) or {}).get("last") or {}
        return last.get("risk"), last.get("forecast"), last

    def urgent(asset_id):
        """Critical and still getting worse, or about to leave its band."""
        risk, fc, last = risk_of(asset_id)
        band, value, trend = (assets.get(asset_id) or {}).get("band"), last.get("value"), last.get("trend")
        worsening = bool(band and value is not None and ((value > band["max"] and trend == "rising") or (value < band["min"] and trend == "falling")))
        soon = bool(fc and fc["seconds"] <= 600 and (fc.get("conf") is None or fc["conf"] >= 0.6))
        return (risk == "critical" and worsening) or soon

    def add(priority, action, asset_id, label, owner, order, status, basis):
        items.append({"priority": priority, "action": action, "asset_id": asset_id, "asset": label, "owner": owner,
                      "order": order["id"] if order else "", "status": status, "basis": basis})

    for f in findings:
        covered.add(f["asset_id"])
        risk, fc, last = risk_of(f["asset_id"])
        rec = assets.get(f["asset_id"]) or {}
        wo = f.get("order")
        if f["kind"] == "incident":
            al = f["alert"]
            if al["state"] != "RESOLVED":
                limit = (" and confirm %s back within %s" % ((al["metric"] or "the reading").lower(), _nb(al["limit"]))) if al.get("limit") else ""
                add("P1", "Complete the incident response on %s: %s%s." % (f["asset"], (al["response"] or "dispatch the response crew").lower(), limit),
                    f["asset_id"], f["asset"], al.get("crew") or crew, wo,
                    {"ACTIVE": "Awaiting acknowledgement", "ACKNOWLEDGED": "Acknowledged", "DISPATCHED": "Crew dispatched",
                     "ON SCENE": "Crew on scene"}.get(al["state"], "Open"), "incident")
            else:
                add("P1" if urgent(f["asset_id"]) else "P2",
                    "Find the cause of the %s on %s and confirm it is fit to return to normal duty." % ((f["finding"] or "incident").lower(), f["asset"]),
                    f["asset_id"], f["asset"], al.get("crew") or crew, wo, "Open", "incident")
        elif f["kind"] in ("inspection", "monitoring") and f["status"] == "out_of_band":
            priority = "P1" if urgent(f["asset_id"]) else "P2"
            if wo and wo["state"] < 4:
                status = {1: "Diagnosed", 2: "Service in progress", 3: "Awaiting verification"}.get(wo["state"], "Open")
                if wo["state"] == 3:
                    add(priority, "Send the robot to verify %s and close %s (serviced, awaiting verification)." % (f["asset"], wo["id"]),
                        f["asset_id"], f["asset"], "Operations", wo, status, "finding")
                else:
                    add(priority, "Complete %s on %s (%s), then verify the reading by robot." % (
                        wo["id"], f["asset"], "service in progress" if wo["state"] == 2 else "diagnosed, service required"),
                        f["asset_id"], f["asset"], "Maintenance", wo, status, "finding")
            elif f["kind"] == "monitoring" and f.get("pending"):
                add(priority, "Inspect %s at its checkpoint later on this route (%s %s)." % (f["asset"], (f["parameter"] or "reading").lower(), _nb(f["measured"])),
                    f["asset_id"], f["asset"], "Operations", wo, "Scheduled", "finding")
            elif f["kind"] == "monitoring":
                band = (", allowed %s" % _nb(f["allowed"])) if f["allowed"] else ""
                add(priority, "Inspect %s by robot (%s %s%s) and raise a work order if the reading is confirmed." % (
                    f["asset"], (f["parameter"] or "reading").lower(), _nb(f["measured"]), band), f["asset_id"], f["asset"], "Operations", wo, "Open", "finding")
            else:
                task = _plain_task(rec.get("task"))
                add(priority, "Raise a work order on %s%s, then verify the reading by robot." % (f["asset"], (": " + task.lower()) if task else ""),
                    f["asset_id"], f["asset"], "Maintenance", wo, "Open", "finding")
        elif f["kind"] in ("inspection", "monitoring"):
            add("P3", "Confirm at the next patrol that %s holds at %s." % (f["asset"], _nb(f["final"] or f["measured"])),
                f["asset_id"], f["asset"], "Operations", wo, "Open", "finding")
        elif f["kind"] == "flag":
            add("P2" if risk in ("high", "critical") else "P3", "Review %s on site and close the follow-up flag." % f["asset"],
                f["asset_id"], f["asset"], "Operations", wo, "Open", "flag")

    for rec in _ranked_insights(m):
        if rec["id"] in covered:
            continue
        last = rec["last"]
        risk, fc = last["risk"], last["forecast"]
        soon = fc["seconds"] if fc else None
        if urgent(rec["id"]):
            priority = "P1"
        elif risk in ("high", "critical") or (soon is not None and soon <= 3600):
            priority = "P2"
        elif risk == "medium" or (soon is not None and soon <= 7 * 86400):
            priority = "P3"
        else:
            continue
        asset = assets.get(rec["id"]) or {}
        if fc and fc.get("limit") is not None:
            why = "forecast to reach %s in %s at the current rate" % (_nb("%s %s" % (_num_text(fc["limit"]), rec["unit"])).strip(), _eta(fc["seconds"]))
        else:
            why = "rated %s risk (health %s/100)" % (risk or "elevated", _num_text(last["health"]) if last["health"] is not None else "—")
        advice = last["advice"].rstrip(".") if last.get("advice") else "Check %s and adjust before it leaves its band" % ((asset.get("metric") or "the reading").lower())
        add(priority, "%s: %s; %s." % (rec["label"], why, advice[:1].lower() + advice[1:]), rec["id"], rec["label"], "Operations", None, "Open", "insights")

    rank = {"P1": 0, "P2": 1, "P3": 2}
    items.sort(key=lambda i: (rank[i["priority"]], i["status"] == "Scheduled"))
    for n, item in enumerate(items, 1):
        item["ref"] = "A%d" % n
    return items


def _eta(seconds):
    """'~35 s', '~9 min', '~3 h', '~2 days'."""
    if seconds is None:
        return "—"
    if seconds < 90:
        return "~%d s" % max(5, int(round(seconds / 5.0) * 5))
    if seconds < 90 * 60:
        return "~%d min" % round(seconds / 60)
    if seconds < 48 * 3600:
        return "~%d h" % round(seconds / 3600)
    return "~%d days" % round(seconds / 86400)


def _ai_summary(m, findings):
    """What travels in report_ready about the AI and the history (all None when not available)."""
    warnings = early_warnings(m)
    ranked = _ranked_insights(m)
    top = ranked[0]["last"] if ranked else None
    since = since_last(m)
    plan = action_plan(m, findings)
    return {
        "early_warning_s": round(warnings[0]["lead_s"], 1) if warnings and warnings[0]["kind"] == "alarm" else None,
        "highest_risk": {"id": top["id"], "label": top["label"], "risk": top["risk"], "health": top["health"]} if top else None,
        "previous": {"id": since["previous"]["id"], "findings": since["previous"]["findings"], "response_s": since["previous"]["response_s"]} if since else None,
        "actions": {p: sum(1 for i in plan if i["priority"] == p) for p in ("P1", "P2", "P3")},
    }


def _plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def _outcome(m, findings, counts):
    incidents = [f for f in findings if f["kind"] == "incident"]
    open_incidents = [f for f in incidents if f["status"] == "critical"]
    bad = [f for f in findings if f["kind"] in ("inspection", "monitoring") and f["status"] == "out_of_band"]
    fixed = [f for f in findings if f["kind"] in ("inspection", "monitoring") and f["status"] != "out_of_band"]
    flags = [f for f in findings if f["kind"] == "flag"]
    parts = []
    if open_incidents:
        parts.append(_plural(len(open_incidents), "incident") + (" under response" if m["status"] == "in_progress" else " open"))
    if len(incidents) > len(open_incidents):
        parts.append(_plural(len(incidents) - len(open_incidents), "incident") + " resolved")
    if bad:
        parts.append(_plural(len(bad), "reading") + " out of band")
    if fixed:
        parts.append(_plural(len(fixed), "reading") + " corrected")
    if flags:
        parts.append(_plural(len(flags), "item") + " flagged")
    progress = "%d of %d checkpoints inspected" % (counts["done"], counts["total"])
    if m["status"] == "in_progress":
        return "In progress — " + ", ".join([progress] + parts)
    if m["status"] == "aborted":
        return "Interrupted — " + ", ".join([progress] + parts)
    if counts["done"] < counts["total"]:
        parts.insert(0, progress)
    return "Completed — " + (", ".join(parts) if parts else "no findings")


# ------------------------------------------------------------------------------------------------ formatting

_WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def _word(n):
    return _WORDS[n] if 0 <= n < len(_WORDS) else str(n)


def fmt_duration(seconds):
    if seconds is None:
        return "—"
    seconds = int(round(seconds))
    if seconds < 60:
        return "%d\u00a0s" % seconds
    if seconds < 3600:
        return "%d\u00a0min\u00a0%02d\u00a0s" % (seconds // 60, seconds % 60)
    return "%d\u00a0h\u00a0%02d\u00a0min" % (seconds // 3600, seconds % 3600 // 60)


def fmt_elapsed(seconds):
    """Elapsed time next to a timeline step: tenths under a minute, whole seconds after."""
    if seconds is None:
        return ""
    if seconds < 60:
        return "%.1f\u00a0s" % seconds
    return fmt_duration(seconds)


def _nb(text):
    """Keep a number and its unit on one line."""
    return (text or "").replace(" ", "\u00a0")


def _split_reading(text):
    value, unit = parse_value(text)
    if value is None:
        return (text or "", "")
    return (_NUM.match(text).group(1), unit)


# ------------------------------------------------------------------------------------------------ inline SVG

_INK, _MUTED, _RULE, _BANDFILL = "#1b2229", "#6a7580", "#c9d1d8", "#dfe5ea"


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def svg_gauge(readings, band=None, limit=None, width=108, height=18):
    """Where a reading sits against its allowed band. `readings` is one value, or [detected, verified] for a
    checkpoint that was corrected: the first is drawn hollow, the last solid, joined by a line."""
    values = [v for v in (readings if isinstance(readings, (list, tuple)) else [readings]) if v is not None]
    if not values:
        return ""
    lo = band["min"] if band else None
    hi = band["max"] if band else (limit if limit is not None else None)
    if hi is None:
        return ""
    if lo is None:
        lo = min(0.0, min(values)) if min(values + [hi]) >= 0 else min(values)
        open_low = True
    else:
        open_low = False
    span = (hi - lo) or 1.0
    d0, d1 = lo - span * (0.12 if open_low else 0.45), hi + span * 0.45
    d0, d1 = min(d0, min(values) - span * 0.12), max(d1, max(values) + span * 0.12)
    pad = 5.0
    sx = lambda v: pad + (v - d0) / (d1 - d0) * (width - 2 * pad)
    y = height / 2
    out = ['<svg class="gauge" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">' % (
        width, height, width, height, _esc("reading %s against band %s to %s" % (_num_text(values[-1]), _num_text(lo), _num_text(hi))))]
    out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (pad, y, width - pad, y, _RULE))
    out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="7" rx="1.5" fill="%s"/>' % (sx(lo), y - 3.5, sx(hi) - sx(lo), _BANDFILL))
    for edge in ([hi] if open_low else [lo, hi]):
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (sx(edge), y - 5.5, sx(edge), y + 5.5, _MUTED))
    if len(values) > 1 and abs(sx(values[0]) - sx(values[-1])) > 1:
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="2 1.5"/>' % (
            sx(values[0]), y, sx(values[-1]), y, _INK))
        out.append('<circle cx="%.1f" cy="%.1f" r="2.9" fill="#fff" stroke="%s" stroke-width="1.2"/>' % (sx(values[0]), y, _INK))
    out.append('<circle cx="%.1f" cy="%.1f" r="3.1" fill="%s" stroke="#fff" stroke-width="1"/>' % (sx(values[-1]), y, _INK))
    out.append("</svg>")
    return "".join(out)


def svg_sparkline(points, band=None, width=104, height=24, title="", forecast=None):
    """Reading over the mission with the allowed band shaded behind it. `points` is [[seconds, value], ...].
    `forecast` ({"rate_s": unit per second, "seconds": time to the band edge, "limit": edge}) adds the AI forecast as a
    dashed extension from the last reading: to the band edge when it is reached within a third of the plotted time,
    otherwise as far as that third goes."""
    points = [p for p in points or [] if p[1] is not None]
    if len(points) < 2:
        return ""
    t0, t1 = points[0][0], points[-1][0]
    ext = None
    if forecast and forecast.get("rate_s") and forecast.get("seconds") is not None:
        cap = max((t1 - t0) * 0.33, 6.0)
        reach = min(float(forecast["seconds"]), cap)
        end = points[-1][1] + forecast["rate_s"] * reach
        if forecast["seconds"] <= cap and forecast.get("limit") is not None:
            end = forecast["limit"]
        ext = (t1 + reach, end, forecast["seconds"] <= cap)
    values = [p[1] for p in points] + ([ext[1]] if ext else [])
    lo, hi = min(values), max(values)
    if band:
        lo, hi = min(lo, band["min"]), max(hi, band["max"])
    else:
        # Without a band there is no scale to judge against: show at least a tenth of the value, so that
        # instrument noise stays a flat line and only a real change stands out.
        least = max(abs(lo + hi) / 2 * 0.1, 1e-6)
        if hi - lo < least:
            mid = (lo + hi) / 2
            lo, hi = mid - least / 2, mid + least / 2
    extra = (hi - lo) * 0.08
    lo, hi = lo - extra, hi + extra
    t_end = ext[0] if ext else t1
    px, py = 3.0, 3.0
    sx = lambda t: px + (t - t0) / ((t_end - t0) or 1) * (width - 2 * px - 2)
    sy = lambda v: height - py - (v - lo) / (hi - lo) * (height - 2 * py)
    out = ['<svg class="spark" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">' % (width, height, width, height, _esc(title or "trend"))]
    if title:
        out.append("<title>%s</title>" % _esc(title))
    if band:
        top, bottom = sy(band["max"]), sy(band["min"])
        out.append('<rect x="0" y="%.1f" width="%d" height="%.1f" fill="%s"/>' % (top, width, max(bottom - top, 1), _BANDFILL))
    path = " ".join("%s%.1f,%.1f" % ("M" if i == 0 else "L", sx(t), sy(v)) for i, (t, v) in enumerate(points))
    out.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round"/>' % (path, _INK))
    if ext:
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.3" stroke-dasharray="2.2 1.8" stroke-linecap="round"/>' % (
            sx(t1), sy(points[-1][1]), sx(ext[0]), sy(ext[1]), ACCENT))
        if ext[2]:
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.3"/>' % (sx(ext[0]), sy(ext[1]) - 3, sx(ext[0]), sy(ext[1]) + 3, ACCENT))
    out.append('<circle cx="%.1f" cy="%.1f" r="2" fill="%s"/>' % (sx(points[-1][0]), sy(points[-1][1]), _INK))
    out.append("</svg>")
    return "".join(out)


def svg_health(health, width=44, height=6):
    """Health 0–100 as a short bar: the filled part is the score."""
    if health is None:
        return ""
    fill = max(0.0, min(1.0, health / 100.0)) * width
    return ('<svg class="bar" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="health %d of 100">'
            '<rect x="0" y="0" width="%d" height="%d" rx="1" fill="%s"/><rect x="0" y="0" width="%.1f" height="%d" rx="1" fill="%s"/></svg>'
            % (width, height, width, height, health, width, height, _BANDFILL, fill, height, ACCENT))


def svg_risk(level):
    """Risk low…critical as one to four filled squares of four."""
    if level is None:
        return ""
    cells = "".join('<rect x="%d" y="0" width="5" height="5" fill="%s"/>' % (i * 7, _INK if i <= level else _BANDFILL) for i in range(4))
    return '<svg class="risk" viewBox="0 0 26 5" width="26" height="5" aria-hidden="true">%s</svg>' % cells


def _vision_name(d):
    return d["label"] if d["kind"] == "asset" else VISION_NAMES.get(d["kind"], d["kind"].capitalize())


def svg_boxes(detections, width, height):
    """The detector's boxes over an evidence photo, in the photo's own proportions (drawn by the report; the photo
    underneath is the original frame)."""
    boxes = [d for d in detections or [] if d.get("box")]
    if not boxes or not width or not height:
        return ""
    vw, vh = 1000.0, 1000.0 * height / width
    size, tall = 24.0, 31.0
    frames, labels, taken = [], [], []
    for d in sorted(boxes, key=lambda d: (VISION_ORDER.get(d["kind"], 9), -d["conf"])):
        u0, v0, u1, v1 = d["box"]
        x0, y0, x1, y1 = u0 * vw, v0 * vh, u1 * vw, v1 * vh
        frames.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="%s" stroke-width="4"/>' % (x0, y0, x1 - x0, y1 - y0, ACCENT))
        text = "%s %.2f" % (_vision_name(d), d["conf"]) + (" · %s" % d["value"] if d.get("value") else "")
        wide = len(text) * size * 0.57 + 14
        tx = min(max(x0 - 2, 0), max(vw - wide, 0))
        # Above the box when there is room, else below it, else inside its top edge; never on top of another label.
        places = [y0 - tall - 1, y1 + 1, y0 + 3] + [y0 + 3 + n * (tall + 2) for n in range(1, 12)]
        clear = lambda ty: 0 <= ty <= vh - tall and not any(tx < ox + ow and ox < tx + wide and ty < oy + tall and oy < ty + tall for ox, oy, ow in taken)
        ty = next((y for y in places if clear(y)), min(max(y0 + 3, 0), vh - tall))
        taken.append((tx, ty, wide))
        labels.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" fill-opacity=".88"/>' % (tx, ty, wide, tall, _INK))
        labels.append('<text x="%.1f" y="%.1f" fill="#fff" font-size="%d" font-weight="700" font-family="inherit">%s</text>' % (tx + 7, ty + size - 1, size, _esc(text)))
    return ('<svg class="boxes" viewBox="0 0 %d %d" preserveAspectRatio="none" aria-hidden="true">' % (vw, round(vh))) + "".join(frames) + "".join(labels) + "</svg>"


def svg_incident(alert, tz, limit_value, width=640, height=150):
    """The alert's measurement from detection to closure, with the limit and the response steps marked."""
    points = [p for p in alert.get("trend") or [] if p[1] is not None]
    if len(points) < 3:
        return ""
    unit = alert.get("unit") or ""
    values = [p[1] for p in points]
    lo, hi = min(values + ([limit_value] if limit_value is not None else [])), max(values + ([limit_value] if limit_value is not None else []))
    extra = (hi - lo or 1) * 0.14
    lo, hi = lo - extra, hi + extra
    t0, t1 = 0.0, max(points[-1][0], 1.0)
    left, right, top, bottom = 46.0, 58.0, 10.0, 30.0
    sx = lambda t: left + (t - t0) / (t1 - t0) * (width - left - right)
    sy = lambda v: height - bottom - (v - lo) / (hi - lo) * (height - top - bottom)
    font = 'font-family="inherit" font-size="9.5"'
    out = ['<svg class="incident-chart" viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s">' % (
        width, height, _esc("%s from detection to closure" % (alert.get("metric") or "Reading")))]
    base = height - bottom
    out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' % (left, base, width - right, base, _RULE))
    steps = alert.get("steps") or {}
    detected = (steps.get("detected") or {}).get("ts")
    names = {"detected": "Detected", "acknowledged": "Acknowledged", "dispatched": "Dispatched", "on_scene": "On scene", "resolved": "Resolved"}
    last_x = -100.0
    for key in ALERT_ORDER:
        step = steps.get(key)
        if not step or detected is None:
            continue
        t = (step["ts"] - detected) / 1000
        if t < t0 - 0.5 or t > t1 + 0.5:
            continue
        x = sx(min(max(t, t0), t1))
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="2 2"/>' % (x, top, x, base + 4, _RULE))
        if x - last_x > 62:
            anchor = "start" if x < left + 30 else ("end" if x > width - right - 30 else "middle")
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s" fill="%s" %s>%s</text>' % (x, base + 15, anchor, _MUTED, font, names[key]))
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s" fill="%s" %s>+%s</text>' % (x, base + 26, anchor, _MUTED, font, _esc(fmt_elapsed(max(t, 0)))))
            last_x = x
    if limit_value is not None:
        y = sy(limit_value)
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="5 3"/>' % (left, y, width - right, y, _INK))
        out.append('<text x="%.1f" y="%.1f" text-anchor="end" fill="%s" %s>Limit</text>' % (left - 6, y - 1, _MUTED, font))
        out.append('<text x="%.1f" y="%.1f" text-anchor="end" fill="%s" %s>%s</text>' % (left - 6, y + 10, _INK, font, _esc(_nb(_num_text(limit_value) + " " + unit))))
    path = " ".join("%s%.1f,%.1f" % ("M" if i == 0 else "L", sx(t), sy(v)) for i, (t, v) in enumerate(points))
    out.append('<path d="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>' % (path, ACCENT))
    peak = max(points, key=lambda p: p[1])
    end = points[-1]
    out.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s" stroke="#fff" stroke-width="1.5"/>' % (sx(end[0]), sy(end[1]), _INK))
    out.append('<text x="%.1f" y="%.1f" fill="%s" %s font-weight="600">%s</text>' % (sx(end[0]) + 8, sy(end[1]) + 3.5, _INK, font, _esc(_nb(_num_text(end[1]) + " " + unit))))
    if abs(peak[1] - end[1]) > (hi - lo) * 0.15:
        out.append('<text x="%.1f" y="%.1f" text-anchor="end" fill="%s" %s font-weight="600">%s</text>' % (
            left - 6, sy(points[0][1]) + 3.5, _INK, font, _esc(_nb(_num_text(points[0][1]) + " " + unit))))
    out.append("</svg>")
    return "".join(out)


def svg_map(m, picture_uri=None, size=300):
    """Plan of the route: the robot's recorded track, the inspected assets numbered in route order (with a sight
    line from where the robot stood), other monitored assets and the dock. Drawn over the site's overhead picture
    when the mission has one. Returns (svg, caption)."""
    track = m.get("track") or []
    assets = {a["id"]: a for a in m["assets"]}
    stops = []
    for c in m["checkpoints"]:
        if not c["on_route"]:
            continue
        a = assets.get(c["id"]) or {}
        x, z = (a.get("x"), a.get("z")) if a.get("x") is not None else (c.get("x"), c.get("z"))
        if x is None or z is None:
            continue
        stood = next((r["at"] for r in c["results"] if r.get("at")), None)
        stops.append((c["index"] + 1, x, z, stood))
    area = m.get("map") or {}
    dock = area.get("dock") if area.get("dock") and area["dock"][0] is not None else None
    others = [(a["id"], a["x"], a["z"]) for a in m["assets"] if not a["on_route"] and a.get("x") is not None
              and not (dock and math.hypot(a["x"] - dock[0], a["z"] - dock[1]) < 2.5)]      # the dock is drawn as the dock
    points = list(track) + [[x, z] for _, x, z, _ in stops] + [[x, z] for _, x, z in others] + ([dock] if dock else [])
    if len(points) < 2:
        return "", ""
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    span = max(max(xs) - min(xs), max(zs) - min(zs), 8.0) + 9.0
    x0, z1 = cx - span / 2, cz + span / 2
    k = size / span
    sx = lambda x: (x - x0) * k
    sy = lambda z: (z1 - z) * k            # the overhead camera looks down with +z up the picture
    font = 'font-family="inherit"'
    halo = 'paint-order="stroke" stroke="#fff" stroke-width="3" stroke-linejoin="round"'
    out = ['<svg class="map" viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Route plan with the inspected assets">' % (size, size)]
    out.append('<defs><clipPath id="mapclip"><rect x="0" y="0" width="%d" height="%d"/></clipPath></defs>' % (size, size))
    out.append('<rect x="0" y="0" width="%d" height="%d" fill="#f6f8f9"/>' % (size, size))
    pictured = bool(picture_uri and all(key in area for key in ("x0", "z0", "x1", "z1")))
    if pictured:
        out.append('<g clip-path="url(#mapclip)"><image href="%s" x="%.1f" y="%.1f" width="%.1f" height="%.1f" preserveAspectRatio="none"/></g>' % (
            picture_uri, sx(area["x0"]), sy(area["z1"]), (area["x1"] - area["x0"]) * k, (area["z1"] - area["z0"]) * k))
    else:
        step = 10.0
        gx = math.ceil(x0 / step) * step
        while gx < x0 + span:
            out.append('<line x1="%.1f" y1="0" x2="%.1f" y2="%d" stroke="#e6eaed" stroke-width="1"/>' % (sx(gx), sx(gx), size))
            gx += step
        gz = math.ceil((z1 - span) / step) * step
        while gz < z1:
            out.append('<line x1="0" y1="%.1f" x2="%d" y2="%.1f" stroke="#e6eaed" stroke-width="1"/>' % (sy(gz), size, sy(gz)))
            gz += step
    if len(track) > 1:
        path = " ".join("%s%.1f,%.1f" % ("M" if i == 0 else "L", sx(x), sy(z)) for i, (x, z) in enumerate(track))
        out.append('<path d="%s" fill="none" stroke="#fff" stroke-width="4.6" stroke-linejoin="round" stroke-linecap="round" opacity=".92"/>' % path)
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="2.1" stroke-linejoin="round" stroke-linecap="round"/>' % (path, ACCENT))
    for _, x, z, stood in stops:
        if stood and math.hypot(x - stood[0], z - stood[1]) * k > 12:
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" stroke-dasharray="2.5 2"/>' % (
                sx(stood[0]), sy(stood[1]), sx(x), sy(z), _INK))
            out.append('<circle cx="%.1f" cy="%.1f" r="2.2" fill="%s" stroke="#fff" stroke-width="1"/>' % (sx(stood[0]), sy(stood[1]), _INK))
    for _, x, z in others:
        px, py = sx(x), sy(z)
        out.append('<rect x="%.1f" y="%.1f" width="7" height="7" fill="#fff" stroke="%s" stroke-width="1.3" transform="rotate(45 %.1f %.1f)"/>' % (px - 3.5, py - 3.5, _INK, px, py))
    if dock:
        px, py = sx(dock[0]), sy(dock[1])
        out.append('<rect x="%.1f" y="%.1f" width="9" height="9" fill="%s" stroke="#fff" stroke-width="1.2"/>' % (px - 4.5, py - 4.5, _INK))
        right = px < size - 50
        out.append('<text x="%.1f" y="%.1f" text-anchor="%s" fill="%s" font-size="9.5" font-weight="700" %s %s>Dock</text>' % (
            px + (9 if right else -9), py + 3.4, "start" if right else "end", _INK, halo, font))
    placed = []
    for number, x, z, _ in stops:
        px, py = sx(x), sy(z)
        for ox, oy in placed:              # assets that sit close together are nudged apart so every number stays readable
            if math.hypot(px - ox, py - oy) < 16:
                angle = math.atan2(py - oy, px - ox) if (px, py) != (ox, oy) else 0.0
                px, py = ox + 16 * math.cos(angle), oy + 16 * math.sin(angle)
        placed.append((px, py))
        out.append('<circle cx="%.1f" cy="%.1f" r="7.6" fill="#fff" stroke="%s" stroke-width="1.5"/>' % (px, py, _INK))
        out.append('<text x="%.1f" y="%.1f" text-anchor="middle" fill="%s" font-size="9.5" font-weight="700" %s>%d</text>' % (px, py + 3.4, _INK, font, number))
    bar = 10.0
    out.append('<g transform="translate(%.1f %.1f)"><line x1="0" y1="0" x2="%.1f" y2="0" stroke="%s" stroke-width="1.5"/>'
               '<line x1="0" y1="-3" x2="0" y2="3" stroke="%s" stroke-width="1.5"/><line x1="%.1f" y1="-3" x2="%.1f" y2="3" stroke="%s" stroke-width="1.5"/>'
               '<text x="%.1f" y="-5" text-anchor="middle" fill="%s" font-size="9" %s %s>10 m</text></g>' % (
                   10, size - 10, bar * k, _INK, _INK, bar * k, bar * k, _INK, bar * k / 2, _INK, halo, font))
    out.append('<rect x="0.5" y="0.5" width="%d" height="%d" fill="none" stroke="%s" stroke-width="1"/>' % (size - 1, size - 1, _MUTED))
    out.append("</svg>")
    caption = "Route plan%s. Blue line: recorded track of the robot. Numbers: inspected assets in route order" % (
        " over the site's overhead picture" if pictured else "")
    if any(stood for _, _, _, stood in stops):
        caption += "; a dashed line joins each to the point the robot inspected it from"
    caption += "."
    if others:
        caption += " Diamond: monitored asset off the route (%s)." % ", ".join(i for i, _, _ in others)
    return "".join(out), caption


def _map_picture(path):
    """The site's overhead picture, toned down to a pale grey backdrop so the route reads on top of it."""
    try:
        from PIL import Image, ImageOps
        picture = ImageOps.grayscale(Image.open(path))
        if picture.width > 900:
            picture = picture.resize((900, round(picture.height * 900 / picture.width)), Image.LANCZOS)
        picture = ImageOps.autocontrast(picture, cutoff=1).point(lambda value: 255 - (255 - value) * 0.32)
        buffer = io.BytesIO()
        picture.save(buffer, "JPEG", quality=80, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:
        return None                         # no Pillow, or no picture: the plan is drawn on a plain grid


# ------------------------------------------------------------------------------------------------ view model

_STATUS_LABEL = {"normal": "Normal", "out_of_band": "Out of band", "critical": "Critical", "resolved": "Resolved",
                 "pending": "Pending", "progress": "In progress", "missed": "Not inspected", "flagged": "Flagged",
                 "open": "Open", "closed": "Closed"}
_CP_STATUS = {CP_PENDING: "pending", CP_EN_ROUTE: "progress", CP_SCANNING: "progress", CP_NORMAL: "normal",
              CP_CRITICAL: "critical", CP_RESOLVED: "resolved", CP_OUT_OF_BAND: "out_of_band"}
_ASSET_STATUS = {0: "normal", 1: "out_of_band", 2: "critical"}


def _chip(status, label=None):
    return {"cls": status, "label": label or _STATUS_LABEL.get(status, status)}


_PICTURES = {}          # (path, mtime, size, max_width) -> (data URI, width, height, sha256): evidence is re-rendered often


def _picture(path, max_width=None):
    """A picture as (data URI, width, height, SHA-256 of the file), or None when the file is missing or unreadable.
    Evidence frames are 1920 px wide; for the report they are scaled to `max_width` when Pillow is available. The file
    itself is never changed."""
    try:
        path = Path(path)
        stat = path.stat()
    except (OSError, TypeError):
        return None
    key = (str(path), stat.st_mtime_ns, stat.st_size, max_width)
    if key in _PICTURES:
        return _PICTURES[key]
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data:
        return None
    digest = hashlib.sha256(data).hexdigest()
    mime = "image/png" if data[:4] == b"\x89PNG" else "image/svg+xml" if data.lstrip()[:4] in (b"<svg", b"<?xm") else "image/jpeg"
    width = height = None
    if mime != "image/svg+xml":
        try:
            from PIL import Image
            picture = Image.open(io.BytesIO(data))
            width, height = picture.size
            if max_width and mime == "image/jpeg" and picture.width > max_width:
                picture = picture.convert("RGB").resize((max_width, round(picture.height * max_width / picture.width)), Image.LANCZOS)
                buffer = io.BytesIO()
                picture.save(buffer, "JPEG", quality=84, optimize=True)
                data = buffer.getvalue()
        except Exception:
            pass
    found = ("data:%s;base64,%s" % (mime, base64.b64encode(data).decode("ascii")), width, height, digest)
    if len(_PICTURES) > 64:
        _PICTURES.clear()
    _PICTURES[key] = found
    return found


def _data_uri(path: Path, max_width=None):
    """A picture as a data URI, or None when the file is missing or unreadable."""
    found = _picture(path, max_width)
    return found[0] if found else None


def _actor(event):
    """Who acted: the control room (a person), the robot by itself, or the response crew."""
    text, level, mode = event["text"], event["level"], event.get("mode")
    if text.startswith("Presenter:"):
        return "Presenter"
    if re.match(r"^(Operator took|Autonomous patrol engaged|Mission paused|Mission resumed|Alert acknowledged by control room|"
                r"Flagged for follow-up|Flag cleared|Robot sent to|Visual check|Evidence E-|Camera source|Stereo 3D|WO-\d+ opened|"
                r"WO-\d+ · service started|WO-\d+ closed)", text):
        return "Control room"
    if re.match(r"^WO-\d+ · service complete", text) or " on scene · " in text:
        return "Maintenance" if text.startswith("WO-") else "Response crew"
    if text.startswith("Alert auto-acknowledged") or event.get("by") == "auto":
        return "Robot · automatic"
    if event.get("by") == "control room":
        return "Control room"
    if level in ("mission", "ok", "warn", "alert", "info", "dispatch"):
        if re.match(r"^(Checkpoint|Asset check)", text) and mode == "manual":
            return "Robot · operator-driven"
        return "Robot · autonomous" if mode != "manual" else "Robot"
    return "Robot"


_LEVEL_LABEL = {"mission": "Mission", "ok": "Result", "warn": "Finding", "alert": "Alert", "ack": "Response", "dispatch": "Response",
                "evidence": "Evidence", "info": "Info"}


def build_view(mission: dict, snapshots_dir=None, assets_dir=None) -> dict:
    """Everything the template prints, already worded and formatted."""
    m = with_insights(mission)
    tz = m.get("tz") or {"offset_min": 0, "label": "UTC"}
    snapshots_dir = Path(snapshots_dir) if snapshots_dir else DEFAULT_SNAPSHOTS
    assets_dir = Path(assets_dir) if assets_dir else DEFAULT_ASSETS
    clock = lambda ms: _local(ms, tz).strftime("%H:%M:%S") if ms else "—"
    started, ended = m["started"], m["ended"]
    in_progress, aborted = m["status"] == "in_progress", m["status"] == "aborted"
    duration = m["duration_s"] if m.get("duration_s") is not None else m["elapsed_s"]
    findings = mission_findings(m)
    counts = _route_counts(m)
    assets = {a["id"]: a for a in m["assets"]}
    by_alert_asset = {al["asset_id"]: al for al in m["alerts"]}
    rel = lambda ms: (ms - started) / 1000 if ms else None

    v = {"id": m["id"], "status": m["status"], "accent": ACCENT, "tz_label": tz["label"],
         "site": m["site"]["name"], "tagline": m["site"].get("tagline") or "", "mission": m["mission"] or "Inspection mission",
         "robot": m["robot"] or "—", "in_progress": in_progress, "aborted": aborted}
    start_local = _local(started, tz)
    v["date"] = "%d %s" % (start_local.day, start_local.strftime("%B %Y"))
    v["date_short"] = start_local.strftime("%Y-%m-%d")
    v["start"], v["end"] = clock(started), clock(ended) if ended else None
    v["as_of"] = clock(m["updated"])
    v["duration"] = fmt_duration(duration)
    v["generated"] = _dt.datetime.now(_dt.timezone(_dt.timedelta(minutes=tz["offset_min"]))).strftime("%d %B %Y, %H:%M").lstrip("0")
    v["doc_status"] = "Interim · mission in progress" if in_progress else "Incomplete · mission interrupted" if aborted else "Final"
    v["logo"] = _data_uri(assets_dir / "tatweer-logo.png") or _data_uri(assets_dir / "tatweer-mark.png")

    # ---- control mode
    control = m["control"]
    seen = control["auto_s"] + control["manual_s"]
    auto_share = control["auto_s"] / seen if seen > 0 else None
    if auto_share is None:
        mode_text, mode_phrase = "Not recorded", ""
    elif auto_share >= 0.995:
        mode_text, mode_phrase = "Autonomous throughout", "under autonomous control throughout"
    elif auto_share <= 0.005:
        mode_text, mode_phrase = "Manual · driven from the control room", "driven manually from the control room"
    else:
        mode_text = "Autonomous %d %% · manual %d %%" % (round(auto_share * 100), 100 - round(auto_share * 100))
        mode_phrase = "under mixed control (autonomous for %d %% of the time, manual for %d %%)" % (round(auto_share * 100), 100 - round(auto_share * 100))
    v["control_mode"] = mode_text
    battery = m["battery"]
    v["battery"] = ("%.0f %% → %.0f %%" % (battery["start"], battery["end"])) if battery["start"] is not None and battery["end"] is not None else "—"
    late = m.get("observed_from") and m["observed_from"] - started > 3000 and m.get("start_source") != "mission"
    v["late_note"] = ("Recording began %s after the mission started; results before %s carry no time stamp and trends start there."
                      % (fmt_duration((m["observed_from"] - started) / 1000), clock(m["observed_from"]))) if late else ""

    # ---- checkpoints (section 4)
    rows = []
    for cp in m["checkpoints"]:
        if not cp["on_route"] and not cp["results"]:
            continue
        rec = assets.get(cp["id"]) or {}
        band = rec.get("band")
        alert = by_alert_asset.get(cp["id"])
        results = cp["results"]
        first, last = (results[0], results[-1]) if results else (None, None)
        status = _CP_STATUS.get(cp["state"], "pending")
        if status in ("pending", "progress") and not in_progress:
            status = "missed"
        if status == "progress" and results:
            status = _CP_STATUS.get(last["state"], status)       # being looked at again: show the standing result
        limit_value = parse_value(alert["limit"])[0] if alert else None
        metric = (alert["metric"] if alert and alert.get("metric") else cp["metric"]) or rec.get("metric") or "—"
        band_text = band["text"] if band else (("≤ " + alert["limit"]) if alert and alert.get("limit") else "—")
        if alert and alert.get("limit") and band and parse_value(alert["limit"])[1] != band.get("unit"):
            band, band_text = None, "≤ " + alert["limit"]         # the incident is measured in another unit than the routine check
        values = [parse_value(r["reading"])[0] for r in results]
        gauge = svg_gauge([values[0], values[-1]] if len(values) > 1 else (values[0] if values else None), band, limit_value) if values else ""
        note = ""
        if first and last is not first:
            how = "verified" if last["state"] in (CP_RESOLVED, CP_NORMAL) else "re-inspected"
            note = "%s %s%s" % (how, _nb(last["reading"]), (" at " + clock(last["ts"])) if last["ts"] else "")
        mode = (first or {}).get("mode")
        rows.append({
            "n": (cp["index"] + 1) if cp["on_route"] else "+", "on_route": cp["on_route"],
            "time": clock(first["ts"]) if first and first["ts"] else ("—" if not first else "before recording"),
            "id": cp["id"], "label": cp["label"], "metric": metric,
            "value": _split_reading(first["reading"])[0] if first else "—", "unit": _split_reading(first["reading"])[1] if first else "",
            "note": note, "band": _nb(band_text), "gauge": gauge, "chip": _chip(status),
            "mode": "operator-driven" if mode == "manual" else "",
        })
    v["checkpoints"] = rows
    v["extra_checks"] = any(not r["on_route"] for r in rows)
    v["manual_checks"] = any(r["mode"] for r in rows)

    # ---- incidents (section 5)
    incidents = []
    step_names = {"detected": "Detected", "acknowledged": "Acknowledged", "dispatched": "Crew dispatched", "on_scene": "Crew on scene", "resolved": "Resolved"}
    for al in m["alerts"]:
        steps, detected = al["steps"], (al["steps"].get("detected") or {}).get("ts") or al.get("since")
        asset_label, what = _split_title(al["title"], al["asset_label"])
        timeline, previous = [], None
        for key in ALERT_ORDER:
            step = steps.get(key)
            by = {"robot": "Robot", "auto": "Automatic", "control room": "Control room", "crew": al.get("crew") or "Response crew"}.get((step or {}).get("by") or "", "")
            if step and not by:
                by = {"detected": "Robot", "on_scene": al.get("crew") or "Response crew", "resolved": "Robot verification"}.get(key, "")
            if key == "resolved" and step and step.get("by") != "robot" and "on_scene" not in steps:
                by = "Closed from the control room"
            if key == "resolved" and step and step.get("by") == "robot":
                by = "Robot verification"
            timeline.append({
                "key": key, "name": step_names[key], "done": bool(step), "time": clock(step["ts"]) if step else "—",
                "elapsed": ("+" + fmt_elapsed(max((step["ts"] - detected) / 1000, 0))) if step and detected and key != "detected" else "",
                "leg": fmt_elapsed((step["ts"] - previous) / 1000) if step and previous and key != "detected" else "",
                "by": by,
            })
            if step:
                previous = step["ts"]
        resolved = al["state"] == "RESOLVED"
        limit_value = parse_value(al["limit"])[0]
        final_value = parse_value(al.get("final_value") or "")[0]
        sensors = [{"label": s["label"], "value": _nb("%s %s" % (_num_text(s["v"]), s["unit"])), "warn": s["warn"]} for s in al.get("sensors") or [] if s.get("v") is not None]
        resolve_s = (steps["resolved"]["ts"] - detected) / 1000 if resolved and "resolved" in steps and detected else None
        incidents.append({
            "id": al["id"] or "—", "title": al["title"], "asset": al["asset_label"] or asset_label, "asset_id": al["asset_id"], "what": _cap(what),
            "severity": (al["severity"] or "Critical").capitalize(), "chip": _chip("resolved" if resolved else "critical", None if resolved else "Critical · " + (al["state"] or "active").lower()),
            "detail": al["detail"], "metric": al["metric"], "detected_value": _nb(al["detected_value"] or "—"), "limit": _nb(al["limit"] or "—"),
            "peak": _nb(_num_text(al["peak"]) + " " + al["unit"]) if al["peak"] is not None else "—",
            "final": _nb(al.get("final_value") or "—") if resolved else None,
            "final_ok": resolved and final_value is not None and limit_value is not None and final_value <= limit_value,
            "response": al["response"], "crew": al["crew"], "note": al["note"], "timeline": timeline, "sensors": sensors,
            "sensor_warn": [s for s in sensors if s["warn"]],
            "response_s": fmt_elapsed(al["response_s"]) if al["response_s"] is not None else "—",
            "resolve_s": fmt_elapsed(resolve_s) if resolve_s is not None else "—",
            "chart": svg_incident(al, tz, limit_value),
            "evidence": [e["id"] for e in m["evidence"] if e.get("alert") and e["alert"] == al["id"]],
            "order": next((wo["id"] for wo in m["work_orders"] if wo.get("alert_id") == al["id"]), ""),
            "state": al["state"], "dispatched": "dispatched" in steps,
        })
    v["incidents"] = incidents

    # ---- work orders (section 6)
    orders = []
    step_text = {"opened": "Opened · diagnosis", "service_started": "Service started", "service_complete": "Service complete · awaiting robot verification",
                 "closed": "Verified by robot · closed", "verify_failed": "Verification failed"}
    for wo in m["work_orders"]:
        steps = []
        alert = next((al for al in m["alerts"] if al["id"] == wo.get("alert_id")), None) if wo.get("alert_id") else None
        if alert:
            names = {"detected": "Incident detected by robot", "dispatched": "%s dispatched" % (alert["crew"] or "Response crew"),
                     "on_scene": "%s on scene" % (alert["crew"] or "Response crew"), "resolved": "Verified by robot at %s · closed" % _nb(alert.get("final_value") or "—")}
            for key in ("detected", "dispatched", "on_scene", "resolved"):
                if key in alert["steps"]:
                    steps.append({"time": clock(alert["steps"][key]["ts"]), "text": names[key],
                                  "detail": alert["note"] if key == "on_scene" else ""})
        else:
            for s in sorted(wo["steps"], key=lambda s: s["ts"]):
                detail = s.get("text") or ""
                text = step_text.get(s["key"], s["key"])
                if s["key"] == "closed" and detail:
                    text, detail = detail + " · closed", ""
                steps.append({"time": clock(s["ts"]), "text": text, "detail": detail})
        closed = wo["state"] == 4
        orders.append({"id": wo["id"], "asset_id": wo["asset_id"], "label": wo["label"],
                       "origin": "Incident response" if wo["origin"] == "incident" else "Raised by control room",
                       "steps": steps, "state": ORDER_TEXT[wo["state"]] if 0 <= wo["state"] < 5 else "",
                       "chip": _chip("closed" if closed else "open", "Closed" if closed else "Open")})
    v["orders"] = orders

    # ---- action plan (after the findings), from the findings and the AI insights
    plan = action_plan(m, findings)
    report_ms = ended or m["updated"]
    due_24h = _local(report_ms + 24 * 3600 * 1000, tz)
    v["plan"] = [dict(item, label=PRIORITY_TEXT[item["priority"]], due=("On this route" if item["status"] == "Scheduled" else
                      "Immediately" if item["priority"] == "P1" else
                      "%d %s, %s" % (due_24h.day, due_24h.strftime("%b"), due_24h.strftime("%H:%M")) if item["priority"] == "P2" else "Next planned maintenance"))
                 for item in plan]
    report_local = _local(report_ms, tz)
    v["plan_from"] = "%s on %d %s" % (report_local.strftime("%H:%M"), report_local.day, report_local.strftime("%B %Y"))
    planned = {}
    for item in plan:
        planned.setdefault(item["asset_id"], item)

    # ---- findings (section 3)
    table = []
    for f in findings:
        wo, al = f.get("order"), f.get("alert")
        if f["kind"] == "incident":
            parts = []
            ack = al["steps"].get("acknowledged")
            if ack:
                parts.append("Acknowledged %s after %s." % ("automatically" if ack.get("by") == "auto" else "by the control room", fmt_elapsed(al["response_s"]) if al["response_s"] is not None else "—"))
            if "dispatched" in al["steps"]:
                parts.append("%s dispatched." % (al["crew"] or "Response crew"))
            if al["note"] and ("on_scene" in al["steps"] or al["state"] == "RESOLVED"):
                parts.append(al["note"])
            if al["state"] == "RESOLVED":
                parts.append("Verified by robot at %s." % _nb(al.get("final_value") or "—"))
            else:
                parts.append("Response in progress (%s)." % (al["state"] or "active").lower() if in_progress else "Open at the end of the record.")
            action = " ".join(parts)
        elif f["status"] == "resolved":
            action = "Serviced under %s and verified by robot at %s." % (wo["id"], _nb(f["final"] or "—")) if wo else "Re-inspected by robot at %s, within band." % _nb(f["final"] or "—")
        elif f["kind"] == "flag":
            action = "Flagged by the control room."
        elif wo and wo["state"] < 4:
            action = "%s open: %s." % (wo["id"], ORDER_TEXT[wo["state"]].replace(" · ", ", ").lower())
        elif f["kind"] == "monitoring" and f.get("pending"):
            action = "Scheduled for inspection later on this route."
        elif f["kind"] == "monitoring" and f["status"] == "normal":
            action = "Returned within band without intervention."
        else:
            action = "None yet."
        if f.get("flagged") and f["kind"] != "flag":
            action += " Flagged for follow-up by the control room."
        item = planned.get(f["asset_id"])
        if item:
            action += " Plan: %s (%s)." % (item["ref"], item["priority"])
        measured = _nb(f["measured"]) or "—"
        if f.get("final") and f["status"] == "resolved":
            measured += " → " + _nb(f["final"])
        table.append({"severity": f["severity"], "asset_id": f["asset_id"], "asset": f["asset"], "finding": f["finding"],
                      "parameter": f["parameter"], "measured": measured, "allowed": _nb(f["allowed"]) or "not reported",
                      "chip": _chip(f["status"]), "action": action, "order": wo["id"] if wo else "—"})
    v["findings"] = table

    # ---- assets (section 7)
    asset_rows = []
    for rec in m["assets"]:
        band = rec.get("band")
        alert = by_alert_asset.get(rec["id"])
        band_text = _nb(band["text"]) if band else "not reported"
        if not band and alert and alert.get("limit") and parse_value(alert["limit"])[1] == rec["unit"]:
            band_text = _nb("≤ " + alert["limit"])
        status = _ASSET_STATUS.get(rec["status"] or 0, "normal")
        order = next((wo for wo in reversed(m["work_orders"]) if wo["asset_id"] == rec["id"]), None)
        low, high = rec["min"], rec["max"]
        trend_title = "%s · %s to %s %s over the mission" % (rec["label"], _num_text(low), _num_text(high), rec["unit"]) if low is not None else rec["label"]
        last = rec["last"] or {}
        judged = (_insight_assets(m).get(rec["id"]) or {}).get("last") or {}
        fc = judged.get("forecast")
        rate_s = (judged.get("rate") or 0) / {"s": 1.0, "min": 60.0, "h": 3600.0}.get(judged.get("per") or "min", 60.0)
        forecast = {"rate_s": rate_s, "seconds": fc["seconds"], "limit": fc["limit"]} if fc and rate_s and not rec["status"] else None
        asset_rows.append({
            "id": rec["id"], "label": rec["label"],
            "n": (rec["index"] + 1) if rec["on_route"] else "—", "on_route": rec["on_route"],
            "metric": rec["metric"] or "—",
            "value": _split_reading(last.get("text"))[0] or "—", "unit": _split_reading(last.get("text"))[1],
            "range": "—" if low is None else _num_text(low) if _num_text(low) == _num_text(high) else _nb("%s – %s" % (_num_text(low), _num_text(high))),
            "band": band_text,
            "spark": svg_sparkline(rec["trend"], band, title=trend_title, forecast=forecast), "forecast": bool(forecast),
            "chip": _chip(status), "order": order["id"] if order else "", "flagged": rec["flagged"],
            "was": _STATUS_LABEL[_ASSET_STATUS.get(rec["worst"], "normal")].lower() if rec["worst"] > (rec["status"] or 0) else "",
        })
    v["assets"] = asset_rows
    v["forecast_drawn"] = any(a["forecast"] for a in asset_rows)
    v["bands_missing"] = any(a["band"] == "not reported" for a in asset_rows)
    v["sensors"] = [{"label": s["label"], "unit": s["unit"], "min": _num_text(s["min"]), "max": _num_text(s["max"]), "last": _num_text(s["last"]),
                     "peak_time": clock(s["peak_ts"]) if s["peak_ts"] and s["max"] != s["min"] else "—",
                     "warn": ("Warning level reached at %s, for %s" % (clock(s["warn_first"]), fmt_duration(s["warn_s"]))) if s["warn_first"] else "Below warning level"}
                    for s in m["sensors"] if s["last"] is not None]

    # ---- evidence (section 8)
    shots = []
    for e in m["evidence"]:
        path = Path(e["path"]) if e.get("path") else (snapshots_dir / e["file"] if e.get("file") else None)
        found = _picture(path, max_width=None if e.get("sim") else 1280) if path else None
        uri, width, height, digest = found if found else (None, None, None, None)
        detections = e.get("vision") or []
        listed = sorted(detections, key=lambda d: (VISION_ORDER.get(d["kind"], 9), -d["conf"]))
        seen_text = ", ".join("%s %.2f" % (_vision_name(d) if d["kind"] == "asset" else _vision_name(d).lower(), d["conf"]) for d in listed[:4])
        if len(listed) > 4:
            seen_text += " and %d more" % (len(listed) - 4)
        parts = [p.strip() for p in e["caption"].split(" · ") if p.strip()]
        rec = assets.get(e.get("asset_id") or "")
        rest = [p for p in parts if not rec or p != rec["label"]]
        if not e.get("auto"):
            # Taken by the operator: the robot captions it with whatever was selected and its live reading.
            if len(rest) == 1 and parse_value(rest[0])[0] is not None:
                rest = ["reading %s at capture" % _nb(rest[0])]
            rest.insert(0, "Operator photograph")
        shows = " · ".join(rest) or e["caption"]
        detail_uri = None
        if found and e.get("sim"):
            # Use the selection's capture-time detection when present. Otherwise retain the optical centre.
            from PIL import Image
            match = next((d for d in detections if d.get("id") == e.get("asset_id") and len(d.get("box", [])) == 4), {})
            u0,v0,u1,v1 = match.get("box", [.25,.25,.75,.75])
            with Image.open(path) as image:
                x0,y0 = int(max(0,min(.99,u0))*image.width),int(max(0,min(.99,v0))*image.height)
                x1,y1 = max(x0+1,int(min(1,u1)*image.width)),max(y0+1,int(min(1,v1)*image.height))
                buffer=io.BytesIO()
                image.crop((x0,y0,x1,y1)).convert("RGB").save(buffer,format="JPEG",quality=90)
                detail_uri="data:image/jpeg;base64,"+base64.b64encode(buffer.getvalue()).decode("ascii")
        shots.append({"sim": e.get("sim"), "detail": detail_uri, "id": e["id"], "time": clock(e["ts"]), "uri": uri, "asset_id": e.get("asset_id") or "", "asset": rec["label"] if rec else "",
                      "shows": shows, "source": "Captured automatically by the robot" if e.get("auto") else "Captured by the control room",
                      "alert": e.get("alert") or "", "file": e.get("file") or (Path(e["path"]).name if e.get("path") else ""),
                      "ratio": "%d / %d" % (width, height) if width and height else "16 / 9",
                      "boxes": svg_boxes(detections, width or 16, height or 9) if uri else "",
                      "vision": ("AI vision: " + seen_text) if seen_text else ("AI vision: nothing detected in this frame" if "vision" in e else ""),
                      "digest": digest[:16] if digest else ""})
    v["evidence"] = shots
    v["evidence_missing"] = sum(1 for s in shots if not s["uri"])
    v["evidence_boxes"] = any(s["boxes"] for s in shots)

    # ---- mission log (section 9), condensed: routine camera and stream switches are left out
    log_rows, skipped = [], 0
    for e in m["events"]:
        if re.match(r"^(Camera source|Stereo 3D)", e["text"]):
            skipped += 1
            continue
        t = rel(e["ts"])
        log_rows.append({"time": clock(e["ts"]), "t": ("+" + fmt_elapsed(t) if t is not None and t >= 0 else ""), "kind": _LEVEL_LABEL.get(e["level"], e["level"].capitalize()),
                         "text": e["text"], "actor": _actor(e), "after": bool(e.get("after")), "level": e["level"]})
    if len(log_rows) > 90:
        keep = [r for r in log_rows if r["level"] != "info"]
        skipped += len(log_rows) - len(keep)
        log_rows = keep[:90] if len(keep) > 90 else keep
    v["log"] = log_rows
    v["log_skipped"] = skipped + (m.get("events_dropped") or 0)

    # ---- who acted (control summary under the log)
    actions = []
    for seg in control["segments"]:
        actions.append({"time": clock(seg["from"]), "text": "Autonomous control" if seg["mode"] == "auto" else "Manual control from the control room",
                        "for": fmt_duration(((seg["to"] or m["updated"]) - seg["from"]) / 1000)})
    v["control_segments"] = actions if len(actions) > 1 else []

    # ---- AI insights and the previous patrol
    v["ai"] = _ai_view(m, clock)
    v["since"] = _since_view(m, clock)

    # ---- executive summary (section 2)
    summary = mission_summary(m)
    v["outcome"] = summary["outcome"]
    v["summary"] = _summary_text(m, v, findings, counts, mode_phrase, duration)
    v["summary_more"] = _summary_more(m, v)
    incident = m["alerts"][0] if m["alerts"] else None
    n_inc = sum(1 for f in findings if f["kind"] == "incident")
    n_oob = sum(1 for f in findings if f["kind"] in ("inspection", "monitoring"))
    n_flag = sum(1 for f in findings if f["kind"] == "flag")
    by_severity = ", ".join(p for p in [
        "%d critical" % n_inc if n_inc else "", "%d out of band" % n_oob if n_oob else "", "%d flagged" % n_flag if n_flag else ""] if p)
    on_route = sum(1 for a in m["assets"] if a["on_route"])
    auto_shots = sum(1 for e in m["evidence"] if e.get("auto"))
    v["figures"] = [
        {"value": "%d / %d" % (counts["done"], counts["total"]), "label": "Checkpoints completed",
         "sub": ("%d normal, %d with findings" % (counts["normal"], counts["anomalies"])) if counts["done"] else "none inspected yet"},
        {"value": str(len(m["assets"])), "label": "Assets monitored", "sub": "%d on route, %d off route" % (on_route, len(m["assets"]) - on_route)},
        {"value": str(len(findings)), "label": "Findings", "sub": by_severity or "none"},
        {"value": (fmt_elapsed(incident["response_s"]) if incident and incident["response_s"] is not None else "—"), "label": "Alert response time",
         "sub": ("resolved %s after detection" % fmt_elapsed(summary["resolve_s"])) if summary["resolve_s"] is not None else
                ("acknowledged, response under way" if incident and incident["response_s"] is not None else "awaiting acknowledgement" if incident else "no alerts raised")},
        {"value": "%d m" % round(m["distance_m"] or 0), "label": "Distance travelled", "sub": "in " + fmt_duration(duration) + (" so far" if in_progress else "")},
        {"value": str(len(m["evidence"])), "label": "Evidence frames",
         "sub": "none captured" if not m["evidence"] else "captured automatically" if auto_shots == len(m["evidence"]) else
                "%d automatic, %d by the control room" % (auto_shots, len(m["evidence"]) - auto_shots)},
    ]
    order = (["summary", "findings", "plan", "checkpoints"] + (["incidents"] if incidents else []) +
             ["ai", "since", "orders", "assets", "evidence", "log", "signoff"])
    v["sec"] = {name: i + 1 for i, name in enumerate(order)}
    picture = (m.get("map") or {}).get("image")
    v["map"], v["map_caption"] = svg_map(m, _map_picture(picture) if picture else None)
    return v


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _fmt_rate(rate, per, unit):
    """+0.42 °C/min"""
    if rate is None:
        return ""
    size = abs(rate)
    text = ("%.0f" if size >= 10 else "%.1f" if size >= 1 else "%.2f") % size
    sign = "+" if rate > 0 and text.strip("0.") else "−" if rate < 0 and text.strip("0.") else "±"
    return _nb("%s%s %s/%s" % (sign, text, unit, per or "min")).replace(" /", "/")


def _signed(value, unit):
    if value is None:
        return ""
    text = _num_text(abs(value)) if abs(value) >= 0.05 else "0"
    if text in ("0", "0.0"):
        return _nb("±0 %s" % unit).strip()
    return _nb("%s%s %s" % ("+" if value > 0 else "−", text, unit)).strip()


_TREND_TEXT = {"rising": "Rising", "falling": "Falling", "stable": "Steady"}
_RISK_TEXT = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}


def _ai_view(m, clock):
    """Section 'AI insights and early warning': the service's last assessment per asset, most at risk first; the early
    warnings; what the AI vision detected."""
    ins = m.get("insights") or {}
    statuses = {a["id"]: a["status"] for a in m["assets"]}
    metrics = {a["id"]: a.get("metric") or "" for a in m["assets"]}
    out = {"available": bool(ins.get("assets")), "rows": [], "warnings": [], "vision": []}
    if out["available"]:
        out["source"] = {"gateway": "the gateway's AI insights service, live during the mission",
                         "recorder": "the AI insights module, run live on the mission's message stream by the report recorder",
                         "report": "the AI insights module, run for this report on the readings kept with the mission "
                                   "(no live assessment was recorded)"}.get(ins.get("source"), "the AI insights service")
        out["derived"] = ins.get("source") == "report"
        out["count"], out["first"], out["last"] = ins["count"], clock(ins["first"]), clock(ins["last"])
        out["summary"] = ins.get("summary") or ""
        low = ins.get("min_site_health")
        said = "site health" in out["summary"].lower()          # insights.py opens its summary with the site health
        out["site_health"] = "" if ins.get("site_health") is None or said else "site health %d of 100" % ins["site_health"]
        if low and ins.get("site_health") is not None and low["value"] < ins["site_health"]:
            out["site_health"] += "%slowest %s%d at %s" % (" · " if said else " (", "site health " if said else "", low["value"], clock(low["ts"])) + ("" if said else ")")
        for n, rec in enumerate(_ranked_insights(m), 1):
            a = rec["last"]
            unit = rec["unit"] or a["unit"]
            fc = a["forecast"]
            if fc and fc.get("limit") is not None:
                forecast = "Would reach %s in %s" % (_nb("%s %s" % (_num_text(fc["limit"]), unit)).strip(), _eta(fc["seconds"]))
                forecast_sub = "its band %s%s" % ("maximum" if fc["which"] == "max" else "minimum",
                                                 (", confidence %.2f" % fc["conf"]) if fc.get("conf") is not None else "")
            elif statuses.get(rec["id"]):
                forecast, forecast_sub = "Outside its band now", ""
            else:
                forecast, forecast_sub = "No crossing forecast", ""
            level = RISKS.index(a["risk"]) if a["risk"] in RISKS else None
            out["rows"].append({
                "n": n, "id": rec["id"], "label": rec["label"], "metric": metrics.get(rec["id"]) or "",
                "health": a["health"], "bar": svg_health(a["health"]), "risk": _RISK_TEXT.get(a["risk"], "—"), "risk_svg": svg_risk(level),
                "risk_strong": level is not None and level >= 2,
                "value": _nb("%s %s" % (_num_text(a["value"]), unit)).strip() if a["value"] is not None else "—",
                "trend": _TREND_TEXT.get(a["trend"], _cap(a["trend"]) or "—"),
                "rate": _fmt_rate(a["rate"], a["per"], unit) if a["trend"] in ("rising", "falling") else "",
                "forecast": forecast, "forecast_sub": forecast_sub,
                "anomaly": ("%.2f" % a["anomaly"]) if a["anomaly"] is not None else "—", "unusual": (a["anomaly"] or 0) >= 0.6,
                "advice": a["advice"] or "—",
            })
        for w in early_warnings(m):
            fc, unit = w.get("forecast"), w.get("unit") or ""
            what = (w.get("metric") or "the reading").lower()
            value = _nb("%s %s" % (_num_text(w["value"]), unit)).strip() if w.get("value") is not None else ""
            rate = _fmt_rate(w.get("rate"), w.get("per"), unit)
            if w["basis"] == "forecast" and fc and fc.get("limit") is not None:
                said = "the insights forecast that the %s of %s%s would reach %s in %s" % (
                    what, w["label"], (" (%s, %s)" % (value, rate) if rate else " (%s)" % value) if value else "",
                    _nb("%s %s" % (_num_text(fc["limit"]), unit)).strip(), _eta(fc["seconds"]))
            else:
                said = "the insights raised the risk on %s from %s to %s (health %s/100%s%s)" % (
                    w["label"], w.get("from") or "low", w.get("risk") or "high", _num_text(w["health"]) if w.get("health") is not None else "—",
                    (", " + value) if value else "", ", outside its band" if w.get("outside") else "")
            facts = [("AI warning", clock(w["ts"]))]
            if fc and w["basis"] == "forecast":
                facts.append(("Forecast crossing", clock(w["ts"] + fc["seconds"] * 1000)))
            if w.get("exit_ts"):
                facts.append(("Left its band", clock(w["exit_ts"])))
            if w["kind"] == "alarm":
                facts.append(("Alarm", clock(w["event_ts"])))
            accuracy = ""
            if fc and w["basis"] == "forecast" and w.get("exit_ts") and w["exit_ts"] >= w["ts"]:
                off = (w["exit_ts"] - (w["ts"] + fc["seconds"] * 1000)) / 1000
                accuracy = ("The reading crossed the band edge at the forecast time." if abs(off) < 2 else
                            "The reading crossed the band edge %s %s than forecast." % (fmt_duration(abs(off)), "later" if off > 0 else "earlier"))
            out["warnings"].append({
                "headline": "Warned %s before the %s" % (fmt_duration(w["lead_s"]), "alarm" if w["kind"] == "alarm" else "reading left its band"),
                "label": w["label"], "asset_id": w["asset_id"],
                "text": "At %s %s.%s" % (clock(w["ts"]), said, (" " + accuracy) if accuracy else ""), "facts": facts,
            })
    else:
        out["reason"] = "No AI insights were received during this mission, so this report gives no health scores, forecasts or early warnings."
    vision = m.get("vision") or {}
    names = {a["id"]: a["label"] for a in m["assets"]}
    found = [d for d in (vision.get("detections") or {}).values() if d["frames"] >= 2 or d["conf_max"] >= 0.5]
    found.sort(key=lambda d: (VISION_ORDER.get(d["kind"], 9), -d["conf_max"]))
    for d in found[:10]:
        owner = d["asset_id"] or _asset_of(m, d["id"], d["label"])
        where = d["label"] if d["kind"] == "asset" or d["label"] != VISION_NAMES.get(d["kind"]) else names.get(owner, "")
        out["vision"].append({"kind": VISION_NAMES.get(d["kind"], _cap(d["kind"])), "where": where or "—", "asset_id": owner,
                              "conf": "%.2f" % d["conf_max"], "mean": "%.2f" % (d["conf_sum"] / d["frames"]) if d["frames"] else "—",
                              "first": clock(d["first"]), "frames": d["frames"], "value": d.get("value") or "—"})
    out["vision_more"] = max(0, len(found) - 10)
    out["vision_frames"] = vision.get("frames", 0)
    out["vision_known"] = "frames" in vision
    return out


def _status_word(status):
    return {0: "Normal", 1: "Out of band", 2: "Critical"}.get(status, "—")


def _since_view(m, clock):
    """Section 'Since last patrol'."""
    s = since_last(m)
    if not s:
        return {"available": False, "reason": "This is the first recorded patrol of %s: there is no earlier mission to compare with." % m["site"]["name"]}
    prev, now = s["previous"], s["now"]
    tz = m.get("tz")
    when = _local(prev["started"], tz)
    in_progress = m["status"] == "in_progress"

    def total(label, then, now_value, fmt, words=None):
        """One mission total: this mission's value, the previous patrol's, and the change in words."""
        if then is None and now_value is None:
            return None
        if then is None or now_value is None or abs(now_value - then) < 1e-9:
            change = "" if then is None or now_value is None else "unchanged"
        elif words:
            change = "%s %s" % (fmt(abs(now_value - then)), words[0] if now_value < then else words[1])
        else:
            change = "%s%s" % ("+" if now_value > then else "−", fmt(abs(now_value - then)))
        return {"label": label, "now": fmt(now_value) if now_value is not None else "—", "then": fmt(then) if then is not None else "none",
                "change": change}

    count = lambda x: "%d" % x
    totals = [total("Findings" + (" so far" if in_progress else ""), prev["findings"], now["findings"], count)]
    if prev["response_s"] is not None or now["response_s"] is not None:
        totals.append(total("Alert response time", prev["response_s"], now["response_s"], fmt_elapsed, ("faster", "slower")))
    if in_progress or prev["checkpoints_done"] != now["checkpoints_done"] or prev["status"] != "complete":
        totals.append({"label": "Checkpoints inspected", "now": "%d / %d" % (now["checkpoints_done"], now["checkpoints_total"]),
                       "then": "%d / %d" % (prev["checkpoints_done"], prev["checkpoints_total"]), "change": ""})
    if not in_progress:
        totals.append(total("Duration", prev["duration_s"], now["duration_s"], fmt_duration, ("shorter", "longer")))
        totals.append(total("Distance travelled", round(prev["distance_m"] or 0), round(now["distance_m"] or 0), lambda x: "%d\u00a0m" % x, ("shorter", "longer")))
    totals = [t for t in totals if t][:4]
    rows = []
    for r in s["rows"]:
        rows.append({"id": r["id"], "label": r["label"], "metric": r["metric"] or "—",
                     "then": _nb(r["then_text"]) or ("not recorded" if not r["known"] else "not inspected"),
                     "now": _nb(r["now_text"]) or ("not yet inspected" if in_progress else "—"),
                     "delta": _signed(r["delta"], r["unit"]) if r["delta"] is not None else "—", "notable": r["weight"] >= 0.05,
                     "status": ("%s → %s" % (_status_word(r["status_then"]), _status_word(r["status_now"]))) if r["status_then"] is not None
                     and r["status_then"] != r["status_now"] else _status_word(r["status_now"]),
                     "changed_status": r["status_then"] is not None and r["status_then"] != r["status_now"],
                     "how": "monitored" if r["how"] == "monitored" else ""})
    describe = lambda f: "%s (%s)" % (f["asset"], {"incident": "critical", "flag": "flagged"}.get(f["kind"], "out of band" if f["status"] == "out_of_band" else f["status"].replace("_", " ")))
    return {"available": True, "id": prev["id"], "when": "%d %s, %s" % (when.day, when.strftime("%B"), when.strftime("%H:%M")),
            "status": "completed" if prev["status"] == "complete" else "interrupted", "totals": totals, "rows": rows,
            "new": _join(describe(f) for f in s["new"]), "cleared": _join(describe(f) for f in s["cleared"])}


def _summary_more(m, v):
    """The executive summary's second paragraph: the AI findings and the comparison with the previous patrol. Empty
    when neither is available."""
    sentences, parts = [], []
    in_progress = m["status"] == "in_progress"
    tz = m.get("tz")
    clock = lambda ms: _local(ms, tz).strftime("%H:%M:%S")
    alarm = next((w for w in early_warnings(m) if w["kind"] == "alarm"), None)
    if alarm:
        if alarm["basis"] == "forecast":
            parts.append("the AI insights forecast the rise on %s at %s, %s before the alarm" % (alarm["label"], clock(alarm["ts"]), fmt_duration(alarm["lead_s"])))
        else:
            parts.append("the AI insights raised the risk on %s to %s at %s, %s before the alarm" % (alarm["label"], alarm.get("risk") or "high", clock(alarm["ts"]), fmt_duration(alarm["lead_s"])))
    ranked = _ranked_insights(m)
    if ranked:
        top = ranked[0]["last"]
        when = "at %s" % v["as_of"] if in_progress else "at the end of the mission"
        if top["risk"] in (None, "low"):
            parts.append("%s the AI insights %s every monitored asset at low risk" % (when, "rate" if in_progress else "rated"))
        else:
            parts.append("%s the highest risk %s %s (%s, health %s/100)" % (
                when, "is" if in_progress else "was", top["label"], top["risk"], _num_text(top["health"]) if top["health"] is not None else "—"))
    since = since_last(m)
    biggest = since["biggest"] if since else None
    change = ""
    if biggest:
        change = "%s %s, %s %s (%s → %s)" % (biggest["label"], (biggest["metric"] or "reading").lower(), "up" if biggest["delta"] > 0 else "down",
                                            _nb("%s %s" % (_num_text(abs(biggest["delta"])), biggest["unit"])).strip(), _nb(biggest["then_text"]), _nb(biggest["now_text"]))
    if ranked and change:
        parts.append("the largest change since the last patrol was " + change)
    if parts:
        sentence = "; ".join(parts)
        sentences.append(sentence[:1].upper() + sentence[1:] + ".")
    if since:
        prev, now = since["previous"], since["now"]
        bits = []
        if in_progress:
            bits.append("%s so far against %d then" % (_plural(now["findings"], "finding"), prev["findings"]))
        elif prev["findings"] == now["findings"]:
            bits.append("the number of findings was unchanged at %d" % now["findings"])
        else:
            bits.append("findings went from %d to %d" % (prev["findings"], now["findings"]))
        if prev["response_s"] is not None and now["response_s"] is not None:
            bits.append("the alert response time went from %s to %s" % (fmt_elapsed(prev["response_s"]), fmt_elapsed(now["response_s"]))
                        if abs(prev["response_s"] - now["response_s"]) >= 0.05 else "the alert response time was unchanged at %s" % fmt_elapsed(now["response_s"]))
        if change and not ranked:
            bits.append("the largest change was " + change)
        sentences.append("Compared with the previous patrol on %s (%s), %s." % (v["since"]["when"], prev["id"], _join(bits)))
    return " ".join(sentences)


def _summary_text(m, v, findings, counts, mode_phrase, duration):
    """Two or three sentences in plain English: what was inspected, what was found, what was done."""
    in_progress, aborted = m["status"] == "in_progress", m["status"] == "aborted"
    robot, name, site = m["robot"] or "The robot", m["mission"] or "inspection mission", m["site"]["name"]
    n_assets = len(m["assets"])
    scope = "%d of %d route checkpoints" % (counts["done"], counts["total"])
    travelled = "%s and %d m" % (fmt_duration(duration), round(m["distance_m"] or 0))
    if in_progress:
        first = "%s is carrying out the %s at %s. As of %s it has inspected %s and is monitoring %s, %s into the mission" % (
            robot, name, site, v["as_of"], scope, _plural(n_assets, "instrumented asset"), fmt_duration(duration))
    elif aborted:
        first = "%s began the %s at %s on %s. The mission was interrupted after %s (%s) with %s inspected and %s monitored" % (
            robot, name, site, v["date"], fmt_duration(duration), m.get("end_reason") or "no reason recorded", scope, _plural(n_assets, "instrumented asset"))
    else:
        first = "%s carried out the %s at %s on %s, inspecting %s and monitoring %s over %s" % (
            robot, name, site, v["date"], scope, _plural(n_assets, "instrumented asset"), travelled)
    if mode_phrase and not aborted:
        first += ", " + mode_phrase
    sentences = [first + "."]

    incidents = [f for f in findings if f["kind"] == "incident"]
    for f in incidents[:1]:
        al = f["alert"]
        asset_label, what = _split_title(al["title"], al["asset_label"])
        text = "%s critical incident was raised: %s on %s, %s against a limit of %s" % (
            _cap(_word(len(incidents))) if len(incidents) == 1 else "The first of %s" % _word(len(incidents)), what or "an alert", asset_label or f["asset"],
            _nb(al["detected_value"] or "—"), _nb(al["limit"] or "—"))
        ack, done = al["steps"].get("acknowledged"), []
        if ack:
            done.append("the alert was acknowledged %s after %s" % ("automatically" if ack.get("by") == "auto" else "by the control room", fmt_elapsed(al["response_s"]) if al["response_s"] is not None else "a short interval"))
        if "dispatched" in al["steps"]:
            done.append("%s was dispatched" % (al["crew"] or "a response crew"))
        if al["state"] == "RESOLVED":
            detected = al["steps"].get("detected", {}).get("ts")
            took = (al["steps"]["resolved"]["ts"] - detected) / 1000 if detected and "resolved" in al["steps"] else None
            limit_value, final_value = parse_value(al["limit"])[0], parse_value(al.get("final_value") or "")[0]
            back = ", back within the limit" if limit_value is not None and final_value is not None and final_value <= limit_value else ""
            done.append("the robot verified the reading at %s%s%s" % (_nb(al.get("final_value") or "—"), back, (", %s after detection" % fmt_duration(took)) if took is not None else ""))
        elif not ack:
            done.append("it is awaiting acknowledgement by the control room")
        else:
            done.append("the response is still in progress" if in_progress else "it had not been closed when the record ended")
        sentences.append(text + "; " + _join(done) + ".")

    bad = [f for f in findings if f["kind"] in ("inspection", "monitoring") and f["status"] == "out_of_band"]
    fixed = [f for f in findings if f["kind"] == "inspection" and f["status"] == "resolved"]
    flags = [f for f in findings if f["kind"] == "flag"]
    if bad:
        def describe(f):
            notes = [("allowed " + _nb(f["allowed"])) if f["allowed"] else "",
                     "" if f["kind"] == "inspection" else "awaiting inspection" if f.get("pending") else "monitored off route" if not f.get("on_route") else "monitored"]
            notes = "; ".join(n for n in notes if n)
            return "%s at %s%s" % (f["asset"], _nb(f["measured"]), (" (" + notes + ")") if notes else "")
        ordered = [f for f in bad if f.get("order") and f["order"]["state"] < 4]
        need = [f for f in bad if not (f.get("order") and f["order"]["state"] < 4) and not f.get("pending")]
        text = "%s %sreading%s out of band: %s" % (_cap(_word(len(bad))), "further " if incidents else "", " is" if len(bad) == 1 else "s are", _join(describe(f) for f in bad[:4]))
        if len(bad) > 4:
            text += " and %d more" % (len(bad) - 4)
        tail = []
        if need:
            tail.append("a maintenance work order is recommended%s" % (" for each" if len(need) > 1 and len(need) == len(bad) else "" if len(need) == len(bad) else " for " + _join(f["asset"] for f in need)))
        if ordered:
            tail.append("%s %s open" % (_join(f["order"]["id"] for f in ordered), "is" if len(ordered) == 1 else "are"))
        sentences.append(text + ("; " + _join(tail) if tail else "") + ".")
    if fixed:
        sentences.append("%s out-of-band reading%s corrected under a work order and verified by the robot (%s)." % (
            _cap(_word(len(fixed))), " was" if len(fixed) == 1 else "s were", _join("%s, %s" % (f["asset"], _nb(f["final"] or "")) for f in fixed[:3])))
    if not incidents and not bad and not fixed:
        if counts["done"]:
            sentences.append("All readings taken %s within their allowed bands and no alerts were raised%s." % (
                "so far are" if in_progress else "were", "" if in_progress else "; no corrective action is required"))
        else:
            sentences.append("No checkpoint has been inspected yet and no alerts have been raised.")
    if flags:
        sentences.append("The control room flagged %s for follow-up." % _join(f["asset"] for f in flags[:4]))
    return " ".join(sentences)


# ------------------------------------------------------------------------------------------------ rendering

_env = None


def _keep_tags_whole(text):
    """Asset names end in a tag such as P-14: never break a line inside one."""
    from markupsafe import Markup, escape
    return Markup(" ").join(Markup('<span class="nowrap">%s</span>') % word if "-" in word else escape(word) for word in str(text).split(" "))


def _environment():
    global _env
    if _env is None:
        from jinja2 import Environment, FileSystemLoader, select_autoescape
        _env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=select_autoescape(["html", "j2"]),
                           trim_blocks=True, lstrip_blocks=True)
        _env.filters["keep"] = _keep_tags_whole
    return _env


def mission_version(mission: dict, snapshots_dir=None, assets_dir=None) -> str:
    """Changes whenever anything the report prints could change: the record, this module, the template, and the
    picture files it embeds. Equal versions give identical reports, so a rendered PDF can be served again."""
    digest = hashlib.sha1(json.dumps(mission, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8"))
    snapshots_dir = Path(snapshots_dir) if snapshots_dir else DEFAULT_SNAPSHOTS
    assets_dir = Path(assets_dir) if assets_dir else DEFAULT_ASSETS
    files = [Path(__file__), TEMPLATES / "report.html.j2", assets_dir / "tatweer-logo.png"]
    if USE_INSIGHTS_MODULE and not _insight_assets(mission):
        files.append(HERE / "insights.py")         # the AI section is then computed with it
    files += [Path(e["path"]) if e.get("path") else snapshots_dir / e["file"] for e in mission.get("evidence") or [] if e.get("path") or e.get("file")]
    if (mission.get("map") or {}).get("image"):
        files.append(Path(mission["map"]["image"]))
    for f in files:
        try:
            st = f.stat()
            digest.update(("%s:%d:%d;" % (f, st.st_mtime_ns, st.st_size)).encode("utf-8"))
        except OSError:
            digest.update(("%s:missing;" % f).encode("utf-8"))
    return digest.hexdigest()[:20]


_HTML_CACHE = {}       # version -> html, the few most recent
RENDERS = {}           # mission id -> timings of its last render (see render_stats())


def render_stats(mission_id=None):
    """Timings of the last renders: {"html_ms", "pdf_ms", "total_ms", "cached", "version", "at"} per mission id."""
    return dict(RENDERS.get(mission_id) or {}) if mission_id else {k: dict(v) for k, v in RENDERS.items()}


def _note_render(mission_id, **values):
    entry = RENDERS.setdefault(mission_id, {})
    entry.update(values, at=time.time())
    if len(RENDERS) > 50:
        RENDERS.pop(next(iter(RENDERS)))


def render_html(mission: dict, snapshots_dir=None, assets_dir=None) -> str:
    """The inspection report as one self-contained HTML document (inline CSS, pictures embedded as data URIs).

    mission        a record from MissionRecorder (current(), get(id), or a missions/<id>.json file loaded with json)
    snapshots_dir  where the gateway stores evidence pictures (default ~/.local/share/TatweerXR/LiveOps/snapshots)
    assets_dir     where the brand marks are (default <repo>/web/assets)

    The result is kept for the mission's version (mission_version()), so asking again for an unchanged mission costs
    a hash, not a render.
    """
    started = time.perf_counter()
    version = mission_version(mission, snapshots_dir, assets_dir)
    html = _HTML_CACHE.get(version)
    if html is None:
        from markupsafe import Markup
        view = build_view(mission, snapshots_dir, assets_dir)
        for row in view["checkpoints"]:
            row["gauge"] = Markup(row["gauge"])
        for row in view["assets"]:
            row["spark"] = Markup(row["spark"])
        for row in view["incidents"]:
            row["chart"] = Markup(row["chart"])
        for row in view["ai"]["rows"]:
            row["bar"], row["risk_svg"] = Markup(row["bar"]), Markup(row["risk_svg"])
        for shot in view["evidence"]:
            shot["boxes"] = Markup(shot["boxes"])
        view["map"] = Markup(view["map"])
        html = _environment().get_template("report.html.j2").render(v=view)
        while len(_HTML_CACHE) >= 6:
            _HTML_CACHE.pop(next(iter(_HTML_CACHE)))
        _HTML_CACHE[version] = html
        _note_render(mission.get("id"), html_ms=round((time.perf_counter() - started) * 1000, 1), html_cached=False, version=version)
    else:
        _note_render(mission.get("id"), html_ms=round((time.perf_counter() - started) * 1000, 1), html_cached=True, version=version)
    return html


# One headless Chrome for every PDF, started on the first request and closed after a few idle minutes.
BROWSER_IDLE_S = 180
_SHARED = {"loop": None, "pw": None, "browser": None, "timer": None, "lock": None}
_PDF_LOCKS = {}


async def _shared_browser():
    loop = asyncio.get_running_loop()
    if _SHARED["loop"] is not loop:
        # A browser started under another event loop (tests run several) cannot be used from this one.
        _SHARED.update(loop=loop, pw=None, browser=None, timer=None, lock=asyncio.Lock())
    async with _SHARED["lock"]:
        browser = _SHARED["browser"]
        if browser is None or not browser.is_connected():
            from playwright.async_api import async_playwright
            if _SHARED["pw"] is None:
                _SHARED["pw"] = await async_playwright().start()
            _SHARED["browser"] = await _SHARED["pw"].chromium.launch(channel="chrome", headless=True)
        if _SHARED["timer"] is not None:
            _SHARED["timer"].cancel()
        _SHARED["timer"] = loop.call_later(BROWSER_IDLE_S, lambda: asyncio.ensure_future(close_browser()))
        return _SHARED["browser"]


async def close_browser():
    """Close the shared Chrome (it also closes by itself after BROWSER_IDLE_S without a PDF)."""
    if _SHARED["loop"] is not asyncio.get_running_loop():
        return
    browser, pw = _SHARED["browser"], _SHARED["pw"]
    if _SHARED["timer"] is not None:
        _SHARED["timer"].cancel()
    _SHARED.update(browser=None, pw=None, timer=None)
    for closing in ((browser.close() if browser else None), (pw.stop() if pw else None)):
        if closing is not None:
            try:
                await closing
            except Exception:
                pass


async def render_pdf(mission: dict, out_path, snapshots_dir=None, assets_dir=None, *, html=None, browser=None, force=False) -> Path:
    """Print the report to an A4 PDF with Chromium (Playwright). Page numbers and the running footer come from the
    page's own print CSS (@page margin boxes), so printing /report/<id> from a browser gives the same result.

    The PDF is rendered once per mission version: when `out_path` already holds the PDF of this exact version (its
    sidecar <out_path>.json says so) it is returned at once. Simultaneous requests for the same file render it once.
    Timings are logged, kept in the sidecar and returned by render_stats(mission id).

    html     pass the output of render_html() to avoid rendering twice
    browser  a Playwright browser to use; by default one shared headless Chrome (closed after BROWSER_IDLE_S idle)
    force    render even when the PDF is up to date
    """
    started = time.perf_counter()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mission_id = mission.get("id") or out_path.stem
    version = mission_version(mission, snapshots_dir, assets_dir)
    meta_path = out_path.with_name(out_path.name + ".json")

    def up_to_date():
        try:
            return out_path.exists() and json.loads(meta_path.read_text(encoding="utf-8")).get("version") == version
        except (OSError, ValueError):
            return False

    def served_from_cache():
        ms = round((time.perf_counter() - started) * 1000, 1)
        _note_render(mission_id, pdf_ms=0.0, total_ms=ms, cached=True, version=version)
        log.info("report %s: PDF unchanged, served from cache in %.0f ms", mission_id, ms)
        return out_path

    if not force and up_to_date():
        return served_from_cache()
    key = (id(asyncio.get_running_loop()), str(out_path))
    lock = _PDF_LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        if not force and up_to_date():
            return served_from_cache()
        t_html = time.perf_counter()
        if html is None:
            # A few hundred milliseconds of CPU: kept off the event loop that relays the video.
            html = await asyncio.get_running_loop().run_in_executor(None, render_html, mission, snapshots_dir, assets_dir)
        html_ms = (time.perf_counter() - t_html) * 1000
        t_pdf = time.perf_counter()
        part = out_path.with_name(out_path.name + ".part")
        active = browser or await _shared_browser()
        page = await active.new_page()
        try:
            await page.set_content(html, wait_until="load")
            await page.emulate_media(media="print")
            await page.pdf(path=str(part), format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            await page.close()
        os.replace(part, out_path)
        pdf_ms = (time.perf_counter() - t_pdf) * 1000
        total_ms = (time.perf_counter() - started) * 1000
        meta = {"id": mission_id, "version": version, "status": mission.get("status"), "html_ms": round(html_ms, 1),
                "pdf_ms": round(pdf_ms, 1), "total_ms": round(total_ms, 1), "rendered": _dt.datetime.now().astimezone().isoformat(timespec="seconds")}
        _atomic_write(meta_path, json.dumps(meta))
        _note_render(mission_id, html_ms=meta["html_ms"], pdf_ms=meta["pdf_ms"], total_ms=meta["total_ms"], cached=False, version=version)
        log.info("report %s: PDF rendered in %.0f ms (HTML %.0f ms, print %.0f ms)", mission_id, total_ms, html_ms, pdf_ms)
    if len(_PDF_LOCKS) > 64:
        _PDF_LOCKS.clear()
    return out_path


# ------------------------------------------------------------------------------------------------ command line

def replay(path, data_dir, limit=None, recorder=None):
    """Feed a JSON-lines recording to a recorder. Returns (recorder, [report_ready dicts])."""
    recorder = recorder or MissionRecorder(data_dir)
    ready = []
    with open(path, encoding="utf-8") as lines:
        for n, line in enumerate(lines):
            if limit is not None and n >= limit:
                break
            line = line.strip()
            if not line:
                continue
            done = recorder.observe(json.loads(line))
            if done:
                ready.append(done)
    return recorder, ready


def _main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    source, out_dir = Path(argv[1]), Path(argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    if source.suffix == ".jsonl":
        recorder, _ = replay(source, out_dir / "data")
        missions = [recorder.get(row["id"]) for row in recorder.list_missions()]
    else:
        missions = [json.loads(source.read_text(encoding="utf-8"))]
    for mission in missions:
        html = render_html(mission)
        target = out_dir / (mission["id"] + ".html")
        target.write_text(html, encoding="utf-8")
        print(target)
        if "--pdf" in argv:
            print(asyncio.run(render_pdf(mission, out_dir / (mission["id"] + ".pdf"), html=html)))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
