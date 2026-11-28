#!/usr/bin/env python3
"""Tests for gateway/insights.py (protocol section 9), on synthetic series and on the recorded mission.

    python3 tests/test_insights.py

Synthetic readings carry the twin's own wobble (two slow sine waves of 1.2 % of the band, as in the v8 catalogue's
Instrument.Sample) plus random noise and the one-decimal display rounding, at two states a second like the robot.
"""
import json
import math
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gateway"))
from insights import Insights  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "mission_adnoc.jsonl"
failures, checks = [], 0
T0 = 1.8e12


def check(name, ok, detail=""):
    global checks
    checks += 1
    if not ok:
        failures.append("%s  %s" % (name, detail))
        print("    FAIL  %s  %s" % (name, detail))
    return ok


def wobble(t, width, phase=8):
    return (math.sin(t * .43 + phase) * .63 + math.sin(t * .17) * .37) * max(.025, width * .012)


ASSETS = [("MET-M01", "Environmental mast", "V", 11.5, 12.8, 12.1), ("VALVE-V107", "Valve manifold V-107", "bar", 3.8, 4.6, 4.2),
          ("HX-E08", "Heat exchanger E-08", "°C", 42, 58, 49), ("PUMP-P14", "Transfer pump P-14", "°C", 30, 75, 60),
          ("TANK-T101", "Storage vessel T-101", "%", 25, 80, 68), ("RACK-P203", "Transfer gallery P-203", "mm/s", 0, 4.5, 2.3),
          ("DOCK-D01", "Rover charging dock", "V", 24, 27, 25.2)]


def state(t, values, card=None, vision=None, alert=None, statuses=None, site="synthetic"):
    assets = []
    for k, (aid, label, unit, lo, hi, _) in enumerate(ASSETS):
        v = values[aid]
        status = (statuses or {}).get(aid, 0 if lo <= v <= hi else 1)
        assets.append({"id": aid, "label": label, "value": "%.1f %s" % (v, unit), "s": status, "o": 0})
    msg = {"t": "state", "ts": T0 + t * 1000, "site": site, "elapsed": t, "phase": "TRANSIT", "assets": assets,
           "alert": alert or {"active": False}, "card": card or {"open": False}}
    if vision is not None:
        msg["vision"] = vision
    return msg


def fresh(data_dir, bands=True):
    ins = Insights(data_dir)
    ins.observe({"t": "site", "id": "synthetic"})
    ins.observe({"t": "mission", "site": "synthetic", "ts": T0})
    if bands:
        for aid, _, unit, lo, hi, _ in ASSETS:
            rec_card = {"open": True, "instrument": True, "id": aid, "band": "%s–%s %s" % (lo, hi, unit), "status": 0}
            ins.observe(state(0, {a[0]: a[5] for a in ASSETS}, card=rec_card))
    return ins


def run(ins, seconds, pump, start=0.0, noise=0.15, extra=None, **kwargs):
    """Feed `seconds` of states (2 a second); the pump follows pump(t), the others sit at their nominal value."""
    rng = random.Random(7)
    costs = []
    for k in range(int(seconds * 2)):
        t = start + k / 2.0
        values = {}
        for aid, _, _, lo, hi, nominal in ASSETS:
            base = pump(t) if aid == "PUMP-P14" else nominal
            values[aid] = round(base + wobble(t, hi - lo, len(aid)) + rng.gauss(0, noise * (hi - lo) / 45.0), 1)
        if extra:
            values.update(extra(t))
        msg = state(t, values, **kwargs)
        began = time.perf_counter()
        ins.observe(msg)
        costs.append(time.perf_counter() - began)
    return costs


def entry(ins, aid="PUMP-P14"):
    return next(e for e in ins.snapshot()["assets"] if e["id"] == aid)


def show(name, e):
    print("    %-30s trend %-7s rate %7.3f/min  forecast %-46s anomaly %.2f  health %3d  risk %-8s %s" % (
        name, e["trend"], e["rate"], json.dumps(e["forecast"]), e["anomaly"], e["health"], e["risk"], e["advice"]))


