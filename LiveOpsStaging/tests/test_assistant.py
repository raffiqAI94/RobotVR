#!/usr/bin/env python3
"""Offline test of the Live Ops voice assistant (gateway/assistant.py).

    python3 tests/test_assistant.py              everything (loads the speech models, about a minute)
    python3 tests/test_assistant.py --no-speech  language and guidance only (a second)
    python3 tests/test_assistant.py --llm        also try the optional LLM fallback (Ollama on this machine, CPU only;
                                                 --llm-model=NAME picks the model, default qwen3:4b)
    python3 tests/test_assistant.py --keep       keep the synthesised voice files (prints the folder)

It replays tests/fixtures/mission_adnoc.jsonl (one recorded mission) through observe(), asks questions at
different points of the mission, checks intents, commands and wording, checks the spoken guidance and its pacing,
and round-trips speech (text → voice file → text). Every answer is printed so it can be read.
"""
import asyncio
import copy
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gateway"))
import assistant as A  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "mission_adnoc.jsonl"
ARGS = set(sys.argv[1:])
failures, checks = [], 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    if not ok:
        failures.append("%s  %s" % (name, detail))
        print("    FAIL  %s  %s" % (name, detail))
    return ok


def section(title):
    print("\n" + "=" * 100 + "\n" + title + "\n" + "=" * 100)


def words(text):
    return len(text.replace("·", " ").split())


class Mission:
    """Feeds the recording to an assistant, with the assistant's clock tied to the recording's own time."""

    def __init__(self, assistant, rows):
        self.a, self.rows, self.at, self.now, self.t0 = assistant, rows, 0, 0.0, None
        self.spoken = []           # (time, Reply)
        assistant.clock = lambda: self.now

    def feed(self, row):
        if row.get("t") == "state":
            self.t0 = self.t0 or row["ts"]
            self.now = max(self.now, (row["ts"] - self.t0) / 1000.0)
        self.a.observe(row)

    async def poll(self):
        await asyncio.sleep(0)     # let audio tasks finish (they hit the cache in the second pass)
        await asyncio.sleep(0)
        line = self.a.guide()
        if line:
            self.spoken.append((self.now, line))
            print("    %6.1f s  guide (p%d, %4.1f s%s)  %s" % (self.now, line.priority, line.ms / 1000, "" if line.audio else ", no audio", line.text))
        return line

    async def until(self, condition, label):
        while self.at < len(self.rows):
            row = self.rows[self.at]
            self.at += 1
            self.feed(row)
            await self.poll()
            if row.get("t") == "state" and condition(row):
                print("\n--- %s (mission time %.0f s) ---" % (label, self.now))
                return row
        raise AssertionError("the recording never reached: " + label)

    async def rest(self, extra_seconds=20):
        while self.at < len(self.rows):
            self.feed(self.rows[self.at])
            self.at += 1
            await self.poll()
        for _ in range(int(extra_seconds * 2)):
            self.now += 0.5
            await self.poll()


async def ask(a, text, intent=None, commands=None, ui=None, has=(), lacks=(), keep=False, source="text"):
    """Ask, print, check. `keep` leaves the conversation state (pending confirmation, topic) changed."""
    saved = (a._pending, a._last_asset, a._busy_until, a._last_end, dict(a._muted), a.guide_on, a.last_reply, a._task, list(a._queue), a._last_turn)
    reply = await a.ask(text, source=source, speak=False)
    if not keep:
        a._pending, a._last_asset, a._busy_until, a._last_end, a._muted, a.guide_on, a.last_reply, a._task, a._queue, a._last_turn = saved
    extra = ("   → " + json.dumps(reply.commands)) if reply.commands else ""
    extra += ("   ui " + json.dumps(reply.ui)) if reply.ui else ""
    print("    Q: %-44s [%s]\n       %s%s" % (text, reply.intent, reply.text, extra))
    if intent is not None:
        check("intent of %r" % text, reply.intent == intent, "got %s, wanted %s" % (reply.intent, intent))
    if commands is not None:
        check("commands of %r" % text, reply.commands == commands, "got %s" % json.dumps(reply.commands))
    if ui is not None:
        check("ui of %r" % text, reply.ui == ui, "got %s" % json.dumps(reply.ui))
    for needle in ([has] if isinstance(has, str) else has):
        check("%r mentions %r" % (text, needle), needle.lower() in reply.text.lower(), reply.text)
    for needle in ([lacks] if isinstance(lacks, str) else lacks):
        check("%r avoids %r" % (text, needle), needle.lower() not in reply.text.lower(), reply.text)
    check("answer to %r is short" % text, len(re.findall(r"[.!?](?:\s|$)", reply.text)) <= 3 and words(reply.text) <= 60, reply.text)
    return reply


SELECT = lambda i: {"cmd": "select", "s": i}   # noqa: E731
GOTO, ACK, DISPATCH, SNAP = {"cmd": "goto"}, {"cmd": "ack"}, {"cmd": "dispatch"}, {"cmd": "snapshot"}
MANUAL, AUTO, ZERO = {"cmd": "mode", "s": "manual"}, {"cmd": "mode", "s": "auto"}, {"cmd": "drive", "a": 0, "b": 0}


# ------------------------------------------------------------------------------------------ 1. text

def test_text():
    section("1. Speech normaliser and input normaliser")
    cases = [
        ("Critical alert: Transfer pump P-14, bearing temperature 96 °C. Press A or say acknowledge.",
         "Critical alert: Transfer pump P fourteen, bearing temperature ninety six degrees Celsius. Press Eigh or say acknowledge."),
        ("Valve manifold V-107: 4.2 bar, within band (3.8–4.6 bar).", "Valve manifold V one oh seven: four point two bar, within band three point eight to four point six bar."),
        ("Rover charging dock at 25.2 V", "Rover charging dock at twenty five point two volts"),
        ("Heat exchanger E-08: 49.0 °C", "Heat exchanger E oh eight: forty nine degrees Celsius"),
        ("Storage vessel T-101 at 67.8 %", "Storage vessel T one oh one at sixty seven point eight percent"),
        ("Transfer gallery P-203 reads 5.6 mm/s", "Transfer gallery P two oh three reads five point six millimetres per second"),
        ("HC gas 5.4 % LEL, H2S 1.6 ppm", "Hydrocarbon gas five point four percent LEL, H two S one point six parts per million"),
        ("WO-001 opened · Incident vehicle A01", "Work order one opened, Incident vehicle Eigh oh one"),
        ("Checkpoint 4/6 · TATWEER ROVER R-01 at ADNOC", "Checkpoint four of six, Tatweer Rover R oh one at Adnoc"),
        ("Maintenance crew M-2 arrives in 14 s, 1 metre away", "Maintenance crew M two arrives in fourteen seconds, one metre away"),
        ("152 metres in 2 minutes 33 seconds, battery 92 %", "One hundred and fifty two metres in two minutes thirty three seconds, battery ninety two percent"),
    ]
    for written, said in cases:
        got = A.spoken(written)
        print("    %-58s → %s" % (written, got))
        check("spoken(%r)" % written, got == said, "got %r" % got)
    heard = [
        ("What is the reading on pump P-14?", "what is the reading on pump p14"), ("tell me about V one oh seven", "tell me about v 107"),
        ("go to pump fourteen", "go to pump 14"), ("Is the exchanger E oh eight okay?", "is the exchanger e 08 ok"), ("this one", "this one"),
        ("a knowledge the alert and despatch", "acknowledge the alert and dispatch"), ("Hey assistant, could you please show me the tank on termal", "show me the tank on thermal"),
        ("T one zero one", "t 101"), ("p two oh three", "p 203"), ("acknowlege", "acknowledge"), ("start the petrol", "start the patrol"), ("Checkpoint four", "checkpoint 4"),
        ("what's happening", "what is happening"), ("select the heat exchanger", "select the heat exchanger"),
    ]
    for raw, wanted in heard:
        got = A._normalise(raw)
        check("normalise(%r)" % raw, got == wanted, "got %r" % got)
    print("    %d input normalisations checked" % len(heard))


# --------------------------------------------------------------------------------- 2. the recording

