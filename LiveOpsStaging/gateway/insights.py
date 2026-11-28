#!/usr/bin/env python3
"""Tatweer Live Ops · AI insights (protocol section 9).

Analytics over the robot's state stream, computed on the site workstation from the live readings of the digital twin:
per asset a health score, a risk level, a noise-robust trend with its rate, a forecast of when the reading will cross the
edge of its band (only when the trend is significant and heading there), an anomaly score against the asset's own recent
behaviour and against previous missions, the change since the previous mission, and a short advice. Plus a ranking (most
at risk first) and a one-sentence summary. It also keeps the latest AI-vision detections (protocol section 8).

    insights = Insights(data_dir)          # reads <data_dir>/missions/*.json (written by report.MissionRecorder)
    insights.observe(msg)                  # every JSON message from the robot node (state, site, mission, snapshot, event)
    insights.snapshot()                    # → {"summary", "assets": [...], "ranking": [...], "site_health", "at"}
    insights.history("PUMP-P14")           # → [(ts_ms, value)] for the mission in progress
    insights.vision()                      # → the latest detections in the inspection camera (fresh ones only)

observe() costs a few microseconds per state message; snapshot() a few milliseconds and is cached per state.
Nothing here needs a model or a GPU: robust statistics only (Theil–Sen slopes, median/MAD noise, a significance test).
"""
from __future__ import annotations

import json
import logging
import math
import re
import threading
from collections import deque
from pathlib import Path

import numpy as np

log = logging.getLogger("liveops.insights")

RISK_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
_NUMBER = re.compile(r"\s*(-?\d+(?:\.\d+)?)\s*(.*)")
_BAND = re.compile(r"\s*(-?\d+(?:\.\d+)?)\s*[–—-]\s*(-?\d+(?:\.\d+)?)\s*(.*)")
_LIMIT = re.compile(r"\s*limit\s+(-?\d+(?:\.\d+)?)", re.I)


def _number(text):
    m = _NUMBER.match(str(text or ""))
    return (float(m.group(1)), m.group(2).strip()) if m else (None, "")


def _band_text(text):
    m = _BAND.match(str(text or ""))
    if m and float(m.group(2)) > float(m.group(1)):
        return float(m.group(1)), float(m.group(2))
    return None


def _fmt(x):
    if x is None:
        return "?"
    return ("%.1f" % x).rstrip("0").rstrip(".") if abs(x) < 100 else "%d" % round(x)


def _minutes(seconds):
    seconds = max(0.0, float(seconds))
    if seconds < 90:
        return "%d seconds" % max(5, int(round(seconds / 5.0) * 5))
    minutes = int(round(seconds / 60.0))
    return "%d minutes" % minutes if minutes < 120 else "%d hours" % round(minutes / 60.0)


class _Asset:
    __slots__ = ("id", "label", "unit", "points", "status", "order", "lo", "hi", "band_source", "value", "text", "quantum")

    def __init__(self, aid):
        self.id, self.label, self.unit = aid, aid, ""
        self.points = deque(maxlen=1800)      # (seconds, value), at most one a second: 30 minutes
        self.status, self.order = 0, 0
        self.lo = self.hi = None
        self.band_source = None
        self.value, self.text = None, ""
        self.quantum = 0.0                    # resolution of the reading as displayed (0.1 for "5.6 mm/s")