def main():
    data_dir = Path(tempfile.mkdtemp(prefix="liveops-insights-test-"))
    try:
        print("1. Synthetic series")
        ins = fresh(data_dir)
        run(ins, 300, lambda t: 50.0)
        e = entry(ins)
        show("flat, noisy", e)
        check("flat: stable", e["trend"] == "stable" and e["rate"] == 0.0, str(e))
        check("flat: no forecast", e["forecast"] is None)
        check("flat: not anomalous", e["anomaly"] < 0.3, str(e["anomaly"]))
        check("flat: low risk, healthy", e["risk"] == "low" and e["health"] >= 80, "%s %s" % (e["risk"], e["health"]))
        flat = ins.snapshot()
        check("flat site: every asset stable", all(a["trend"] == "stable" and a["forecast"] is None for a in flat["assets"]), str([(a["id"], a["trend"]) for a in flat["assets"]]))

        for rate in (1.5, 3.0, 0.8):
            ins = fresh(data_dir)
            run(ins, 300, lambda t, r=rate: 55.0 + r * t / 60.0)
            e = entry(ins)
            show("steady rise %.1f/min" % rate, e)
            true_now = 55.0 + rate * 299.5 / 60.0
            true_seconds = (75.0 - true_now) / (rate / 60.0)
            check("rise %.1f: rising" % rate, e["trend"] == "rising")
            check("rise %.1f: rate within 10 %%" % rate, abs(e["rate"] - rate) <= 0.1 * rate, "%.3f" % e["rate"])
            check("rise %.1f: forecast to the band top within 15 %%" % rate, e["forecast"] is not None and e["forecast"]["which"] == "max" and e["forecast"]["limit"] == 75
                  and abs(e["forecast"]["seconds"] - true_seconds) <= 0.15 * true_seconds, "%s vs %.0f s" % (e["forecast"], true_seconds))
            if true_seconds < 900:
                check("rise %.1f: confident forecast" % rate, e["forecast"]["conf"] >= 0.6, str(e["forecast"]))

        ins = fresh(data_dir)
        run(ins, 300, lambda t: 60.0 - 2.0 * t / 60.0)
        e = entry(ins)
        show("steady fall 2/min", e)
        check("fall: forecast to the band bottom", e["forecast"] is not None and e["forecast"]["which"] == "min" and e["forecast"]["limit"] == 30, str(e["forecast"]))
        true_seconds = (60.0 - 2.0 * 299.5 / 60.0 - 30.0) / (2.0 / 60.0)
        check("fall: forecast within 15 %", abs(e["forecast"]["seconds"] - true_seconds) <= 0.15 * true_seconds, "%s vs %.0f" % (e["forecast"], true_seconds))

        ins = fresh(data_dir)
        run(ins, 60, lambda t: 55.0 + 1.5 * t / 60.0)
        e = entry(ins)
        show("rise, only 60 s of data", e)
        check("a trend needs a minute of readings before it is forecast", e["forecast"] is None or e["forecast"]["conf"] < 0.6, str(e["forecast"]))

        ins = fresh(data_dir)
        run(ins, 300, lambda t: 50.0 + (8.0 if t >= 290 else 0.0))
        e = entry(ins)
        show("step +8 at 290 s", e)
        check("step: anomaly high", e["anomaly"] >= 0.7, str(e["anomaly"]))
        check("step: shows the jump, makes no forecast", e["trend"] == "rising" and e["forecast"] is None and e["basis"]["step"], str(e))
        check("step: not low risk", e["risk"] != "low", e["risk"])
        run(ins, 200, lambda t: 58.0, start=300)
        e = entry(ins)
        show("… 200 s after the step", e)
        check("after a step the new level settles: stable, anomaly fades", e["trend"] == "stable" and e["anomaly"] < 0.3 and e["forecast"] is None, str(e))

        ins = fresh(data_dir)
        run(ins, 300, lambda t: 70.0 + 0.5 * math.sin(t / 30.0) + (6 if t > 296 else 0))
        e = entry(ins)
        check("a jump out of band raises risk", e["risk"] in ("high", "critical") and e["value"] > 75, "%s %s" % (e["risk"], e["value"]))

        ins = fresh(data_dir)
        run(ins, 300, lambda t: 50.0, noise=0.0)
        e = entry(ins, "RACK-P203")
        show("quantised small reading", e)
        check("one-decimal rounding is not a trend or an anomaly", e["trend"] == "stable" and e["anomaly"] < 0.2, str(e))

        print("\n2. Bands, alert limit, ranking, summary")
        ins = fresh(data_dir, bands=False)
        run(ins, 120, lambda t: 50.0)
        e = entry(ins)
        check("no band known: still a health score from the status", e["band"] is None and 0 <= e["health"] <= 100, str(e))
        ins.observe(dict(state(120.5, {a[0]: a[5] for a in ASSETS}), target="Transfer pump P-14", verdict="Within band 30–75 °C"))
        check("band learned from an inspection verdict", (entry(ins)["band"] or {}).get("max") == 75, str(entry(ins)["band"]))
        msg = state(121, {a[0]: a[5] for a in ASSETS})
        msg["assets"][2].update(min=40, max=60)
        ins.observe(msg)
        check("band from the robot's asset list wins", (entry(ins, "HX-E08")["band"] or {}).get("min") == 40)
        ins = fresh(data_dir, bands=False)
        alert = {"active": True, "state": "ACTIVE", "asset": "Transfer pump P-14", "limit": "75 °C"}
        run(ins, 60, lambda t: 96.0, alert=alert, statuses={"PUMP-P14": 2})
        e = entry(ins)
        check("an alert makes it critical, ranked first", e["risk"] == "critical" and ins.snapshot()["ranking"][0] == "PUMP-P14" and e["health"] <= 15, str(e))
        check("the alert's limit stands in for an unknown band", (e["band"] or {}).get("max") == 75)
        ins = fresh(data_dir)
        run(ins, 300, lambda t: 55.0 + 3.0 * t / 60.0, extra=lambda t: {"RACK-P203": 5.6})
        snap = ins.snapshot()
        print("    summary: " + snap["summary"])
        check("ranking: most at risk first", snap["ranking"][:2] == ["PUMP-P14", "RACK-P203"] or snap["ranking"][:2] == ["RACK-P203", "PUMP-P14"], str(snap["ranking"]))
        check("summary is one sentence naming the main risk", snap["summary"].count(". ") == 0 and snap["summary"].endswith(".") and "is the main risk" in snap["summary"], snap["summary"])
        check("history: one point a second, in ms", len(ins.history("PUMP-P14")) in (299, 300, 301) and ins.history("PUMP-P14")[1][0] - ins.history("PUMP-P14")[0][0] >= 1000)
        example = snap

        print("\n3. Previous missions and vision")
        missions = data_dir / "missions"
        missions.mkdir(exist_ok=True)
        record = {"schema": 1, "id": "SYNTHETIC-20261127-090000", "status": "complete", "site": {"id": "synthetic"}, "started": T0 - 7.2e6, "ended": T0 - 6.6e6,
                  "assets": [{"id": "PUMP-P14", "last": {"value": 52.0}, "min": 51.0, "max": 53.5, "band": {"min": 30, "max": 75}},
                             {"id": "VALVE-V107", "last": {"value": 4.2}, "min": 4.1, "max": 4.3, "band": {"min": 3.8, "max": 4.6}}]}
        (missions / (record["id"] + ".json")).write_text(json.dumps(record))
        (missions / "SYNTHETIC-20261127-100000.json").write_text(json.dumps(dict(record, id="SYNTHETIC-20261127-100000", status="in_progress", started=T0 - 1000)))
        ins = Insights(data_dir)
        ins.observe({"t": "site", "id": "synthetic"})
        ins._loading.join(5)
        ins.observe({"t": "mission", "site": "synthetic", "ts": T0})
        vision = [{"id": "PUMP-P14", "kind": "asset", "label": "Transfer pump P-14", "conf": 0.93, "box": [0.3, 0.2, 0.6, 0.7], "value": "61.0 °C"},
                  {"kind": "vapour", "label": "Vapour", "conf": 0.71, "box": [0.4, 0.1, 0.5, 0.3], "value": None}]
        check("vision: None before the robot reports any", ins.vision() is None)
        run(ins, 120, lambda t: 61.0, vision=vision)
        e = entry(ins)
        print("    since: %s   anomaly %.2f" % (e["since"], e["anomaly"]))
        check("since: compared with the previous completed mission", e["since"] and e["since"]["mission"] == "SYNTHETIC-20261127-090000" and abs(e["since"]["delta"] - 9.0) < 0.6, str(e["since"]))
        check("band known from the previous mission", (e["band"] or {}).get("max") == 75 and e["band"]["source"] == "previous mission", str(e["band"]))
        check("well outside its previous range: anomalous", e["anomaly"] >= 0.5, str(e["anomaly"]))
        check("an asset as it was last time is not anomalous", entry(ins, "VALVE-V107")["anomaly"] < 0.3, str(entry(ins, "VALVE-V107")))
        check("vision: latest detections kept", ins.vision() == vision)
        ins.observe(state(125.0, {a[0]: a[5] for a in ASSETS}))
        check("vision: stale detections are dropped", ins.vision() == [], str(ins.vision()))

        print("\n4. Costs (7 assets, 2 states a second)")
        ins = fresh(data_dir)
        costs = run(ins, 600, lambda t: 55.0 + 1.0 * t / 60.0)
        costs.sort()
        snaps = []
        for k in range(30):
            ins.observe(state(600 + k, {a[0]: a[5] for a in ASSETS}))
            began = time.perf_counter()
            ins.snapshot()
            snaps.append(time.perf_counter() - began)
        snaps.sort()
        print("    observe(): median %.1f µs, p99 %.1f µs, max %.0f µs" % (costs[len(costs) // 2] * 1e6, costs[int(len(costs) * .99)] * 1e6, costs[-1] * 1e6))
        print("    snapshot(): median %.2f ms, max %.2f ms (a repeated call on the same state is cached)" % (snaps[len(snaps) // 2] * 1e3, snaps[-1] * 1e3))
        check("observe() well under 1 ms", costs[int(len(costs) * .99)] < 0.001)
        check("snapshot() under 5 ms", snaps[-1] < 0.005, "%.2f ms" % (snaps[-1] * 1e3))

        print("\n5. The recorded mission (readings that do not evolve yet)")
        ins = Insights(data_dir / "replay")
        alert_seen = None
        for line in open(FIXTURE):
            msg = json.loads(line)
            ins.observe(msg)
            if msg.get("t") == "state" and msg["alert"].get("active") and msg["alert"]["state"] == "ACTIVE" and msg["elapsed"] < 60 and alert_seen is None:
                alert_seen = entry(ins)
            if msg.get("t") == "state" and 100 < msg["elapsed"] < 101:
                calm = ins.snapshot()
        show("pump at the alert", alert_seen)
        check("the alert jump is a step: critical, anomalous", alert_seen["risk"] == "critical" and alert_seen["anomaly"] >= 0.7, str(alert_seen))
        steady = [a for a in calm["assets"] if a["id"] not in ("PUMP-P14",)]
        check("the twin's wobble reads as stable, with no forecasts", all(a["trend"] == "stable" and a["forecast"] is None for a in steady), str([(a["id"], a["trend"], a["forecast"]) for a in steady]))
        print("    summary at the end: " + ins.snapshot()["summary"])

        print("\n6. Example `insights` snapshot (synthetic: pump rising 3 °C a minute, gallery out of band)")
        print(json.dumps(example, ensure_ascii=False, indent=1)[:4000])
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)
    print("\n%d checks, %d failed" % (checks, len(failures)))
    for failure in failures:
        print("  FAIL  " + failure)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