async def test_mission(rows, data_dir, speech):
    section("2. Recorded mission: questions at each stage, and the guidance heard along the way" + ("" if speech else "  (speech off: durations estimated)"))
    a = A.Assistant(data_dir)
    a.speech = speech
    m = Mission(a, rows)

    await m.until(lambda s: s["phase"] == "TRANSIT" and s["cp"] == 1 and s["elapsed"] < 60, "autonomous patrol, heading to checkpoint 2")
    await ask(a, "status", "status", [], has=["Autonomous patrol", "checkpoint 2 of 6", "Valve manifold V-107", "battery"])
    await ask(a, "what's happening", "status", [])
    await ask(a, "anything need attention", "attention", [], has="out of band")
    await ask(a, "which assets are out of band", "attention", [], has=["Transfer gallery P-203", "Rover charging dock"])
    await ask(a, "battery", "battery", [], has="96 %")
    await ask(a, "where are we", "where", [], has=["digital twin", "ADNOC Refinery"])
    await ask(a, "how far to the next checkpoint", "distance", [], has=["Valve manifold V-107", "metres"])
    await ask(a, "what's next", "next", [], has="Valve manifold V-107")
    await ask(a, "how many checkpoints are left", "next", [], has="5 checkpoints remain")
    await ask(a, "what is the reading on the pump", "asset", [], has=["Transfer pump P-14", "bearing temperature", "°C"])
    await ask(a, "tell me about V-107", "asset", [], has=["Valve manifold V-107", "4.2 bar", "within band"])
    await ask(a, "is the exchanger ok", "asset", [], has=["Yes", "Heat exchanger E-08"])
    await ask(a, "what's the pressure", "asset", [], has="Valve manifold V-107")
    await ask(a, "what is the vibration", "asset", [], has=["Transfer gallery P-203", "out of band"])
    for phrase in ("P 14", "pump fourteen", "the transfer pump", "pump", "how is P-14 doing", "bearing temperature"):
        await ask(a, phrase, "asset", [], has="Transfer pump P-14")
    await ask(a, "tell me about v one oh seven", "asset", [], has="Valve manifold V-107")
    await ask(a, "what about the tank", "asset", [], has="Storage vessel T-101")
    await ask(a, "status of the valve and the tank", "asset+asset", [], has=["Valve manifold V-107", "Storage vessel T-101"])
    await ask(a, "show me the tank", "select", [SELECT("TANK-T101")], has="Selected. Level indication")
    await ask(a, "show me the tank on thermal", "select", [SELECT("TANK-T101")], ui=[{"ui": "view", "s": "thermal"}])
    await ask(a, "select the heat exchanger", "select", [SELECT("HX-E08")])
    await ask(a, "where is the gallery", "locate", [SELECT("RACK-P203")], has="metres")
    await ask(a, "go to the pump", "goto", [SELECT("PUMP-P14"), GOTO], has=["Leaving the patrol", "metres"], lacks="Transfer pump")
    await ask(a, "drive to checkpoint three", "goto", [SELECT("HX-E08"), GOTO])
    await ask(a, "go to the next checkpoint", "goto", [SELECT("VALVE-V107"), GOTO])
    await ask(a, "start the patrol", "auto", [], has="already running")
    await ask(a, "stop", "stop", [MANUAL, ZERO])
    await ask(a, "hold", "stop", [MANUAL, ZERO])
    await ask(a, "take manual control", "manual", [MANUAL], has="left stick")
    await ask(a, "return to dock", "dock", [{"cmd": "mission", "s": "dock"}], has="5 checkpoints not inspected")
    await ask(a, "go home", "dock", [{"cmd": "mission", "s": "dock"}])
    await ask(a, "restart the mission", "restart", [{"cmd": "mission", "s": "restart"}])
    await ask(a, "pause the mission", "pause", [{"cmd": "mission", "s": "pause"}])
    await ask(a, "inspect the valve", "inspect", [SELECT("VALVE-V107"), {"cmd": "inspect"}])
    await ask(a, "inspect the pump", "inspect", [SELECT("PUMP-P14"), GOTO], has="driving there")
    await ask(a, "inspect it", "inspect", [], has="Which asset")
    await ask(a, "take a photo", "photo", [SNAP])
    await ask(a, "capture evidence", "photo", [SNAP])
    await ask(a, "flag the pump", "flag", [SELECT("PUMP-P14"), {"cmd": "flag"}])
    await ask(a, "open a work order", "workorder", [], has="Which asset")
    await ask(a, "open a work order for P-203", "workorder", [SELECT("RACK-P203"), {"cmd": "wo", "s": "diagnose"}])
    await ask(a, "verify the repair", "verify", [], has="No repair is waiting")
    await ask(a, "acknowledge", "ack", [], has="no active alert")
    await ask(a, "dispatch the crew", "dispatch", [], has="no active alert")
    await ask(a, "what happened", "what_happened", [], has="No incident")
    await ask(a, "what should I do", "advise", [], has="Nothing is needed")
    await ask(a, "thermal", "view", [], ui=[{"ui": "view", "s": "thermal"}])
    await ask(a, "normal camera", "view", [], ui=[{"ui": "view", "s": "ptz"}])
    await ask(a, "drone view", "view", [], ui=[{"ui": "view", "s": "uav"}])
    await ask(a, "overview", "view", [], ui=[{"ui": "view", "s": "uav"}])
    await ask(a, "show the map", "map", [], ui=[{"ui": "map"}])
    await ask(a, "zoom in", "zoom", [{"cmd": "ptz", "a": 0, "b": 0, "c": 0.5}])
    await ask(a, "zoom out", "zoom", [{"cmd": "ptz", "a": 0, "b": 0, "c": -0.5}])
    await ask(a, "switch to civil defence", "site", [{"cmd": "site", "s": "civildefence"}], has="Civil Defence Station")
    await ask(a, "switch to police", "site", [{"cmd": "site", "s": "police"}])
    await ask(a, "switch to the refinery", "site", [], has="already on screen")
    await ask(a, "generate the report", "report", [], ui=[{"ui": "report"}], has=["So far", "1 of 6"])
    await ask(a, "help", "help", [], has="Try:")
    await ask(a, "what can you do", "help", [])
    await ask(a, "how do I drive", "controls", [], has="left stick")
    await ask(a, "how do I talk to you", "controls", [], has="left grip")
    await ask(a, "who are you", "identity", [], has="assistant")
    await ask(a, "what is this", "about", [], has=["digital twin", "inspection"], lacks=["world", "leading", "revolution", "best", "customers"])
    await ask(a, "what does this system do", "about", [])
    await ask(a, "is this a real refinery", "reality", [], has=["digital twin", "simulated"])
    await ask(a, "is this deployed at ADNOC", "commercial", [], lacks=["yes", "deployed at"])
    await ask(a, "tell me a joke", "unknown", [], has="You can say")
    await ask(a, "will it rain tomorrow", "unknown", [])
    await ask(a, "I like it", "unknown", [])
    await ask(a, "", "empty", [])

    await m.until(lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE" and s["elapsed"] < 60, "alert raised at the pump")
    await ask(a, "status", "status", [], has=["Critical alert", "Transfer pump P-14", "75 °C"])
    await ask(a, "what happened", "what_happened", [], has=["Bearing over-temperature", "75 °C limit"])
    await ask(a, "anything need attention", "attention", [], has=["Critical alert", "Transfer gallery P-203"])
    await ask(a, "is the pump ok", "asset", [], has=["No", "critical"])
    await ask(a, "what is the reading on this one", "asset", [], has=["Transfer pump P-14", "critical"])
    await ask(a, "tell me about it", "asset", [], has="Transfer pump P-14")
    await ask(a, "what is this one", "asset", [], has="Transfer pump P-14")
    await ask(a, "is it ok", "asset", [], has="Transfer pump P-14")
    await ask(a, "will it rain tomorrow", "unknown", [], has="acknowledge")
    await ask(a, "go to the tank", "goto", [], has="holding on the active alert")
    await ask(a, "inspect it", "inspect", [], has="alert first")
    await ask(a, "start the patrol", "auto", [], has="holding on the alert")
    await ask(a, "return to dock", "dock", [], has="still open")
    await ask(a, "stop", "stop", [], has="already holding")
    await ask(a, "take a photo", "photo", [SNAP], has=["photo E-002 saved", "incident"])
    await ask(a, "is the crew on the way", "crew", [], has="Not yet")
    await ask(a, "dispatch the crew", "dispatch", [DISPATCH], has="Maintenance crew M-2")
    await ask(a, "acknowledge and dispatch", "ack+dispatch", [ACK, DISPATCH], lacks="Say dispatch")
    await ask(a, "what should I do", "advise", [], has=["acknowledge", "Maintenance crew M-2"], keep=True)
    await ask(a, "yes", "ack", [ACK], has="acknowledged")
    await ask(a, "acknowledge", "ack", [ACK], has="Alert acknowledged")
    await ask(a, "a knowledge the alert", "ack", [ACK])

    await m.until(lambda s: s["alert"]["state"] == "ACKNOWLEDGED", "alert acknowledged")
    await ask(a, "acknowledge", "ack", [], has="already acknowledged")
    await ask(a, "what should I do", "advise", [], has="Dispatch Maintenance crew M-2")
    await ask(a, "send the maintenance crew", "dispatch", [DISPATCH])
    await ask(a, "status", "status", [], has="not been dispatched")

    await m.until(lambda s: s["alert"]["state"] == "DISPATCHED" and s["alert"]["eta"] <= 10, "crew dispatched")
    await ask(a, "dispatch", "dispatch", [], has="already on the way")
    await ask(a, "when will the crew arrive", None, [], has="seconds")
    await ask(a, "status", "status", [], has="Maintenance crew M-2")
    await ask(a, "what should I do", "advise", [])

    await m.until(lambda s: s["alert"]["state"] == "ON SCENE", "crew on scene")
    await ask(a, "status", "status", [], has="on scene")
    await ask(a, "what is the reading on the pump", "asset", [], has="°C")

    await m.until(lambda s: s["alert"]["state"] == "RESOLVED" and s["phase"] == "TRANSIT", "incident closed, patrol resumed")
    await ask(a, "what happened", "what_happened", [], has=["Acknowledged in 5 seconds", "54 °C"])
    await ask(a, "is the pump ok", "asset", [], has=["Yes", "within band"])
    await ask(a, "what did the robot find", "findings", [], has="Transfer pump P-14")
    await ask(a, "anything need attention", "attention", [], has="Transfer gallery P-203", lacks="Transfer pump")

    await m.until(lambda s: s["cps"][5]["s"] == 6, "checkpoint 6 read out of band")
    for _ in range(3):
        await m.until(lambda s: True, "…")      # let the guidance line about it be spoken
    await ask(a, "what should I do", "advise", [], has=["Transfer gallery P-203", "work order"])
    await ask(a, "open a work order", "workorder", [SELECT("RACK-P203"), {"cmd": "wo", "s": "diagnose"}], has="Transfer gallery P-203")
    await ask(a, "flag it", "flag", [SELECT("RACK-P203"), {"cmd": "flag"}])
    await ask(a, "yes", "workorder", [SELECT("RACK-P203"), {"cmd": "wo", "s": "diagnose"}])

    await m.until(lambda s: s["phase"] == "COMPLETE", "mission complete, robot docked")
    await m.rest(extra_seconds=0)
    await ask(a, "generate the report", "report", [], ui=[{"ui": "report"}], has=["Mission complete in 2 minutes 33 seconds", "2 findings", "152 metres", "on screen"])
    await ask(a, "summarise the mission", "report", [], ui=[{"ui": "report"}], has="acknowledged in 5 seconds")
    await ask(a, "status", "status", [], has="Mission complete")
    await ask(a, "what's next", "next", [], has="report")
    await ask(a, "start the patrol", "auto", [{"cmd": "mission", "s": "restart"}])
    await ask(a, "return to dock", "dock", [], has="already at the dock")
    await ask(a, "how long did the mission take", "elapsed", [], has="2 minutes 33 seconds")
    await m.rest(extra_seconds=25)       # the robot stays docked; the last guidance lines are spoken

    t = time.perf_counter()
    probe = A.Assistant(data_dir)
    probe.speech = False
    for row in rows:
        probe.observe(row)
        probe.guide()
    print("\n    observe() + guide() cost: %.0f microseconds a message (%d messages)" % ((time.perf_counter() - t) * 1e6 / len(rows), len(rows)))
    check("observing is cheap", (time.perf_counter() - t) / len(rows) < 0.002)
    print("\n--- guidance heard during the mission ---")
    kinds = [line.intent.split(":")[1] for _, line in m.spoken]
    print("    " + " → ".join(kinds))
    for kind in ("brief", "result", "alert", "acked", "dispatched", "onscene", "closed", "outofband", "complete"):
        check("guidance has a %s line" % kind, kind in kinds, str(kinds))
    check("briefing is two lines", kinds[:2] == ["brief", "brief"], str(kinds[:3]))
    end = -1e9
    for at, line in m.spoken:
        check("guidance never talks over itself", at >= end - 1e-6, "%.1f s: %s (previous line ends at %.1f s)" % (at, line.text, end))
        if line.priority == 1 and line.intent != "guide:brief" and not (line.intent == "guide:result"):
            check("routine lines are spaced", at - end >= a.ROUTINE_GAP - 1e-6, "%.1f s after the previous line: %s" % (at - end, line.text))
        check("guidance line is short", words(line.text) <= (20 if line.intent == "guide:predict" else 18), "%d words: %s" % (words(line.text), line.text))
        check("guidance line has a duration", 1200 <= line.ms <= 9000, "%d ms: %s" % (line.ms, line.text))
        if speech:
            check("guidance line has audio", bool(line.audio) and (Path(data_dir) / line.audio.lstrip("/")).exists(), line.text)
        end = at + line.ms / 1000.0
    alert_at = next(at for at, line in m.spoken if line.intent == "guide:alert")
    check("the alert is announced within 2.5 s of being raised", alert_at - 51.3 < 2.5, "%.1f s" % alert_at)
    return a, m


# ---------------------------------------------------------------------------- 3. synthetic situations

def state_at(rows, condition):
    return copy.deepcopy(next(r for r in rows if r.get("t") == "state" and condition(r)))


def fresh(rows, data_dir, state, site=None):
    a = A.Assistant(data_dir)
    a.speech = False
    now = [1000.0]
    a.clock = lambda: now[0]
    a.observe(site or next(r for r in rows if r.get("t") == "site"))
    a.observe(state)
    a._brief_due = False
    a._queue = []
    return a, now


async def test_manual_and_maintenance(rows, data_dir):
    section("3. Manual control, idle prompt, maintenance work order, robot offline (states derived from the recording)")
    base = state_at(rows, lambda s: s["phase"] == "TRANSIT" and s["cp"] == 1 and s["elapsed"] < 60)
    base.update(mode="MANUAL", spd=0.0, status="Manual control · drive to checkpoint 2 · Valve manifold V-107, or switch to autonomous")

    print("\n--- manual control, robot standing still ---")
    a, now = fresh(rows, data_dir, base)
    await ask(a, "status", "status", [], has=["Manual control", "checkpoint 2 of 6"])
    await ask(a, "take manual control", "manual", [], has="already have manual control")
    await ask(a, "start the patrol", "auto", [AUTO], has="Autonomous patrol engaged")
    await ask(a, "continue patrol", "auto", [AUTO])
    await ask(a, "stop", "stop", [MANUAL, ZERO], has="standing still")
    await ask(a, "what should I do", "advise", [], has=["checkpoint 2", "start the patrol"])
    await ask(a, "go to the valve", "goto", [SELECT("VALVE-V107"), GOTO], has="scan starts on arrival")
    said = []
    for step in range(1, 141):                      # 70 s of standing still, two states a second
        st = copy.deepcopy(base)
        st["ts"] = base["ts"] + step * 500
        now[0] += 0.5
        a.observe(st)
        line = a.guide()
        if line:
            said.append((step * 0.5, line))
            print("    %5.1f s idle  guide  %s" % (step * 0.5, line.text))
    check("idle prompt after about 20 s", len(said) >= 1 and 19 <= said[0][0] <= 23 and "checkpoint 2" in said[0][1].text, str([(t, l.text) for t, l in said]))
    check("idle prompt repeats once, later", len(said) == 2 and said[1][0] - said[0][0] >= 44, str([t for t, _ in said]))
    await ask(a, "yes", "goto", [SELECT("VALVE-V107"), GOTO])
    await ask(a, "go to it", "goto", [SELECT("VALVE-V107"), GOTO])

    print("\n--- manual arrival at a checkpoint ---")
    a, now = fresh(rows, data_dir, base)
    arrive = copy.deepcopy(base)
    arrive.update(phase="INSPECT", status="Checkpoint 2/6 · AI vision inspecting Valve manifold V-107", scan=0.1, reading="acquiring", verdict="AI vision · analysing 10%")
    arrive["cps"][1]["s"] = 2
    a.observe(arrive)
    line = a.guide()
    print("    guide  %s" % (line.text if line else None))
    check("arrival is confirmed under manual control", line is not None and "Checkpoint 2, Valve manifold V-107" in line.text and "Scanning" in line.text)
    done = copy.deepcopy(arrive)
    done.update(scan=1.0, reading="4.2 bar", verdict="Within band 3.8–4.6 bar", done=2)
    done["cps"][1] = {"s": 3, "v": "4.2 bar"}
    now[0] += 4.2
    a.observe(done)
    line = a.guide()
    check("the reading waits for the arrival line to finish", line is None)
    now[0] += 1.6
    line = a.guide()
    print("    guide  %s" % (line.text if line else None))
    check("the reading follows the arrival line, without repeating the checkpoint", line is not None and line.text == "Valve manifold V-107: 4.2 bar, within band.", str(line and line.text))

    print("\n--- robot sent to an asset: stop must release it ---")
    errand = copy.deepcopy(base)
    errand.update(spd=1.4, status="Driving to Storage vessel T-101 · touch the stick to take over")
    a, now = fresh(rows, data_dir, errand)
    await ask(a, "stop", "stop", [MANUAL, ZERO, {"cmd": "drive", "a": 0, "b": 0.25}])
    await ask(a, "status", "status", [], has="driving itself to Storage vessel T-101")

    print("\n--- voice agent: emergency stop, resume, product questions, offers that wait for an answer ---")
    a, now = fresh(rows, data_dir, errand)
    reply = await ask(a, "emergency stop", "estop", [{"cmd": "mission", "s": "pause"}, ZERO], ui=[{"ui": "stop"}], has="Robot stopped")
    stopped = copy.deepcopy(base)
    stopped.update(paused=True)
    a, now = fresh(rows, data_dir, stopped)
    await ask(a, "resume", "resume", [{"cmd": "mission", "s": "resume"}], has="Resuming")
    reply = await ask(a, "what should I do", "advise", [], has="Shall I resume", keep=True)
    check("an offer waits for the answer", reply is not None and reply.expect)
    await ask(a, "yes", "resume", [{"cmd": "mission", "s": "resume"}])
    await ask(a, "what does this do for a civil defence station", "sector", [], has="civil defence station")
    await ask(a, "how would the police use it", "sector", [], has="police district")
    await ask(a, "where does the AI run", "where_ai", [], has="site workstation")
    await ask(a, "can it connect to a real robot", "integration", [], has="physical inspection robot")
    await ask(a, "quiet", "hush", [], ui=[{"ui": "hush"}])

    print("\n--- maintenance work order on the out-of-band gallery ---")
    wo = state_at(rows, lambda s: s["cps"][5]["s"] == 6 and s["phase"] == "RETURN")
    wo.update(mode="MANUAL", phase="RETURN", spd=0.0, status="All checkpoints done · drive back to the dock, or switch to autonomous")
    for asset in wo["assets"]:
        asset["sel"] = asset["id"] == "RACK-P203"
    wo["card"].update(open=True, instrument=True, id="RACK-P203", label="Transfer gallery P-203", metric="Support vibration", unit="mm/s", value="5.6 mm/s", band="0–4.5 mm/s",
                      statusText="OUT OF BAND", status=1, order=0, orderId="", orderText="No work order", dist=30.0, eta=0)
    a, now = fresh(rows, data_dir, wo)

    def step(order, **card):
        st = copy.deepcopy(wo)
        st["ts"] += 1000 * order
        st["assets"][5]["o"] = order
        st["card"].update(order=order, orderId="WO-002" if order else "", **card)
        if order >= 3:
            st["assets"][5].update(value="2.3 mm/s", s=0)
            st["card"].update(value="2.3 mm/s", status=0, statusText="NORMAL")
        now[0] += 12
        a.observe(st)
        line = a.guide()
        print("    order step %d  guide  %s" % (order, line.text if line else None))
        return line

    await ask(a, "is it ok", "asset", [], has=["No", "outside its 0–4.5 mm/s band"])
    await ask(a, "what's the band", "asset", [], has="0–4.5 mm/s")
    await ask(a, "open a work order", "workorder", [{"cmd": "wo", "s": "diagnose"}], has="Work order opened on Transfer gallery P-203")
    a.observe({"t": "event", "ts": 0, "level": "ack", "text": "WO-002 opened · Transfer gallery P-203 · Compare the vibration trend with the marked support reference."})
    line = step(1)
    check("work order opening is announced", line is not None and "WO-002 opened on Transfer gallery P-203" in line.text)
    await ask(a, "open a work order", "workorder", [], has=["already open", "start the service"])
    await ask(a, "what should I do", "advise", [], has="start the service")
    await ask(a, "start the service", "service", [{"cmd": "wo", "s": "service"}], has="Service started")
    await ask(a, "verify the repair", "verify", [], has="nothing to verify")
    line = step(2, eta=9)
    check("service start is announced", line is not None and "Service started on Transfer gallery P-203" in line.text)
    await ask(a, "verify the repair", "verify", [], has="still in progress")
    await ask(a, "what is the status of the work order", "wo_status", [], has=["WO-002", "in service"])
    line = step(3)
    check("service completion asks for verification", line is not None and "Service complete" in line.text and "send the robot to verify" in line.text and line.expect)
    await ask(a, "what should I do", "advise", [], has=["Service is complete", "verify"])
    await ask(a, "verify the repair", "verify", [GOTO], has=["within 12 metres", "30 metres away"])
    near = copy.deepcopy(a.state)
    near["card"]["dist"] = 4.0
    near["ts"] += 500
    a.observe(near)
    await ask(a, "verify the repair", "verify", [{"cmd": "wo", "s": "validate"}], has="Verifying Transfer gallery P-203")
    line = step(4)
    check("verification closes the work order", line is not None and "verified at 2.3 mm/s" in line.text and "closed" in line.text)
    await ask(a, "verify the repair", "verify", [], has="already verified")
    await ask(a, "return to dock", "dock", [{"cmd": "mission", "s": "dock"}])

    print("\n--- headset joins mid-mission; guidance switched off; robot offline ---")
    a, now = fresh(rows, data_dir, base)
    a.observe({"t": "stats", "immersed": 1})
    first, _ = a.guide(), now.__setitem__(0, now[0] + 8)
    second = a.guide()
    print("    guide  %s\n    guide  %s" % (first.text if first else None, second.text if second else None))
    check("a headset joining gets the two-line briefing", first is not None and second is not None and "digital twin of ADNOC Refinery" in first.text and "left stick" in second.text, str((first and first.text, second and second.text)))
    await ask(a, "stop talking", "hush", [], ui=[{"ui": "hush"}], keep=True)
    await ask(a, "guidance off", "quiet", [], ui=[{"ui": "guide", "on": False}], keep=True)
    a.observe({"t": "stats", "immersed": 0})
    a.observe({"t": "stats", "immersed": 1})
    now[0] += 30
    check("no guidance while it is switched off", a.guide() is None)
    a.set_guide(True)
    a.observe({"t": "robot", "online": False})
    await ask(a, "status", "status", [], has="not connected")
    await ask(a, "go to the pump", "goto", [], has="not connected")
    await ask(a, "what is this", "about", [])
    await ask(a, "thermal", "view", [], ui=[{"ui": "view", "s": "thermal"}])


SITES = {
    "civildefence": ("Civil Defence Station", "Station Readiness & Fire Watch", "TATWEER ROVER R-02", [
        ("HYDRANT-H3", "Water point H-3", "6.2 bar", 0), ("RESCUE-UNIT-01", "Aerial rescue appliance R-01", "23.4 V", 1), ("HOSE-H4", "Hose service trolley", "98.0 %", 0),
        ("SCBA-R2", "Breathing apparatus rack", "83.0 %", 1), ("GEN-G02", "Standby generator G-02", "118 °C", 2), ("TOWER-T2", "Training tower", "24.4 V", 0),
        ("ROVER-R2", "Response inspection rover", "28.0 %", 1)],
        {"asset": "Standby generator G-02", "title": "Standby generator G-02 · smoke and over-temperature", "metric": "Enclosure temperature", "value": "118 °C", "limit": "70 °C",
         "detail": "Smoke at the generator enclosure. Thermal camera reads 118 °C on the housing against a 70 °C limit.", "crew": "Fire crew Alpha", "response": "Dispatch fire crew"}),
    "police": ("Police Traffic District", "Incident Perimeter Patrol", "TATWEER ROVER R-03", [
        ("VAN-C1", "Mobile incident office", "18.0 dB", 0), ("PATROL-UNIT-01", "Response vehicle P-12", "72.0 %", 0), ("MAST-S3", "Roadside lighting mast", "81.0 %", 0),
        ("CHARGE-E3", "Mobility charging point", "59.0 °C", 1), ("VEHICLE-A01", "Incident vehicle A01", "124 °C", 2), ("BARRIER-ZONE-02", "North cordon B-02", "26.0 %", 1),
        ("ROVER-P2", "District inspection rover", "11.4 V", 1)],
        {"asset": "Incident vehicle A01", "title": "Incident vehicle A01 · engine-bay heat and fuel leak", "metric": "Engine-bay temperature", "value": "124 °C", "limit": "60 °C",
         "detail": "Heat signature of 124 °C at the engine bay with fuel vapour near the vehicle. Fire risk inside the cordon.", "crew": "Patrol P-12 with recovery unit", "response": "Dispatch patrol and recovery"}),
}


def other_site(rows, sid):
    name, mission, robot, assets, incident = SITES[sid]
    site = copy.deepcopy(next(r for r in rows if r.get("t") == "site"))
    site.update(id=sid, name=name, mission=mission, robot=robot, response=incident["response"],
                checkpoints=[{"id": i, "label": l, "metric": "", "unit": "", "x": 3.0 * k, "z": 2.0 * k} for k, (i, l, v, s) in enumerate(assets[:6])])
    st = state_at(rows, lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE" and s["elapsed"] < 60)
    st.update(site=sid, cp=4, target=incident["asset"], x=12.0, z=8.0)
    st["assets"] = [{"id": i, "label": l, "value": v, "s": s, "o": 0, "az": 20.0 * k - 60, "el": 0.0, "d": 4.0 + 5 * abs(k - 4), "x": 3.0 * k, "z": 2.0 * k, "sel": s == 2, "flag": False}
                    for k, (i, l, v, s) in enumerate(assets)]
    st["cps"] = [{"s": 3 if k < 4 else 4 if k == 4 else 0, "v": v if k <= 4 else ""} for k, (i, l, v, s) in enumerate(assets)]
    st["alert"].update(incident, state="ACTIVE", active=True)
    st["card"].update(id=assets[4][0], label=assets[4][1], metric=incident["metric"], value=incident["value"], status=2, statusText="CRITICAL", dist=0.1)
    st["sensors"] = []
    return site, st


async def test_other_sites(rows, data_dir):
    section("4. The other two sites: asset names as people say them (states built from the site catalogues)")
    site, st = other_site(rows, "civildefence")
    a, now = fresh(rows, data_dir, st, site)
    for phrase, asset in (("tell me about the generator", "Standby generator G-02"), ("G 02", "Standby generator G-02"), ("generator g zero two", "Standby generator G-02"),
                          ("what is the reading on the hydrant", "Water point H-3"), ("is the fire truck ok", "Aerial rescue appliance R-01"),
                          ("the breathing apparatus", "Breathing apparatus rack"), ("how is the hose trolley", "Hose service trolley"),
                          ("what about the training tower", "Training tower"), ("this one", "Standby generator G-02")):
        await ask(a, phrase, "asset", [], has=asset)
    await ask(a, "show me the hydrant", "select", [SELECT("HYDRANT-H3")])
    await ask(a, "what happened", "what_happened", [], has=["Smoke and over-temperature", "Standby generator G-02", "70 °C limit"])
    await ask(a, "what should I do", "advise", [], has=["acknowledge", "Fire crew Alpha"])
    await ask(a, "dispatch the fire crew", "dispatch", [DISPATCH], has="Fire crew Alpha")
    await ask(a, "is this real", "reality", [], has="digital twin of Civil Defence Station")
    await ask(a, "switch to the refinery", "site", [{"cmd": "site", "s": "adnoc"}])
    await ask(a, "switch to civil defence", "site", [], has="already on screen")

    site, st = other_site(rows, "police")
    a, now = fresh(rows, data_dir, st, site)
    for phrase, asset in (("tell me about the vehicle", "Incident vehicle A01"), ("the incident vehicle", "Incident vehicle A01"), ("A 01", "Incident vehicle A01"),
                          ("the police car", "Response vehicle P-12"), ("P twelve", "Response vehicle P-12"), ("how is the van", "Mobile incident office"),
                          ("the barrier", "North cordon B-02"), ("what is the reading on the charging point", "Mobility charging point"), ("the lighting mast", "Roadside lighting mast")):
        await ask(a, phrase, "asset", [], has=asset)
    await ask(a, "send the patrol", "dispatch", [DISPATCH], has="Patrol P-12 with recovery unit")
    await ask(a, "status", "status", [], has=["Incident vehicle A01", "124 °C", "60 °C"])
    await ask(a, "acknowledge", "ack", [ACK])


# ------------------------------------------------------------------- 7. the voice agent, with a stand-in robot

class FakeRobot:
    """Just enough of the robot node to carry out the assistant's commands: it drives, scans, raises and closes the
    incident, runs work orders and patrols, so multi-step tasks and conversations can be followed through offline."""
    SPEED = 1.5

    def __init__(self, state, site, serviced=None):
        self.st = copy.deepcopy(state)
        self.st["paused"] = False
        self.site = site
        self.stop = {cp["id"]: (cp["x"], cp["z"]) for cp in site.get("checkpoints") or []}
        self.dock = (site.get("dockX", 0.0), site.get("dockZ", 0.0))
        self.goal = None              # asset id, or "dock"
        self.scanning = None
        self.timers = []
        self.messages = []            # messages the robot sends besides its state
        self.serviced = serviced or {}
        self.alert_at, self.base_evidence, self.evidence_id, self.on_scene = 0.0, 0, None, 0.0
        self.sent = []

    def asset(self, aid):
        return next(a for a in self.st["assets"] if a["id"] == aid)

    def index(self, aid):
        return next(i for i, a in enumerate(self.st["assets"]) if a["id"] == aid)

    def point(self, aid):
        if aid == "dock":
            return self.dock
        return self.stop.get(aid) or (self.asset(aid)["x"], self.asset(aid)["z"])

    def selected(self):
        return next((a["id"] for a in self.st["assets"] if a.get("sel")), None)

    def live_alert(self):
        alert = self.st.get("alert") or {}
        return alert if alert.get("active") and alert.get("state") != "RESOLVED" else None

    def event(self, level, text):
        self.messages.append({"t": "event", "ts": self.st["ts"], "level": level, "text": text})

    def command(self, c):
        self.sent.append(c)
        cmd, st = c.get("cmd"), self.st
        if cmd == "select":
            for a in st["assets"]:
                a["sel"] = a["id"] == c.get("s")
            if c.get("s"):
                a = self.asset(c["s"])
                st["card"] = {"open": True, "instrument": True, "id": a["id"], "label": a["label"], "value": a["value"], "status": a["s"], "order": a["o"], "dist": 0.0,
                              "metric": "", "band": "", "check": "", "task": "", "trend": []}
            else:
                st["card"] = {"open": False}
        elif cmd == "goto" and self.selected() and not self.live_alert():
            st["mode"] = "MANUAL"
            self.goal = self.selected()
            st["status"] = "Driving to %s · touch the stick to take over" % self.asset(self.goal)["label"]
        elif cmd == "inspect" and self.selected() and not self.live_alert():
            if math.dist((st["x"], st["z"]), self.point(self.selected())) <= 14:
                self.scan(self.selected())
        elif cmd == "snapshot":
            self.evidence_id = "E-%03d" % (1 + max([int(m["id"][2:]) for m in self.messages if m.get("t") == "snapshot"] + [self.base_evidence]))
            self.messages.append({"t": "snapshot", "id": self.evidence_id, "ts": st["ts"], "caption": "Operator photo", "alert": None, "url": "/snapshots/x.jpg"})
        elif cmd == "mission" and c.get("s") in ("pause", "resume"):
            st["paused"] = c["s"] == "pause"
        elif cmd == "mode":
            st["mode"] = "AUTO" if c.get("s") == "auto" else "MANUAL"
            if st["mode"] == "MANUAL":
                self.goal = None
        elif cmd == "drive" and (c.get("a") or c.get("b")) and self.goal and st["mode"] == "MANUAL":
            self.goal = None
            st["status"] = "Manual control"
        elif cmd == "flag" and self.selected():
            self.asset(self.selected())["flag"] = not self.asset(self.selected())["flag"]
        elif cmd == "wo" and self.selected():
            a = self.asset(self.selected())
            if c.get("s") == "diagnose" and a["o"] in (0, 4):
                a["o"] = 1
                self.wo = getattr(self, "wo", 1) + 1
                self.event("ack", "WO-%03d opened · %s · Compare the trend." % (self.wo, a["label"]))
            elif c.get("s") == "service" and a["o"] in (0, 1, 4):
                a["o"] = 2
                self.timers.append((self.st["elapsed"] + 9.0, a["id"]))
            elif c.get("s") == "validate" and a["o"] == 3 and math.dist((st["x"], st["z"]), self.point(a["id"])) <= 12:
                a["o"], a["s"] = 4, 0
        elif cmd == "ack" and self.live_alert() and st["alert"]["state"] == "ACTIVE":
            st["alert"].update(state="ACKNOWLEDGED", responseSec=round(st["elapsed"] - self.alert_at, 1))
        elif cmd == "dispatch" and self.live_alert() and st["alert"]["state"] in ("ACTIVE", "ACKNOWLEDGED"):
            if st["alert"]["state"] == "ACTIVE":
                st["alert"].update(responseSec=round(st["elapsed"] - self.alert_at, 1))
            st["alert"].update(state="DISPATCHED", eta=14.0)
            self.event("dispatch", "%s dispatched · ETA 14 s" % st["alert"]["crew"])

    def scan(self, aid):
        st = self.st
        i = self.index(aid)
        st.update(phase="INSPECT", target=self.asset(aid)["label"], scan=0.0, reading="acquiring")
        st["cps"][i]["s"] = 2
        self.scanning = aid

    def step(self, dt=0.5):
        st = self.st
        st["ts"] += dt * 1000
        st["elapsed"] += dt
        st["spd"] = 0.0
        if not st["paused"]:
            if self.goal is None and st["mode"] == "AUTO" and st["phase"] in ("TRANSIT", "RETURN") and not self.live_alert():
                todo = [i for i in range(st["total"]) if st["cps"][i]["s"] < 3]
                self.goal = st["assets"][todo[0]]["id"] if todo else "dock"
                st["phase"] = "TRANSIT" if todo else "RETURN"
                st["cp"] = todo[0] if todo else st["cp"]
            if self.goal is not None:
                gx, gz = self.point(self.goal)
                gap = math.dist((st["x"], st["z"]), (gx, gz))
                move = min(gap, self.SPEED * dt)
                if gap > 1e-6:
                    st["x"] += (gx - st["x"]) / gap * move
                    st["z"] += (gz - st["z"]) / gap * move
                st["spd"] = move / dt
                if gap - move < 0.5:
                    goal, self.goal = self.goal, None
                    st["spd"] = 0.0
                    if goal == "dock":
                        st.update(phase="COMPLETE", status="Docked · mission complete")
                        cps = st["cps"][:st["total"]]
                        self.messages.append({"t": "report", "site": self.site["name"], "mission": self.site["mission"], "robot": self.site["robot"], "incident": st["alert"].get("title", ""),
                                              "ts": st["ts"], "duration": round(st["elapsed"]), "distance": round(st["dist"]), "responseSec": st["alert"].get("responseSec", 0),
                                              "resolveSec": 33.0, "battery": 91.0, "checkpoints": st["total"], "normal": sum(1 for c in cps if c["s"] == 3),
                                              "anomalies": sum(1 for c in cps if c["s"] >= 4), "evidence": 3})
                    else:
                        st["status"] = "Manual control · arrived" if st["mode"] == "MANUAL" else "Checkpoint"
                        i = self.index(goal)
                        if st["cps"][i]["s"] < 3 and st["phase"] in ("TRANSIT", "RETURN"):
                            self.scan(goal)
                st["dist"] += move
            if self.scanning:
                st["scan"] = min(1.0, st["scan"] + dt / 4.2)
                if st["scan"] >= 1.0:
                    aid, self.scanning = self.scanning, None
                    a, i = self.asset(aid), self.index(aid)
                    st["cps"][i] = {"s": 6 if a["s"] == 1 else 3, "v": a["value"]}
                    st.update(phase="TRANSIT", target="", reading=a["value"], scan=0.0)
                    st["done"] = sum(1 for c in st["cps"][:st["total"]] if c["s"] >= 3)
        for due, aid in list(self.timers):
            if st["elapsed"] >= due:
                self.timers.remove((due, aid))
                a = self.asset(aid)
                a.update(o=3, value=self.serviced.get(aid, a["value"]))
                self.event("dispatch", "service complete · %s · send the robot to verify" % a["label"])
        alert = self.live_alert()
        if alert and alert["state"] == "DISPATCHED":
            alert["eta"] = max(0.0, alert["eta"] - dt)
            if alert["eta"] <= 0:
                alert.update(state="ON SCENE", note="Pump isolated and standby pump P-15 online. Bearing cooling to normal.")
                self.on_scene = st["elapsed"]
                self.event("dispatch", "%s on scene" % alert["crew"])
        elif alert and alert["state"] == "ON SCENE" and st["elapsed"] - self.on_scene >= 9:
            pump = self.asset(next(a["id"] for a in st["assets"] if a["label"] == alert["asset"]))
            alert.update(state="RESOLVED", value="54 °C")
            pump.update(value="54.0 °C", s=0, o=4)
            st["cps"][self.index(pump["id"])] = {"s": 5, "v": "54 °C"}
            st.update(phase="TRANSIT", status="Incident closed · resuming patrol")
            self.event("ok", "Incident closed · %s verified at 54 °C · patrol resumes" % pump["label"])
        for a in st["assets"]:
            a["d"] = math.dist((st["x"], st["z"]), (a["x"], a["z"]))
        if (st.get("card") or {}).get("open"):
            card = st["card"]
            a = self.asset(card["id"])
            card.update(value=a["value"], status=a["s"], order=a["o"], dist=math.dist((st["x"], st["z"]), self.point(a["id"])))
        out, self.messages = self.messages, []
        return [copy.deepcopy(st)] + out


class Talk:
    """A conversation with the assistant over the stand-in robot: guidance lines and answers, with commands carried out."""

    def __init__(self, a, robot, now):
        self.a, self.robot, self.now = a, robot, now
        self.spoken = []
        self.transcript = []

    def log(self, who, text, extra=""):
        line = "%7.1f s  %-9s %s%s" % (self.now[0], who, text, extra)
        self.transcript.append(line)
        print("    " + line)

    def execute(self, reply):
        for command in reply.commands or []:
            self.robot.command(command)

    async def tick(self):
        """Half a second of the site: the robot moves, the assistant observes, and may say its next line."""
        self.now[0] += 0.5
        for message in self.robot.step(0.5):
            self.a.observe(message)
        line = self.a.guide()
        if line:
            self.spoken.append(line)
            self.execute(line)
            if line.text or line.commands:
                self.log("assistant", line.text or "(silent step)", ("   [waits for an answer]" if line.expect else "") + ("   → %s" % json.dumps(line.commands) if line.commands else ""))
        return line

    async def wait(self, condition, limit=180, label=""):
        for _ in range(int(limit * 2)):
            line = await self.tick()
            if condition(line):
                return line
        check("conversation reached: " + label, False, "timed out")
        return None

    async def say(self, text, source="voice", **expect):
        self.log("operator", '"%s"' % text, "   (hands-free)" if source == "handsfree" else "")
        reply = await ask(self.a, text, keep=True, source=source, **expect)
        self.execute(reply)
        if reply.text or reply.ui:
            self.log("assistant", reply.text or "(no speech)", ("   [waits for an answer]" if reply.expect else "") + ("   ui %s" % json.dumps(reply.ui) if reply.ui else "")
                     + ("   → %s" % json.dumps(reply.commands) if reply.commands else ""))
        else:
            self.log("assistant", "(nothing: not addressed to the assistant)")
        for _ in range(max(2, int(reply.ms / 500.0))):          # the answer is being spoken; the site carries on
            self.now[0] += 0.5
            for message in self.robot.step(0.5):
                self.a.observe(message)
        return reply


async def test_voice_agent(rows, data_dir):
    section("7. Voice agent: follow-ups, explanations, trends, offers, tasks, interruptions (recording + stand-in robot)")
    site = next(r for r in rows if r.get("t") == "site")

    print("\n--- answers from what was observed (recording replay) ---")
    a = A.Assistant(data_dir)
    a.speech = False
    m = Mission(a, rows)
    await m.until(lambda s: s["phase"] == "TRANSIT" and s["cp"] == 3 and s["elapsed"] < 60, "heading to the pump")
    await ask(a, "brief me", "briefing", [], has=["digital twin of ADNOC Refinery", "6 checkpoints", "7 assets", "heading to checkpoint 4"])
    await ask(a, "is the exchanger getting hotter?", "trend", [], has=["No, steady", "49"], keep=True)
    await ask(a, "is it stable?", "trend", [], has=["Yes, steady", "49"])
    await ask(a, "what is the worst reading?", "compare", [], has="The worst is Transfer pump P-14")
    await ask(a, "which is the hottest?", "compare", [], has="Transfer pump P-14")
    await ask(a, "compare the pump and the exchanger", "compare", [], has=["Transfer pump P-14 at", "Heat exchanger E-08 at"])
    reply = await ask(a, "how long until the mission is done?", "eta_mission", [], has=["of 6 done after", "to go", "the drive back to the dock"])
    await ask(a, "tell me about the pump", "asset", [], has="Transfer pump P-14", keep=True)
    await ask(a, "why?", "explain", [], has=["Because it reads", "review the bearing temperature trend"], keep=True)
    reply = await ask(a, "what does that mean?", "explain", [], has=["outside the normal range", "Shall I open one?"], keep=True)
    check("an explanation that offers an action waits for the answer", reply.expect)
    await ask(a, "what would you do?", "advise", [], has=["work order on Transfer pump P-14", "Shall I open one?"], keep=True)
    await ask(a, "and the dock?", "asset", [], has="Rover charging dock", keep=True)
    await ask(a, "what about its trend?", "trend", [], has=["Steady", "23.2 V"], keep=True)
    await ask(a, "go there", "goto", [SELECT("DOCK-D01"), GOTO], has="Leaving the patrol")
    await ask(a, "flag the gallery", "flag", [SELECT("RACK-P203"), {"cmd": "flag"}], has="Flagged for follow-up", lacks="Transfer gallery", keep=True)
    await ask(a, "do the same for the dock", "flag", [SELECT("DOCK-D01"), {"cmd": "flag"}], keep=True)
    await ask(a, "what did you just say?", "repeat", [], has="Flagged")
    await m.until(lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE" and s["elapsed"] < 60, "alert raised")
    await ask(a, "is the pump getting hotter?", "trend", [], has=["Yes: rising", "75 °C limit"])
    await ask(a, "why?", "explain", [], has=["Because its bearing temperature is 96", "75 °C limit"])
    await ask(a, "what is the worst reading?", "compare", [], has="21 °C above the limit")
    await ask(a, "how much longer?", "eta_mission", [], has="Once the incident is closed")
    await m.until(lambda s: s["alert"]["state"] == "ON SCENE" and s["elapsed"] > 79, "crew on scene, reading falling")
    await ask(a, "is the pump cooling down?", "trend", [], has=["Yes: falling"])
    await m.until(lambda s: s["phase"] == "COMPLETE", "mission complete")
    await m.rest(extra_seconds=0)
    await ask(a, "summarise the mission", "report", [], ui=[{"ui": "report"}], has=["Mission complete in 2 minutes 33 seconds", "152 metres", "2 findings",
                                                                                     "acknowledged in 5 seconds", "Transfer gallery P-203, out of band at 5.6 mm/s"])
    await ask(a, "brief me", "briefing", [], has="The mission is complete, with 2 findings")
    await ask(a, "what's the worst reading?", "compare", [], has="1.1 mm/s above the band")

    print("\n--- confirmations are short and vary; hands-free input that is not for the assistant is left alone ---")
    st = state_at(rows, lambda s: s["phase"] == "TRANSIT" and s["cp"] == 5 and s["elapsed"] > 120)
    a, now = fresh(rows, data_dir, st)
    texts = []
    for _ in range(3):
        texts.append((await ask(a, "open a work order on the gallery", "workorder")).text)
    check("confirmations vary", len(set(texts)) >= 2, str(texts))
    check("confirmations do not repeat the asset the operator named", all("Transfer gallery" not in t for t in texts), str(texts))
    for heard in ("the conference starts at ten in hall three", "thank you for watching", "uh"):
        reply = await ask(a, heard, source="handsfree")
        check("hands-free babble is ignored: %r" % heard, reply.intent in ("ignored", "thanks") and (reply.text == "" or reply.intent == "thanks"), "%s %r" % (reply.intent, reply.text))
    await ask(a, "what is the status", "status", [], source="handsfree", has="checkpoint 6 of 6")

    await ask(a, "what does out of band mean?", "explain", [], has="outside the normal range")
    await ask(a, "hold steady", "stop", [MANUAL, ZERO])
    await ask(a, "is the robot stable?", "robot", [])
    await ask(a, "inspect the gallery and the dock", "task_sweep", [SELECT("RACK-P203"), GOTO], has=["the gallery and the dock in turn", "Say stop to cancel"])
    await ask(a, "check everything", "attention", [])
    await ask(a, "walk me through the incident", "task_walk", [], has="Acknowledged in 5 seconds")      # closed: a summary instead of steps

    print("\n--- a hands-free conversation through the incident and the follow-up work ---")
    a = A.Assistant(data_dir)
    a.speech = False
    m = Mission(a, rows)
    alert_row = next(k for k, r in enumerate(rows) if r.get("t") == "state" and r["alert"]["active"] and r["alert"]["state"] == "ACTIVE" and r["elapsed"] < 60)
    for r in rows[:alert_row]:
        m.feed(r)
        a.guide()
    a._queue = []
    robot = FakeRobot(rows[alert_row], site, serviced={"RACK-P203": "2.3 mm/s", "DOCK-D01": "25.2 V"})
    robot.alert_at = rows[alert_row]["elapsed"]
    robot.base_evidence = 1
    now = [m.now]
    a.clock = lambda: now[0]
    talk = Talk(a, robot, now)
    line = await talk.wait(lambda l: l is not None and l.intent == "guide:alert", 10, "alert announced")
    check("the alert asks for the decision and waits", line is not None and line.expect and "Do you acknowledge?" in line.text)
    await talk.say("is it getting hotter?", "handsfree", intent="trend")
    await talk.say("yes, acknowledge", intent="ack", commands=[ACK], has="Shall I dispatch Maintenance crew M-2?")
    reply = await talk.say("yes", "handsfree", intent="dispatch", commands=[DISPATCH])
    check("dispatch is confirmed briefly", "on the way" in reply.text and words(reply.text) <= 15, reply.text)
    reply = await talk.say("take a photo", intent="photo", commands=[SNAP])
    await talk.tick()
    check("the photo id spoken is the one the robot files", "photo %s saved" % robot.evidence_id in reply.text, "%s vs %s" % (reply.text, robot.evidence_id))
    await talk.wait(lambda l: l is not None and l.intent == "guide:closed", 60, "incident closed")
    await talk.say("anything else need attention?", intent="attention", has=["Transfer gallery P-203", "Rover charging dock"])
    await talk.say("inspect everything that is out of band", intent="task_sweep", has=["Re-inspecting 2 assets", "Say stop to cancel"])
    summary = await talk.wait(lambda l: l is not None and l.intent == "guide:task" and "Sweep done" in l.text, 150, "sweep finished")
    task_lines = [l.text for l in talk.spoken if l.intent == "guide:task" and l.text]
    check("the sweep reports each asset once and offers the next action", summary is not None and summary.expect and "Shall I open a work order" in summary.text and len(task_lines) == 2, str(task_lines))
    check("guidance did not repeat what the sweep reported", not any(l.intent in ("guide:outofband", "guide:result", "guide:arrive") for l in talk.spoken), str([l.intent for l in talk.spoken]))
    reply = await talk.say("yes", "handsfree", intent="workorder", has="Shall I start the service?")
    check("each offer waits for the answer", reply.expect)
    await talk.say("yes", "handsfree", intent="service", has="ready to verify")
    line = await talk.wait(lambda l: l is not None and l.intent == "guide:wo3", 30, "service complete")
    check("service complete offers verification", line is not None and line.expect and "Shall I" in line.text)
    await talk.say("yes", "handsfree", intent="verify")
    line = await talk.wait(lambda l: l is not None and l.intent == "guide:wo4", 60, "work order closed")
    check("the verification result is spoken", line is not None and "verified at" in line.text and "closed" in line.text)
    await talk.say("and the gallery?", intent="asset", has="Transfer gallery P-203")
    await talk.say("what would you do?", intent="advise", has=["work order on Transfer gallery P-203", "Shall I open one?"])
    await talk.say("not now", "handsfree", intent="decline")
    await talk.say("how long until the mission is done?", intent="eta_mission")
    await talk.say("continue the patrol and tell me when you find something", intent="task_watch", commands=[AUTO], has="only speak up")
    await talk.wait(lambda l: l is not None and "Patrol complete" in l.text, 120, "watched patrol")
    check("the watched patrol stayed quiet until it had something to say", not any(l.intent in ("guide:result", "guide:return") for l in talk.spoken), str([l.intent for l in talk.spoken]))
    await talk.say("stop talking", intent="hush", ui=[{"ui": "hush"}])
    await talk.say("emergency stop", intent="estop", commands=[{"cmd": "mission", "s": "pause"}, ZERO], ui=[{"ui": "stop"}], has="Robot stopped")
    await talk.say("resume", intent="resume", commands=[{"cmd": "mission", "s": "resume"}])
    line = await talk.wait(lambda l: l is not None and l.intent == "guide:complete", 120, "mission complete")
    check("mission end offers the report and waits", line is not None and line.expect)
    await talk.say("yes", "handsfree", intent="report", ui=[{"ui": "report"}])
    await talk.say("the conference starts at ten in hall three", "handsfree", intent="ignored")
    global TRANSCRIPT
    TRANSCRIPT = talk.transcript

    print("\n--- walkthrough of the open incident, then cancelling tasks ---")
    a = A.Assistant(data_dir)
    a.speech = False
    m = Mission(a, rows)
    for r in rows[:alert_row + 1]:
        m.feed(r)
        a.guide()
    a._queue = []
    robot = FakeRobot(rows[alert_row], site)
    robot.alert_at, robot.base_evidence = rows[alert_row]["elapsed"], 1
    now = [m.now]
    a.clock = lambda: now[0]
    talk = Talk(a, robot, now)
    reply = await talk.say("take me through the incident", intent="task_walk", has=["Step 1", "96 °C against a 75 °C limit", "Shall I put it on thermal?"])
    check("walkthrough step waits for the answer", reply.expect)
    reply = await talk.say("yes", "handsfree", intent="view", ui=[{"ui": "view", "s": "thermal"}], has=["Step 2", "Do you acknowledge?"])
    reply = await talk.say("yes", "handsfree", intent="ack", commands=[ACK], has=["Alert acknowledged.", "Step 3", "Shall I send them?"], lacks="Shall I dispatch")
    await talk.tick()
    reply = await talk.say("yes", "handsfree", intent="dispatch", commands=[DISPATCH], has=["Step 4", "Shall I take a photo?"])
    reply = await talk.say("no", "handsfree", intent="decline", has=["Skipped", "Last step"])
    check("the walkthrough ends after its last step", a._task is None)
    check("guidance did not repeat the walkthrough", not any(l.intent in ("guide:acked", "guide:dispatched") for l in talk.spoken), str([l.intent for l in talk.spoken]))
    await talk.wait(lambda l: l is not None and l.intent == "guide:closed", 60, "incident closed after the walkthrough")

    print("\n    cancel a sweep with 'stop', and with 'emergency stop'")
    for stopper, intent in (("stop", "cancel_task"), ("emergency stop", "estop")):
        before = len(robot.sent)
        await talk.say("inspect all the out of band assets", intent="task_sweep")
        for _ in range(4):
            await talk.tick()
        reply = await talk.say(stopper, intent=intent)
        check("%r cancels the sweep" % stopper, a._task is None, str(a._task))
        check("%r halts the robot" % stopper, any(c.get("cmd") in ("drive", "mission") for c in reply.commands), json.dumps(reply.commands))
        for _ in range(20):
            await talk.tick()
        check("no sweep step after %r" % stopper, not any(l.intent == "guide:task" and l.commands for l in talk.spoken[-5:]), str([l.text for l in talk.spoken[-5:]]))
        robot.command({"cmd": "mission", "s": "resume"})
        del before

    print("\n--- turn-taking without audio models: silence and steady noise never start a turn ---")
    ep = a.endpointer(16000)
    import random
    random.seed(2)
    verdicts = []
    for k in range(50):
        chunk = b"".join(int(random.gauss(0, 300)).to_bytes(2, "little", signed=True) for _ in range(1920))
        verdict = ep.feed(chunk)
        if verdict:
            verdicts.append((round(ep.elapsed, 2), verdict))
    check("noise only: one timeout after about 5 s, no speech", verdicts and verdicts[0][1] == "timeout" and 4.9 <= verdicts[0][0] <= 5.6 and len(verdicts) == 1, str(verdicts))
    ep = a.endpointer(48000)
    verdict = None
    for _ in range(60):
        verdict = ep.feed(b"\x00\x00" * 5760) or verdict
    check("48 kHz silence also times out", verdict == "timeout", str(verdict))


TRANSCRIPT = []


# ------------------------------------------------------------------- 8. insights: risk, forecasts, vision, honesty

def evolving_states(rows, seconds, rate=1.6, start_value=60.0, vision=True, alert=False, pano="front"):
    """States built on a recorded one, with the pump's bearing temperature rising steadily (protocol section 8: readings
    evolve before the alert) and AI-vision detections in the inspection camera."""
    import random
    template = state_at(rows, lambda s: s["phase"] == "TRANSIT" and s["cp"] == 1 and s["elapsed"] < 60)
    template["alert"] = state_at(rows, lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE")["alert"] if alert else {"active": False}
    rng = random.Random(3)
    for k in range(int(seconds * 2)):
        t = k / 2.0
        st = copy.deepcopy(template)
        st["ts"] = template["ts"] + t * 1000
        st["elapsed"] = 10 + t
        st["pano"] = pano
        value = start_value + rate * t / 60.0 + (math.sin(t * .43 + 8) * .63 + math.sin(t * .17) * .37) * 0.54 + rng.gauss(0, 0.1)
        for a in st["assets"]:
            if a["id"] == "PUMP-P14":
                a.update(value="%.1f °C" % value, s=0 if value <= 75 else 1)
        if vision:
            st["vision"] = [{"id": "PUMP-P14", "kind": "asset", "label": "Transfer pump P-14", "conf": 0.93, "box": [0.31, 0.22, 0.62, 0.71], "value": "%.1f °C" % value},
                            {"kind": "hotspot", "label": "Hot spot", "conf": 0.78, "box": [0.45, 0.4, 0.52, 0.5], "value": "%.0f °C" % (value + 4)},
                            {"kind": "person", "label": "Person", "conf": 0.55, "box": [0.8, 0.3, 0.9, 0.8], "value": None}]
        yield t, st, value


async def test_insights(rows, data_dir):
    section("8. Insights: risk, forecasts, predictive warning, vision, changes since the last patrol, honesty, surround view")
    site = next(r for r in rows if r.get("t") == "site")
    folder = Path(tempfile.mkdtemp(prefix="insights-", dir=data_dir))
    (folder / "missions").mkdir()
    previous = {"schema": 1, "id": "ADNOC-20261127-090000", "status": "complete", "site": {"id": "adnoc"},
                "started": rows[1].get("ts", 1.7e12) - 7.2e6 if False else 1.0e12, "ended": 1.0e12 + 6e5,
                "assets": [{"id": "PUMP-P14", "last": {"value": 52.0}, "min": 51.2, "max": 53.0, "band": {"min": 30, "max": 75, "unit": "°C"}},
                           {"id": "VALVE-V107", "last": {"value": 4.2}, "min": 4.1, "max": 4.3, "band": {"min": 3.8, "max": 4.6, "unit": "bar"}},
                           {"id": "RACK-P203", "last": {"value": 5.6}, "min": 5.5, "max": 5.7, "band": {"min": 0, "max": 4.5, "unit": "mm/s"}}]}
    (folder / "missions" / "ADNOC-20261127-090000.json").write_text(json.dumps(previous))

    a = A.Assistant(folder)
    a.speech = False
    now = [0.0]
    a.clock = lambda: now[0]
    a.observe(site)
    a.insights._loading.join(5)
    a.observe({"t": "mission", "site": "adnoc", "ts": evolving_states.__defaults__ and 0})
    said = []
    first_warning = None
    for t, st, value in evolving_states(rows, 480):
        now[0] = t
        a.observe(st)
        line = a.guide()
        if line:
            said.append((t, line))
            if line.intent == "guide:predict" and first_warning is None:
                first_warning = (t, line, value)
                print("    %5.1f s  guide  %s   [waits for an answer: %s]" % (t, line.text, line.expect))
                await ask(a, "how sure are you?", "confidence", [], has="Confidence", keep=True)
                await ask(a, "which asset is most at risk?", "risk", [], has=["Transfer pump P-14 is most at risk", "rising", "a minute"], keep=True)
                await ask(a, "when will the pump hit its limit?", "predict", [], has=["Transfer pump P-14", "75 °C limit", "Confidence"])
                reply = await ask(a, "yes", "inspect", keep=True)
                check("yes to the warning sends the robot to inspect the pump", any(c.get("cmd") in ("goto", "inspect") for c in reply.commands) and SELECT("PUMP-P14") in reply.commands, json.dumps(reply.commands))
                a._task, a._queue = None, []
    warnings = [line for _, line in said if line.intent == "guide:predict"]
    check("one predictive warning, before the reading left its band", len(warnings) == 1 and first_warning is not None and first_warning[2] < 75, str([(t, l.text) for t, l in said]))
    if first_warning:
        t, line, value = first_warning
        true_left = (75.0 - 60.0) / 1.6 * 60.0
        print("    warned at %.0f s (value %.1f °C); the reading leaves its band at about %.0f s, %.0f s later" % (t, value, true_left, true_left - t))
        check("the warning comes under three minutes ahead", 0 < true_left - t <= 200, "%.0f s ahead" % (true_left - t))
        check("the warning offers to inspect and waits for the answer", line.expect and "Shall I inspect it?" in line.text and "out of band in about" in line.text, line.text)
        check("the warning cites the rate", "rising 1.6 °C a minute" in line.text or "rising 1.5 °C a minute" in line.text or "rising 1.7 °C a minute" in line.text, line.text)
        check("the warning line is short", words(line.text) <= 20, "%d words" % words(line.text))

    print("\n--- questions on the evolving site (pump rising 1.6 °C a minute, now %s) ---" % a._asset("PUMP-P14", a.state)["value"])
    await ask(a, "how healthy is the site?", "health", [], has="Site health")
    await ask(a, "how healthy is the pump?", "health", [], has=["Transfer pump P-14: health", "risk"])
    await ask(a, "predict", "predict", [])
    await ask(a, "is the pump getting hotter?", "trend", [], has=["Yes: rising", "a minute over the last"])
    await ask(a, "what has changed since the last patrol?", "changes", [], has=["Since the patrol at 09:00", "Transfer pump P-14 up"])
    await ask(a, "what do you see?", "vision", [], has=["Transfer pump P-14, 93 % sure, reading", "a hot spot", "a person"], keep=True)
    await ask(a, "how sure are you?", "confidence", [], has=["93 %", "simulated"])
    await ask(a, "what is in front of the camera?", "vision", [])
    await ask(a, "is this real AI?", "ai_real", [], has=["digital twin", "simulated"], lacks=["deployed", "customers"])
    await ask(a, "how does the AI work?", "ai_how", [], has=["robust trend", "site workstation"])
    await ask(a, "full 360 view", "pano", [{"cmd": "pano", "s": "full"}], has="Full 360 view.")
    await ask(a, "show me all around", "pano", [{"cmd": "pano", "s": "full"}])
    await ask(a, "front view", "pano", [], has="already shows the front")
    await ask(a, "normal camera", "view", [], ui=[{"ui": "view", "s": "ptz"}])

    print("\n--- the same site with the surround in full 360 ---")
    full = copy.deepcopy(a.state)
    full["pano"] = "full"
    full["ts"] += 500
    now[0] += 0.5
    a.observe(full)
    await ask(a, "normal view", "pano", [{"cmd": "pano", "s": "front"}], has="Front view.")
    await ask(a, "current view", "pano", [{"cmd": "pano", "s": "front"}])

    print("\n--- an explanation cites the trend ---")
    b = A.Assistant(folder)
    b.speech = False
    clock = [0.0]
    b.clock = lambda: clock[0]
    b.observe(site)
    b.insights._loading.join(5)
    for t, st, value in evolving_states(rows, 200, rate=1.2):
        clock[0] = t
        b.observe(st)
    await ask(b, "tell me about the pump", "asset", [], keep=True)
    reply = await ask(b, "why?", "explain", [], has=["inside its band", "rising", "at this rate it reaches its 75 °C limit in about"])
    reply = await ask(b, "is the valve getting worse?", "trend", [], has="steady")

    print("\n--- no warning with guidance off, or while an alert is open; none on a flat site ---")
    for label, kwargs, guide in (("guidance off", {}, False), ("alert open", {"alert": True}, True), ("flat", {"rate": 0.0}, True)):
        c = A.Assistant(folder)
        c.speech = False
        clock = [0.0]
        c.clock = lambda clock=clock: clock[0]
        c.observe(site)
        c.set_guide(guide)
        lines = []
        for t, st, value in evolving_states(rows, 480, vision=False, **kwargs):
            clock[0] = t
            c.observe(st)
            line = c.guide()
            if line:
                lines.append(line.intent)
        check("no predictive warning (%s)" % label, "guide:predict" not in lines, str(lines))
        if label == "flat":
            snap = c.insights.snapshot()
            check("flat site: no forecasts, nothing at risk", all(e["forecast"] is None for e in snap["assets"]) and snap["ranking"], snap["summary"])
            reply = await ask(c, "predict", "predict", [], has="nothing to forecast")
            reply = await ask(c, "what do you see?", "vision", [], has="not reporting")


# ------------------------------------------------------------------------------------------ 5. speech

def decode(path, rate=16000):
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(rate), "pipe:1"], capture_output=True, check=True)
    return done.stdout


def probe(path):
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,sample_rate,channels", "-of", "json", str(path)], capture_output=True, text=True, check=True)
    info = json.loads(done.stdout)
    return float(info["format"]["duration"]), info["streams"][0]


def similarity(said, heard):
    """Loose comparison: letters and digits only, so "M2" equals "M two" and "stand by" equals "standby"."""
    import difflib
    a = "".join(A._numbers_to_digits(A._normalise(A.spoken(said).replace("Eigh", "A")).split()))
    b = "".join(A._numbers_to_digits(A._normalise(heard).split()))
    return difflib.SequenceMatcher(None, a, b).ratio()


async def test_speech(data_dir, lines):
    section("5. Speech: engines, timings, round trip (text → voice file → text)")
    a = A.Assistant(data_dir)
    stall = [0.0]

    async def ticker():         # the gateway's loop must stay free while the models work
        last = time.perf_counter()
        while True:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            stall[0] = max(stall[0], now - last - 0.005)
            last = now

    watch = asyncio.ensure_future(ticker())
    fifteen = "Alert acknowledged and Maintenance crew M-2 dispatched. The robot holds position and tracks the source."
    other = "Service complete on Transfer gallery P-203. Bring the robot within 12 metres, then say verify."
    t = time.perf_counter()
    url, ms = await a.speak(fifteen)
    cold = time.perf_counter() - t
    t = time.perf_counter()
    url2, ms2 = await a.speak(other)
    warm = time.perf_counter() - t
    t = time.perf_counter()
    again = await a.speak(fifteen)
    cached = time.perf_counter() - t
    cold_stall, stall[0] = stall[0], 0.0
    print("    engine: %s, voice %s at speed %.2f" % (a.tts_engine, *a._voice_settings()))
    print("    TTS cold (model load + first line, %d words): %.2f s for %.1f s of audio" % (words(fifteen), cold, ms / 1000))
    print("    TTS warm (new %d-word line):                  %.2f s for %.1f s of audio" % (words(other), warm, ms2 / 1000))
    print("    TTS cached (same line again):                 %.4f s" % cached)
    check("speech engine loaded", a.tts_engine in ("kokoro", "piper"), str(a.tts_engine))
    check("cached line returns the same file at once", again == (url, ms) and cached < 0.05, "%.3f s" % cached)
    path = Path(data_dir) / url.lstrip("/")
    check("voice file lives under <data>/voice and is named by hash", path.parent == Path(data_dir) / "voice" and re.fullmatch(r"[0-9a-f]{20}\.(mp3|wav)", path.name) is not None, str(path))
    duration, stream = probe(path)
    print("    file: %s, %s %s Hz, %d channel, %.2f s (reported %d ms)" % (path.name, stream["codec_name"], stream["sample_rate"], stream["channels"], duration, ms))
    check("file plays (ffprobe) and its duration matches", abs(duration * 1000 - ms) < 150, "%.0f ms vs %d ms" % (duration * 1000, ms))
    rate = len(A.spoken(fifteen).split()) / (ms / 1000.0) * 60
    print("    speaking rate: %.0f words a minute" % rate)
    check("duration is plausible for the text", 110 <= rate <= 215, "%.0f words a minute" % rate)

    t = time.perf_counter()
    heard = await a.transcribe(decode(path), 16000)
    stt_cold = time.perf_counter() - t
    t = time.perf_counter()
    await a.transcribe(decode(path), 16000)
    stt_warm_long = time.perf_counter() - t
    print("    STT model: faster-whisper %s (int8, CPU)" % a.stt_model)
    stt_cold_stall = stall[0]
    print("    STT cold (model load + %.1f s clip): %.2f s" % (duration, stt_cold))
    print("    STT warm (%.1f s clip):              %.2f s" % (duration, stt_warm_long))
    print("    said : %s\n    heard: %s" % (A.spoken(fifteen), heard))
    check("round trip matches", similarity(fifteen, heard) >= 0.9, "%.2f" % similarity(fifteen, heard))

    print("\n--- every kind of line the assistant says, through the same round trip ---")
    worst = 1.0
    for text in lines:
        url, ms = await a.speak(text)
        clip = Path(data_dir) / url.lstrip("/")
        heard = await a.transcribe(decode(clip), 16000)
        score = similarity(text, heard)
        worst = min(worst, score)
        per_word = ms / max(1, len(A.spoken(text).split()))
        flag = "" if score >= 0.9 else "   <-- check"
        print("    %.2f  %4.1f s  %s\n                  heard: %s%s" % (score, ms / 1000, text, heard, flag))
        check("round trip of %r" % text[:50], score >= 0.85, "%.2f: %s" % (score, heard))
        check("pace of %r" % text[:50], 200 <= per_word <= 620, "%.0f ms a word" % per_word)
    print("    lowest round-trip score: %.2f" % worst)

    print("\n--- an operator's voice (other voices, 24 kHz in) → transcribe → ask ---")
    commands = []
    try:
        import numpy as np
        import onnxruntime as rt
        from kokoro_onnx import Kokoro
        folder = Path.home() / ".cache" / "kokoro-onnx"
        options = rt.SessionOptions()
        options.intra_op_num_threads = 8
        operator = Kokoro.from_session(rt.InferenceSession(str(folder / "kokoro-v1.0.onnx"), options, providers=["CPUExecutionProvider"]), str(folder / "voices-v1.0.bin"))
        commands = [("am_michael", "What is the reading on pump P-14?", "asset"), ("bm_george", "Tell me about valve manifold V-107.", "asset"),
                    ("bf_emma", "Acknowledge the alert and dispatch the crew.", "ack+dispatch"), ("am_fenrir", "Go to the heat exchanger.", "goto"),
                    ("bm_lewis", "Which assets are out of band?", "attention"), ("am_puck", "Show me the storage vessel on thermal.", "select"),
                    ("af_bella", "How far to the next checkpoint?", "distance"), ("bm_daniel", "Switch to civil defence.", "site"), ("am_eric", "Generate the report.", "report")]
    except Exception as error:
        print("    skipped: no second voice available (%s)" % error)
    if commands:
        rows = [json.loads(line) for line in open(FIXTURE)]
        a.speech = False
        m = Mission(a, rows)
        await m.until(lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE" and s["elapsed"] < 60, "alert raised (for the voice commands)")
        took = []
        for voice, sentence, intent in commands:
            samples, rate = operator.create(sentence, voice=voice, speed=1.0, lang="en-gb" if voice[0] == "b" else "en-us")
            pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
            t = time.perf_counter()
            heard = await a.transcribe(pcm, rate)
            took.append((time.perf_counter() - t, len(samples) / rate))
            reply = await ask(a, heard, intent)
            print("       spoken by %s (%.1f s clip, transcribed in %.2f s): %s" % (voice, took[-1][1], took[-1][0], sentence))
        mean = sum(t for t, _ in took) / len(took)
        clip = sum(d for _, d in took) / len(took)
        print("    STT warm, mean over %d commands of %.1f s: %.2f s (slowest %.2f s)" % (len(took), clip, mean, max(t for t, _ in took)))
        check("speech-to-text answers in about a second", mean < 1.3, "%.2f s" % mean)
        four = np.zeros(int(4.0 * 24000), np.float32)
        samples, rate = operator.create("What is the reading on the heat exchanger E-08?", voice="am_michael", speed=0.9, lang="en-us")
        four[:min(len(four), len(samples))] = samples[:len(four)]
        check("the 4 s test clip holds the whole sentence", len(samples) <= len(four), "%.1f s" % (len(samples) / rate))
        t = time.perf_counter()
        heard = await a.transcribe((four * 32767).astype("<i2").tobytes(), 24000)
        print("    STT warm, one 4.0 s clip (%.1f s of speech): %.2f s  → %s" % (len(samples) / rate, time.perf_counter() - t, heard))
    clip = decode(path)
    await asyncio.sleep(0.05)
    stall[0] = 0.0
    await asyncio.gather(a.speak("The robot is under manual control and waits for your stick. Say start the patrol to let it drive itself."),
                         a.transcribe(clip, 16000), a.speak("Nothing is needed: the robot is heading to checkpoint 5, Storage vessel T-101."))
    print("    event loop while the models work: longest stall %.0f ms with models loaded (while loading: voice %.0f ms, recogniser %.0f ms; load() at start-up avoids these)"
          % (stall[0] * 1000, cold_stall * 1000, stt_cold_stall * 1000))
    check("the event loop is not held up by speech work", stall[0] < 0.05, "%.0f ms" % (stall[0] * 1000))
    watch.cancel()
    if commands:
        await test_turn_taking(a, operator)
    await test_first_audio(data_dir)
    silence = await a.transcribe(b"\x00\x00" * 16000 * 2, 16000)
    check("silence transcribes to nothing", silence == "", repr(silence))
    import random
    random.seed(4)
    noise = b"".join(int(random.gauss(0, 600)).to_bytes(2, "little", signed=True) for _ in range(16000 * 2))
    hiss = await a.transcribe(noise, 16000)
    print("    2 s of noise → %r" % hiss)
    check("noise transcribes to nothing", hiss == "", repr(hiss))

    print("\n--- prewarm: all fixed lines in the background ---")
    t = time.perf_counter()
    count = await a.prewarm(stt=False)
    print("    %d fixed lines cached in %.1f s (%.2f s a line); a second prewarm takes %.3f s" % (count, time.perf_counter() - t, (time.perf_counter() - t) / max(1, count), await _timed(a.prewarm(stt=False))))
    check("prewarm cached every fixed line", count >= len(a.fixed_lines()), "%d of %d" % (count, len(a.fixed_lines())))
    a.speech = True
    reply = await a.ask("how do I drive")
    check("a prewarmed answer carries audio", bool(reply.audio) and reply.ms > 2000, str(reply.audio))
    print("    ask('how do I drive') → %s, %d ms" % (reply.audio, reply.ms))
    a.close()


async def test_turn_taking(a, operator):
    """Hands-free turns in hall noise: false starts when nobody answers, missed or late ends when someone does."""
    import numpy as np
    from scipy.signal import resample_poly

    print("\n--- hands-free turn-taking in exhibition noise (operator at -20 dBFS, crowd of three voices, 120 ms chunks) ---")

    def voice(text, name, speed=1.0):
        samples, _ = operator.create(text, voice=name, speed=speed, lang="en-gb" if name[0] == "b" else "en-us")
        return resample_poly(samples, 2, 3).astype(np.float32)

    hall_lines = [("af_sarah", "Welcome to the stand, we have many products on display for visitors today."), ("am_eric", "The keynote starts at ten in hall three and runs all afternoon."),
                  ("bf_alice", "Please leave your business card at the desk and someone will call you."), ("am_liam", "Have you seen the autonomous vehicles in the other hall?"),
                  ("af_nicole", "The coffee is over there, next to the registration counter."), ("bm_fable", "We signed the agreement yesterday and the pilot starts next year.")]
    tracks = [voice(text, name) for name, text in hall_lines]
    length = 16000 * 8
    crowd = np.zeros(length, np.float32)
    for k, track in enumerate(tracks):
        crowd += np.resize(np.roll(np.concatenate([track, np.zeros(8000, np.float32)]), k * 7919), length) / (np.sqrt(np.mean(track ** 2)) + 1e-9)
    crowd /= np.sqrt(np.mean(crowd ** 2))
    replies = [voice(text, name) for name, text in (("am_michael", "Yes."), ("bm_george", "Acknowledge the alert."), ("bf_emma", "No, not now."),
                                                     ("am_fenrir", "What is the reading on pump P-14?"), ("hf_alpha", "Open a work order."), ("bm_lewis", "Yes, go ahead."))]
    rng = np.random.default_rng(5)

    def level(x, db):
        active = x[np.abs(x) > 0.02 * np.abs(x).max()]
        return x * (10 ** (db / 20) / np.sqrt(np.mean(active ** 2)))

    def hall(n, snr):
        return np.resize(np.roll(crowd, -int(rng.integers(0, length))), n) * 10 ** ((-20 - snr) / 20) + rng.normal(0, 10 ** (-62 / 20), n).astype(np.float32)

    costs = []

    def run(x):
        ep = a.endpointer(16000)
        out = []
        for i in range(0, len(x), 1920):
            t = time.perf_counter()
            verdict = ep.feed((np.clip(x[i:i + 1920], -1, 1) * 32767).astype("<i2").tobytes())
            costs.append(time.perf_counter() - t)
            if verdict:
                out.append((verdict, ep.elapsed))
            if verdict in ("end", "timeout"):
                break
        return out, ep

    for snr in (20, 15, 10):
        for known in (False, True):
            def prepare():
                a.ambient = None
                if known:
                    run(hall(16000 * 6, snr))
            false = 0
            for _ in range(15):
                prepare()
                false += any(v == "speech" for v, _ in run(hall(int(16000 * 5.5), snr))[0])
            missed, late, tails = 0, 0, []
            for k, reply in enumerate(replies * 2):
                lead = 0.4 if k % 2 == 0 else 1.0
                speech = level(reply, -20)
                start = int(16000 * lead)
                x = hall(start + len(speech) + 16000 * 4, snr)
                x[start:start + len(speech)] += speech
                prepare()
                out, ep = run(x)
                last = lead + len(speech) / 16000
                began = next((t for v, t in out if v == "speech"), None)
                ended = next((t for v, t in out if v == "end"), None)
                if began is None or ended is None or ended < last - 0.25:
                    missed += 1
                elif ended > last + 1.5:
                    late += 1
                else:
                    tails.append(ended - last)
            print("    crowd %2d dB below the operator, %-10s  false starts %2d/15   replies missed %2d/12, ended late %d/12   end of turn %.2f s after the last word" % (
                snr, "hall known" if known else "first turn", false, missed, late, sum(tails) / len(tails) if tails else -1))
            if snr >= 15:
                check("no false starts at %d dB (%s)" % (snr, "hall known" if known else "first turn"), false == 0, "%d/15" % false)
            if snr == 20:
                check("replies heard at 20 dB (%s)" % ("hall known" if known else "first turn"), missed <= 1, "%d/12 missed" % missed)
    costs.sort()
    print("    feed() cost per 120 ms chunk: median %.2f ms, p99 %.2f ms, max %.2f ms over %d chunks" % (costs[len(costs) // 2] * 1e3, costs[int(len(costs) * 0.99)] * 1e3, costs[-1] * 1e3, len(costs)))
    check("feed() is cheap enough to call inline", costs[int(len(costs) * 0.99)] < 0.005, "%.2f ms" % (costs[int(len(costs) * 0.99)] * 1e3))
    a.ambient = None


async def test_first_audio(data_dir):
    """Time to the first sound of a three-sentence answer with nothing cached, sentence by sentence and as one file."""
    print("\n--- time to first audio: a three-sentence answer, cold cache (voice model already loaded) ---")
    text = ("The alert at Transfer pump P-14 is acknowledged: bearing temperature 96 °C against a 75 °C limit. "
            "Maintenance crew M-2 is on the way and arrives in 14 seconds. Shall I take an evidence photo while they travel?")
    results = {}
    for mode in ("parts", "whole"):
        b = A.Assistant(Path(tempfile.mkdtemp(prefix="liveops-ttfa-", dir=data_dir)))
        b.load(stt=False)
        await b.speak("Warm-up line for the voice.")       # as in the gateway, where prewarm() has already run
        t = time.perf_counter()
        if mode == "parts":
            first, count = None, 0
            async for url, ms, part in b.speak_parts(text):
                count += 1
                if first is None:
                    first = time.perf_counter() - t
                    print("    first part ready after %.2f s (%.1f s of audio): %s" % (first, ms / 1000, part))
            results[mode] = (first, time.perf_counter() - t, count)
        else:
            url, ms = await b.speak(text)
            results[mode] = (time.perf_counter() - t, time.perf_counter() - t, 1)
        b.close()
    print("    speak_parts: first audio %.2f s, all %d parts %.2f s;  speak (one file): %.2f s" % (results["parts"][0], results["parts"][2], results["parts"][1], results["whole"][0]))
    check("speak_parts yields the answer in parts", results["parts"][2] >= 3, str(results["parts"]))
    check("the first sentence plays sooner than the whole answer", results["parts"][0] < results["whole"][0], str(results))


async def _timed(awaitable):
    t = time.perf_counter()
    await awaitable
    return time.perf_counter() - t


async def test_llm(rows, data_dir):
    section("6. Optional LLM fallback (off unless llm_url is given; needs Ollama on this machine)")
    model = next((arg.split("=", 1)[1] for arg in ARGS if arg.startswith("--llm-model=")), "qwen3:4b")
    print("    model: %s, CPU only, hard limit 6 s; without an answer in time the deterministic fallback is used" % model)
    a = A.Assistant(data_dir, llm_url="http://127.0.0.1:11434/v1", llm_model=model)
    a.speech = False
    m = Mission(a, rows)
    await m.until(lambda s: s["alert"]["active"] and s["alert"]["state"] == "ACTIVE" and s["elapsed"] < 60, "alert raised")
    for question in ("Which asset is the furthest from the robot right now?", "What colour is the robot?", "Will it rain at the site tomorrow?"):
        t = time.perf_counter()
        reply = await a.ask(question, speak=False)
        took = time.perf_counter() - t
        print("    Q: %s\n       [%s, %.1f s] %s" % (question, reply.intent, took, reply.text))
        check("LLM fallback never takes longer than its timeout", took < 6.6, "%.1f s" % took)
        check("there is always an answer, from the model or the built-in fallback", bool(reply.text) and reply.intent in ("llm", "unknown"), reply.intent)
    if a._llm_warming is not None:
        try:
            await a._llm_warming
        except Exception:
            pass


# ------------------------------------------------------------------------------------------------ main

async def main():
    if not FIXTURE.exists():
        sys.exit("fixture missing: %s" % FIXTURE)
    rows = [json.loads(line) for line in open(FIXTURE)]
    data_dir = Path(tempfile.mkdtemp(prefix="liveops-assistant-test-"))
    started = time.perf_counter()
    try:
        test_text()
        a, m = await test_mission(rows, data_dir, speech=False)
        await test_manual_and_maintenance(rows, data_dir)
        await test_other_sites(rows, data_dir)
        await test_voice_agent(rows, data_dir)
        await test_insights(rows, data_dir)
        if "--no-speech" not in ARGS:
            lines = [line.text for _, line in m.spoken]
            lines += ["Checkpoint 1 of 6, Environmental mast: 12.1 V, within band.", "WO-002 opened on Transfer gallery P-203. Say start the service.",
                      "Rover charging dock: reads 25.2 V, within band (24–27 V).", "Around the robot: HC gas 0.4 % LEL, H2S 0.2 ppm and Ambient 34.5 °C. All below warning levels.",
                      "Critical alert: Incident vehicle A01, engine-bay temperature 124 °C. Press A or say acknowledge.",
                      "Critical alert: Standby generator G-02, enclosure temperature 118 °C. Press A or say acknowledge.",
                      "Next is checkpoint 2, Valve manifold V-107, 12 metres to your left. Drive there, or say go to it.",
                      A.FIXED["controls"], A.FIXED["about"], A.FIXED["identity"]]
            await test_speech(data_dir, list(dict.fromkeys(lines)))
            section("2b. The same mission again with the voice on: every guidance line carries audio and real durations")
            await test_mission_guidance_with_audio(rows, data_dir, [line.text for _, line in m.spoken])
        if "--llm" in ARGS or any(arg.startswith("--llm-model=") for arg in ARGS):
            await test_llm(rows, data_dir)
    finally:
        if "--keep" in ARGS:
            print("\nvoice files kept in %s" % (data_dir / "voice"))
        else:
            shutil.rmtree(data_dir, ignore_errors=True)
    section("RESULT")
    print("%d checks, %d failed, %.0f s" % (checks, len(failures), time.perf_counter() - started))
    for failure in failures:
        print("  FAIL  " + failure)
    sys.exit(1 if failures else 0)


async def test_mission_guidance_with_audio(rows, data_dir, expected):
    # The replay runs faster than real time, so lines are synthesised ahead: the first pass told us most of them,
    # and a line that only appears with the real durations is cached before the replay is run again.
    for attempt in range(4):
        a = A.Assistant(data_dir)
        for text in expected:
            await a.speak(text)
        print("  replay %d" % (attempt + 1))
        m = Mission(a, rows)
        await m.rest()
        missing = [line.text for _, line in m.spoken if not line.audio]
        if not missing:
            break
        expected = expected + missing
        a.close()
    end = -1e9
    for at, line in m.spoken:
        check("line has audio", bool(line.audio), line.text)
        check("no overlap with real durations", at >= end - 1e-6, "%.1f s: %s (previous ends %.1f s)" % (at, line.text, end))
        check("spoken line under 9 s", line.ms < 9000, "%d ms %s" % (line.ms, line.text))
        end = at + line.ms / 1000.0
    kinds = [line.intent.split(":")[1] for _, line in m.spoken]
    print("    " + " → ".join(kinds))
    for kind in ("brief", "result", "alert", "acked", "dispatched", "onscene", "closed", "outofband", "complete"):
        check("with audio: guidance has a %s line" % kind, kind in kinds, str(kinds))
    total = sum(line.ms for _, line in m.spoken) / 1000.0
    print("    %d lines, %.0f s of speech in a %.0f s mission (%.0f %% of the time)" % (len(m.spoken), total, 154, 100 * total / 154))
    a.close()


if __name__ == "__main__":
    asyncio.run(main())