class Insights:
    LONG = 600.0          # seconds of history the slow trend is fitted on
    SHORT = 30.0          # seconds that show a step or a fast change
    MAX_POINTS = 64       # points a fit uses (the long window is thinned to this)
    FORECAST_LIMIT = 3600.0
    MIN_SPAN = 60.0       # seconds of steady readings before a trend counts (the twin's readings swing over about 37 s)

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self._assets = {}                 # id → _Asset
        self._order = []                  # asset ids in the robot's order
        self._site = None
        self._mission_start = None        # seconds
        self._now = None                  # seconds of the latest state
        self._alert = None                # the live alert: {"asset", "limit", "state"}
        self._vision = (None, None)       # (seconds, detections) — None when the robot never sent any
        self._vision_seen = False
        self._previous = {}               # asset id → [{"mission", "ended", "last", "min", "max", "band"}] newest first
        self._previous_site = None
        self._loading = None
        self._cache = None
        self._cache_at = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------------------------- observe

    def observe(self, msg) -> None:
        """Feed every JSON message from the robot node (dict or raw line)."""
        if isinstance(msg, (bytes, bytearray, str)):
            try:
                msg = json.loads(msg)
            except ValueError:
                return
        if not isinstance(msg, dict):
            return
        kind = msg.get("t")
        try:
            if kind == "state":
                self._on_state(msg)
            elif kind == "site":
                self._on_site(msg.get("id"))
            elif kind == "mission":
                self._mission_start = (msg.get("ts") or 0) / 1000.0 or self._now
                for asset in self._assets.values():
                    asset.points.clear()
                self._cache = None
            elif kind == "snapshot" and isinstance(msg.get("vision"), list):
                self._vision_seen = True
                self._vision = ((msg.get("ts") or 0) / 1000.0, msg["vision"])
        except Exception:
            log.exception("insights could not process a %s message", kind)

    def _on_site(self, site_id):
        if not site_id or site_id == self._site:
            return
        self._site = site_id
        self._assets, self._order, self._cache = {}, [], None
        self._mission_start = None
        self._load_previous(site_id)

    def _on_state(self, st):
        now = (st.get("ts") or 0) / 1000.0
        if self._site != st.get("site"):
            self._on_site(st.get("site"))
        if self._mission_start is None and st.get("elapsed") is not None and now:
            self._mission_start = now - float(st.get("elapsed") or 0)
        self._now = now
        alert = st.get("alert") or {}
        if alert.get("active") and alert.get("state") != "RESOLVED":
            self._alert = {"asset": alert.get("asset"), "limit": _number(alert.get("limit"))[0], "state": alert.get("state")}
        else:
            self._alert = None
        if "vision" in st:
            self._vision_seen = True
            self._vision = (now, st.get("vision") or [])
        assets = st.get("assets") or []
        if len(assets) != len(self._order):
            self._order = [a.get("id") for a in assets]
        for a in assets:
            aid = a.get("id")
            if not aid:
                continue
            rec = self._assets.get(aid)
            if rec is None:
                rec = self._assets[aid] = _Asset(aid)
                self._band_from_previous(rec)
            rec.label = a.get("label") or aid
            rec.status, rec.order = int(a.get("s") or 0), int(a.get("o") or 0)
            value, unit = _number(a.get("value"))
            rec.text = str(a.get("value") or "")
            if unit:
                rec.unit = unit
            if isinstance(a.get("min"), (int, float)) and isinstance(a.get("max"), (int, float)) and a["max"] > a["min"]:
                rec.lo, rec.hi, rec.band_source = float(a["min"]), float(a["max"]), "robot"
            if value is None:
                continue
            rec.value = value
            if not rec.quantum:
                m = re.match(r"\s*-?\d+(?:\.(\d+))?", rec.text)
                rec.quantum = 10.0 ** -len(m.group(1)) if m and m.group(1) else 1.0
            if not rec.points or now - rec.points[-1][0] >= 1.0:
                rec.points.append((now, value))
        self._learn_bands(st)

    def _learn_bands(self, st):
        card = st.get("card") or {}
        rec = self._assets.get(card.get("id")) if card.get("open") and card.get("instrument") else None
        if rec is not None and rec.band_source != "robot":
            band = _band_text(card.get("band"))
            if band is None and card.get("status") != 2 and isinstance(card.get("min"), (int, float)) and isinstance(card.get("max"), (int, float)) and card["max"] > card["min"]:
                band = (float(card["min"]), float(card["max"]))
            if band:
                rec.lo, rec.hi, rec.band_source = band[0], band[1], "card"
        verdict = str(st.get("verdict") or "")
        m = re.match(r"(?:Within band|OUT OF BAND) (.+?)(?: · |$)", verdict)
        if m and st.get("target"):
            band = _band_text(m.group(1))
            for rec in self._assets.values():
                if rec.label == st["target"] and band and rec.band_source not in ("robot", "card"):
                    rec.lo, rec.hi, rec.band_source = band[0], band[1], "inspection"

    # ------------------------------------------------------------------------- previous missions

    def _load_previous(self, site_id):
        """Read the recorded missions of this site in the background (a few milliseconds, once per site)."""
        def work():
            found = {}
            folder = self.data_dir / "missions"
            try:
                files = sorted(folder.glob("%s-*.json" % str(site_id).upper()), reverse=True)[:12]
            except OSError:
                files = []
            for path in files:
                try:
                    record = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if (record.get("site") or {}).get("id") != site_id or record.get("status") not in ("complete", "aborted"):
                    continue
                for a in record.get("assets") or []:
                    last = (a.get("last") or {}).get("value")
                    if not a.get("id") or not isinstance(last, (int, float)):
                        continue
                    band = a.get("band") or {}
                    found.setdefault(a["id"], []).append({
                        "mission": record.get("id"), "started": (record.get("started") or 0) / 1000.0, "ended": (record.get("ended") or 0) / 1000.0,
                        "last": float(last), "min": a.get("min"), "max": a.get("max"),
                        "band": (band.get("min"), band.get("max")) if isinstance(band.get("min"), (int, float)) and isinstance(band.get("max"), (int, float)) else None})
            with self._lock:
                if self._site == site_id:
                    self._previous, self._previous_site = found, site_id
                    for rec in self._assets.values():
                        self._band_from_previous(rec)
                    self._cache = None
        self._loading = threading.Thread(target=work, name="insights-previous", daemon=True)
        self._loading.start()

    def _band_from_previous(self, rec):
        if rec.band_source is not None:
            return
        for entry in self._previous.get(rec.id, ()):
            if entry["band"]:
                rec.lo, rec.hi = entry["band"]
                rec.band_source = "previous mission"
                return

    def _previous_for(self, aid):
        """The same asset in the newest mission that ended before this one started."""
        start = self._mission_start or 0.0
        for entry in self._previous.get(aid, ()):
            if entry["started"] < start - 5:
                return entry
        return None

    # ------------------------------------------------------------------------------- statistics

    @staticmethod
    def _theil_sen(x, y):
        """Median of pairwise slopes and the matching intercept."""
        dx = x[None, :] - x[:, None]
        dy = y[None, :] - y[:, None]
        mask = dx > 1e-9
        if not mask.any():
            return 0.0, float(np.median(y))
        slope = float(np.median(dy[mask] / dx[mask]))
        return slope, float(np.median(y - slope * x))

    def _fit(self, T, V, since):
        """Trend of the readings after `since` (seconds) → dict or None. T, V: times and values, in time order."""
        i = int(np.searchsorted(T, since, "left"))
        n = len(T) - i
        if n < 6:
            return None
        if n > self.MAX_POINTS:
            pick = np.linspace(i, len(T) - 1, self.MAX_POINTS).round().astype(int)
            x, y = T[pick], V[pick]
        else:
            x, y = T[i:], V[i:]
        x = x - x[-1]                                # seconds before now (≤ 0)
        slope, intercept = self._theil_sen(x, y)
        residual = y - (intercept + slope * x)
        sigma = 1.4826 * float(np.median(np.abs(residual - np.median(residual))))
        sxx = float(np.sum((x - x.mean()) ** 2)) or 1e-9
        span = float(x[-1] - x[0])
        variance = float(np.var(y))
        r2 = max(0.0, 1.0 - float(np.var(residual)) / variance) if variance > 1e-12 else 0.0
        return {"slope": slope, "now": intercept, "sigma": sigma, "se": sigma / math.sqrt(sxx), "span": span, "n": len(x), "r2": r2,
                "median": float(np.median(y)), "last": float(y[-1])}

    def _regime_start(self, T, V, start, scale, quantum):
        """Start of the latest stretch without a jump: a trend is fitted only on readings that belong together."""
        i = int(np.searchsorted(T, start, "left"))
        if len(T) - i < 15:
            return start
        times, values = T[i:], V[i:]
        noise = max(1.4826 * float(np.median(np.abs(np.diff(values)))) / math.sqrt(2.0), scale * 0.003, quantum, 1e-6)
        n = len(values) // 5
        if n < 3:
            return start
        cut = len(values) - n * 5
        blocks = values[cut:].reshape(n, 5).mean(axis=1)
        starts = times[cut:].reshape(n, 5)[:, 0]
        jumps = np.nonzero(np.abs(np.diff(blocks)) > max(0.1 * scale, 6.0 * noise))[0]
        return float(starts[jumps[-1] + 1]) if len(jumps) else start

    def _analyse(self, rec):
        now = self._now or 0.0
        lo, hi = rec.lo, rec.hi
        first_guess = (hi - lo) if lo is not None and hi is not None else max(abs(rec.value or 0) * 0.1, 0.05)
        points = list(rec.points)
        if rec.value is not None and (not points or points[-1][0] < now):
            points.append((now, rec.value))          # the latest reading, even inside the one-second spacing
        both = np.asarray(points, float).reshape(-1, 2)
        T, V = both[:, 0], both[:, 1]
        start = self._regime_start(T, V, max(self._mission_start or 0.0, now - self.LONG), first_guess, rec.quantum)
        long = self._fit(T, V, start)
        short = self._fit(T, V, now - self.SHORT)
        alert = self._alert if self._alert and self._alert.get("asset") == rec.label else None
        if alert and hi is None and alert.get("limit") is not None:
            hi = alert["limit"]                      # a critical alert tells its limit even when the band is unknown
        width = (hi - lo) if lo is not None and hi is not None else None
        value = rec.value
        scale = width if width else max(abs(long["median"]) * 0.1 if long else abs(value or 0) * 0.1, 0.05)
        noise = max(long["sigma"] if long else 0.0, scale * 0.003, rec.quantum, 1e-6)

        trend, rate, forecast, step = "stable", 0.0, None, False
        significant = False
        if short and short["n"] >= 6:
            base = V[(T >= now - self.SHORT) & (T <= now - 10.0)]
            recent = V[T >= now - 3.0]
            if len(base) and len(recent):
                jump = float(recent.mean()) - float(np.median(base))
                if abs(jump) >= max(4.0 * noise, 0.1 * scale):
                    step = True
                    trend = "rising" if jump > 0 else "falling"
                    rate = short["slope"] * 60.0 if abs(short["slope"]) * short["span"] >= abs(jump) * 0.5 else jump / max(1.0, short["span"]) * 60.0
        if not step and long and long["n"] >= 20 and long["span"] >= self.MIN_SPAN:
            change = abs(long["slope"]) * long["span"]
            t_stat = abs(long["slope"]) / max(long["se"], 1e-12)
            significant = t_stat >= 4.0 and change >= max(4.0 * noise, 0.04 * scale)
            if significant:
                trend = "rising" if long["slope"] > 0 else "falling"
                rate = long["slope"] * 60.0
                level = long["now"]
                edge, which = (hi, "max") if long["slope"] > 0 else (lo, "min")
                inside = (lo is None or (value is not None and value >= lo)) and (hi is None or (value is not None and value <= hi))
                if edge is not None and inside:
                    seconds = (edge - level) / long["slope"]
                    if 0 <= seconds <= self.FORECAST_LIMIT:
                        strength = min(1.0, max(0.0, (t_stat - 4.0) / 8.0))
                        horizon = min(1.0, max(0.3, 1.5 * long["span"] / max(seconds, 1.0)))
                        coverage = min(1.0, long["span"] / 120.0)
                        conf = 0.1 + 0.87 * strength * math.sqrt(long["r2"]) * horizon * (0.6 + 0.4 * coverage)
                        forecast = {"limit": edge, "which": which, "seconds": int(round(seconds)), "conf": round(min(0.97, conf), 2)}

        # anomaly: against the asset's own recent behaviour, and against previous missions
        anomaly = 0.0
        if value is not None and len(V) >= 10:
            arr = V[(T >= max(self._mission_start or 0.0, now - 120.0)) & (T <= now - 15.0)]
            if len(arr) >= 8:
                centre = float(np.median(arr))
                spread = max(1.4826 * float(np.median(np.abs(arr - centre))), noise, 0.01 * scale)
                recent = V[T >= now - 5.0]
                z = abs(float(recent.mean() if len(recent) else value) - centre) / spread
                if significant:
                    z = max(0.0, z - abs(long["slope"]) * 15.0 / spread)        # a steady trend is expected to move on
                anomaly = 1.0 - math.exp(-max(0.0, z - 2.5) / 3.0)
        previous = self._previous_for(rec.id)
        if previous is not None and value is not None:
            low = min(x for x in (previous.get("min"), previous["last"]) if isinstance(x, (int, float)))
            high = max(x for x in (previous.get("max"), previous["last"]) if isinstance(x, (int, float)))
            margin = 0.05 * scale
            outside = max(0.0, low - margin - value, value - high - margin)
            anomaly = max(anomaly, 0.8 * min(1.0, outside / max(0.15 * scale, 1e-6)))
        anomaly = round(min(1.0, anomaly), 2)

        # health: where the reading sits in its band, how it moves, how unusual it is
        if lo is not None and hi is not None and value is not None:
            if lo <= value <= hi:
                margin = min(value - lo, hi - value) / (hi - lo) * 2.0
                health = 60.0 + 40.0 * margin
            else:
                excess = (lo - value if value < lo else value - hi) / (hi - lo)
                health = max(0.0, 40.0 - 100.0 * excess)
        elif hi is not None and value is not None:
            health = 70.0 if value <= hi else max(0.0, 40.0 - 100.0 * (value - hi) / max(abs(hi), 1.0))
        else:
            health = {0: 80.0, 1: 35.0, 2: 10.0}.get(rec.status, 60.0)
        if rec.status == 1:
            health = min(health, 40.0)
        if rec.status == 2 or alert:
            health = min(health, 15.0)
        if forecast:
            health -= 25.0 * max(0.0, 1.0 - forecast["seconds"] / 600.0) * forecast["conf"]
        health -= 20.0 * anomaly
        health = int(round(max(0.0, min(100.0, health))))

        soon = forecast is not None and forecast["conf"] >= 0.6
        # Out of band and still moving further out is the most urgent; a reading that sits steadily out of band is serious
        # but not critical on its own (it needs a work order, not an emergency).
        outside_hi = hi is not None and value is not None and value > hi
        outside_lo = lo is not None and value is not None and value < lo
        worsening = trend != "stable" and ((outside_hi and rate > 0) or (outside_lo and rate < 0))
        if rec.status == 2 or alert or (worsening and health < 40) or (health < 15 and (worsening or anomaly >= 0.6)):
            risk = "critical"
        elif health < 15:
            risk = "high"
        elif health < 40 or (soon and forecast["seconds"] <= 180):
            risk = "high"
        elif health < 65 or (soon and forecast["seconds"] <= 600) or anomaly >= 0.6:
            risk = "medium"
        else:
            risk = "low"

        if alert:
            advice = "Follow the incident response: acknowledge, dispatch, verify."
        elif rec.order in (1, 2, 3):
            advice = {1: "Start the service on the open work order.", 2: "Service in progress; verify it afterwards.", 3: "Have the robot verify the repair."}[rec.order]
        elif rec.status == 1:
            advice = "Open a work order; it is out of band."
        elif soon and forecast["seconds"] <= 600:
            advice = "Inspect it now; it is heading out of band."
        elif forecast:
            advice = "Watch the trend on the next patrol."
        elif anomaly >= 0.6:
            advice = "Unusual behaviour; have the robot inspect it."
        else:
            advice = "No action needed."

        since = None
        if previous is not None and value is not None:
            since = {"mission": previous["mission"], "value": round(previous["last"], 2), "delta": round(value - previous["last"], 2)}
        return {"id": rec.id, "label": rec.label, "unit": rec.unit, "value": value, "health": health, "risk": risk, "trend": trend,
                "rate": round(rate, 3), "per": "min", "forecast": forecast, "anomaly": anomaly, "since": since, "advice": advice,
                "band": {"min": lo, "max": hi, "source": rec.band_source if rec.band_source or not alert else "alert"} if (lo is not None or hi is not None) else None,
                "basis": {"seconds": int(round(long["span"])) if long else 0, "points": long["n"] if long else 0,
                          "noise": round(noise, 4), "fit": round(long["r2"], 2) if long else 0.0, "step": step}}

    # ---------------------------------------------------------------------------------- results

    def snapshot(self) -> dict:
        """The `insights` message of protocol section 9 (without "t"), recomputed at most once per state."""
        if self._cache is not None and self._cache_at == self._now:
            return self._cache
        with self._lock:
            entries = [self._analyse(self._assets[aid]) for aid in self._order if aid in self._assets and self._assets[aid].value is not None]
        def soon(e):                         # within a risk level, an asset about to leave its band comes first
            f = e["forecast"]
            return f["seconds"] if f and f["conf"] >= 0.6 else 1e9
        ranking = sorted(entries, key=lambda e: (RISK_ORDER[e["risk"]], soon(e), e["health"], -e["anomaly"]))
        site_health = int(round(0.5 * sum(e["health"] for e in entries) / len(entries) + 0.5 * min(e["health"] for e in entries))) if entries else None
        result = {"ts": int((self._now or 0) * 1000), "summary": self._summary(ranking, site_health), "assets": entries,
                  "ranking": [e["id"] for e in ranking], "site_health": site_health}
        self._cache, self._cache_at = result, self._now
        return result

    @staticmethod
    def describe_trend(entry):
        """'rising 0.4 °C a minute' / 'steady'."""
        if entry["trend"] == "stable":
            return "steady"
        return "%s %s %s a minute" % (entry["trend"], _fmt(abs(entry["rate"])), entry["unit"])

    def _summary(self, ranking, site_health):
        if not ranking:
            return "No readings yet."
        top = ranking[0]
        if top["risk"] == "low":
            what = "the monitored asset is" if len(ranking) == 1 else "all %d monitored assets are" % len(ranking)
            return "Site health %d of 100: %s within band, and none is close to a limit." % (site_health, what)
        what = "%s is the main risk" % top["label"]
        if top["risk"] == "critical":
            alerted = bool(self._alert) and self._alert.get("asset") == top["label"] and self._alert.get("state") not in (None, "", "RESOLVED")
            reason = "under a critical alert" if alerted else "far outside its band at %s %s" % (_fmt(top["value"]), top["unit"])
        elif top["forecast"] and top["forecast"]["conf"] >= 0.6:
            reason = "%s, out of band in about %s" % (self.describe_trend(top), _minutes(top["forecast"]["seconds"]))
        elif top["health"] < 40:
            reason = "out of band at %s %s" % (_fmt(top["value"]), top["unit"])
        elif top["anomaly"] >= 0.6:
            reason = "behaving unusually"
        else:
            reason = self.describe_trend(top)
        others = sum(1 for e in ranking[1:] if e["risk"] in ("critical", "high", "medium"))
        tail = "" if not others else ", and %d more %s attention" % (others, "needs" if others == 1 else "need")
        return "Site health %d of 100: %s, %s%s." % (site_health, what, reason, tail)

    def asset(self, aid):
        return next((e for e in self.snapshot()["assets"] if e["id"] == aid), None)

    def history(self, asset_id):
        """[(ts_ms, value)] of the mission in progress, at most one point a second."""
        rec = self._assets.get(asset_id)
        return [(int(t * 1000), v) for t, v in rec.points] if rec else []

    def vision(self, max_age=3.0):
        """Latest AI-vision detections, or [] when they are stale; None when the robot has never reported any."""
        if not self._vision_seen:
            return None
        at, items = self._vision
        if items is None or (self._now is not None and at is not None and self._now - at > max_age):
            return []
        return list(items)
