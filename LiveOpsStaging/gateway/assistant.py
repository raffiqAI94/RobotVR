#!/usr/bin/env python3
"""Tatweer Live Ops · AI voice assistant (operations copilot).

Self-contained module for the gateway. It keeps the current situation from the robot's messages,
answers questions and instructions given in words, produces spoken guidance from state changes,
and does speech-to-text and text-to-speech locally on the CPU.

    assistant = Assistant(DATA)
    assistant.load()                            # at start-up, before serving: loads the speech models (blocking, about 4 s)
    assistant.prewarm()                         # once the event loop runs: fixed lines are synthesised in the background
    assistant.observe(message_dict)             # every JSON message from the robot node
    reply = await assistant.ask("status")       # Reply(text, commands, ui, audio, ms, expect, ...)
    reply = await assistant.ask(heard, "handsfree")   # words from a microphone that opened by itself: babble gets text ""
    line = assistant.guide()                    # about twice a second; a Reply or None (may carry commands and ui)
    text = await assistant.transcribe(pcm, 16000)
    url, ms = await assistant.speak("Alert acknowledged.")
    async for url, ms, part in assistant.speak_parts(text): ...   # sentence by sentence, first sound sooner
    ep = assistant.endpointer(16000); ep.feed(chunk) -> "speech" | "end" | "timeout" | None; ep.utterance()

Reply.expect is true when the line asks the operator something it can carry out on "yes" (open the microphone).
UI actions: {"ui":"view","s":"thermal"|"ptz"|"uav"}, {"ui":"map"}, {"ui":"map","on":false}, {"ui":"report"},
{"ui":"guide","on":bool}, {"ui":"hush"} (stop playing speech now), {"ui":"stop"} (emergency stop shown).
Tasks the assistant runs over several steps (sweep of out-of-band assets, watched patrol, incident walkthrough,
drive-then-verify) speak through guide() as lines of kind "task", whose commands the gateway carries out.

Engines (all CPU): faster-whisper `small` int8 for speech-to-text, Kokoro-82M (kokoro-onnx) for
text-to-speech with piper as a fallback. Environment overrides: TATWEER_STT_MODEL, TATWEER_STT_THREADS,
TATWEER_TTS (kokoro|piper|off), TATWEER_VOICE, TATWEER_VOICE_SPEED, TATWEER_TTS_THREADS,
TATWEER_KOKORO_DIR, TATWEER_PIPER_VOICE.

The language engine is deterministic: it never states anything that is not in the live state.
An optional LLM (OpenAI-compatible endpoint) is used only for questions the engine cannot answer,
and only when `llm_url` is given.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import difflib
import hashlib
import json
import logging
import math
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
import wave
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    from insights import Insights, _fmt as _fmt_num, _minutes as _minutes_text
except ImportError:          # imported as part of a package
    from .insights import Insights, _fmt as _fmt_num, _minutes as _minutes_text

log = logging.getLogger("liveops.assistant")
logging.getLogger("faster_whisper").setLevel(logging.WARNING)      # it reports every clip at INFO
logging.getLogger("phonemizer").setLevel(logging.ERROR)            # it warns about word counts on every line

# --------------------------------------------------------------------------------------------- reply


@dataclass
class Reply:
    text: str = ""
    commands: list = field(default_factory=list)   # robot commands, executed in order by the gateway
    ui: list = field(default_factory=list)         # client-side actions
    audio: str | None = None                       # URL path under /voice/
    ms: int = 0                                    # duration of the spoken line
    intent: str = ""                               # what the engine understood (logging, tests)
    role: str = "assistant"                        # "assistant" for answers, "guide" for guidance
    priority: int = 0                              # guidance only: 1 routine, 2 important, 3 critical
    expect: bool = False                           # the line asks the operator something and waits for the answer

    def to_dict(self):
        return asdict(self)

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)


# ------------------------------------------------------------------------------- numbers and speech

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
         "sixteen seventeen eighteen nineteen").split()
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def _int_words(n: int) -> str:
    if n < 0:
        return "minus " + _int_words(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " and " + _int_words(n % 100))
    if n < 1000000:
        rest = n % 1000
        return _int_words(n // 1000) + " thousand" + ("" if rest == 0 else (" and " if rest < 100 else " ") + _int_words(rest))
    return " ".join(_ONES[int(d)] for d in str(n))


def _number_words(text: str) -> str:
    """'12.1' → 'twelve point one', '49.0' → 'forty nine'."""
    negative = text.startswith("-")
    whole, _, fraction = text.lstrip("+-").partition(".")
    fraction = fraction.rstrip("0")
    words = _int_words(int(whole or 0))
    if fraction:
        words += " point " + " ".join(_ONES[int(d)] for d in fraction)
    return ("minus " if negative else "") + words


def _code_words(digits: str) -> str:
    """Equipment numbers the way people say them: 14 → fourteen, 08 → oh eight, 107 → one oh seven."""
    if len(digits) == 1:
        return _ONES[int(digits)]
    if len(digits) == 2:
        return "oh " + _ONES[int(digits[1])] if digits[0] == "0" else _int_words(int(digits))
    if len(digits) == 3 and digits[0] != "0":
        if digits[1:] == "00":
            return _ONES[int(digits[0])] + " hundred"
        return _ONES[int(digits[0])] + " " + _code_words(digits[1:])
    return " ".join("oh" if d == "0" else _ONES[int(d)] for d in digits)


# unit as written → (singular, plural) as spoken. Longest first.
_UNITS = [
    ("% LEL", "percent LEL", "percent LEL"), ("% obs/m", "percent obscuration per metre", "percent obscuration per metre"),
    ("°C", "degree Celsius", "degrees Celsius"), ("° C", "degree Celsius", "degrees Celsius"), ("mm/s", "millimetre per second", "millimetres per second"),
    ("km/h", "kilometre per hour", "kilometres per hour"), ("m/s", "metre per second", "metres per second"),
    ("ppm", "part per million", "parts per million"), ("bar", "bar", "bar"), ("dB", "decibel", "decibels"), ("kPa", "kilopascal", "kilopascals"),
    ("min", "minute", "minutes"), ("%", "percent", "percent"), ("°", "degree", "degrees"), ("V", "volt", "volts"),
    ("m", "metre", "metres"), ("s", "second", "seconds"),
]
_UNIT_SPOKEN = {u: (one, many) for u, one, many in _UNITS}
_UNIT_RE = "|".join(re.escape(u) for u, _, _ in _UNITS)
_QUANTITY = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s?(" + _UNIT_RE + r")(?![\w/°])")
_RANGE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s?[–—-]\s?(\d+(?:\.\d+)?)(?=\s?(?:" + _UNIT_RE + r")(?![\w/]))")
_WORDS = [  # written → spoken, whole words, case-sensitive. Plain abbreviations (UAV, PTZ, LEL, AI) are spelled out by the voice itself.
    ("ADNOC", "Adnoc"), ("TATWEER", "Tatweer"), ("ROVER", "Rover"), ("H2S", "H two S"), ("HC gas", "hydrocarbon gas"), ("CO2", "C O two"),
    ("CO", "carbon monoxide"), ("ETA", "E T A"), ("OK", "okay"), ("ID", "I D"),
]
_LETTERS = {"A": "Eigh"}   # the voice reads a lone "A" as the article; this spelling gives the letter's name


def spoken(text: str) -> str:
    """The text as it should be read aloud: ids, numbers, units and symbols written out."""
    t = " " + str(text).replace(" ", " ") + " "
    t = t.replace(" · ", ", ").replace("·", ", ")
    t = re.sub(r"\bWO-0*(\d+)\b", lambda m: "work order " + _int_words(int(m.group(1))), t)
    t = re.sub(r"\b(\d+)\s?/\s?(\d+)\b", r"\1 of \2", t)
    for written, said in _WORDS:
        t = re.sub(r"(?<![\w-])" + re.escape(written) + r"(?![\w-])", said, t)
    t = _RANGE.sub(lambda m: m.group(1) + " to " + m.group(2), t)

    def quantity(m):
        one, many = _UNIT_SPOKEN[m.group(2)]
        return _number_words(m.group(1)) + " " + (one if m.group(1) in ("1", "1.0") else many)

    t = _QUANTITY.sub(quantity, t)
    # equipment codes: P-14, V-107, E-08, A01, M-2
    t = re.sub(r"(?<![\w-])([A-Z]{1,2})-(\d{1,3})(?![\w-])", lambda m: " ".join(_LETTERS.get(c, c) for c in m.group(1)) + " " + _code_words(m.group(2)), t)
    t = re.sub(r"(?<![\w-])([A-Z])(\d{2,3})(?![\w-])", lambda m: _LETTERS.get(m.group(1), m.group(1)) + " " + _code_words(m.group(2)), t)
    t = re.sub(r"\b([Pp]ress(?:ing)?|[Bb]utton) A\b", lambda m: m.group(1) + " Eigh", t)
    t = re.sub(r"\bA(?= button\b)", "Eigh", t)
    t = re.sub(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])", lambda m: _number_words(m.group(0)), t)
    t = t.replace("&", " and ").replace("%", " percent ").replace("°", " degrees ").replace("~", "about ").replace("+", " plus ")
    t = re.sub(r"\s?[–—]\s?", ", ", t)
    t = re.sub(r"[()\[\]\"“”]", " ", t).replace("’", "'")
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", t)
    return _upper_first(re.sub(r"\s+", " ", t).strip())


def _duration_text(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 60:
        return "%d second%s" % (seconds, "" if seconds == 1 else "s")
    minutes, rest = divmod(seconds, 60)
    text = "%d minute%s" % (minutes, "" if minutes == 1 else "s")
    return text if rest == 0 else text + " %d second%s" % (rest, "" if rest == 1 else "s")


def _metres(d: float) -> str:
    n = int(round(d))
    return "1 metre" if n == 1 else "%d metres" % n


def _plural(n: int, word: str) -> str:
    return "%s %s%s" % (n if n else "no", word, "" if n == 1 else "s")


def _join(items) -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text[:1].isupper() and not text[1:2].isupper() else text


def _upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def _estimate_ms(text: str) -> int:
    return int(300 + 330 * len(spoken(text).split()))


def _trim_pauses(samples, rate, np, longest=0.34, floor=0.008):
    """Shorten silences inside a spoken line to `longest` seconds: a control-room voice does not linger between sentences."""
    window = max(1, int(rate * 0.02))
    quiet = np.convolve(np.abs(samples), np.ones(window, np.float32) / window, "same") < floor
    edges = np.flatnonzero(np.diff(quiet.astype(np.int8)))
    starts = [0] + [int(e) + 1 for e in edges]
    ends = [int(e) + 1 for e in edges] + [len(samples)]
    keep, limit = [], int(rate * longest)
    for a, b in zip(starts, ends):
        if quiet[a] and b - a > limit and a > 0 and b < len(samples):
            half = limit // 2
            keep.append(samples[a:a + half])
            keep.append(samples[b - (limit - half):b])
        else:
            keep.append(samples[a:b])
    return np.concatenate(keep) if keep else samples


# --------------------------------------------------------------------------------- language: input

_NUMBER_WORDS = {w: i for i, w in enumerate(_ONES)}
_NUMBER_WORDS.update({w: i * 10 for i, w in enumerate(_TENS) if i >= 2})
_NUMBER_WORDS["oh"] = 0
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
_COUNT_NOUNS = {"checkpoint", "number", "unit", "stop", "point", "waypoint", "station", "asset", "pump", "valve", "tank", "generator", "exchanger"}

_PHRASE_FIXES = [  # frequent mishearings and spelling variants, applied on the lower-cased text
    (r"\ba knowledge\b|\backnowledged?\b|\backnowledging\b|\backnowlege\b|\backnowledgement\b", "acknowledge"),
    (r"\bthis patch\b|\bdespatch(ed)?\b|\bdispatched\b|\bdispatching\b|\bthe spatch\b", "dispatch"),
    (r"\bterm all\b|\bthermo\b|\bthermals\b", "thermal"), (r"\bpetrol\b|\bpatrols\b|\bpatrolling\b", "patrol"),
    (r"\bcheck ?points\b|\bcheck point\b", "checkpoint"), (r"\bworkorders?\b|\bwork orders\b", "work order"),
    (r"\bdefense\b", "defence"), (r"\bauto pilot\b", "autopilot"), (r"\bre start\b", "restart"), (r"\bsit rep\b", "sitrep"),
    (r"\binfra red\b", "infrared"), (r"\bokay\b", "ok"), (r"\bp t z\b", "ptz"), (r"\bu a v\b", "uav"), (r"\bfollow up\b", "followup"),
    (r"\bad ?no[ck]k?\b|\badd knock\b|\badnock\b", "adnoc"), (r"\bcentre\b|\bcentered\b|\bcentred\b", "center"),
    (r"\bsummarise\b|\bsummarized?\b|\bsummarised\b", "summarize"), (r"\bcolour\b", "color"), (r"\bmeters\b|\bmeter\b", "metres"),
    (r"\bphotos\b|\bphotograph\b|\bpictures\b|\bpics?\b", "photo"), (r"\bsnap shot\b", "snapshot"), (r"\bover view\b", "overview"),
    (r"\bon ?scene\b", "onscene"), (r"\bbirds? eye\b", "birdseye"), (r"\bs c b a\b", "scba"), (r"\bh 2 s\b|\bh two s\b", "h2s"),
]
# words the spelling repair may restore (length ≥ 6): the vocabulary that carries meaning for the engine
_KEYWORDS = ("acknowledge dispatch thermal patrol inspect inspection battery checkpoint status manual autonomous restart report "
             "summarize verify service generate capture evidence overview refinery police defence generator exchanger manifold "
             "vessel gallery hydrant apparatus vehicle barrier cordon attention reading temperature pressure voltage vibration "
             "maintenance mission continue resume control snapshot situation happening distance position location infrared "
             "diagnose validate guidance headset trigger appliance trolley charging environmental transfer "
             "storage").split()
_PROTECTED = set("""service serviced services station stations reading heading control controls patron central portal
    should before between through around another please little number points pointer because already almost always
    really actually something anything everything nothing during minute minutes second seconds answer question
    people person system systems camera cameras normal manually automatic pictures picture inside outside current
    selecting selection connect connected section action actions active static status states stated starting started
    restarted reported reports reporter inspected inspector inspections missions position positions conditions condition
    generate generated general generally capture captured verified despite display distant instance resumed continued
    contains pressing pressed present presents maintain remaining remains remain vehicles barriers hydrants reader readings
    """.split())

_FILLER_HEAD = re.compile(r"^(?:(?:please|kindly|now|ok|so|and|then|also|just|well|um|uh|hey|hi|hello)\s+)*"
                          r"(?:(?:can|could|would|will) you (?:please )?|i (?:want|need|would like) (?:you )?to |i wanna |let us |lets )?")
_FILLER_TAIL = re.compile(r"(?:\s+(?:please|now|for me|thanks|thank you|right now|if you can))+$")
_WAKE = re.compile(r"^\s*(?:hey|ok|okay|hi|hello)?[\s,]*(?:assistant|tatweer|copilot|co-pilot|computer)\s*[,:.!]?\s+", re.I)


def _digits_from_run(run):
    parts, k = [], 0
    while k < len(run):
        word = run[k]
        if word == "hundred":
            base = int(parts.pop()) if parts and int(parts[-1]) < 10 else 1
            value, k = base * 100, k + 1
            if k < len(run) and run[k] != "hundred" and run[k] != "oh":
                value += _NUMBER_WORDS[run[k]]
                k += 1
                if value % 100 >= 20 and value % 10 == 0 and k < len(run) and run[k] not in ("hundred", "oh") and 0 < _NUMBER_WORDS[run[k]] < 10:
                    value += _NUMBER_WORDS[run[k]]
                    k += 1
            parts.append(str(value))
            continue
        value = _NUMBER_WORDS[word]
        if value >= 20 and k + 1 < len(run) and run[k + 1] not in ("hundred", "oh") and 0 < _NUMBER_WORDS[run[k + 1]] < 10:
            parts.append(str(value + _NUMBER_WORDS[run[k + 1]]))
            k += 2
            continue
        parts.append(str(value))
        k += 1
    return "".join(parts)


def _numbers_to_digits(tokens):
    """'p fourteen' → 'p 14', 'v one oh seven' → 'v 107', 'checkpoint four' → 'checkpoint 4'. 'this one' stays."""
    out, i = [], 0
    while i < len(tokens):
        word = tokens[i]
        if word in _NUMBER_WORDS or (word == "o" and i + 1 < len(tokens) and tokens[i + 1] in _NUMBER_WORDS and out and len(out[-1]) == 1):
            run, j = [], i
            while j < len(tokens):
                w = tokens[j]
                if w in _NUMBER_WORDS or (w == "hundred" and run) or (w == "o" and run):
                    run.append("oh" if w == "o" else w)
                elif w == "and" and run and run[-1] == "hundred" and j + 1 < len(tokens) and tokens[j + 1] in _NUMBER_WORDS:
                    pass
                else:
                    break
                j += 1
            previous = out[-1] if out else ""
            lone = len(run) == 1 and run[0] in ("one", "oh")
            if lone and not (run[0] == "one" and (len(previous) == 1 or previous in _COUNT_NOUNS)):
                out.append(word)
                i += 1
                continue
            out.append(_digits_from_run(run))
            i = j
            continue
        out.append(word)
        i += 1
    return out


def _normalise(text: str, extra_vocabulary=()) -> str:
    t = _WAKE.sub("", str(text)).lower().replace("’", "'").replace("‘", "'")
    t = re.sub(r"\b(what|where|who|how|that|there|it|here|when|everything|anything)'s\b", r"\1 is", t)
    t = re.sub(r"\b(what|where|who|how)s\b", r"\1 is", t)
    for short, full in (("i'm", "i am"), ("i'll", "i will"), ("i'd", "i would"), ("let's", "let us"), ("can't", "cannot"), ("won't", "will not"),
                        ("we're", "we are"), ("you're", "you are"), ("they're", "they are"), ("what're", "what are")):
        t = t.replace(short, full)
    t = t.replace("n't", " not").replace("'ve", " have").replace("'re", " are").replace("'ll", " will")
    t = re.sub(r"'s\b", "", t).replace("'", "")
    t = t.replace("°c", " degrees ").replace("%", " percent ")
    t = re.sub(r"(?<=[a-z])-(?=\d)", "", t)          # p-14 → p14
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for pattern, fixed in _PHRASE_FIXES:
        t = re.sub(pattern, fixed, t)
    tokens = _numbers_to_digits(t.split())
    vocabulary = set(_KEYWORDS) | set(extra_vocabulary)
    targets = [w for w in vocabulary if len(w) >= 6]
    for k, token in enumerate(tokens):
        if len(token) < 6 or token in vocabulary or token in _PROTECTED or token.isdigit():
            continue
        if token.endswith("s") and token[:-1] in vocabulary:
            tokens[k] = token[:-1]
            continue
        near = difflib.get_close_matches(token, targets, n=1, cutoff=0.85)
        if near and near[0][0] == token[0]:
            tokens[k] = near[0]
    t = " ".join(tokens)
    t = _FILLER_HEAD.sub("", t)
    t = _FILLER_TAIL.sub("", t)
    return t.strip()


# id prefix → other names people use for that kind of equipment
_SYNONYMS = {
    "hx": ["heat exchanger", "exchanger"], "tank": ["tank", "storage tank"], "rack": ["pipe rack", "rack", "pipe gallery", "pipe bridge"],
    "met": ["met mast", "weather mast", "weather station", "met station"], "dock": ["charging dock", "dock", "charging station", "docking station"],
    "pump": ["pump"], "valve": ["valve", "valves"], "gen": ["generator", "genset", "standby generator"],
    "scba": ["scba", "breathing apparatus", "air packs", "breathing sets"], "hydrant": ["hydrant", "fire hydrant"],
    "rescue": ["rescue unit", "rescue truck", "fire truck", "fire engine", "ladder truck", "rescue appliance", "aerial ladder"],
    "hose": ["hose", "hose reel", "hose trolley"], "tower": ["tower"], "rover": ["rover"], "van": ["van", "command van", "incident office", "mobile office"],
    "patrol": ["patrol unit", "patrol car", "police car", "patrol vehicle", "response vehicle"], "mast": ["mast", "lighting mast", "light mast", "street light"],
    "charge": ["charging point", "ev charger", "charge point", "charger"], "vehicle": ["incident vehicle", "vehicle", "crashed car", "car", "wreck"],
    "barrier": ["barrier", "cordon", "barriers", "north cordon"],
}
_GENERIC_HEADS = {"point", "unit", "zone", "area", "system"}


class _Lexicon:
    """Names by which the assets of the current site can be referred to."""

    def __init__(self, assets):
        self.ids = [a["id"] for a in assets]
        self.labels = [a.get("label", a["id"]) for a in assets]
        self.patterns = []      # (compiled, asset index, weight, kind)
        self.words = set()
        self.short = {}         # asset index → the short everyday name ("pump")
        numbers = {}
        staged = []
        for i, asset in enumerate(assets):
            label, aid = asset.get("label", ""), asset["id"]
            codes = [(m.group(1).lower(), m.group(2), 1.0) for m in re.finditer(r"\b([A-Za-z]{1,2})-?(\d{1,3})\b", label)]
            for part in aid.split("-"):
                m = re.fullmatch(r"([A-Za-z]{1,2})(\d{1,3})", part)
                if m and not any(c[0] == m.group(1).lower() and int(c[1]) == int(m.group(2)) for c in codes):
                    codes.append((m.group(1).lower(), m.group(2), 0.95))
            for letters, digits, weight in codes:
                staged.append((r"\b%s ?0*%d\b" % (letters, int(digits)), i, weight, "code"))
                numbers.setdefault(int(digits), set()).add(i)
            names = [w for w in re.sub(r"\b[A-Za-z]{1,2}-?\d{1,3}\b", " ", label).lower().replace("-", " ").split() if w.isalpha()]
            for size in range(len(names), 1, -1):
                for start in range(0, len(names) - size + 1):
                    staged.append((r"\b%s\b" % " ".join(names[start:start + size]), i, 0.9 + 0.02 * size, "name"))
            if names and names[-1] not in _GENERIC_HEADS:
                staged.append((r"\b%ss?\b" % names[-1], i, 0.8, "head"))
                self.short[i] = names[-1]
            for part in aid.lower().split("-"):
                if not part.isalpha():
                    continue
                for k, alias in enumerate(_SYNONYMS.get(part, [])):
                    staged.append((r"\b%s\b" % alias, i, 0.84 + 0.03 * alias.count(" ") - 0.001 * k, "synonym"))
                if part in _SYNONYMS:
                    self.short.setdefault(i, _SYNONYMS[part][0])
                    if part == "tank" or part == "gen" or part == "hx":
                        self.short[i] = {"tank": "tank", "gen": "generator", "hx": "exchanger"}[part]
                elif len(part) >= 4 and part not in _GENERIC_HEADS:
                    staged.append((r"\b%s\b" % part, i, 0.8, "id"))
            self.words.update(names)
        for number, owners in numbers.items():
            if len(owners) == 1 and number >= 10:
                staged.append((r"(?<!checkpoint )(?<!stop )(?<!number )\b0*%d\b(?! (?:percent|metres|seconds|degrees|minutes|volts|bar)\b)" % number, next(iter(owners)), 0.6, "digits"))
        for pattern, i, weight, kind in staged:
            self.patterns.append((re.compile(pattern), i, weight, kind))
            self.words.update(w for w in re.findall(r"[a-z]{4,}", pattern))

    def find(self, q, prefer=()):
        """Best asset mentioned in q → (index, score, matched text) or None. `prefer` breaks ties (asset ids, best first)."""
        best = {}
        for pattern, i, weight, kind in self.patterns:
            m = pattern.search(q)
            if m and weight > best.get(i, (0, ""))[0]:
                best[i] = (weight, m.group(0))
        if not best:
            return None
        top = max(score for score, _ in best.values())
        tied = [i for i, (score, _) in best.items() if top - score < 0.015]
        if len(tied) > 1:
            for aid in prefer:
                if aid in self.ids and self.ids.index(aid) in tied:
                    tied = [self.ids.index(aid)]
                    break
        i = tied[0]
        return i, best[i][0], best[i][1]

    def find_all(self, q):
        found = {}
        for pattern, i, weight, kind in self.patterns:
            m = pattern.search(q)
            if m and weight >= 0.8 and weight > found.get(i, (0, 0))[0]:
                found[i] = (weight, m.start())
        return [i for i, _ in sorted(found.items(), key=lambda kv: kv[1][1])]


_SITE_NAMES = {
    "adnoc": r"adnoc|refinery|oil and gas|oil|process unit|energy site|the plant",
    "civildefence": r"civil defence|civil|fire station|rescue station|fire and rescue|fire brigade",
    "police": r"police|traffic district|traffic|the district",
}
_SITE_VERB = r"(?:switch|change|load|open|go|take (?:me|us)|move|bring up|show(?: me)?|jump|select|next|another|different)"

# Intent patterns on the normalised text. Order matters: the first match wins.
_P = {
    "confirm": r"^(?:yes|yeah|yep|yup|ok|do it|go ahead|confirm|confirmed|affirmative|sure|please do|do that|yes please|go for it|correct|right)$",
    "decline": r"^(?:no|not|nope|negative|cancel|never mind|nevermind|not now|forget it|no thanks|no thank you)$",
    "hush": r"^(?:stop talking|stop speaking|quiet|be quiet|enough|that's enough|thats enough|ok enough|shh+|hush|silence|shut up|okay stop talking|ok stop talking)$",
    "estop": r"emergency stop|e[ -]?stop\b|stop the (?:robot|rover|vehicle)|halt the (?:robot|rover)|^halt$|^freeze$|stop (?:it )?(?:right )?now|stop immediately|^abort$",
    "resume": r"^(?:resume|carry on|continue|go on|unpause|un pause|start again|keep going|resume the (?:mission|patrol|robot)|continue the (?:mission|patrol))$",
    "sector": r"how (?:would|could|can|do|does|might) (?:the |a |an )?(?:police|civil defen[cs]e|fire (?:service|brigade|department)|rescue service|energy (?:company|operator|sector)|oil (?:and gas )?(?:company|operator|sector)|refiner(?:y|ies)|utilit(?:y|ies)|city|municipalit(?:y|ies)) (?:use|benefit from|apply)|(?:for|in|at|to) (?:an? |the )?(?:energy|oil|gas|refiner(?:y|ies)|petrochemical|utilit(?:y|ies)|power|plant|civil defen[cs]e|fire|rescue|emergency|police|security|traffic|public safety|city|cities|municipal)\b.*\b(?:do|help|use|offer|benefit|value|mean)|(?:what|how) (?:does|can|would) (?:it|this|the system|live ops) (?:do|help|work|be used) (?:for|in|at)|use cases?|which (?:sectors|industries)|(?:energy|oil and gas|civil defen[cs]e|police|public safety) (?:use case|application|customers?)",
    "where_ai": r"where (?:does|is) (?:the |this |your )?(?:ai|assistant|model|intelligence|processing|speech|voice) (?:run|running|hosted|live|happen)|(?:is|does) (?:it|this|the ai|your data|the data) (?:go to|run in|use) (?:the )?cloud|on[- ]prem|data privacy|where (?:is|does) (?:the )?data (?:go|stored|kept)",
    "integration": r"(?:connect|integrate|integration|work|plug) (?:with|to|into) (?:a |an |the |your )?(?:real|physical|actual|existing|other|our)? ?(?:robots?|rover|drones?|scada|dcs|cmms|sap|maximo|erp|maintenance system|historian|systems?)|real robots?\b|which robots|what robot",
    "roadmap": r"what(?:'s| is| comes)? next for|road ?map|future (?:plans|features|version)|coming soon|what else can it do|multiple robots|robot fleet|predictive maintenance",
    "quiet": r"(?:stop|quit|no more) (?:the guidance|guidance|guiding)|(?:guidance|voice guidance|guide|voice) off|\bsilence\b(?! the alarm)|^mute\b|shut up|(?:guidance|voice guidance|guide|voice) off|(?:turn|switch) off (?:the )?(?:guidance|voice|guide)|mute (?:the )?(?:guidance|voice|guide|assistant)",
    "unquiet": r"(?:guidance|voice guidance|guide|voice) on\b|unmute|(?:resume|start|enable) (?:the )?guidance|guide me|(?:turn|switch) on (?:the )?(?:guidance|voice|guide)|talk to me",
    "repeat": r"^repeat\b|say (?:that|it) again|^pardon|come again|what did you (?:just )?say|once more|repeat that",
    "incident_trigger": r"(?:trigger|simulate|stage|inject|force|demo|demonstrate|jump to|skip to|show (?:me )?(?:the|an)?) (?:the |an? )?(?:incident|alert|alarm|emergency|fault|failure)\b(?! (?:detail|status|info))",
    "incident_clear": r"(?:clear|cancel|reset|end|dismiss|close) (?:the )?(?:incident|alert|alarm|emergency)",
    "commercial": r"\b(?:price|pricing|cost|costs|how much (?:does|is|would)|buy|purchase|customers?|clients?|deployed|deployment|deployments|in production|who uses|sold|roi|contract|licen[cs]e)\b",
    "reality": r"\breal\b|\breally\b|\bactual(?:ly)?\b|digital twin|simulat(?:ed|ion|or)|\bfake\b|\bgenuine\b|\blive (?:site|footage|video|robot|feed)\b|is (?:this|it|that) live\b|pre ?recorded|\bcgi\b|video game|\bgame\b|\bunity\b",
    "identity": r"who are you|what are you\b|your name|are you (?:an? )?(?:ai|robot|human|person|bot|assistant|machine|chat ?gpt|llm)|who (?:is|am i) (?:this|speaking|talking)|introduce yourself|who made you|who built you",
    "controls": r"how (?:do|can|should|would) (?:i|we|you) (?:drive|move|steer|turn|look|zoom|select|pick|talk|speak|use|control|operate|take a photo|take photo|acknowledge|dispatch|walk|navigate|click|grab|get around|aim)|how to (?:drive|move|steer|turn|look|zoom|select|talk|speak|use|control|operate|acknowledge)|\bcontrols\b|\bcontroller|which (?:button|stick)|what does (?:the )?(?:a button|a|trigger|grip|left stick|right stick|left grip) do|(?:left|right) (?:stick|grip)|joystick|thumbstick|\bbuttons?\b|how does (?:the )?headset work|how do i (?:start|begin)$",
    "help": r"^help\b|\bhelp me\b|what can (?:you|i|we) (?:do|say|ask)|what (?:commands|options)|(?:list|show) (?:of |me )?(?:the )?commands|capabilities|what do you do|how can you help|what are you able|what should i (?:say|ask)|what do i say",
    "about": r"^what is (?:this|that|it)(?: all| here| thing| place| about)?$|what (?:is|does) (?:tatweer|live ops|tatweer live ops|the system|the demo|the solution|this demo|this system|this solution|this platform|this product|this exhibit|the product)(?: do| about| for)?|what does (?:this|it|that)(?: system| demo| thing| all)? do|what am i (?:looking at|seeing|watching)|what are we (?:looking at|seeing|watching)|(?:explain|describe) (?:this|the|your) (?:system|demo|solution|platform|product|concept)|tell me (?:more )?about (?:this|the|your) (?:system|demo|solution|platform|product|company|project|technology)|what is (?:this|it) (?:for|used for)|what is the (?:purpose|point|idea|concept)|what do you (?:guys )?(?:offer|sell|make|show)|how does (?:this|it|the system|the demo|the solution) work|what is (?:going on|happening) here|what is being (?:shown|demonstrated)|use case",
    "sitrep": r"status report|situation report|sitrep|report (?:the )?status|report in",
    "report": r"(?:generate|create|make|produce|prepare|show|open|get|give me|view|print|export|pull up|display|see|write|compile|build|send|issue|read) (?:me |us )?(?:the |a |an |my |our )?(?:\w+ )?report\b|^(?:the )?report$|(?:mission|inspection|patrol|final|incident) report|\bsummar(?:ize|y)\b|\bdebrief|wrap up|\brecap\b|how did (?:the mission|the patrol|it|we) go",
    "ack": r"\backnowledge\b|^ack$|\back (?:it|the alert|alert)\b|confirm (?:the )?(?:alert|alarm)|i (?:see|have|got) (?:it|the alert|the alarm)$|^roger\b|^copy(?: that)?$|silence the alarm|accept the (?:alert|alarm)|take charge",
    "dispatch": r"\bdispatch\b|(?:send|call|deploy|notify|get|request|mobilize|mobilise|bring) (?:in |out |for |up )?(?:the |a |an |some )?(?:maintenance |fire |response |repair |recovery |emergency |rescue )?(?:crew|team|maintenance|firefighters|fire brigade|fire service|responders|response|help|backup|back up|technicians?|engineers?|recovery|ambulance|people|someone|somebody)\b|(?:send|call|deploy|dispatch) (?:the |a )?(?:patrol|unit|units)\b",
    "what_happened": r"what (?:has |just |had )?happened|what is (?:the|this|that) (?:alert|alarm|incident|emergency|problem|issue|fault|warning)|what went wrong|(?:tell me about|describe|explain|details? (?:of|on|about)) (?:the |this )?(?:alert|alarm|incident|emergency|problem|fault)|why (?:did|has|is|are|have) (?:it|the robot|the rover|we|you) (?:stop|stopped|holding|waiting|not moving|standing|halted|paused)|(?:alert|incident|alarm) (?:details?|info|information)|what (?:is|was) the (?:cause|reason)|what caused|why is (?:there|it) (?:an? )?(?:alert|alarm|red)|what is the (?:emergency|alarm)",
    "advise": r"what (?:should|do|can|must|shall|would) (?:i|we) do|^what now|now what|what is (?:the|my|our) next (?:step|action|move|task)|^next (?:step|action)|next best action|\badvi[sc]e\b|recommend|suggest|what would you do|how (?:do|should|can) (?:i|we) (?:respond|handle|deal|proceed|fix|resolve|react)|what is required|what is needed|what do you need|guide me through|^and now|what am i supposed to do|what are my options",
    "pause": r"\bpause\b|suspend (?:the )?(?:mission|patrol)",
    "stop": r"^(?:stop|halt|hold|freeze|wait|whoa|brake|stay|standby|stand by|stand still)\b(?! talking)|(?:stop|halt) (?:the )?(?:robot|rover|patrol|mission|moving|driving|it|there|here|now|everything|motion)|hold (?:position|it|there|here|on|still|the robot|up|your position)|emergency stop|\be stop\b|all stop|do not move|stay (?:there|here|put|still)",
    "dock": r"(?:return|go|head|come|drive|send (?:it|the robot|the rover)|bring (?:it|the robot|the rover)|get|move|take (?:it|the robot|the rover)) (?:back )?(?:to )?(?:the |its )?(?:dock|base|home|charging dock|charging station|docking station|charger|start point|starting point|garage)\b|^dock\b|dock (?:it|the robot|the rover)|come (?:back|home)|go home|\brecall\b|(?:end|finish|abort|terminate|conclude) (?:the |this )?(?:mission|patrol|inspection)|^abort\b|(?:call|bring) (?:it|the robot|the rover) back|return home|return to base|\brtb\b|head back|go back(?: now)?$|recharge",
    "restart": r"\b(?:restart|reset|redo|rerun|replay|relaunch)\b|start (?:over|again|a new|new|afresh|from scratch)|(?:new|another|fresh|next) (?:mission|patrol|run)|run (?:it|the mission|the patrol|that) again|from the (?:beginning|start|top)|begin again|(?:do|go) (?:it|that) again|one more time|second (?:mission|run)",
    "manual": r"(?:take|give me|i take|i will take|assume|switch to|go to|change to|enter|i have|i want|let me have|hand me|hand over|put (?:it|me) in) (?:manual |back |full |the )?(?:control|over|controls|the wheel|manual|manual mode|manual control)\b|\bmanual\b|i (?:will|want to|would like to|can|wanna)? ?drive\b|let me (?:drive|steer|control)|drive (?:it )?myself|my control|teleop|joystick mode|i have control|let me take",
    "auto": r"(?:start|begin|launch|commence|run|kick off|continue|resume|carry on(?: with)?|proceed with|go on with|engage|activate|enable|switch to|go to|change to|back to|return to|go back to|put (?:it|the robot) (?:in|on|into)) (?:the |an? |with the |your )?(?:autonomous |automatic |auto |inspection |robot )?(?:patrol|mission|inspection|tour|round|rounds|route|autonomy|autonomous|automatic|auto|autopilot|auto mode|autonomous mode|automatic mode)\b|^(?:continue|resume|carry on|proceed|go on|autonomous|automatic|auto|autopilot|go|begin|start|keep going|move on|next)(?: mode| patrol| mission)?$|(?:autonomous|automatic|auto) (?:mode|patrol|control|drive)|\bautopilot\b|\bunpause\b|(?:drive|go|run|continue|patrol) (?:by )?(?:itself|by itself|on its own|on your own|alone|automatically|autonomously)|let (?:it|the robot|the rover) (?:drive|go|continue|patrol|take over|carry on|work)|(?:you|robot) (?:drive|take over)|take over(?: the driving)?$|hands off",
    "deselect": r"\bdeselect\b|\bunselect\b|(?:close|hide|dismiss|remove) (?:the |this |that )?(?:card|panel|asset card|details)|clear (?:the )?selection|select nothing",
    "unflag": r"\bunflag\b|(?:clear|remove|delete|cancel|drop) (?:the |that |this )?flag|un flag",
    "verify": r"\bverif(?:y|ication)\b|\bvalidate\b|confirm (?:the )?(?:repair|fix|service|reading|work)|(?:close|complete|finish|close out) (?:the |this |out the )?(?:work order|order|job|ticket)|sign (?:it )?off|check (?:the )?(?:repair|fix)|is (?:it|the repair|the fix) (?:fixed|done|good|working)",
    "wo_status": r"(?:what|how|is|are|any|which|status|where|show) .*\bwork order|work order (?:status|state|progress)|(?:is|has) the (?:service|repair|maintenance) (?:done|finished|complete|completed|ready)|how long (?:for|until|is|will) the (?:service|repair)",
    "service": r"(?:start|begin|do|perform|run|carry out|commence|go ahead with|execute|proceed with|schedule|order) (?:the |a |with the |with )?(?:service|servicing|repair|repairs|maintenance|fix|work)\b|\bservice (?:it|this|that|the|now)|^service$|\b(?:repair|fix) (?:it|this|that|the)\b|^(?:repair|fix)$",
    "workorder": r"work order|(?:open|raise|create|log|file|issue|make|new|submit|write|put in) (?:a |an |the )?(?:order|ticket|job|maintenance (?:request|order|ticket)|wo|diagnosis|fault report|defect|fault|maintenance)\b|\bdiagnos(?:e|is)\b|maintenance request|report (?:a |the )?(?:fault|defect)",
    "flag": r"\bflag\b|mark (?:it|this|that|the \w+)\b|\bfollowup\b|\bbookmark\b|needs? (?:a )?(?:follow|second look|review)",
    "photo": r"(?:take|capture|grab|snap|shoot|get|save|record|make) (?:a |an |the |some |another )?(?:photo|picture|snapshot|image|shot|screenshot|evidence|frame|still)\b|^(?:photo|snapshot|picture|capture|evidence|screenshot|cheese)$|capture (?:it|this|that|evidence)|document (?:it|this|that)|take evidence|evidence photo|\bsnapshot\b",
    "inspect": r"\b(?:inspect|scan|examine|reinspect|rescan|analyse|analyze|measure)\b(?!ion)|(?:run|do|start|perform|carry out|make) (?:an? |the |another )?(?:inspection|scan|check|measurement) (?:on|of|at|for)\b|take a reading|re ?check (?:it|this|that|the)\b|check (?:it|this|that) again",
    "goto": r"(?:\bgo\b|drive|move|head|navigate|proceed|travel|take (?:me|us|it|the robot|the rover)|send (?:it|the robot|the rover)|bring (?:me|us|it|the robot|the rover)|get (?:me|us|it|the robot) |approach|visit|go over|drive over|get closer|move closer|go closer|closer to|next to|up to)\b",
    "locate": r"where is\b|where are the\b|\blocate\b|\bfind\b|which way (?:is|to)|point me to|direction (?:to|of)",
    "select": r"(?:show|select|pick|choose|open|focus on|look at|bring up|display|highlight|point (?:the camera )?(?:at|to)|track|aim at|camera on|zoom (?:in )?on|let me see|pull up|switch to|go to card|view|see|watch|monitor)\b",
    "view_thermal": r"\bthermal\b|\binfrared\b|heat (?:view|camera|map|vision|signature|image)|\bir (?:view|camera)\b|thermography",
    "view_uav": r"\bdrone\b|\buav\b|\boverview\b|\boverwatch\b|\baerial\b|\bbirdseye\b|top (?:down )?view|from above|sky (?:view|cam)|helicopter view",
    "view_ptz": r"(?:normal|regular|standard|optical|visible|visual|color|main|inspection|ptz|daylight|rgb|robot|rover|default|usual) (?:camera|view|picture|image|video|feed|vision)|^(?:normal|ptz|optical|camera)$|back to (?:normal|the camera|the robot|ptz|the main)|(?:exit|leave|close|turn off|switch off|stop) (?:the )?(?:thermal|infrared|drone|uav|overview)|robot (?:view|camera)|camera view|first person",
    "map_off": r"(?:hide|close|remove|dismiss|turn off|switch off) (?:the )?(?:map|floor ?plan|site plan|minimap)",
    "map": r"\bmap\b|floor ?plan|site (?:plan|layout)|mini ?map|\blayout\b",
    "zoom_in": r"zoom (?:in|closer|more|further in)|closer look|\bmagnify\b|\benlarge\b|get a close ?up|\bclose ?up\b|^zoom$|zoom (?:on|to)\b|tighter",
    "zoom_out": r"zoom (?:out|back|less|wide)|\bwider\b|pull back|wide (?:view|shot|angle)|zoom reset|reset (?:the )?zoom|unzoom",
    "center": r"(?:center|reset|straighten|recenter|re center) (?:the |my )?(?:camera|view|ptz|picture)|look (?:straight|ahead|forward|front)|camera (?:forward|ahead|center|front)|face (?:forward|front)",
    "look": r"(?:look|pan|tilt|turn the camera|camera|aim) (?:to the |to your |a bit |a little |further |more )?(left|right|up|down)\b",
    "crew": r"(?:is|are|has|have|where is|where are|did|when (?:will|does|do|is)|how long (?:until|for|before|till)) (?:the |a |any )?(?:maintenance |fire |response |repair |recovery )?(?:crew|team|they|maintenance|help|responders|firefighters|patrol|someone|anyone)\b.*\b(?:on the way|on their way|coming|arrived?|here|there|dispatch|en route|sent|onscene|on site|called|notified|get|be)\b|crew (?:status|eta|location)|where is the (?:crew|team)",
    "elapsed": r"how long (?:has|have|did|is|was|does|will)|mission time|\belapsed\b|\bduration\b|time (?:so far|elapsed|taken|on mission)|distance (?:travel+ed|covered|driven|so far)|how far (?:have|has|did)|\bodometer\b|how much time",
    "distance": r"how far|\bdistance\b|how (?:long|much (?:further|longer|more)) (?:until|to|till|before)|\beta\b|how close|how many metres|how near|time to (?:reach|arrive|get)|when (?:will|do|does) (?:we|it|the robot|the crew|they|the team) (?:arrive|get there|reach|be there|be here)",
    "next": r"what is next|^what next|\bnext (?:checkpoint|stop|asset|one|target|waypoint|location|destination|inspection)\b|where (?:to )?next|where (?:are we|is (?:it|the robot|the rover)|are you) (?:going|heading|headed|off to)|\bupcoming\b|what is (?:left|remaining|still to do|outstanding)|how many (?:checkpoints? |stops |assets |inspections )?(?:are |is )?(?:left|remaining|to go|more|outstanding)|remaining (?:checkpoints?|stops)|after (?:this|that)|what comes next|then what|which (?:checkpoints?|ones) (?:are|is) (?:left|remaining)|where (?:do|should) (?:i|we) go",
    "where": r"where (?:are|is|am) (?:we|i|the robot|the rover|it|you)\b|(?:robot|rover|our|current|my) (?:location|position)|^(?:location|position)$|\bwhereabouts\b|which (?:site|facility|plant|place|location)|what (?:site|place|facility) (?:is this|are we|am i)|where (?:is this|are we)",
    "battery": r"\bbattery\b|charge level|power (?:level|left|remaining|status)|how much (?:charge|power|juice|energy)|state of charge|\bsoc\b|enough (?:charge|power|battery)",
    "attention": r"^check (?:everything|all(?: the)? assets|all|the site)$|\battention\b|out of (?:band|range|limits?|bounds|spec|tolerance|order)|(?:any|which|what|are there|is there|how many|show|list|got)\b.*\b(?:issue|problem|alarm|alert|anomal\w+|fault|finding|defect|warning|abnormal\w*|concern|trouble|out of band|deviation|exception)s?\b|what is wrong|anything wrong|everything (?:ok|normal|fine|all right|alright|in order|nominal|good)|all (?:clear|good|normal|ok|fine)\b|is (?:all|everything) |anything (?:abnormal|unusual|to report|i should know|i need to know|to worry|urgent|critical)|red flags|\bpriorit|what needs|needs? (?:action|fixing|maintenance|repair)|which (?:assets|ones|equipment) (?:need|are (?:bad|failing|abnormal|in trouble|critical))|what is (?:critical|urgent|abnormal|failing|broken)|any (?:thing|one) (?:broken|failing|critical)|is it safe|is the (?:site|area|plant) safe|\bhazards?\b|\bdanger",
    "findings": r"\bfindings?\b|what (?:did|has|have) (?:it|the robot|the rover|we|you) (?:find|found|see|seen|detect|detected|inspect|inspected)|results so far|inspection results|what (?:was|were) (?:inspected|checked|found)|which (?:checkpoints?|assets) (?:are|were|have been) (?:done|inspected|checked|complete|completed)|recent events|last events?|event log|what did i miss|\bhistory\b(?! of)|what is (?:done|completed|inspected)",
    "progress": r"\bprogress\b|how many (?:checkpoints?|assets|inspections|stops) (?:are |have been |were |did we )?(?:done|complete|completed|inspected|checked|visited|finished)|how (?:are|is) (?:we|it|the mission|the patrol|the robot|things) (?:doing|going|getting on|progressing)|checkpoints? (?:done|complete|completed)|\bcompletion\b|how much (?:is )?(?:done|left|complete)|percent (?:done|complete)|how far along",
    "sensors": r"\bgas\b|air quality|\bambient\b|environment(?:al)? (?:reading|sensor|condition|data)s?|^sensors?$|sensor (?:readings?|values?|data|status)|\bsmoke\b|\bfumes\b|atmospher|\bh2s\b|\blel\b|\bvapou?r\b|carbon monoxide|\bco level|noise level|\bnoise\b|how (?:hot|warm) is it|outside temperature|air temperature|\bhydrocarbon",
    "robot": r"(?:robot|rover) (?:status|state|health|ok|condition|telemetry|mode|speed|doing)|how is the (?:robot|rover)|is the (?:robot|rover) (?:ok|fine|working|moving|alright|healthy|stable|steady)|\bspeed\b|how fast|\bheading\b|which (?:way|direction) (?:is|are) (?:it|the robot|we)|what mode|which mode|^mode$|current mode|is (?:it|the robot|the rover) (?:in |on )?(?:manual|auto|autonomous|automatic)|who (?:is|has) (?:driving|control)|who is in control|what is the (?:robot|rover) doing|what is it doing|\btelemetry\b|about the (?:robot|rover)$|^(?:the )?(?:robot|rover)$",
    "status": r"\bstatus\b|\bsitrep\b|\bsituation\b|what is (?:happening|going on|up|the latest|new|the state|the story|the picture|occurring)|\bupdate\b|brief me|\bbriefing\b|fill me in|where do we stand|give me (?:a|the) (?:rundown|run down|picture|overview|brief)|anything new|how are things|what do we have|what have we got|talk to me|^report$|current state|bring me up to speed|what is the mission|which mission|mission (?:brief|objective|details|plan)|what are we doing|tell me about the mission",
    "greeting": r"^(?:hello|hi|hey|good (?:morning|afternoon|evening|day)|salam|marhaba|assalam\w*|greetings|howdy)\b",
    "thanks": r"^(?:thank|thanks|cheers|great|perfect|good job|well done|nice|excellent|awesome|shukran|appreciated)\b",
    "goodbye": r"^(?:bye|goodbye|good bye|see you|that is all|that will be all|i am done|we are done)\b",
}
_P.update({
    "risk": r"\b(?:most|biggest|highest|greatest|main) (?:at )?risk|\bat risk\b|\briskiest\b|(?:most|more) likely to (?:fail|break|go out|trip)|(?:fail|break|go out of band) first|weakest (?:asset|link|point|one)|what (?:will|could|might) (?:fail|break)|\brisks\b",
    "predict": r"\bpredict\w*|\bforecast\w*|\bprojection\b|what will happen|when will (?:it|the [a-z]+(?: [a-z]+)?|[a-z]+ \d+) (?:hit|reach|cross|exceed|leave|go out|break|pass|get to|be out)|how (?:long|soon) (?:until|before|till) (?:it|the [a-z]+(?: [a-z]+)?) (?:hits?|reach\w*|cross\w*|exceed\w*|leaves?|goes out|break\w*)|will (?:it|the [a-z]+(?: [a-z]+)?|anything) (?:go|be|end up|get) out of (?:band|range|spec)|(?:going|about) to (?:go )?out of band",
    "health": r"\bhealth\b|\bhealthy\b|how (?:is|are) (?:the )?(?:site|plant|assets|equipment) (?:doing|overall)|overall (?:condition|state|picture)|condition of the (?:site|plant|assets)",
    "changes": r"(?:what|anything) (?:has |have )?changed|what is (?:different|new) (?:since|from|compared)|since (?:the )?(?:last|previous) (?:patrol|mission|round|run|time|inspection|visit)|compared (?:to|with) (?:the )?(?:last|previous)|(?:last|previous) (?:patrol|mission|round)'?s? (?:readings|values|results)|any (?:changes|differences)",
    "vision": r"what (?:do|can) you see|what (?:is|are) (?:in front of|in view of|before) (?:the |your )?camera|what is the camera (?:looking at|seeing|showing|on|pointed at)|what (?:is|s) (?:in view|on camera|in the picture|in the frame|in the image)|what does the (?:camera|detector|vision) (?:see|show|detect)|\bdetections\b|anything (?:in view|on camera)|what are you looking at|\bai vision\b|what (?:has|did) the (?:detector|vision) (?:found|find|detected|detect)",
    "confidence": r"how (?:sure|confident|certain|reliable|accurate|good) (?:are you|is (?:that|it|this|the (?:forecast|prediction|estimate|detection)))|(?:what is|what s) (?:the|your) confidence|confidence level|^are you sure|how much do you trust|how do you know",
    "ai_how": r"how (?:does|do) (?:the |your )?(?:ai|analytics|prediction|predictions|forecast|forecasts|insights|health score|anomaly score|you predict|you forecast)|how (?:do|did) you (?:predict|calculate|compute|forecast|work (?:it|that) out)|what is (?:the|an) (?:health score|anomaly score|anomaly)",
    "pano_full": r"(?:full|whole|complete|entire|wide|all round|all around) (?:360 )?(?:degree )?(?:view|surround|panorama|picture|vision)|\b360\b|(?:see|view|show|look) (?:me |us )?(?:all|all the way) (?:a)?round|^all (?:a)?round$|\bpanorama\b|everything around (?:the robot|us|me|it)",
    "pano_front": r"(?:front|forward|current|normal|standard|default) (?:view|surround|panorama)\b|(?:back to|only) (?:the )?front|front only|just the front",
    "task_watch": r"(?:patrol|carry on|continue|keep going|go on|start|resume|run)\b.*\b(?:tell|let|call|alert|warn) me (?:know )?(?:when|if|as soon as)\b|(?:tell|let|warn|alert) me (?:know )?(?:when|if|as soon as) (?:you|it|the robot|the rover) (?:finds?|sees?|spots?|detects?|gets?) (?:something|anything|a problem|a finding)|(?:watch|look) (?:out )?for (?:problems|anything|findings|trouble)|only (?:tell|speak|talk|interrupt)(?: to)?(?: me)? (?:when|if)|quiet patrol",
    "task_walk": r"(?:take|walk|guide|talk|lead|step|bring) (?:me|us) through (?:the |this |that )?(?:incident|alert|alarm|emergency|response)|(?:incident|alert|response) walk ?through|walk me through it|step by step (?:through )?(?:the )?(?:incident|alert|response)?",
    "cancel_task": r"^(?:cancel|abort|stop|end|drop|forget|never mind)(?: it| that| this)?(?: (?:the |this )?(?:task|sweep|walk ?through|watch|plan|job|round|tour))?$|(?:cancel|abort|stop|end|drop) (?:the |this )?(?:task|sweep|walk ?through|watch)",
    "trend": r"\btrends?\b|\btrending\b|getting (?:hotter|warmer|colder|cooler|worse|better|higher|lower)|(?:going|moving|heading|trending) (?:up|down)|\b(?:rising|falling|increasing|decreasing|climbing|dropping|cooling down|heating up|stable|steady|stabili[sz]\w*|fluctuat\w*)\b|(?:is|has) (?:it|the reading|the \w+) (?:changed|changing|moved)",
    "explain": r"^(?:why|how come|why so|why is that|why not|but why|and why|explain)\b|what (?:does|did) (?:that|this|it) mean|what is the meaning|what (?:does|is) (?:out of band|in band|within band|the band|a band|band) (?:mean)?|what causes|what is causing|what could cause",
    "compare": r"\b(?:worst|most critical|most urgent|most serious|biggest (?:problem|issue|concern)|hottest|warmest|coldest)\b|\bcompare\b|\brank\b|(?:which|what) (?:one|asset|reading) is (?:the )?(?:worse|hotter|higher|lower|furthest out)|furthest (?:out of|from its|outside)",
    "briefing": r"^brief me\b|\bbriefing\b|bring me up to speed|fill me in|site (?:overview|summary|brief)|overview of (?:the |this )?(?:site|mission|patrol)|tell me about (?:the |this )?(?:site|mission|patrol)$|what is (?:the|this) mission|what are we doing (?:here|today)?$|catch me up",
    "eta_mission": r"how long (?:until|till|before|to) (?:we are |we re |it is |the mission is |the patrol is |we |it |the robot is |the robot )?(?:done|finished|complete|finish|end|back|over)|how (?:much|many) (?:longer|more time|more minutes|time is left|time left)|when (?:will|do|does|is|are) (?:we|it|the mission|the patrol|the robot|the round) (?:be )?(?:done|finish|finished|complete|end|over|back)|(?:time|minutes) (?:remaining|left|to go)|remaining time|how long (?:will|does|should) (?:the |this )?(?:mission|patrol|round|rest) (?:take|last)|estimated (?:time|finish|completion)|(?:mission|patrol) eta|eta (?:for|of) the (?:mission|patrol)",
})
_RX = {name: re.compile(pattern) for name, pattern in _P.items()}
_FOLLOW_QUESTION = re.compile(r"^(?:and|what about|how about|and what about|and how about|and the|and for)\b")
_FOLLOW_SAME = re.compile(r"^(?:same for|do the same for|the same for|same with|do the same with|same thing for|do that for|do it for|now the|then the|also)\b|\b(?:too|as well)$")
_ANSWER_QUESTIONS = ("asset", "trend", "explain", "distance", "locate", "wo_status")
_ANSWER_ACTIONS = ("select", "goto", "inspect", "photo", "flag", "unflag", "workorder", "service", "verify")


def _sweep_request(q):
    """'inspect everything that is out of band', 'check all the abnormal ones', 'go round the problem assets'."""
    verb = re.search(r"\b(?:inspect|reinspect|re inspect|check|recheck|re check|scan|rescan|visit|go (?:round|around)|look at|survey)\b", q)
    scope = re.search(r"\b(?:all|every|each|everything|anything|the ones|those|them all)\b", q)
    what = re.search(r"\b(?:out of band|out of range|out of spec|abnormal|bad|problem|problems|problematic|findings?|failing|off ?spec|red ones)\b", q)
    return bool(verb and what and (scope or re.search(r"\b(?:assets|ones|items|equipment)\b", q)))
_PROTECTED.update(re.findall(r"[a-z]{6,}", " ".join(_P.values())))      # words the patterns themselves look for are never "repaired"
_PRONOUN_HERE = re.compile(r"\b(?:this one|that one|this asset|that asset|this|selected|the selected|current asset|the asset|this equipment|this thing|this item|here)\b")
_PRONOUN_IT = re.compile(r"\b(?:it|its|that|there|them|same one|the same)\b")
_QUESTION = re.compile(r"^(?:what|which|is|are|does|do|did|how|why|when|where|who|any|has|have|can|could|will|would|should|tell me|give me|show me|status|check)\b")
_CONJUNCTION = re.compile(r"\s+(?:and then|and also|and after that|after that|then|and|plus)\s+")

# intents that act on an asset, in the order they are tried when an asset (or "it") is part of the sentence
_ASSET_VERBS = ("unflag", "verify", "wo_status", "service", "workorder", "flag", "photo", "inspect", "locate", "goto", "select")
_SUPPRESS = {  # guidance kinds an operator's own voice command already covers
    "ack": ("acked",), "dispatch": ("acked", "dispatched"), "workorder": ("wo1",), "service": ("wo1", "wo2"),
    "restart": ("brief",), "site": ("brief",), "dock": ("return",), "inspect": ("arrive",), "goto": ("arrive",),
}

FIXED = {
    "about": "This is Tatweer Live Ops: remote robotic inspection with a live surround view, AI monitoring of asset readings, guided incident response, maintenance work orders and automatic reporting. It is shown here on a digital twin of the site, with a simulated robot.",
    "identity": "I am the Live Ops assistant, the operations copilot of this control room. I report live readings and alerts and carry out your commands.",
    "commercial": "I can only speak about the live situation in this demonstration. For deployments and commercial questions, please ask the team at the stand.",
    "controls": "Look around freely with your head; the left stick drives and the right stick zooms the inspection camera. Point and pull the trigger to select equipment or press a button, press A to acknowledge, dispatch or take a photo, and hold the left grip to talk to me.",
    "controls_drive": "Push the left stick forward or back to move, and left or right to turn the robot. You can look around freely with your head while you drive.",
    "controls_look": "Just turn your head: the surround view follows you. The right stick zooms the inspection camera.",
    "controls_select": "Point at the equipment or at a button and pull the trigger. Selecting equipment opens its card with the live reading, history and work order.",
    "controls_zoom": "Use the right stick to zoom the inspection camera, or say zoom in or zoom out.",
    "controls_talk": "Hold the left grip while you speak, then release it. I answer by voice and on the panel.",
    "controls_a": "The A button acknowledges an alert, then dispatches the response. With no alert open, it takes an evidence photo.",
    "controls_photo": "Press A when no alert is open, or say take a photo. The picture is filed as evidence in the report.",
    "controls_ack": "Press A, or say acknowledge. Then press A again, or say dispatch, to send the response crew.",
    "no_robot": "The robot is not connected, so I have no live data yet.",
    "welcome": "You're welcome.",
    "goodbye": "Understood. I am here when you need me.",
    "decline": "Understood. Nothing changed.",
    "nothing_pending": "There is nothing waiting for confirmation. Tell me what you would like to do.",
    "quiet": "Guidance is off. I will still answer when you ask.",
    "unquiet": "Guidance is on.",
    "nothing_to_repeat": "I have not said anything yet.",
    "no_alert_ack": "There is no active alert to acknowledge.",
    "no_alert_clear": "There is no open incident to clear.",
    "empty_voice": "I did not hear anything. Hold the left grip while you speak.",
    "empty_text": "Please ask a question or give an instruction.",
    "thermal": "Thermal view.",
    "ptz": "Inspection camera.",
    "uav": "Overview from the drone.",
    "map": "Site map.",
    "map_off": "Map closed.",
    "zoom_in": "Zooming in.",
    "zoom_out": "Zooming out.",
    "center": "Camera centred.",
    "deselect": "Selection cleared.",
    "paused": "Mission paused. Say resume to continue.",
    "already_paused": "The mission is already paused. Say resume to continue.",
    "stop": "Robot stopped. You have manual control.",
    "stop_alert": "The robot is already holding position on the alert.",
    "stop_docked": "The robot is docked and not moving.",
    "auto_alert": "The robot is holding on the active alert. Acknowledge and dispatch first; the patrol resumes when the incident is closed.",
    "goto_alert": "The robot is holding on the active alert and cannot leave until the incident is closed.",
    "inspect_alert": "Handle the active alert first. The robot will inspect again once the incident is closed.",
    "which_asset": "Which asset? Select one, or name it.",
    "photo": "Evidence photo captured.",
    "llm_unavailable": "I cannot answer that from the live data.",
}

# What a visitor may ask about the product. Sober, per sector, and never claims a deployment, a customer or a date.
KNOWLEDGE = {
    "sector": {
        "adnoc": "For an energy operator it takes routine rounds out of hazardous process areas. The robot reads gauges and temperatures on every patrol and flags anything out of band; an operator anywhere can step onto the robot, look closer and dispatch a crew.",
        "civildefence": "For a civil defence station it keeps watch over readiness and fire risk. Water points, appliances and generators are checked on patrol; smoke or heat raises an alert, and the response is dispatched and verified from the control room.",
        "police": "For a police district it gives eyes on a scene before anyone walks in. The robot approaches an incident vehicle and reads heat and gas, and the control room dispatches patrol and recovery with the evidence attached.",
    },
    "sector_all": "The same control room serves energy sites, civil defence stations and police districts: remote inspection, AI monitoring of readings, guided incident response, work orders and automatic reports. Ask me about any of the three.",
    "where_ai": "I run on the site workstation itself: speech recognition, answers and my voice. Nothing is sent to a cloud service; only the encrypted site link carries video and commands to this control room.",
    "integration": "The control room talks to the robot through one message link, so it is designed to connect to a physical inspection robot in place of this digital twin, and to hand work orders and reports to a maintenance system. For specific robots and systems, please ask the team at the stand.",
    "ai_how": "For each reading I fit a robust trend, test whether it stands out from the normal noise, and only then project it to the edge of its band. Anomaly scores compare recent readings with the asset's own history and with previous missions. It all runs on the site workstation, on the live readings of the digital twin.",
    "ai_real": "The analytics are real: trends, forecasts, health and anomaly scores are computed here on the live readings, but those readings come from a digital twin, and the vision detections are simulated in the twin.",
    "roadmap": "The direction is several robots from one control room, and predictive maintenance from the reading trends the system already records. For plans and timelines, please ask the team at the stand.",
}

# -------------------------------------------------------------------------------------- endpointer


class Endpointer:
    """Hands-free turn-taking: tells when a speaker has started and when they have finished.

        ep = assistant.endpointer(rate=16000)
        signal = ep.feed(chunk)       # for every microphone chunk (about 120 ms of PCM16LE mono)

    feed() returns "speech" once when speech starts, "end" when the speaker has finished (enough speech followed by
    `silence` seconds without it, or `max_seconds` of talking), "timeout" if nobody speaks within `start_timeout`
    seconds, otherwise None. After "end" or "timeout" the object is finished and returns None.

    It combines a neural voice-activity model (Silero, CPU) with a loudness test, because in an exhibition hall the
    background is itself speech: a frame only counts when it is clearly louder than the hall and, once the operator is
    talking, not far below the operator's own level. feed() costs well under a millisecond and may be called inline.
    """
    WINDOW = 512          # samples per decision at 16 kHz (32 ms)
    CONTEXT = 64

    def __init__(self, session, rate=16000, silence=0.7, max_seconds=12.0, start_timeout=5.0, ambient=None, learned=None):
        import numpy as np

        self._np = np
        self._session = session
        self.rate = int(rate)
        self.silence, self.max_seconds, self.start_timeout = float(silence), float(max_seconds), float(start_timeout)
        self.ambient = ambient            # loudness of the hall as heard before (dBFS, upper range), or None
        self._learned = learned           # callback(level) when this turn has measured the hall
        self.state = "waiting"            # waiting → speech → ended | timeout
        self.elapsed = 0.0                # seconds of audio fed
        self.speech_seconds = 0.0
        self.started_at = None
        self._model_state = np.zeros((2, 1, 128), np.float32)
        self._context = np.zeros(self.CONTEXT, np.float32)
        self._pending = np.zeros(0, np.float32)
        self._carry = np.zeros(0, np.float32)
        self._audio = []                  # 16 kHz float windows, for utterance()
        self._recent = []                 # last decisions while waiting
        self._levels = []                 # loudness of every window (dB)
        self._noise = []                  # loudness of windows judged to be the hall
        self._voice = []                  # loudness of windows judged to be the operator
        self._quiet = 0.0                 # seconds since the operator was last heard
        self._begin = 0
        self._gate_level = -60.0          # the hall's loudness when the operator started
        self._hall_levels = []            # loudness of windows known to be the hall
        self._held = []                   # windows that may be the operator's first words

    # -- audio in

    def _to_16k(self, pcm16):
        np = self._np
        samples = np.frombuffer(pcm16[:len(pcm16) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        if self.rate == 16000:
            return samples
        samples = np.concatenate([self._carry, samples])
        if self.rate % 16000 == 0:
            step = self.rate // 16000
            usable = len(samples) // step * step
            self._carry = samples[usable:]
            return samples[:usable].reshape(-1, step).mean(axis=1)
        ratio = self.rate / 16000.0
        count = int((len(samples) - 1) / ratio)
        if count <= 0:
            self._carry = samples
            return np.zeros(0, np.float32)
        positions = np.arange(count) * ratio
        self._carry = samples[int(count * ratio):]
        return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)

    def feed(self, pcm16: bytes):
        """One microphone chunk in; "speech", "end", "timeout" or None out."""
        if self.state in ("ended", "timeout"):
            return None
        np = self._np
        self._pending = np.concatenate([self._pending, self._to_16k(pcm16)])
        signal = None
        while len(self._pending) >= self.WINDOW and self.state not in ("ended", "timeout"):
            window, self._pending = self._pending[:self.WINDOW], self._pending[self.WINDOW:]
            result = self._window(window)
            signal = result or signal
        return signal

    # -- one 32 ms decision

    HALL_MARGIN = 5.0     # dB above the hall's usual loudness that a window must reach to be the operator
    NEED, OF = 7, 10      # speech starts when NEED of the last OF windows were the operator
    HISTORY = 6           # windows of hall (0.2 s) needed before a first turn can start
    UNSURE = 0.4          # extra margin (dB) per missing window of hall on a first turn

    def _hall(self):
        """The hall's usual loudness (dB): a high percentile of the last 1.7 s the microphone heard while nobody was
        answering. Windows that might be the operator's first words are held back until they turn out to be the hall,
        and the percentile follows the steady upper level of the crowd rather than its quiet gaps, so a crowd's own words
        do not reach the gate."""
        np = self._np
        history = self._hall_levels[-53:]
        here = float(np.percentile(history, 80)) if len(history) >= self.HISTORY else None
        if self.ambient is None:
            return here
        if here is None:
            return self.ambient
        return max(here, self.ambient - 2.0)       # a hall heard on earlier turns sets a floor (it is re-learned after every turn)

    def _window(self, window):
        np = self._np
        frame = np.concatenate([self._context, window])[None, :]
        self._context = window[-self.CONTEXT:]
        output, self._model_state = self._session.run(None, {"input": frame, "state": self._model_state, "sr": np.array(16000, np.int64)})
        probability = float(output[0][0])
        level = 20.0 * math.log10(float(np.sqrt(np.mean(window * window))) + 1e-7)
        self._audio.append(window)
        self._levels.append(level)
        self.elapsed += self.WINDOW / 16000.0
        step = self.WINDOW / 16000.0

        if self.state == "waiting":
            hall = self._hall()
            if hall is None:                                 # the first 0.2 s of a first turn: only learn the hall
                self._recent = []
                self._hall_levels.append(level)
                return None
            known = len(self._hall_levels)          # windows the hall estimate rests on
            margin = self.HALL_MARGIN + (max(0.0, (24 - known) * self.UNSURE) if self.ambient is None else 0.0)    # unsure of the hall: ask for more
            heard = probability >= 0.5 and level >= max(-55.0, hall + margin)
            self._recent = (self._recent + [heard])[-self.OF:]
            if not heard:
                self._noise.append(level)
            if heard or any(self._recent[-6:]):
                self._held.append(level)                     # perhaps the operator: not the hall, for now
            else:
                self._hall_levels += self._held + [level]     # a crowd's word that did not last: it was the hall
                self._held = []
            if sum(self._recent) >= self.NEED and all(self._recent[-2:]):      # most of the last ~0.3 s, and still going
                self.state = "speech"
                self._gate_level = hall
                self.started_at = self.elapsed - len(self._recent) * step
                self._begin = max(0, len(self._audio) - len(self._recent) - 10)      # keep 0.3 s before the first word
                self._voice = [lv for lv, h in zip(self._levels[-len(self._recent):], self._recent) if h]
                self.speech_seconds = sum(self._recent) * step
                self._quiet = 0.0
                return "speech"
            if self.elapsed >= self.start_timeout and sum(self._recent[-4:]) < 2:
                return self._finish("timeout")
            return None

        own = float(np.median(self._voice[-150:])) if self._voice else level
        heard = probability >= 0.35 and level >= max(-58.0, self._gate_level + 3.0, own - 10.0)
        if heard:
            self._voice.append(level)
            self.speech_seconds += step
            self._quiet = 0.0
        else:
            self._quiet += step
            if self._quiet > 0.25:
                self._noise.append(level)
        if (self._quiet >= self.silence and self.speech_seconds >= 0.25) or self.elapsed - self.started_at >= self.max_seconds:
            return self._finish("ended")
        return None

    def _finish(self, state):
        np = self._np
        self.state = state
        if self._learned is not None and len(self._noise) >= 12:
            try:
                self._learned(float(np.percentile(self._noise, 80)))
            except Exception:
                pass
        return "end" if state == "ended" else "timeout"

    def utterance(self) -> bytes:
        """What was said, as 16 kHz PCM16LE mono, from just before the first word to the end."""
        np = self._np
        if self.started_at is None or not self._audio:
            return b""
        samples = np.concatenate(self._audio[self._begin:])
        return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


# ------------------------------------------------------------------------------------------- guide


@dataclass
class _Line:
    kind: str
    text: str
    priority: int = 1
    created: float = 0.0
    ttl: float = 20.0
    chain: bool = False          # follows the previous line after a short pause instead of the routine gap
    pending: tuple | None = None  # (intent, slots) the operator can confirm with "yes"
    audio: str | None = None
    ms: int = 0
    task: object = None
    held_since: float | None = None
    tag: str | None = None       # asset the line is about
    commands: list = None        # robot commands carried out when the line is spoken (tasks the assistant runs)
    ui: list = None              # client actions carried out when the line is spoken
    on_spoken: object = None     # called with the time the line is handed out (tasks time their steps from it)
    not_before: float = 0.0      # not spoken before this time


# --------------------------------------------------------------------------------------- assistant


class Assistant:
    ROUTINE_GAP = 5.0       # seconds of silence before a routine guidance line
    IMPORTANT_GAP = 1.2
    CHAIN_GAP = 0.6
    IDLE_AFTER = 20.0       # manual mode, robot standing still, checkpoints left
    IDLE_REPEAT = 45.0
    STALE_AFTER = 10.0      # no state for this long: the robot is treated as offline

    def __init__(self, data_dir, llm_url=None, llm_model=None, insights=None):
        self.data_dir = Path(data_dir)
        self._own_insights = insights is None
        self.insights = insights if insights is not None else Insights(self.data_dir)   # section 9 analytics; the gateway may broadcast assistant.insights.snapshot()
        self.voice_dir = self.data_dir / "voice"
        self.llm_url = (llm_url or "").rstrip("/") or None
        self.llm_model = llm_model or "qwen3:4b"
        self.clock = time.monotonic          # replaceable (tests replay a recording against its own time)
        self.speech = True                   # ask() and guide() attach audio
        self.site = None
        self.state = None
        self.report = None
        self.events = deque(maxlen=80)
        self.guide_on = True
        self.listening = False
        self.last_reply = None
        self.stats = {"asked": 0, "unknown": 0, "llm": 0, "guide": 0, "tts_ms": [], "stt_ms": []}

        self._state_at = None
        self._online = True
        self._lexicon = None
        self._lexicon_key = None
        self._bands, self._metrics, self._order_ids = {}, {}, {}
        self._evidence = 0
        self._queue = []
        self._busy_until = 0.0
        self._last_end = -1e9
        self._brief_due = False
        self._track = None                   # previous values for transition detection
        self._idle_since = None
        self._idle_said = {}
        self._idle_last = -1e9
        self._muted = {}
        self._pending = None
        self._last_asset = None              # (asset id, time) last asset talked about
        self._immersed = 0
        self._llm_warming = None
        self._briefed, self._briefed_at = None, -1e9
        self._arrived = None                 # asset whose arrival line was spoken (its result line is then shorter)
        self._history = {}                   # asset id → deque of (time, value): what the readings did lately
        self._details = {}                   # asset id → {"check", "task"} from the asset card, once seen
        self._evidence_ids = []              # evidence photo ids of this mission, in order
        self._last_turn = None               # (intent, slots, time) of the last thing the operator asked
        self._task = None                    # the multi-step task the assistant is running, if any
        self._vary_n = {}                    # rotation of short confirmations
        self._speeds = deque(maxlen=400)     # robot speed while moving, for time estimates
        self._warned = set()                 # assets a predictive warning was given for, this mission
        self._predict_checked = -1e9
        self._basis = None                   # (kind, data, time) behind the last answer, for "how sure are you?"

        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=3, thread_name_prefix="assistant-tts")
        self._chunk_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="assistant-voice")
        self._stt_pool = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="assistant-stt")
        self._sentences = {}                 # spoken sentence → (samples, rate), most recent 240
        self._tts = None
        self._tts_lock = threading.Lock()
        self._vad = None
        self.ambient = None                  # loudness of the hall (dBFS) learned from earlier microphone turns
        self._stt = None
        self._stt_warm = False
        self._stt_lock = threading.Lock()
        self._voice_index = None
        self._index_lock = threading.Lock()
        self._inflight = {}
        self._mp3 = None
        self.tts_engine = None               # "kokoro", "piper" or "off" once loaded
        self.stt_model = None

    # ================================================================================== observing

    def observe(self, msg) -> None:
        """Feed every JSON message from the robot node (dict, or the raw line)."""
        if isinstance(msg, (bytes, bytearray, str)):
            try:
                msg = json.loads(msg)
            except ValueError:
                return
        if not isinstance(msg, dict):
            return
        kind = msg.get("t")
        if self._own_insights:
            self.insights.observe(msg)
        try:
            if kind == "state":
                self._on_state(msg)
            elif kind == "event":
                self._on_event(msg)
            elif kind == "site":
                self._on_site(msg)
            elif kind == "mission":
                self._on_mission(msg)
            elif kind == "report":
                self._on_report(msg)
            elif kind == "snapshot":
                self._evidence += 1
                if msg.get("id"):
                    self._evidence_ids.append(str(msg["id"]))
            elif kind == "robot":
                self._online = bool(msg.get("online", True))
                if not self._online:
                    self.state, self._track, self._queue = None, None, []
            elif kind == "stats" and "immersed" in msg:
                immersed = int(msg.get("immersed") or 0)
                if immersed > self._immersed == 0:
                    self.brief()
                self._immersed = immersed
        except Exception:
            log.exception("assistant could not process a %s message", kind)

    def _on_site(self, msg):
        changed = not self.site or self.site.get("id") != msg.get("id")
        self.site = {k: v for k, v in msg.items() if k != "map"}
        for cp in msg.get("checkpoints") or []:
            if cp.get("metric"):
                self._metrics[cp["id"]] = cp["metric"]
        if changed:
            self._lexicon = None
            self._brief_due = True
            self._schedule_site_prewarm()

    def _on_mission(self, msg):
        self.report = None
        self.events.clear()
        self._evidence = 0
        self._evidence_ids = []
        self._warned = set()
        self._history = {}                   # readings restart with the mission (the robot resets its assets)
        if self._task and self._task.get("kind") != "watch":
            self._task = None
        self._order_ids = {}
        self._track = None
        self._idle_since, self._idle_said, self._pending = None, {}, None
        self._queue = [line for line in self._queue if line.priority >= 3]
        self._brief_due = True

    def _on_event(self, msg):
        text = str(msg.get("text", ""))
        self.events.append((msg.get("ts", 0), msg.get("level", "info"), text))
        m = re.match(r"(WO-\d+) opened · (.+?) · ", text)
        if m:
            self._order_ids[m.group(2)] = m.group(1)
        m = re.match(r"(?:Checkpoint \d+/\d+|Asset check) · (.+?) · (.+?) (-?\d[\d.]* \S+)", text)
        if m and self.state:
            for asset in self.state.get("assets") or []:
                if asset.get("label") == m.group(1):
                    self._metrics.setdefault(asset["id"], m.group(2))

    def _on_report(self, msg):
        self.report = msg
        findings = int(msg.get("anomalies", 0))
        text = "Mission complete: %s, %s, %s. The report is ready. Shall I open it?" % (
            _plural(int(msg.get("checkpoints", 0)), "checkpoint"), _plural(findings, "finding"), _metres(msg.get("distance", 0)))
        self._say("complete", text, priority=2, ttl=40, pending=("report", {}))

    def _on_state(self, st):
        previous = self.state
        self.state = st
        self._state_at = self.clock()
        self._online = True
        if previous is None or previous.get("site") != st.get("site") or len(previous.get("assets") or []) != len(st.get("assets") or []):
            self._track = None
            if previous is not None and previous.get("site") != st.get("site"):
                self._bands, self._lexicon = {}, None
        self._learn(st)
        self._record(st)
        track = self._snapshot_track(st)
        if self._track is not None:
            try:
                self._transitions(self._track, track, st)
            except Exception:
                log.exception("guidance transition failed")
        self._track = track
        if self._task is not None:
            try:
                self._task_tick(st)
            except Exception:
                log.exception("assistant task failed")
                self._task = None
        try:
            self._predictive(st)
        except Exception:
            log.exception("predictive guidance failed")
        if self._brief_due and self.site and self.site.get("id") == st.get("site") and st.get("phase") != "STANDBY":
            self._brief_due = False
            self._brief_lines(first=True)
        self._idle_check(st)

    def _record(self, st):
        """Keep about two minutes of every asset's readings, for trend questions."""
        now = self.clock()
        if (st.get("spd") or 0) > 0.3:
            self._speeds.append(float(st["spd"]))
        for asset in st.get("assets") or []:
            m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(asset.get("value") or ""))
            if not m:
                continue
            series = self._history.setdefault(asset["id"], deque(maxlen=300))
            if series and now - series[-1][0] < 0.25:
                continue
            series.append((now, float(m.group(1))))

    def _learn(self, st):
        card = st.get("card") or {}
        if card.get("open") and card.get("id") and (card.get("check") or card.get("task")):
            self._details[card["id"]] = {"check": card.get("check") or "", "task": card.get("task") or ""}
        if card.get("open") and card.get("instrument") and card.get("status") != 2:
            if card.get("band"):
                self._bands[card["id"]] = card["band"]
            if card.get("metric"):
                self._metrics[card["id"]] = card["metric"]
            if card.get("orderId"):
                self._order_ids[card.get("label", "")] = card["orderId"]
        verdict = st.get("verdict") or ""
        m = re.match(r"(?:Within band|OUT OF BAND) (.+?)(?: · |$)", verdict)
        if m and st.get("target"):
            for asset in st.get("assets") or []:
                if asset.get("label") == st["target"]:
                    self._bands[asset["id"]] = m.group(1)

    @staticmethod
    def _snapshot_track(st):
        alert = st.get("alert") or {}
        return {
            "phase": st.get("phase"), "mode": st.get("mode"), "cp": st.get("cp"),
            "alert": alert.get("state") if alert.get("active") else None, "alert_id": alert.get("id") if alert.get("active") else None,
            "cps": [c.get("s", 0) for c in st.get("cps") or []],
            "orders": {a["id"]: a.get("o", 0) for a in st.get("assets") or []},
        }

    # ----------------------------------------------------------------------- guidance from state

    def _transitions(self, was, now, st):
        assets = st.get("assets") or []
        alert = st.get("alert") or {}
        route = st.get("route") or st.get("total") or 0
        alert_asset = self._alert_asset_id(st)

        # incident
        if now["alert"] != was["alert"] or now["alert_id"] != was["alert_id"]:
            stage = now["alert"]
            crew = alert.get("crew") or "the response crew"
            name = alert.get("asset") or "the asset"
            if stage == "ACTIVE":
                title = str(alert.get("title") or "")
                problem = title.split(" · ", 1)[1] if " · " in title else ""
                value = alert.get("value", "")
                m = re.match(r"(-?\d+(?:\.\d+)?)\s*(.*)", value)
                if m:
                    value = "%d %s" % (round(float(m.group(1))), m.group(2))
                what = "%s at %s" % (problem, name) if problem else "%s, %s %s" % (name, _lower_first(alert.get("metric") or "reading"), value)
                self._queue = []
                self._say("alert", "Critical alert: %s. Do you acknowledge? Say yes, or press A." % what, priority=3, ttl=40, pending=("ack", {}), tag=alert_asset)
            elif stage == "ACKNOWLEDGED":
                took = alert.get("responseSec") or 0
                lead = "Acknowledged in %s." % _duration_text(took) if took >= 1 else "Alert acknowledged."
                self._say("acked", "%s Shall I dispatch %s?" % (lead, _lower_first(crew) if crew.startswith("the ") else crew), priority=2, ttl=25, pending=("dispatch", {}))
            elif stage == "DISPATCHED":
                eta = int(alert.get("eta") or 0)
                self._drop("acked")
                self._say("dispatched", "%s dispatched, arriving in %s." % (crew, _duration_text(eta)) if eta else "%s dispatched." % crew, priority=2, ttl=12)
            elif stage == "ON SCENE":
                note = (alert.get("note") or "").split(". ")[0].rstrip(".")
                self._drop("dispatched")
                self._say("onscene", "%s on scene. %s." % (crew, note) if note else "%s on scene. The robot is verifying the reading." % crew, priority=2, ttl=12)
            elif stage == "RESOLVED" and was["alert"] not in (None, "RESOLVED"):
                self._drop("onscene")
                self._say("closed", "Incident closed: %s verified at %s." % (name, alert.get("value", "a normal reading")), priority=2, ttl=25)

        # checkpoints
        for i, (before, after) in enumerate(zip(was["cps"], now["cps"])):
            if before == after or i >= len(assets):
                continue
            asset = assets[i]
            label = asset.get("label", "")
            value = (st.get("cps") or [])[i].get("v") or asset.get("value", "")
            place = "Checkpoint %d, %s" % (i + 1, label) if i < route else label
            if after == 2 and st.get("mode") == "MANUAL" and not (i == self._index(alert_asset) and self._alert_live(st)):
                self._say("arrive", "%s. Scanning, hold still." % place, priority=1, ttl=3.5, tag=asset["id"])
            elif after == 3:
                announced = self._arrived == asset["id"]
                self._drop("arrive")
                self._drop("result")
                # the robot on its own patrol reports by asset name; an operator driving also hears which checkpoint it was
                self._say("result", "%s: %s, within band." % (label if announced or st.get("mode") == "AUTO" else place, value), priority=1, ttl=7, chain=True)
            elif after == 6:
                self._say("outofband", "%s is out of band at %s. Shall I open a work order?" % (label, value), priority=2, ttl=25, tag=asset["id"],
                          pending=("workorder", {"asset": asset["id"]}))

        # maintenance work orders
        for asset in assets:
            before, after = was["orders"].get(asset["id"], 0), now["orders"].get(asset["id"], 0)
            if before == after:
                continue
            label = asset.get("label", "")
            if asset["id"] == alert_asset and after == 4 and before == 0:
                continue        # closed by the incident response, already announced
            order = self._order_ids.get(label) or ((st.get("card") or {}).get("orderId") if (st.get("card") or {}).get("id") == asset["id"] else "") or "Work order"
            if after == 1 and before in (0, 4):
                self._say("wo1", "%s opened on %s. Shall I start the service?" % (order, label), priority=2, ttl=25, pending=("service", {"asset": asset["id"]}))
            elif after == 1 and before == 3:
                self._say("wo1", "%s is still out of band after service. Shall I repeat the service?" % label, priority=2, ttl=25, pending=("service", {"asset": asset["id"]}))
            elif after == 2:
                self._drop("wo1")
                self._say("wo2", "Service started on %s, about 10 seconds." % label, priority=2, ttl=8)
            elif after == 3:
                near = self._distance(asset, st) <= 12
                self._say("wo3", "Service complete on %s. %s" % (label, "Shall I verify the repair?" if near else "Shall I send the robot to verify it?"),
                          priority=2, ttl=30, pending=("verify", {"asset": asset["id"]}), tag=asset["id"])
            elif after == 4:
                self._drop("wo3")
                self._say("wo4", "%s verified at %s. Work order closed." % (label, asset.get("value", "")), priority=2, ttl=25)

        # end of the round
        if now["phase"] == "RETURN" and was["phase"] != "RETURN":
            if st.get("mode") == "MANUAL":
                self._say("return", "All checkpoints inspected. Shall I take the robot back to the dock?", priority=1, ttl=30, pending=("dock", {}))
            else:
                self._say("return", "All checkpoints inspected. Returning to dock.", priority=1, ttl=12)

    def _idle_check(self, st):
        """Robot standing still under manual control with work left: offer the next step (timed by the robot's own clock)."""
        ts = (st.get("ts") or 0) / 1000.0
        idle = (st.get("mode") == "MANUAL" and st.get("phase") in ("TRANSIT", "RETURN") and not st.get("paused") and abs(st.get("spd") or 0) < 0.08
                and not self._alert_live(st) and not str(st.get("status", "")).startswith("Driving to"))
        if not idle or not self.guide_on:
            self._idle_since = None
            return
        if self._idle_since is None:
            self._idle_since = ts
            return
        key = (st.get("phase"), st.get("cp"))
        said = self._idle_said.get(key, 0)
        wait = self.IDLE_AFTER if said == 0 else self.IDLE_REPEAT
        quiet_for = self.clock() - max(self._last_end, self._busy_until)
        if ts - self._idle_since < wait or said >= 2 or quiet_for < 8 or any(line.kind != "idle" for line in self._queue):
            return
        self._idle_since = ts
        self._idle_said[key] = said + 1
        if st.get("phase") == "RETURN":
            self._say("idle", "All checkpoints are done. Shall I take the robot back to the dock?", priority=1, ttl=15, pending=("dock", {}))
            return
        nxt = self._next_checkpoint(st)
        if nxt is None:
            return
        i, asset = nxt
        self._say("idle", "Next is checkpoint %d, %s, %s %s. Shall I take the robot there?" % (i + 1, asset.get("label", ""), _metres(self._distance(asset, st)), self._bearing(asset)),
                  priority=1, ttl=15, pending=("goto", {"asset": asset["id"]}))

    def brief(self):
        """Queue the two-line briefing (call when a headset enters the control room; also runs at each mission start)."""
        if self.state and self.site:
            self._brief_lines(first=False)
        else:
            self._brief_due = True

    def _brief_lines(self, first):
        st, site = self.state, self.site
        if not st or not site or self._is_muted("brief"):
            return
        self._drop("brief")
        total = st.get("total") or 0
        key = (site.get("id"), site.get("mission"))
        if not first or self._briefed != key or self.clock() - self._briefed_at > 20:
            self._say("brief", "%s on a digital twin of %s, %s." % (site.get("mission") or "Inspection patrol", site.get("name") or "the site", _plural(total, "checkpoint")),
                      priority=1, ttl=30)
        self._briefed, self._briefed_at = key, self.clock()
        text, pending = self._next_action(st, brief=True)
        self._say("brief", text, priority=1, ttl=30, chain=True, pending=pending)

    def _say(self, kind, text, priority=1, ttl=20.0, chain=False, pending=None, tag=None, commands=None, force=False, ui=None, on_spoken=None):
        task = self._task
        if task is not None and kind != "task":
            if kind in task.get("mute", ()):
                return None                      # the task reports this itself
            if kind in task.get("report", ()):
                force = True                     # what the operator asked to be told about
        if (not self.guide_on and not force) or self._is_muted(kind):
            return None
        line = _Line(kind=kind, text=text, priority=priority, created=self.clock(), ttl=ttl, chain=chain, pending=pending, tag=tag, commands=commands,
                     ui=ui, on_spoken=on_spoken)
        self._queue.append(line)
        if self.speech and text:
            line.task = self._background(self._line_audio(line))
        if task is not None and kind in task.get("report", ()) and task.get("kind") == "watch":
            self._task = None                    # the patrol found something: the watch has done its job
        return line

    async def _line_audio(self, line):
        try:
            line.audio, line.ms = await self.speak(line.text)
        except Exception as error:
            log.warning("guidance audio failed: %s", error)

    def _drop(self, kind):
        self._queue = [line for line in self._queue if line.kind != kind]

    def _is_muted(self, kind):
        until = self._muted.get(kind)
        return until is not None and self.clock() < until

    def set_guide(self, on: bool) -> None:
        self.guide_on = bool(on)
        if not self.guide_on:
            self._queue = []
            self._idle_since = None

    def set_listening(self, on: bool) -> None:
        """Optional: the gateway may call this while a microphone is open, so guidance waits for the operator."""
        self.listening = bool(on)

    def guide(self):
        """Next guidance line as a Reply, or None. Call about twice a second."""
        now = self.clock()
        if not self.guide_on:
            self._queue = [line for line in self._queue if line.kind == "task"]     # a task the operator asked for still reports
        self._queue = [line for line in self._queue if now - line.created <= line.ttl or line.held_since is not None]
        ready = [line for line in self._queue if line.not_before <= now]
        if not ready or self.listening or now < self._busy_until:
            return None
        top = max(line.priority for line in ready)
        line = next(line for line in ready if line.priority == top)
        gap = 0.3 if line.priority >= 3 else self.IMPORTANT_GAP if line.priority == 2 else self.CHAIN_GAP if line.chain else self.ROUTINE_GAP
        if now - self._last_end < gap:
            return None
        if line.audio is None and line.task is not None and not line.task.done():
            if line.held_since is None:
                line.held_since = now
            if now - line.held_since < (1.5 if line.priority >= 3 else 3.0):
                return None     # its audio is being synthesised; next poll
        self._queue.remove(line)
        ms = line.ms or (_estimate_ms(line.text) if line.text else 0)
        self._busy_until = now + ms / 1000.0
        self._last_end = self._busy_until
        if line.pending:
            self._pending = (line.pending[0], dict(line.pending[1]), now + ms / 1000.0 + 30)
            if line.pending[1].get("asset"):
                self._last_asset = (line.pending[1]["asset"], now + ms / 1000.0)
        if line.kind == "arrive":
            self._arrived = line.tag
        if line.tag and self._asset(line.tag):
            self._last_asset = (line.tag, now + ms / 1000.0)
        if line.on_spoken is not None:
            try:
                line.on_spoken(now)
            except Exception:
                log.exception("task step failed")
        self.stats["guide"] += 1
        return Reply(text=line.text, audio=line.audio, ms=ms, intent="guide:" + line.kind, role="guide", priority=line.priority,
                     expect=bool(line.pending) and "?" in line.text, commands=list(line.commands or []), ui=list(line.ui or []))

    # ================================================================================ state access

    def _live(self):
        """Current state, or None when the robot is offline or silent."""
        if self.state is None or not self._online:
            return None
        if self.STALE_AFTER and self._state_at is not None and self.clock() - self._state_at > self.STALE_AFTER:
            return None
        return self.state

    @staticmethod
    def _alert_live(st):
        alert = (st or {}).get("alert") or {}
        return alert if alert.get("active") and alert.get("state") != "RESOLVED" else None

    def _alert_asset_id(self, st):
        alert = (st or {}).get("alert") or {}
        if not alert.get("active"):
            return None
        for asset in st.get("assets") or []:
            if asset.get("label") == alert.get("asset"):
                return asset["id"]
        return None

    def _asset(self, aid, st=None):
        for asset in (st or self.state or {}).get("assets") or []:
            if asset["id"] == aid:
                return asset
        return None

    def _index(self, aid, st=None):
        for i, asset in enumerate((st or self.state or {}).get("assets") or []):
            if asset["id"] == aid:
                return i
        return -1

    def _selected_id(self, st):
        card = (st or {}).get("card") or {}
        if card.get("open") and card.get("id"):
            return card["id"]
        for asset in (st or {}).get("assets") or []:
            if asset.get("sel"):
                return asset["id"]
        return None

    def _distance(self, asset, st):
        """Metres from the robot to the asset's inspection point (straight line)."""
        card = st.get("card") or {}
        if card.get("open") and card.get("id") == asset["id"] and card.get("dist") is not None:
            return float(card["dist"])
        if self.site and self.site.get("id") == st.get("site"):
            for cp in self.site.get("checkpoints") or []:
                if cp["id"] == asset["id"]:
                    return math.hypot(cp["x"] - st.get("x", 0), cp["z"] - st.get("z", 0))
        return max(0.0, float(asset.get("d") or 0) - 2.5)

    @staticmethod
    def _bearing(asset):
        az = float(asset.get("az") or 0)
        if abs(az) <= 30:
            return "ahead"
        if abs(az) >= 150:
            return "behind you"
        return "to your right" if az > 0 else "to your left"

    def _next_checkpoint(self, st):
        assets, cps, route = st.get("assets") or [], st.get("cps") or [], st.get("route") or st.get("total") or 0
        cp = st.get("cp", 0)
        if st.get("phase") in ("TRANSIT", "INSPECT") and 0 <= cp < min(route, len(assets)) and cps[cp].get("s", 0) < 3 and st.get("phase") == "TRANSIT":
            return cp, assets[cp]
        for i in range(min(route, len(assets), len(cps))):
            if cps[i].get("s", 0) < 3 and not (st.get("phase") == "INSPECT" and i == cp):
                return i, assets[i]
        return None

    def _lex(self, st):
        assets = (st or {}).get("assets") or []
        if not assets and self.site:
            assets = [{"id": cp["id"], "label": cp.get("label", cp["id"])} for cp in self.site.get("checkpoints") or []]
        key = tuple(a["id"] for a in assets)
        if self._lexicon is None or self._lexicon_key != key:
            self._lexicon, self._lexicon_key = _Lexicon(assets), key
        return self._lexicon

    def _band(self, aid):
        if aid in self._bands:
            return self._bands[aid]
        rec = self.insights._assets.get(aid) if self.insights is not None else None
        if rec is not None and rec.lo is not None and rec.hi is not None:
            return "%s–%s %s" % (_fmt_num(rec.lo), _fmt_num(rec.hi), rec.unit)
        return None

    def _metric(self, aid, st):
        card = (st or {}).get("card") or {}
        if card.get("open") and card.get("id") == aid and card.get("metric"):
            return card["metric"]
        return self._metrics.get(aid)

    def _out_of_band(self, st):
        live = self._alert_live(st)
        skip = self._alert_asset_id(st) if live else None
        return [a for a in st.get("assets") or [] if a.get("s") == 1 and a["id"] != skip]

    def _site_name(self):
        return (self.site or {}).get("name") or "the site"

    def _short(self, st, aid):
        lex = self._lex(st)
        i = self._index(aid, st)
        return lex.short.get(i) or (self._asset(aid, st) or {}).get("label", "asset").lower()

    # ================================================================================== answering

    async def ask(self, text: str, source: str = "text", speak: bool | None = None) -> Reply:
        """Answer a question or carry out an instruction given in words."""
        started = time.perf_counter()
        self.stats["asked"] += 1
        self._idle_since = None
        offered = self._pending
        try:
            reply = self._answer(text or "", source)
        except Exception:
            log.exception("assistant failed on %r", text)
            reply = Reply(text="I could not process that. Please try again.", intent="error")
        if source == "handsfree" and reply.intent in ("unknown", "empty"):
            # the microphone opened by itself after a question: words that are not for the assistant are left alone
            reply = Reply(text="", intent="ignored")
        if reply.intent == "unknown":
            self.stats["unknown"] += 1
            if self.llm_url:
                answer = await self._llm(text)
                if answer:
                    reply.text, reply.intent = answer, "llm"
                    self.stats["llm"] += 1
        if self._pending is not None and self._pending is not offered and "?" in reply.text:
            reply.expect = True
        if reply.intent != "repeat" and reply.text:
            self.last_reply = reply
        if reply.commands:      # the answer already covers what the robot is about to report
            for part in reply.intent.split("+"):
                for kind in _SUPPRESS.get(part, ()):
                    self._muted[kind] = self.clock() + 8
        if self.speech if speak is None else speak:
            try:
                reply.audio, reply.ms = await self.speak(reply.text)
            except Exception as error:
                log.warning("speech synthesis failed: %s", error)
                reply.audio, reply.ms = None, _estimate_ms(reply.text)
        else:
            reply.ms = _estimate_ms(reply.text)
        now = self.clock()
        self._busy_until = max(self._busy_until, now + reply.ms / 1000.0)
        self._last_end = max(self._last_end, self._busy_until - self.ROUTINE_GAP + 1.5)   # guidance may follow an answer after 1.5 s
        log.info("ask (%s, %.0f ms) %r → [%s] %s", source, (time.perf_counter() - started) * 1000, text, reply.intent, reply.text)
        return reply

    def _answer(self, text, source):
        st = self._live()
        q = _normalise(text, self._lex(st).words if (st or self.site) else ())
        if not q:
            return Reply(text=FIXED["empty_voice" if source in ("voice", "handsfree") else "empty_text"], intent="empty")
        ctx = {"st": st, "q": q, "sel": None, "alert": None, "asset": None, "went": None, "blocked": False, "following": []}
        parts = [q]
        pieces = [p.strip() for p in _CONJUNCTION.split(q) if p.strip()]
        if re.match(r"(?:compare|difference between|between|inspect|scan|reinspect|recheck)\b", q) or _RX["task_watch"].search(q) or _RX["task_walk"].search(q) or _sweep_request(q):
            pieces = [q]
        if 1 < len(pieces) <= 3:
            parsed = [self._parse(p, ctx) for p in pieces]
            distinct = {(name, slots.get("asset") if name == "asset" else None) for name, slots in parsed}
            if all(name != "unknown" for name, _ in parsed) and len(distinct) == len(parsed):
                parts = pieces
                ctx["plan"] = [name for name, _ in parsed]
        replies = []
        for k, part in enumerate(parts):
            intent, slots = self._parse(part, ctx)
            ctx["q"] = part
            ctx["following"] = ctx.get("plan", [])[k + 1:]
            task = self._task
            if intent == "estop" and task is not None:
                self._end_task()
            awaited = task.get("await") if task is not None and task.get("kind") == "walk" else None
            if awaited and intent == "decline":
                reply = self._walk_continue(Reply(text="Skipped.", intent="decline"), st)
            else:
                reply = self._respond(intent, slots, ctx)
                reply.intent = reply.intent or intent
                if awaited and reply.intent == awaited and self._task is task:
                    reply = self._walk_continue(reply, st)
            replies.append(reply)
            if slots.get("asset"):
                ctx["asset"] = slots["asset"]
        if len(replies) == 1:
            return replies[0]
        merged = Reply(intent="+".join(r.intent for r in replies))
        for reply in replies:
            merged.commands += [c for c in reply.commands if not (c.get("cmd") == "select" and c in merged.commands)]
            merged.ui += [u for u in reply.ui if u not in merged.ui]
        merged.text = " ".join(r.text for r in replies if r.text)
        return merged

    # ------------------------------------------------------------------------------------ parsing

    def _find_asset(self, q, st, ctx, pronouns=True):
        """Asset the sentence refers to → (asset id, how) or (None, None)."""
        if not st:
            return None, None
        assets = st.get("assets") or []
        route = st.get("route") or st.get("total") or 0
        m = re.search(r"\b(?:checkpoint|stop|waypoint) (?:number )?(\d{1,2})\b", q)
        if m and 1 <= int(m.group(1)) <= min(route, len(assets)):
            return assets[int(m.group(1)) - 1]["id"], "checkpoint"
        m = re.search(r"\b(%s) (?:checkpoint|stop|waypoint|one)\b" % "|".join(_ORDINALS), q)
        if m and _ORDINALS[m.group(1)] <= min(route, len(assets)):
            return assets[_ORDINALS[m.group(1)] - 1]["id"], "checkpoint"
        if re.search(r"\blast (?:checkpoint|stop|waypoint)\b", q) and route:
            return assets[min(route, len(assets)) - 1]["id"], "checkpoint"
        if re.search(r"\bnext (?:checkpoint|stop|waypoint|one|asset|target|location)\b|\bthe next\b", q):
            nxt = self._next_checkpoint(st)
            if nxt:
                return nxt[1]["id"], "next"
        selected = ctx.get("sel") or self._selected_id(st)
        target = None
        if st.get("target"):
            target = next((a["id"] for a in assets if a.get("label") == st["target"]), None)
        prefer = [x for x in (ctx.get("asset"), selected, self._alert_asset_id(st), target) if x]
        prefer += [a["id"] for a in sorted(assets, key=lambda a: a.get("d") or 0)]
        found = self._lex(st).find(q, prefer)
        if found:
            return assets[found[0]]["id"], "name"
        if not pronouns:
            return None, None
        recent = self._last_asset[0] if self._last_asset and self.clock() - self._last_asset[1] < 45 and self._asset(self._last_asset[0], st) else None
        if _PRONOUN_HERE.search(q):
            ref = ctx.get("asset") or selected or recent
            if ref:
                return ref, "pronoun"
        if _PRONOUN_IT.search(q):
            ref = ctx.get("asset") or recent or selected
            if ref:
                return ref, "pronoun"
        return None, None

    def _implied_asset(self, st, ctx):
        """Asset meant when none is named: the selection, then the asset under inspection or alert."""
        if not st:
            return None
        if ctx.get("asset") or ctx.get("sel"):
            return ctx.get("asset") or ctx.get("sel")
        if self._last_asset and self.clock() - self._last_asset[1] < 45 and self._asset(self._last_asset[0], st):
            return self._last_asset[0]
        selected = self._selected_id(st)
        if selected:
            return selected
        live = self._alert_asset_id(st) if self._alert_live(st) else None
        if live:
            return live
        if st.get("phase") == "INSPECT" and st.get("target"):
            return next((a["id"] for a in st.get("assets") or [] if a.get("label") == st["target"]), None)
        return None

    def _find_site(self, q):
        ids = list((self.site or {}).get("siteIds") or _SITE_NAMES)
        names = list((self.site or {}).get("siteNames") or [])
        for k, sid in enumerate(ids):
            pattern = _SITE_NAMES.get(sid, "")
            if k < len(names):
                pattern = (pattern + "|" if pattern else "") + re.escape(names[k].lower())
            if pattern and re.search(r"\b(?:%s)\b" % pattern, q):
                return sid, (names[k] if k < len(names) else sid)
        if re.search(r"\b(?:next|another|other|different) (?:site|scene|scenario|location|sector|facility)\b", q):
            return "next", "the next site"
        return None, None

    def _parse(self, q, ctx):
        """Normalised sentence → (intent, slots)."""
        st = ctx["st"]
        has = lambda name: _RX[name].search(q) is not None   # noqa: E731
        slots = {}

        if self._task is not None and (has("cancel_task") or re.fullmatch(r"(?:stop|stop it|stop that|stop now|cancel|cancel it|cancel that|abort)", q)):
            return "cancel_task", slots
        for name in ("confirm", "decline"):
            if has(name):
                return name, slots
        if has("estop"):
            return "estop", slots
        if has("hush"):
            return "hush", slots
        if has("resume") and ctx["st"] is not None and ctx["st"].get("paused"):
            return "resume", slots
        if has("task_walk"):
            return "task_walk", slots
        if has("task_watch"):
            return "task_watch", slots
        if _sweep_request(q):
            return "task_sweep", slots
        if re.match(r"(?:inspect|scan|reinspect|re inspect|check|recheck)\b", q) and st is not None:
            several = self._lex(st).find_all(q)
            if len(several) >= 2:
                return "task_sweep", {"targets": [(st.get("assets") or [])[i]["id"] for i in several]}
        for name in ("sector", "where_ai", "integration", "roadmap"):
            if has(name):
                return name, slots
        for name in ("quiet", "unquiet", "repeat"):
            if has(name):
                return name, slots
        aid, how = self._find_asset(q, st, ctx)

        # follow-ups: "and the valve?", "what about the tank", "do the same for the gallery", "the dock too"
        last = self._last_turn if self._last_turn and self.clock() - self._last_turn[2] < 120 else None
        if last and aid and how == "name" and (_FOLLOW_QUESTION.search(q) or _FOLLOW_SAME.search(q)):
            found = self._lex(st).find(q, [aid])
            rest = q.replace(found[2], " ") if found else q
            rest = re.sub(r"\b(?:and|what|about|how|the|same|for|do|with|thing|too|as|well|also|then|now|that|it|please|one|is|of|its|s)\b", " ", rest).split()
            if not rest:
                intent, previous = last[0], dict(last[1])
                if _FOLLOW_SAME.search(q) and intent in _ANSWER_ACTIONS + _ANSWER_QUESTIONS:
                    return intent, dict(previous, asset=aid, how="name")
                if intent in _ANSWER_QUESTIONS:
                    return intent, dict(previous, asset=aid, how="name")
                return "asset", {"asset": aid, "how": "name", "focus": "reading"}

        if has("ai_how"):
            return "ai_how", slots
        if has("reality") and re.search(r"\b(?:ai|artificial intelligence|machine learning|analytics|predictions?|forecasts?|vision|detections?|smart)\b", q):
            return "ai_real", slots
        if has("confidence"):
            return "confidence", slots
        if has("vision"):
            return "vision", slots
        if has("risk"):
            return "risk", slots
        if has("predict"):
            return "predict", {"asset": aid, "how": how}
        if has("changes"):
            return "changes", slots
        if has("health") and not re.search(r"\b(?:robot|rover|battery)\b", q):
            return "health", {"asset": aid if how in ("name", "checkpoint", "pronoun") else None, "how": how}
        if has("pano_full"):
            return "pano", {"mode": "full"}
        if has("pano_front") and (not re.search(r"\bnormal\b", q) or (st or {}).get("pano") == "full"):
            return "pano", {"mode": "front"}
        if has("explain") and not (has("what_happened") and not aid and not re.match(r"(?:why|how come|but why|and why)$", q)):
            return "explain", {"asset": aid, "how": how, "meaning": bool(re.search(r"\bmean", q))}
        if has("eta_mission"):
            return "eta_mission", slots
        if has("trend") and not has("task_watch") and not re.match(r"(?:hold|stay|keep)\b", q) and not (re.search(r"\b(?:robot|rover)\b", q) and how != "name"):
            return "trend", {"asset": aid, "how": how}
        if has("compare"):
            return "compare", {}

        if has("incident_trigger") and not _QUESTION.match(q):
            return "incident_trigger", slots
        if has("incident_clear"):
            return "incident_clear", slots
        if has("commercial"):
            return "commercial", slots
        if has("reality") and not (aid and how == "name"):
            return "reality", slots
        for name in ("identity", "controls", "help", "about"):
            if has(name):
                slots["topic"] = q
                return name, slots
        if has("briefing"):
            return "briefing", slots

        # another site: needs a verb, the word site, or the bare name
        sid, sname = self._find_site(q)
        if sid and not (aid and how == "name") and (re.search(r"\b%s\b" % _SITE_VERB, q) or re.search(r"\b(?:site|scene|scenario|sector)\b", q) or len(q.split()) <= 3):
            if not re.search(r"\bwhere|\bwhich|\bwhat\b", q):
                return "site", {"site": sid, "name": sname}

        if has("sitrep"):
            return "status", slots
        if has("report"):
            return "report", slots
        if has("ack") and not (has("controls")):
            return "ack", slots
        if has("dispatch"):
            return "dispatch", slots
        if has("what_happened"):
            return "what_happened", slots
        if has("advise"):
            return "advise", slots
        if has("pause"):
            return "pause", slots
        if has("stop"):
            return "stop", slots
        if has("restart"):
            return "restart", slots
        if has("dock") and not re.search(r"\b(?:about|inspect|scan|select|show|reading|status|where is|how far)\b", q):
            return "dock", {"force": bool(re.search(r"\b(?:anyway|regardless|force|override|confirm)\b", q))}
        if has("auto") and not (aid and how in ("name", "checkpoint")):
            return "auto", slots
        if has("manual"):
            return "manual", slots
        if has("deselect"):
            return "deselect", slots

        # views can ride along with an asset ("show me the tank on thermal")
        view = "thermal" if has("view_thermal") else "uav" if has("view_uav") else "ptz" if has("view_ptz") else None

        # things done to an asset
        for name in _ASSET_VERBS:
            if not has(name):
                continue
            if name == "workorder" and (_QUESTION.match(q) and not re.search(r"\b(?:open|raise|create|log|file|issue|make|new|start)\b", q)):
                name = "wo_status"
            offline = st is None and not re.search(r"\b(?:thermal|map|drone|camera|view|site|police|civil|refinery|report)\b", q)
            if name == "goto":
                if not (aid or offline or re.search(r"\b(?:there|closer)\b", q)):
                    continue
            if name == "locate" and not (aid or offline):
                continue
            if name == "select":
                if not (aid or offline) or (how == "pronoun" and view):
                    continue
                if _QUESTION.match(q) and not re.match(r"(?:show|give) me\b", q) and not re.match(r"^(?:show|select|pick|choose|open|view|see)\b", q):
                    continue
            if name == "photo" and re.search(r"\bhow\b", q):
                continue
            slots = {"asset": aid, "how": how}
            if view and name in ("select", "goto", "inspect", "locate"):
                slots["view"] = view
            return name, slots

        if has("map_off"):
            return "map_off", slots
        if view and not re.search(r"\bwhat is\b|\bhow\b|\bwhy\b", q):
            return "view", {"view": view}
        if has("map") and not re.search(r"\bhow\b|\bwhy\b", q):
            return "map", slots
        if has("zoom_out"):
            return "zoom", {"step": -1, "big": bool(re.search(r"\b(?:all the way|fully|max|maximum|lot|way)\b", q))}
        if has("zoom_in"):
            return "zoom", {"step": 1, "big": bool(re.search(r"\b(?:all the way|fully|max|maximum|lot|way|much)\b", q))}
        if has("center"):
            return "center", slots
        m = _RX["look"].search(q)
        if m:
            return "look", {"dir": m.group(1)}

        # questions about a named asset come before the general ones
        named = aid and how in ("name", "checkpoint")
        if has("elapsed"):
            return "elapsed", slots
        if has("distance"):
            return "distance", {"asset": aid, "how": how}
        if has("crew"):
            return "crew", slots
        if named and not has("next") and not (has("attention") and re.search(r"\b(?:which|any|anything|everything|all|assets|ones|what needs)\b", q)):
            return "asset", {"asset": aid, "how": how, "focus": "full" if has("attention") and not re.match(r"(?:is|are|does)\b", q) else self._focus(q)}
        if has("next"):
            return "next", {"count": bool(re.search(r"\bhow many\b|\bremaining\b|\bleft\b|\boutstanding\b|\bwhich\b", q))}
        if has("where"):
            return "where", slots
        metric_asset = self._asset_by_metric(q, st, ctx)
        if metric_asset and not has("sensors"):
            return "asset", {"asset": metric_asset, "how": "metric", "focus": "reading"}
        if has("battery"):
            return "battery", slots
        if has("attention"):
            return "attention", slots
        if has("findings"):
            return "findings", slots
        if has("progress"):
            return "progress", slots
        if has("sensors") or self._sensor_named(q, st):
            return "sensors", {"sensor": self._sensor_named(q, st)}
        if has("robot"):
            return "robot", slots
        if aid and (how != "pronoun" or len(q.split()) <= 2 or re.search(
                r"\b(?:reading|value|level|temperature|pressure|voltage|ok|fine|normal|healthy|about|status|state|condition|band|limit|range|wrong|problem|details|info|history|log|this one|that one|selected)\b"
                r"|\b(?:what|how) is (?:it|this|that)\b|^is (?:it|this|that)\b", q)):
            return "asset", {"asset": aid, "how": how, "focus": self._focus(q)}
        if has("status"):
            return "status", slots
        if re.search(r"\b(?:reading|value|level|measurement|readings|band|limit|limits|range|trend|log|inspected)\b|^(?:is|how is) (?:it|this|that) ", q):
            implied = self._implied_asset(st, ctx)
            if implied:
                return "asset", {"asset": implied, "how": "implied", "focus": self._focus(q)}
            return "asset", {"asset": None, "focus": "reading"}
        for name in ("greeting", "thanks", "goodbye"):
            if has(name):
                return name, slots
        if re.fullmatch(r"(?:hold|wait|stop)(?: \w+)?", q):
            return "stop", slots
        return "unknown", slots

    @staticmethod
    def _focus(q):
        if re.search(r"\b(?:ok|fine|normal|healthy|good|safe|alright|all right|working|in band|within band|within limits|problem|wrong|issue)\b", q):
            return "ok"
        if re.search(r"\b(?:band|limit|limits|range|threshold|allowed|should it be|supposed to)\b", q):
            return "band"
        if re.search(r"\b(?:tell me about|about|details|describe|info|information|history|log|status|state|condition|summary|overview|what is the|situation)\b", q) and not re.search(r"\b(?:reading|value|level|temperature|pressure|voltage|vibration|charge|measurement)\b", q):
            return "full"
        return "reading"

    def _asset_by_metric(self, q, st, ctx):
        """'what is the pressure' → the asset that measures pressure, when that is unambiguous."""
        if not st:
            return None
        owners = {}
        for asset in st.get("assets") or []:
            metric = (self._metric(asset["id"], st) or "").lower()
            if not metric:
                continue
            words = metric.replace("-", " ").split()
            if metric in q:
                owners.setdefault("full", []).append(asset["id"])
            elif words and re.search(r"\b%s\b" % re.escape(words[-1]), q):
                owners.setdefault("head", []).append(asset["id"])
        for kind in ("full", "head"):
            ids = owners.get(kind) or []
            if len(ids) == 1:
                return ids[0]
            if len(ids) > 1:
                for candidate in (ctx.get("asset"), ctx.get("sel") or self._selected_id(st), self._alert_asset_id(st)):
                    if candidate in ids:
                        return candidate
                if kind == "full":
                    return ids[0]
        return None

    @staticmethod
    def _sensor_named(q, st):
        for sensor in (st or {}).get("sensors") or []:
            label = str(sensor.get("label", "")).lower()
            if label and re.search(r"\b%s\b" % re.escape(label), q):
                return sensor.get("label")
        return None

    # --------------------------------------------------------------------------------- responding

    def _respond(self, intent, slots, ctx):
        st = ctx["st"]
        handler = getattr(self, "_do_" + intent, None)
        needs_state = intent not in ("confirm", "decline", "quiet", "unquiet", "repeat", "commercial", "reality", "identity", "controls", "help", "about", "hush",
                                     "ai_how", "ai_real", "confidence", "vision", "pano",
                                     "sector", "where_ai", "integration", "roadmap",
                                     "site", "view", "map", "map_off", "greeting", "thanks", "goodbye", "unknown", "zoom", "center", "look")
        if needs_state and st is None:
            return Reply(text=FIXED["no_robot"], intent=intent)
        reply = handler(slots, ctx) if handler else self._do_unknown(slots, ctx)
        reply.intent = reply.intent or intent
        if slots.get("asset") and intent != "unknown":
            self._last_asset = (slots["asset"], self.clock())
        if reply.intent in _ANSWER_QUESTIONS + _ANSWER_ACTIONS + ("compare",) and slots.get("asset"):
            self._last_turn = (reply.intent, {k: v for k, v in slots.items() if k in ("asset", "how", "focus", "view")}, self.clock())
        return reply

    # ---- conversation

    def _do_confirm(self, slots, ctx):
        pending = self._pending
        if pending and self.clock() < pending[2]:
            self._pending = None
            reply = self._respond(pending[0], dict(pending[1]), ctx)
            reply.intent = pending[0]
            return reply
        st = ctx["st"]
        if st is not None:
            text, pending = self._next_action(st)
            if pending:
                self._pending = (pending[0], pending[1], self.clock() + 30)
            return Reply(text=text, intent="advise")
        return Reply(text=FIXED["nothing_pending"], intent="confirm")

    def _do_decline(self, slots, ctx):
        self._pending = None
        return Reply(text=FIXED["decline"])

    def _do_hush(self, slots, ctx):
        self._queue = [line for line in self._queue if line.priority >= 3]
        return Reply(text="", ui=[{"ui": "hush"}])

    def _do_estop(self, slots, ctx):
        self._queue = [line for line in self._queue if line.priority >= 3]
        self._pending = ("resume", {}, self.clock() + 120)
        return Reply(text="Robot stopped. Say resume when you are ready.", commands=[{"cmd": "mission", "s": "pause"}, {"cmd": "drive", "a": 0, "b": 0}], ui=[{"ui": "stop"}])

    def _do_resume(self, slots, ctx):
        st = ctx["st"]
        if not st.get("paused"):
            return Reply(text="The robot is not stopped.")
        mode = "autonomous patrol" if st.get("mode") == "AUTO" else "manual control"
        return Reply(text="Resuming, under %s." % mode, commands=[{"cmd": "mission", "s": "resume"}])

    def _sector_of(self, q):
        if re.search(r"civil|fire|rescue|emergency", q):
            return "civildefence"
        if re.search(r"police|security|traffic|public safety|city|cities|municipal", q):
            return "police"
        if re.search(r"energy|oil|gas|refiner|petro|utilit|power|plant", q):
            return "adnoc"
        return None

    def _do_sector(self, slots, ctx):
        return Reply(text=KNOWLEDGE["sector"].get(self._sector_of(ctx["q"]), KNOWLEDGE["sector_all"]))

    def _do_where_ai(self, slots, ctx):
        return Reply(text=KNOWLEDGE["where_ai"])

    def _do_integration(self, slots, ctx):
        return Reply(text=KNOWLEDGE["integration"])

    def _do_roadmap(self, slots, ctx):
        return Reply(text=KNOWLEDGE["roadmap"])

    def _do_quiet(self, slots, ctx):
        self.set_guide(False)
        return Reply(text=FIXED["quiet"], ui=[{"ui": "guide", "on": False}])

    def _do_unquiet(self, slots, ctx):
        self.set_guide(True)
        return Reply(text=FIXED["unquiet"], ui=[{"ui": "guide", "on": True}])

    def _do_repeat(self, slots, ctx):
        if self.last_reply is None:
            return Reply(text=FIXED["nothing_to_repeat"])
        return Reply(text=self.last_reply.text, intent="repeat")

    def _do_greeting(self, slots, ctx):
        st = ctx["st"]
        if st is None:
            return Reply(text="Live Ops assistant ready. " + FIXED["no_robot"])
        return Reply(text="Live Ops assistant ready. " + self._status_text(st))

    def _do_thanks(self, slots, ctx):
        return Reply(text=FIXED["welcome"])

    def _do_goodbye(self, slots, ctx):
        return Reply(text=FIXED["goodbye"])

    def _do_identity(self, slots, ctx):
        return Reply(text=FIXED["identity"])

    def _do_about(self, slots, ctx):
        return Reply(text=FIXED["about"])

    def _do_commercial(self, slots, ctx):
        return Reply(text=FIXED["commercial"])

    def _do_ai_real(self, slots, ctx):
        return Reply(text=KNOWLEDGE["ai_real"])

    def _do_reality(self, slots, ctx):
        return Reply(text="This is a digital twin of %s, driven by a simulated robot, and every reading is simulated. The control room, the video link and the workflow are what an operator would use." % self._site_name())

    def _do_controls(self, slots, ctx):
        q = slots.get("topic", "")
        if re.search(r"\b(?:photo|evidence|capture)\b", q):
            key = "controls_photo"
        elif re.search(r"\backnowledge|dispatch\b", q):
            key = "controls_ack"
        elif re.search(r"\b(?:a button|what does (?:the )?a)\b", q):
            key = "controls_a"
        elif re.search(r"\b(?:drive|move|steer|turn|walk|navigate|get around|left stick|joystick|thumbstick)\b", q) and "right stick" not in q:
            key = "controls_drive"
        elif re.search(r"\b(?:zoom|right stick)\b", q):
            key = "controls_zoom"
        elif re.search(r"\b(?:look|aim)\b", q):
            key = "controls_look"
        elif re.search(r"\b(?:select|pick|click|trigger|grab)\b", q):
            key = "controls_select"
        elif re.search(r"\b(?:talk|speak|grip)\b", q):
            key = "controls_talk"
        else:
            key = "controls"
        return Reply(text=FIXED[key])

    def _do_help(self, slots, ctx):
        st = ctx["st"]
        return Reply(text="I report status, readings and alerts, send the robot to assets, run inspections and work orders, switch camera views and summarise the mission. Try: %s." % self._suggestions(st))

    def _suggestions(self, st):
        """Two or three things worth saying right now."""
        if st is None:
            return "what is this, how do I drive, or switch to police"
        alert = self._alert_live(st)
        if alert:
            stage = alert.get("state")
            if stage == "ACTIVE":
                return "acknowledge, what happened, or thermal view"
            if stage == "ACKNOWLEDGED":
                return "dispatch the crew, what happened, or take a photo"
            return "status, thermal view, or take a photo"
        for asset in st.get("assets") or []:
            if asset.get("o") == 1:
                return "start the service, status, or take a photo"
            if asset.get("o") == 3:
                return "verify the repair, go to the %s, or status" % self._short(st, asset["id"])
        phase = st.get("phase")
        if phase == "COMPLETE":
            return "generate the report, restart the mission, or switch site"
        selected = self._selected_id(st)
        chosen = self._asset(selected, st) if selected else None
        if chosen and chosen.get("s") == 1 and chosen.get("o") == 0:
            return "open a work order, inspect it, or take a photo"
        nxt = self._next_checkpoint(st)
        name = self._short(st, nxt[1]["id"]) if nxt else None
        if st.get("mode") == "MANUAL":
            return ("go to the %s, start the patrol, or status" % name) if name else "return to dock, anything need attention, or status"
        return ("status, tell me about the %s, or take manual control" % name) if name else "status, anything need attention, or generate the report"

    def _do_unknown(self, slots, ctx):
        return Reply(text="I did not understand that. You can say: %s." % self._suggestions(ctx["st"]), intent="unknown")

    # ---- short confirmations

    _OK = {"act": ("On it.", "Okay.", "Right away."), "go": ("On it.", "Okay, sending the robot.", "Heading there now."), "done": ("Done.", "All set.", "Done.")}

    def _vary(self, key):
        options = self._OK[key]
        n = self._vary_n.get(key, 0)
        self._vary_n[key] = n + 1
        return options[n % len(options)]

    @staticmethod
    def _named(slots):
        """The operator said the asset's name: the answer need not repeat it."""
        return slots.get("how") in ("name", "metric")

    def _next_evidence(self):
        numbers = [int(x[2:]) for x in self._evidence_ids if re.fullmatch(r"E-\d+", x)]
        return "E-%03d" % ((max(numbers) if numbers else 0) + 1)

    def _recent_asset(self, st, seconds=60):
        if self._last_asset and self.clock() - self._last_asset[1] < seconds and self._asset(self._last_asset[0], st):
            return self._last_asset[0]
        return None

    @staticmethod
    def _task_text(text):
        """A catalogue task or check, without the exercise wording ("Simulate servicing the bearing assembly.")."""
        text = re.sub(r"^\s*Simulate (?:a |an |the )?", "", str(text or "")).replace("simulated ", "").replace("Simulated ", "").strip().rstrip(".")
        return _lower_first(text)

    @staticmethod
    def _number_unit(value):
        m = re.match(r"\s*(-?\d+(?:\.\d+)?)\s*(.*)", str(value or ""))
        return (float(m.group(1)), m.group(2).strip()) if m else (None, "")

    @staticmethod
    def _band_range(band):
        m = re.match(r"\s*(-?\d+(?:\.\d+)?)\s*[–—-]\s*(-?\d+(?:\.\d+)?)", str(band or ""))
        return (float(m.group(1)), float(m.group(2))) if m else None

    @staticmethod
    def _fmt(x):
        return ("%.1f" % x).rstrip("0").rstrip(".") if abs(x) < 100 else "%d" % round(x)

    # ---- explanation, trend, comparison, briefing, estimate

    def _excess(self, asset, st):
        """How far a reading is outside its limits: (amount, unit, side, width) or None."""
        value, unit = self._number_unit(asset.get("value"))
        if value is None:
            return None
        alert = self._alert_live(st)
        if asset.get("s") == 2 and alert:
            limit, _ = self._number_unit(alert.get("limit"))
            return (value - limit, unit, "above the limit", max(1.0, abs(limit))) if limit is not None else None
        band = self._band_range(self._band(asset["id"]))
        if not band:
            return None
        low, high = band
        if value > high:
            return value - high, unit, "above the band", max(1e-6, high - low)
        if value < low:
            return low - value, unit, "below the band", max(1e-6, high - low)
        return 0.0, unit, "inside the band", max(1e-6, high - low)

    def _do_explain(self, slots, ctx):
        st = ctx["st"]
        q = ctx["q"]
        if slots.get("meaning") and re.search(r"\b(?:out of band|in band|within band|band)\b", q) and not slots.get("how") == "name":
            return Reply(text="Out of band means a reading is outside the normal range set for that asset. It is not an emergency, but maintenance should look at it, which is what a work order does.")
        if slots.get("meaning") and re.search(r"\bcritical\b", q):
            return Reply(text="A critical alert means a reading is past its safety limit. The control room acknowledges it, dispatches the crew, and the robot verifies the reading after the repair.")
        aid = slots.get("asset") or self._recent_asset(st) or (self._alert_asset_id(st) if self._alert_live(st) else None)
        meaning = slots.get("meaning")
        if not aid:
            if st.get("paused"):
                self._pending = ("resume", {}, self.clock() + 60)
                return Reply(text="Because the mission is paused: the robot was stopped from here. Shall I resume?")
            return self._do_what_happened({}, dict(ctx, q="why " + ctx["q"]))
        slots["asset"] = aid
        asset = self._asset(aid, st)
        label, value, status = asset.get("label"), asset.get("value"), asset.get("s", 0)
        alert = self._alert_live(st)
        if status == 2 and alert:
            if meaning:
                return Reply(text="A critical alert means a reading is past its safety limit. The control room acknowledges it, dispatches the crew, and the robot verifies the reading after the repair.")
            detail = [x for x in re.split(r"(?<=[.!?])\s+", str(alert.get("detail") or "")) if x]
            extra = " %s" % detail[-1] if len(detail) > 1 else ""
            return Reply(text="Because its %s is %s, above the %s limit.%s" % (_lower_first(alert.get("metric") or "reading"), value, alert.get("limit"), extra))
        excess = self._excess(asset, st)
        band = self._band(aid)
        details = self._details.get(aid) or {}
        order = asset.get("o", 0)
        if meaning:
            if status == 1:
                if order == 0:
                    self._pending = ("workorder", {"asset": aid}, self.clock() + 30)
                    tail = " Shall I open one?"
                else:
                    tail = ""
                return Reply(text="Out of band means the reading is outside the normal range set for this asset. It is not an emergency, but maintenance should look at it, which is what a work order does.%s" % tail)
            return Reply(text="Within band means %s reads inside the normal range set for it%s, so nothing is needed." % (label, ", %s" % band if band else ""))
        entry = self._ins(aid)
        moving = entry is not None and entry["trend"] != "stable" and not entry["basis"]["step"]
        if status == 1:
            if excess and excess[0] > 0:
                text = "Because it reads %s and its band is %s, so it is %s %s %s." % (value, band, self._fmt(excess[0]), excess[1], excess[2])
            else:
                text = "Because it reads %s, outside the band set for it. I learn the exact band when the robot inspects it or you select it." % value
            if moving and excess is not None and excess[0] > 0:
                away = (entry["trend"] == "rising") == (excess[2] == "above the band")
                text += " It is %s, %s." % (self._trend_words(entry), "moving further out" if away else "coming back towards the band")
            elif moving:
                text += " It is %s." % self._trend_words(entry)
            elif details.get("check"):
                text += " The recommended check: %s." % self._task_text(details["check"])
            self._basis = ("forecast", entry, self.clock()) if entry else self._basis
            return Reply(text=text)
        if order in (1, 2, 3):
            return Reply(text="Its work order is %s." % {1: "open and waiting for service", 2: "in service", 3: "serviced and waiting for the robot to verify"}[order])
        clause = self._forecast_clause(entry, 0.5) if entry else ""
        if moving and clause:
            self._basis = ("forecast", entry, self.clock())
            return Reply(text="It is inside its band%s for now, at %s, but %s; %s." % (" of %s" % band if band else "", value, self._trend_words(entry), clause))
        return Reply(text="It is fine: %s is inside its band%s%s." % (value, " of %s" % band if band else "", ", and steady" if entry is not None and entry["trend"] == "stable" else ""))

    def _series(self, aid, st, window=30.0):
        """Recent readings of an asset as [(seconds ago, value)], from what was observed, else from the asset card."""
        now = self.clock()
        points = [(now - t, v) for t, v in self._history.get(aid, ()) if now - t <= window]
        card = st.get("card") or {}
        if (not points or points[0][0] < 5) and card.get("open") and card.get("id") == aid and card.get("trend"):
            trend = list(card["trend"])[-int(window):]
            points = [(float(len(trend) - 1 - k), float(v)) for k, v in enumerate(trend)]
        return sorted(points, reverse=True)

    def _do_trend(self, slots, ctx):
        st = ctx["st"]
        aid = slots.get("asset") or self._implied_asset(st, ctx)
        if not aid or not self._asset(aid, st):
            return Reply(text=FIXED["which_asset"], intent="trend")
        slots["asset"] = aid
        asset = self._asset(aid, st)
        label = asset.get("label")
        value, unit = self._number_unit(asset.get("value"))
        points = self._series(aid, st)
        span = points[0][0] - points[-1][0] if points else 0
        if len(points) < 4 or span < 4:
            return Reply(text="I have only a few seconds of readings for %s so far; it reads %s now." % (label, asset.get("value")))
        ys = [p[1] for p in points]
        oldest, newest = points[0][0], points[-1][0]
        start = [v for ago, v in points if ago >= oldest - 5.0]
        end = [v for ago, v in points if ago <= newest + 1.5]
        my = sum(ys) / len(ys)
        change = sum(end) / len(end) - sum(start) / len(start)
        band = self._band_range(self._band(aid))
        alert = self._alert_live(st)
        if asset.get("s") == 2 and alert:
            limit, _ = self._number_unit(alert.get("limit"))
            scale = abs(limit) * 0.3 if limit else max(1.0, abs(my) * 0.3)
        else:
            scale = (band[1] - band[0]) if band else max(abs(my) * 0.1, 0.1)
        if abs(change) < 0.05 * scale:
            direction = "steady"
        else:
            direction = "rising" if change > 0 else "falling"
        entry = self._ins(aid)
        slow = None                      # a significant trend over minutes, from the insights
        if entry is not None and (entry["basis"]["step"] or entry["basis"]["seconds"] >= 30):
            direction = "steady" if entry["trend"] == "stable" else entry["trend"]
            if entry["trend"] != "stable" and not entry["basis"]["step"]:
                slow = entry
        q = ctx["q"]
        asks_up = re.search(r"\b(?:hotter|warmer|higher|rising|increasing|climbing|going up|heating up|worse)\b", q)
        asks_down = re.search(r"\b(?:colder|cooler|lower|falling|decreasing|dropping|going down|cooling down|better)\b", q)
        asks_steady = re.search(r"\b(?:stable|steady|stabili[sz]\w*|fluctuat\w*|changing|changed|moved)\b", q)
        secs = int(round(span / 5.0) * 5) or int(span)
        if direction == "steady":
            lead = "Yes, steady" if asks_steady and not re.search(r"\bchang|\bmoved\b|fluctuat", q) else "No, steady" if (asks_up or asks_down or re.search(r"\bchang|\bmoved\b", q)) else "Steady"
            text = "%s at about %s %s over the last %d seconds" % (lead, self._fmt(ys[-1] if value is None else value), unit, secs)
        else:
            if asks_up:
                lead = "Yes" if direction == "rising" else "No, the opposite"
            elif asks_down:
                lead = "Yes" if direction == "falling" else "No, the opposite"
            elif asks_steady:
                lead = "No"
            else:
                lead = None
            if slow is not None:
                text = ("%s: %s" % (lead, direction) if lead else direction.capitalize()) + " %s %s a minute over the last %s" % (
                    self._fmt(abs(slow["rate"])), unit, _minutes_text(slow["basis"]["seconds"]))
            else:
                text = ("%s: %s" % (lead, direction) if lead else direction.capitalize()) + ", from %s to %s %s in the last %d seconds" % (self._fmt(ys[0]), self._fmt(ys[-1]), unit, secs)
        if asset.get("s") == 2 and alert:
            text += ", still above the %s limit." % alert.get("limit")
        elif asset.get("s") == 1:
            text += ", outside its band."
        else:
            text += ", within band."
            clause = self._forecast_clause(slow, 0.5) if slow is not None else ""
            if clause:
                self._basis = ("forecast", slow, self.clock())
                text += " %s." % _upper_first(clause)
        if slow is not None:
            self._basis = ("forecast", slow, self.clock())
        return Reply(text=text)

    def _do_compare(self, slots, ctx):
        st = ctx["st"]
        q = ctx["q"]
        assets = st.get("assets") or []
        named = self._lex(st).find_all(q)
        if len(named) >= 2:
            words = {0: "within band", 1: "out of band", 2: "critical"}
            parts = ["%s at %s, %s" % (assets[i].get("label"), assets[i].get("value"), words.get(assets[i].get("s", 0), "")) for i in named[:3]]
            return Reply(text="; ".join(parts) + ".")
        if re.search(r"\b(?:hottest|warmest|coldest)\b", q):
            hot = [(self._number_unit(a.get("value"))[0], a) for a in assets if "°C" in str(a.get("value"))]
            hot = [(v, a) for v, a in hot if v is not None]
            if not hot:
                return Reply(text="None of the monitored assets reports a temperature.")
            v, a = (min if "coldest" in q else max)(hot, key=lambda pair: pair[0])
            return Reply(text="%s, at %s%s." % (a.get("label"), a.get("value"), ", critical" if a.get("s") == 2 else ", out of band" if a.get("s") == 1 else ", within band"))
        ranked = []
        for a in assets:
            if a.get("s", 0) == 0:
                continue
            excess = self._excess(a, st)
            ranked.append((a.get("s", 0), (excess[0] / excess[3]) if excess else 0.0, a, excess))
        if not ranked:
            return Reply(text="Nothing is out of band: every monitored reading is within its band.")
        ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)

        def say(entry):
            status, _, a, excess = entry
            if excess and excess[0] > 0:
                return "%s at %s, %s %s %s" % (a.get("label"), a.get("value"), self._fmt(excess[0]), excess[1], excess[2])
            return "%s at %s, %s" % (a.get("label"), a.get("value"), "critical" if status == 2 else "out of band")

        text = "The worst is %s." % say(ranked[0])
        if len(ranked) > 1:
            text += " Next is %s." % say(ranked[1])
        slots["asset"] = ranked[0][2]["id"]
        return Reply(text=text)

    def _do_briefing(self, slots, ctx):
        st = ctx["st"]
        site = self.site or {}
        robot = site.get("robot") or "The robot"
        robot = robot.title() if robot.isupper() else robot
        total, monitored = st.get("total", 0), len(st.get("assets") or [])
        first = "This is the %s on a digital twin of %s: %s inspects %s and monitors %s." % (
            site.get("mission") or "inspection patrol", self._site_name(), robot, _plural(total, "checkpoint"), _plural(monitored, "asset"))
        alert = self._alert_live(st)
        out = self._out_of_band(st)
        if alert:
            second = self._alert_short(alert)
        elif st.get("phase") == "COMPLETE":
            findings = len(self._findings(st))
            second = "The mission is complete, with %s." % _plural(findings, "finding")
        else:
            second = "%d of %d are inspected%s." % (st.get("done", 0), total, ", and nothing is out of band" if not out else "; out of band: %s" % _join(a.get("label") for a in out[:2]))
        phase, mode = st.get("phase"), st.get("mode")
        nxt = self._next_checkpoint(st)
        if phase in ("STANDBY", "COMPLETE"):
            third = "The robot is at its dock."
        elif alert and phase == "ALERT":
            third = "The robot is holding on the alert."
        elif mode == "AUTO" and nxt:
            third = "The robot is patrolling on its own, heading to checkpoint %d, %s." % (nxt[0] + 1, nxt[1].get("label"))
        elif nxt:
            third = "You have manual control; next is checkpoint %d, %s." % (nxt[0] + 1, nxt[1].get("label"))
        else:
            third = "All checkpoints are done; the robot is on its way back to the dock." if mode == "AUTO" else "All checkpoints are done."
        return Reply(text=" ".join([first, second, third]))

    def _moving_speed(self):
        speeds = [v for v in self._speeds if v > 0.5]
        return max(0.8, sum(speeds) / len(speeds)) if len(speeds) >= 6 else 1.4

    def _do_eta_mission(self, slots, ctx):
        st = ctx["st"]
        phase = st.get("phase")
        if phase == "COMPLETE":
            return Reply(text="The mission is already complete." + (" It took %s." % _duration_text(self.report.get("duration", 0)) if self.report else ""))
        if phase == "STANDBY":
            return Reply(text="No mission is running yet.")
        site = self.site or {}
        points = {cp["id"]: (cp["x"], cp["z"]) for cp in site.get("checkpoints") or []}
        assets, cps, total = st.get("assets") or [], st.get("cps") or [], st.get("total", 0)
        remaining = [assets[i]["id"] for i in range(min(total, len(assets), len(cps))) if cps[i].get("s", 0) < 3]
        here = (st.get("x", 0.0), st.get("z", 0.0))
        path, at = 0.0, here
        for aid in remaining:
            if aid in points:
                path += math.dist(at, points[aid])
                at = points[aid]
        path += math.dist(at, (site.get("dockX", at[0]), site.get("dockZ", at[1])))
        seconds = path * 1.25 / self._moving_speed() + 6.0 * len(remaining)
        seconds = max(10, int(round(seconds / 10.0) * 10))
        done = st.get("done", 0)
        lead = "%d of %d done after %s." % (done, total, _duration_text(st.get("elapsed") or 0))
        what = "%s and the drive back to the dock" % _plural(len(remaining), "checkpoint") if remaining else "the drive back to the dock"
        if self._alert_live(st):
            return Reply(text="%s Once the incident is closed, about %s more: %s." % (lead, _duration_text(seconds), what))
        if st.get("mode") == "MANUAL":
            return Reply(text="%s On autopilot it would be about %s more for %s; under manual control it depends on your driving." % (lead, _duration_text(seconds), what))
        return Reply(text="%s About %s to go: %s." % (lead, _duration_text(seconds), what))

    # ---- tasks the assistant runs over several steps

    TASK_NAMES = {"sweep": "Sweep", "watch": "Watch", "walk": "Walkthrough", "verify": "Verification run"}

    def _task_line(self, text, commands=None, pending=None, priority=2, delay=0.0, on_spoken=None, ui=None, tag=None):
        line = self._say("task", text, priority=priority, ttl=90, commands=commands, force=True, pending=pending, ui=ui, on_spoken=on_spoken, tag=tag)
        if line is not None and delay:
            line.not_before = self.clock() + delay
        return line

    def _end_task(self):
        self._task = None
        self._queue = [line for line in self._queue if line.kind != "task" or not line.commands]

    def _leg_commands(self, aid, st, selected):
        asset = self._asset(aid, st)
        commands = [] if selected == aid else [{"cmd": "select", "s": aid}]
        near = self._distance(asset, st) <= 3.0
        return commands + [{"cmd": "inspect"} if near else {"cmd": "goto"}], near

    def _start_sweep(self, st, targets, single=False):
        """Go to each asset in turn, have the robot inspect it, and report. Returns the first leg's commands."""
        now = self.clock()
        first = targets[0]
        commands, near = self._leg_commands(first, st, self._selected_id(st))
        self._task = {"kind": "sweep", "targets": list(targets[1:]), "current": first, "stage": "scanning" if near else "going", "since": now,
                      "results": [], "single": single, "saw_scan": False, "mute": ("arrive", "result", "outofband", "idle", "return")}
        return commands

    def _do_task_sweep(self, slots, ctx):
        st = ctx["st"]
        if self._alert_live(st):
            return Reply(text="The alert comes first. Once it is closed I can go round the out-of-band assets.")
        if st.get("phase") in ("STANDBY", "COMPLETE"):
            return Reply(text="The robot is docked and the mission is over; a sweep would start a new mission. Say restart the mission first.")
        if slots.get("targets"):
            out = [self._asset(aid, st) for aid in slots["targets"] if self._asset(aid, st)]
        else:
            out = sorted(self._out_of_band(st), key=lambda a: self._distance(a, st))
        if not out:
            return Reply(text="Nothing is out of band right now, so there is nothing to re-inspect.")
        targets = [a["id"] for a in out]
        commands = self._start_sweep(st, targets)
        if len(targets) == 1:
            what = "the %s, %s away" % (self._short(st, targets[0]), _metres(self._distance(out[0], st)))
        elif slots.get("targets"):
            what = "%s in turn" % _join("the " + self._short(st, aid) for aid in targets)
        else:
            what = "%d assets, nearest first: %s" % (len(targets), _join("the " + self._short(st, aid) for aid in targets))
        verb = "Inspecting" if slots.get("targets") else "Re-inspecting"
        return Reply(text="%s %s %s. Say stop to cancel." % (self._vary("act"), verb, what), commands=commands)

    def _sweep_result(self, aid, st):
        asset = self._asset(aid, st)
        i = self._index(aid, st)
        cps = st.get("cps") or []
        state = cps[i].get("s", 0) if 0 <= i < len(cps) else 0
        value = (cps[i].get("v") if 0 <= i < len(cps) else "") or asset.get("value")
        if state == 6 or asset.get("s") == 1:
            return aid, "out", "%s: still out of band at %s." % (asset.get("label"), value)
        return aid, "ok", "%s now reads %s, within band." % (asset.get("label"), value)

    def _task_tick(self, st):
        task = self._task
        kind = task.get("kind")
        now = self.clock()
        if kind == "watch":
            if st.get("phase") in ("RETURN", "COMPLETE") and not self._alert_live(st):
                self._end_task()
                self._task_line("Patrol complete, and nothing new is out of band.", priority=1)
            return
        if kind == "walk":
            if not self._alert_live(st):
                self._end_task()
            return
        if self._alert_live(st):
            self._end_task()
            self._task_line("I have stopped the %s: the alert comes first." % ("sweep" if kind == "sweep" else "verification run"))
            return
        aid = task.get("current")
        asset = self._asset(aid, st)
        if asset is None:
            self._end_task()
            return
        i = self._index(aid, st)
        cps = st.get("cps") or []
        state = cps[i].get("s", 0) if 0 <= i < len(cps) else 0
        driving = str(st.get("status", "")).startswith("Driving to")
        distance = self._distance(asset, st)
        if task["stage"] == "going":
            if task.get("since") is None:
                return                                           # the leg's line has not been spoken yet
            if st.get("phase") == "INSPECT" and st.get("target") == asset.get("label"):
                task["stage"], task["since"] = "scanning", now
                task["saw_scan"] = True
            elif distance <= (10.0 if kind == "verify" else 3.0) and not driving and abs(st.get("spd") or 0) < 0.3 and now - task["since"] > 1.5:
                if kind == "verify":
                    self._end_task()
                    self._task_line("Verifying %s now." % asset.get("label"), commands=[{"cmd": "wo", "s": "validate"}], tag=aid)
                    return
                task["stage"], task["since"] = "scanning", now
                self._task_line("", commands=[{"cmd": "inspect"}])
            elif now - task["since"] > 6 and not driving and distance > 3.0 and abs(st.get("spd") or 0) > 0.3 and st.get("mode") == "MANUAL":
                self._end_task()
                self._task_line("You have the wheel, so I have stopped the %s." % ("sweep" if kind == "sweep" else "verification run"), priority=1)
            elif now - task["since"] > 150:
                self._advance(st, (aid, "skip", "I could not get the robot to %s." % asset.get("label")))
            return
        if state == 2:
            task["saw_scan"] = True
        if task["saw_scan"] and state in (3, 5, 6) and (st.get("phase") != "INSPECT" or st.get("target") != asset.get("label") or (st.get("scan") or 0) >= 1):
            self._advance(st, self._sweep_result(aid, st))
        elif now - task["since"] > 25:
            self._advance(st, (aid, "skip", "I could not get a reading from %s." % asset.get("label")))

    def _advance(self, st, result):
        task = self._task
        task["results"].append(result)
        said = result[2]
        if task["targets"]:
            nxt = task["targets"].pop(0)
            commands, near = self._leg_commands(nxt, st, task["current"])
            task.update(current=nxt, stage="scanning" if near else "going", since=None, saw_scan=False)
            asset = self._asset(nxt, st)

            def started(at, task=task):
                task["since"] = at

            self._task_line("%s Next, %s, %s away." % (said, asset.get("label"), _metres(self._distance(asset, st))), commands=commands, on_spoken=started, tag=nxt)
            return
        self._end_task()
        if task.get("single"):
            self._task_line(said, tag=result[0])
            return
        still = [aid for aid, kind, _ in task["results"] if kind == "out"]
        if not still:
            self._task_line("%s Sweep done: everything I re-inspected is now within band." % said)
            return
        first = self._asset(still[0], st)
        if len(still) == len(task["results"]) and len(still) > 1:
            summary = "Sweep done; %s still out of band." % ("both are" if len(still) == 2 else "all %d are" % len(still))
        elif len(still) == 1 and len(task["results"]) == 1:
            summary = "Sweep done."
        else:
            summary = "Sweep done; %d still out of band." % len(still)
        self._task_line("%s %s Shall I open a work order for %s?" % (said, summary, first.get("label")), pending=("workorder", {"asset": still[0]}), tag=still[0])

    def _do_task_watch(self, slots, ctx):
        st = ctx["st"]
        if self._alert_live(st):
            return Reply(text="There is an open alert already. Let us handle it first.")
        reply = self._do_auto(slots, ctx)
        if not reply.commands and not (st.get("mode") == "AUTO" and st.get("phase") in ("TRANSIT", "INSPECT")):
            return reply
        self._task = {"kind": "watch", "mute": ("result", "arrive", "brief", "idle", "return", "acked"), "report": ("outofband", "alert")}
        lead = self._vary("act") + " Patrolling" if reply.commands else "Patrol running"
        return Reply(text="%s; I will only speak up when I find something." % lead, commands=reply.commands)

    def _walk_step(self, st):
        """Next step of the incident walkthrough → (text, intent awaited, pending) or None when nothing is left to guide."""
        task = self._task
        alert = self._alert_live(st)
        if not alert or task is None:
            return None
        done = task["done"]
        stage, name, crew = alert.get("state"), alert.get("asset") or "the asset", alert.get("crew") or "the response crew"
        task["n"] += 1
        n = task["n"]
        if "look" not in done:
            done.add("look")
            title = str(alert.get("title") or "")
            problem = title.split(" · ", 1)[1] if " · " in title else "alert"
            return ("Step %d, the facts: %s at %s, %s against a %s limit. Shall I put it on thermal?" % (
                n, problem, name, alert.get("value"), alert.get("limit")), "view", ("view", {"view": "thermal"}))
        if stage == "ACTIVE" and "ack" not in done:
            done.add("ack")
            return "Step %d: acknowledge it, so this control room owns the response. Do you acknowledge?" % n, "ack", ("ack", {})
        if stage in ("ACTIVE", "ACKNOWLEDGED") and "dispatch" not in done:
            done.add("dispatch")
            return "Step %d: dispatch %s. Shall I send them?" % (n, crew), "dispatch", ("dispatch", {})
        if "photo" not in done:
            done.add("photo")
            if stage in ("ACTIVE", "ACKNOWLEDGED"):
                return "Step %d: capture evidence for the report. Shall I take a photo?" % n, "photo", ("photo", {})
            return "Step %d: while the crew %s, capture evidence for the report. Shall I take a photo?" % (n, "works" if stage == "ON SCENE" else "travels"), "photo", ("photo", {})
        self._end_task()
        if stage in ("ACTIVE", "ACKNOWLEDGED"):
            return "That is the walkthrough. %s is not dispatched yet; say dispatch when you are ready." % crew, None, None
        if stage == "ON SCENE":
            return "Last step: the crew is on scene, and the robot verifies the reading when they finish. I will tell you when it closes.", None, None
        return "Last step: wait for the crew; the robot verifies the reading when they finish. I will tell you when it closes.", None, None

    def _walk_continue(self, reply, st):
        """Add the walkthrough's next step to an answer that carried out the current one."""
        step = self._walk_step(st)
        if step is None:
            return reply
        text, awaited, pending = step
        if self._task is not None:
            self._task["await"] = awaited
        self._pending = (pending[0], pending[1], self.clock() + 45) if pending else None
        reply.text = (reply.text + " " + text).strip()
        return reply

    def _do_task_walk(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        if not alert:
            closed = (st.get("alert") or {})
            if closed.get("active"):
                return self._do_what_happened({}, ctx)
            return Reply(text="There is no open incident to walk through.")
        self._task = {"kind": "walk", "done": set(), "n": 0, "await": None, "mute": ("acked", "dispatched")}
        if alert.get("state") != "ACTIVE":
            self._task["done"].add("ack")
        return self._walk_continue(Reply(text=""), st)

    def _do_cancel_task(self, slots, ctx):
        st = ctx["st"]
        task = self._task
        if task is None:
            return self._do_stop(slots, ctx) if re.match(r"stop\b", ctx["q"]) else Reply(text=FIXED["decline"], intent="decline")
        kind = task.get("kind")
        self._end_task()
        self._pending = None
        text = "%s stopped." % self.TASK_NAMES.get(kind, "Task")
        commands = []
        if kind in ("sweep", "verify", "watch") and st is not None and (abs(st.get("spd") or 0) > 0.1 or str(st.get("status", "")).startswith("Driving to")):
            commands = [{"cmd": "mode", "s": "manual"}, {"cmd": "drive", "a": 0, "b": 0}]
            if str(st.get("status", "")).startswith("Driving to"):
                commands.append({"cmd": "drive", "a": 0, "b": 0.25})
            text += " The robot is holding; you have manual control."
        elif kind == "watch":
            text = "Understood. Back to normal guidance."
        return Reply(text=text, commands=commands)

    # ---- insights: risk, forecasts, health, changes, vision, confidence

    def _ins(self, aid=None):
        """The insights snapshot, or one asset's entry from it."""
        try:
            snap = self.insights.snapshot()
        except Exception:
            log.exception("insights failed")
            return None
        if aid is None:
            return snap
        return next((e for e in snap["assets"] if e["id"] == aid), None)

    @staticmethod
    def _pct(conf):
        return "%d %%" % int(round(conf * 100))

    def _edge_words(self, entry):
        f = entry.get("forecast")
        band = entry.get("band") or {}
        if not f:
            return ""
        one_sided = band.get("min") is None or band.get("max") is None
        what = "reaches its %s %s limit" % (_fmt_num(f["limit"]), entry["unit"]) if one_sided or f["which"] == "max" else "falls to the %s %s bottom of its band" % (_fmt_num(f["limit"]), entry["unit"])
        return what

    def _forecast_clause(self, entry, minimum_conf=0.5):
        """'at this rate it reaches its 75 °C limit in about 9 minutes' or ''."""
        f = entry.get("forecast") if entry else None
        if not f or f["conf"] < minimum_conf:
            return ""
        return "at this rate it %s in about %s" % (self._edge_words(entry), _minutes_text(f["seconds"]))

    def _trend_words(self, entry):
        return Insights.describe_trend(entry) if entry else "steady"

    def _do_risk(self, slots, ctx):
        snap = self._ins()
        if not snap or not snap["ranking"]:
            return Reply(text="I have no readings to judge yet.")
        entries = {e["id"]: e for e in snap["assets"]}
        top = entries[snap["ranking"][0]]
        slots["asset"] = top["id"]
        self._basis = ("risk", top, self.clock())
        if top["risk"] == "low":
            return Reply(text="Nothing is at real risk: every asset is within band and none is heading for a limit. Site health is %d of 100." % snap["site_health"])
        reason = self._reason(top)
        text = "%s is most at risk: health %d of 100, %s." % (top["label"], top["health"], reason)
        second = [entries[i] for i in snap["ranking"][1:2] if entries[i]["risk"] in ("critical", "high", "medium")]
        if second:
            text += " Next is %s, %s." % (second[0]["label"], self._reason(second[0]))
        return Reply(text=text)

    def _reason(self, entry):
        """Why an asset ranks where it does, in a few words."""
        st = self.state or {}
        asset = self._asset(entry["id"], st) or {}
        if asset.get("s") == 2:
            return "under a critical alert at %s" % asset.get("value")
        clause = self._forecast_clause(entry, 0.6)
        if asset.get("s") == 1:
            return "out of band at %s%s" % (asset.get("value"), ", and %s" % self._trend_words(entry) if entry["trend"] != "stable" else "")
        if clause:
            return "%s; %s" % (self._trend_words(entry), clause)
        if entry["anomaly"] >= 0.6:
            return "behaving unusually for it, now %s" % asset.get("value")
        return "%s at %s" % (self._trend_words(entry), asset.get("value"))

    def _do_predict(self, slots, ctx):
        st = ctx["st"]
        aid = slots.get("asset") or (self._implied_asset(st, ctx) if re.search(r"\b(?:it|its|this|that)\b", ctx["q"]) else None)
        snap = self._ins()
        if not snap:
            return Reply(text="I have no readings to forecast from yet.")
        if aid:
            slots["asset"] = aid
            entry = next((e for e in snap["assets"] if e["id"] == aid), None)
            asset = self._asset(aid, st) or {}
            label = asset.get("label") or aid
            if entry is None or entry["basis"]["seconds"] < 20:
                return Reply(text="I need about half a minute more of readings from %s before I can forecast it." % label)
            self._basis = ("forecast", entry, self.clock())
            if asset.get("s") == 2:
                return Reply(text="%s is already under a critical alert, at %s." % (label, asset.get("value")))
            if asset.get("s") == 1:
                return Reply(text="%s is already out of band at %s, %s." % (label, asset.get("value"), self._trend_words(entry)))
            f = entry.get("forecast")
            if f:
                if f["conf"] >= 0.6:
                    return Reply(text="At %s a minute, %s %s in about %s. Confidence %s." % (
                        "%s %s" % (_fmt_num(abs(entry["rate"])), entry["unit"]), label, self._edge_words(entry), _minutes_text(f["seconds"]), self._pct(f["conf"])))
                return Reply(text="Only a rough estimate: %s is %s and might %s in about %s, but my confidence is %s." % (
                    label, self._trend_words(entry), self._edge_words(entry).replace("reaches", "reach").replace("falls", "fall"), _minutes_text(f["seconds"]), self._pct(f["conf"])))
            if entry["trend"] != "stable":
                return Reply(text="%s is %s, but no band edge is in reach within the hour at that rate, so I make no forecast." % (label, self._trend_words(entry)))
            return Reply(text="%s is steady at %s, so there is nothing to forecast: at its current rate it stays within band." % (label, asset.get("value")))
        ahead = sorted((e for e in snap["assets"] if e.get("forecast") and e["forecast"]["conf"] >= 0.4), key=lambda e: e["forecast"]["seconds"])
        if not ahead:
            return Reply(text="No asset is heading for a band edge at its current rate, so there is nothing to forecast.")
        first = ahead[0]
        slots["asset"] = first["id"]
        self._basis = ("forecast", first, self.clock())
        text = "%s is %s and %s in about %s, confidence %s." % (first["label"], self._trend_words(first), self._edge_words(first), _minutes_text(first["forecast"]["seconds"]),
                                                               self._pct(first["forecast"]["conf"]))
        if len(ahead) > 1:
            text += " Also %s, in about %s." % (ahead[1]["label"], _minutes_text(ahead[1]["forecast"]["seconds"]))
        else:
            text += " Everything else is steady or moving away from its limits."
        return Reply(text=text)

    def _do_health(self, slots, ctx):
        snap = self._ins()
        if not snap or snap["site_health"] is None:
            return Reply(text="I have no readings to judge yet.")
        aid = slots.get("asset")
        if aid:
            entry = next((e for e in snap["assets"] if e["id"] == aid), None)
            if entry:
                self._basis = ("risk", entry, self.clock())
                return Reply(text="%s: health %d of 100, %s risk, %s. %s" % (entry["label"], entry["health"], entry["risk"], self._reason(entry), entry["advice"]))
        self._basis = ("risk", None, self.clock())
        return Reply(text=snap["summary"])

    def _do_changes(self, slots, ctx):
        snap = self._ins()
        rows = [e for e in (snap or {}).get("assets", []) if e.get("since")]
        if not rows:
            return Reply(text="I have no earlier patrol of this site on record to compare with.")
        mission = rows[0]["since"]["mission"]
        m = re.search(r"-(\d{8})-(\d{2})(\d{2})(\d{2})", mission or "")
        when = "the patrol at %s:%s" % (m.group(2), m.group(3)) if m else "the previous patrol"
        changed = []
        for e in rows:
            band = e.get("band") or {}
            width = (band["max"] - band["min"]) if band.get("min") is not None and band.get("max") is not None else None
            delta = e["since"]["delta"]
            if abs(delta) >= max(0.05 * width if width else 0.02 * abs(e["since"]["value"]), 0.05):
                changed.append((abs(delta) / (width or max(abs(e["since"]["value"]), 1.0)), e))
        if not changed:
            return Reply(text="Since %s nothing has moved much: every reading is within a few percent of where it was." % when)
        changed.sort(key=lambda pair: pair[0], reverse=True)
        parts = ["%s %s %s %s, now %s %s" % (e["label"], "up" if e["since"]["delta"] > 0 else "down", _fmt_num(abs(e["since"]["delta"])), e["unit"], _fmt_num(e["value"]), e["unit"])
                 for _, e in changed[:3]]
        rest = len(rows) - len(changed)
        tail = " The other %d are about the same." % rest if rest > 0 else ""
        return Reply(text="Since %s: %s.%s" % (when, "; ".join(parts), tail))

    def _do_vision(self, slots, ctx):
        items = self.insights.vision()
        if items is None:
            return Reply(text="AI vision is not reporting from the robot at the moment.")
        if not items:
            return Reply(text="The detector reports nothing it recognises in the inspection camera right now.")
        items = sorted(items, key=lambda d: -(d.get("conf") or 0))
        names = {"hotspot": "a hot spot", "vapour": "vapour", "smoke": "smoke", "person": "a person", "vehicle": "a vehicle", "gauge": "a gauge"}
        parts = []
        for d in items[:3]:
            name = d.get("label") if d.get("kind") in ("asset", "gauge", "vehicle") and d.get("label") else names.get(d.get("kind"), d.get("label") or "an object")
            part = "%s, %s sure" % (name, self._pct(float(d.get("conf") or 0)))
            if d.get("value"):
                part += ", reading %s" % d["value"]
            parts.append(part)
        first = next((d for d in items if d.get("id") and self._asset(d["id"], self.state)), None)
        if first:
            slots["asset"] = first["id"]
        self._basis = ("vision", items[:3], self.clock())
        more = " and %d more" % (len(items) - 3) if len(items) > 3 else ""
        return Reply(text="In the inspection camera: %s%s." % ("; ".join(parts), more))

    def _do_confidence(self, slots, ctx):
        basis = self._basis if self._basis and self.clock() - self._basis[2] < 180 else None
        if basis and basis[0] == "forecast" and basis[1]:
            entry = basis[1]
            f = entry.get("forecast")
            minutes = max(1, int(round(entry["basis"]["seconds"] / 60.0)))
            if f:
                return Reply(text="Confidence %s. The trend is fitted on %s of readings%s; if the rate changes, the time changes with it." % (
                    self._pct(f["conf"]), _plural(minutes, "minute"), " and stands well clear of the noise" if f["conf"] >= 0.6 else ", but it is not far above the noise"))
            return Reply(text="Quite sure: over %s of readings the change is within the normal noise, so there is no trend to project." % _plural(minutes, "minute"))
        if basis and basis[0] == "vision" and basis[1]:
            d = basis[1][0]
            return Reply(text="The detector rates %s at %s. Scores drop when an object is far, small or partly hidden. In this twin the detections are simulated." % (
                d.get("label") or d.get("kind"), self._pct(float(d.get("conf") or 0))))
        if basis and basis[0] == "risk":
            return Reply(text="Health and risk come straight from the live readings and their bands. The only uncertain part is a forecast, and I give it with its confidence.")
        return Reply(text="What I report comes straight from the robot's live readings. Forecasts are the exception, and I always say how sure they are.")

    def _do_ai_how(self, slots, ctx):
        return Reply(text=KNOWLEDGE["ai_how"])

    def _do_pano(self, slots, ctx):
        st = ctx["st"]
        mode = slots.get("mode")
        if st is not None and st.get("pano") == mode:
            return Reply(text="The surround view already shows %s." % ("the full 360 degrees" if mode == "full" else "the front"))
        return Reply(text="Full 360 view." if mode == "full" else "Front view.", commands=[{"cmd": "pano", "s": mode}])

    def _predictive(self, st):
        """One warning per asset when its forecast says it leaves the band within three minutes, before any alarm."""
        now = self.clock()
        if now - self._predict_checked < 2.0:
            return
        self._predict_checked = now
        if self._alert_live(st) or any(line.priority >= 3 for line in self._queue):
            return
        snap = self._ins()
        for entry in (snap or {}).get("assets", []):
            f = entry.get("forecast")
            if not f or f["conf"] < 0.6 or f["seconds"] > 180 or entry["id"] in self._warned or entry["basis"]["seconds"] < 60:
                continue
            asset = self._asset(entry["id"], st)
            if asset is None or asset.get("s") != 0:
                continue
            self._warned.add(entry["id"])
            band = entry.get("band") or {}
            leave = "out of band" if band.get("min") is not None and band.get("max") is not None else "at its %s %s limit" % (_fmt_num(f["limit"]), entry["unit"])
            text = "%s is %s; %s in about %s. Shall I inspect it?" % (entry["label"], self._trend_words(entry), leave, _minutes_text(f["seconds"]))
            self._basis = ("forecast", entry, now)
            self._say("predict", text, priority=2, ttl=30, pending=("inspect", {"asset": entry["id"]}), tag=entry["id"])
            return

    # ---- situation

    def _progress_tail(self, st):
        done = st.get("done", 0)
        out = self._out_of_band(st)
        return "%d inspected, %s, battery %d %%." % (done, "no active alert" if not out else "%s out of band" % _plural(len(out), "asset"), round(st.get("batt") or 0))

    def _alert_sentence(self, st, alert):
        stage, name = alert.get("state"), alert.get("asset") or "the asset"
        metric, value, limit, crew = alert.get("metric") or "Reading", alert.get("value", ""), alert.get("limit", ""), alert.get("crew") or "the response crew"
        if stage == "ACTIVE":
            return "Critical alert at %s: %s %s against a %s limit, awaiting acknowledgement." % (name, _lower_first(metric), value, limit)
        if stage == "ACKNOWLEDGED":
            return "Alert at %s is acknowledged: %s %s, limit %s. %s has not been dispatched yet." % (name, _lower_first(metric), value, limit, crew)
        if stage == "DISPATCHED":
            return "%s is on the way to %s, arriving in %s. %s is %s against a %s limit." % (crew, name, _duration_text(alert.get("eta") or 0), metric, value, limit)
        return "%s is on scene at %s. %s is now %s against a %s limit, and the robot is verifying." % (crew, name, metric, value, limit)

    def _status_text(self, st):
        alert = self._alert_live(st)
        total, done = st.get("total", 0), st.get("done", 0)
        if alert:
            sentence = self._alert_sentence(st, alert)
            return "%s %d of %d checkpoints inspected." % (sentence, done, total) if alert.get("state") == "ACTIVE" else sentence
        phase, mode, cp = st.get("phase"), st.get("mode"), st.get("cp", 0)
        closed = st.get("alert") or {}
        if phase == "ALERT" and closed.get("active"):
            return "The incident at %s is closed and the reading is back to %s. %s" % (closed.get("asset"), closed.get("value"), "The patrol resumes." if mode == "AUTO" else "You have control.")
        assets = st.get("assets") or []
        target = assets[cp] if 0 <= cp < len(assets) else None
        lead = "Mission paused. " if st.get("paused") else ""
        if phase == "STANDBY":
            return lead + "The robot is docked and waiting for the operator. No mission is running."
        if phase == "COMPLETE":
            return lead + self._summary_text(st, final=True)
        if phase == "RETURN":
            dock = math.hypot((self.site or {}).get("dockX", st.get("x", 0)) - st.get("x", 0), (self.site or {}).get("dockZ", st.get("z", 0)) - st.get("z", 0))
            how = "The robot is returning to the dock" if mode == "AUTO" else "Manual control: drive back to the dock"
            return lead + "All %d checkpoints are inspected. %s, %s away." % (total, how, _metres(dock))
        if phase == "INSPECT" and target:
            place = "checkpoint %d of %d, %s" % (cp + 1, total, target.get("label")) if cp < total else target.get("label")
            verdict = st.get("verdict") or ""
            if verdict.startswith("Within band"):
                return lead + "At %s: %s, within band. %s" % (place, st.get("reading"), self._progress_tail(st))
            if verdict.startswith("OUT OF BAND"):
                return lead + "At %s: %s, out of band. %s" % (place, st.get("reading"), self._progress_tail(st))
            return lead + "Inspecting %s, scan %d %% complete. %s" % (place, round((st.get("scan") or 0) * 100), self._progress_tail(st))
        if phase == "TRANSIT" and target:
            distance = _metres(self._distance(target, st))
            if str(st.get("status", "")).startswith("Driving to"):
                going = str(st["status"])[len("Driving to "):].split(" · ")[0]
                return lead + "The robot is driving itself to %s. %s" % (going, self._progress_tail(st))
            if mode == "AUTO":
                return lead + "Autonomous patrol, heading to checkpoint %d of %d, %s. %s" % (cp + 1, total, target.get("label"), self._progress_tail(st))
            return lead + "Manual control. Next is checkpoint %d of %d, %s, %s away. %s" % (cp + 1, total, target.get("label"), distance, self._progress_tail(st))
        return lead + (st.get("status") or "No status available.").replace(" · ", ", ") + "."

    def _do_status(self, slots, ctx):
        return Reply(text=self._status_text(ctx["st"]))

    def _do_progress(self, slots, ctx):
        st = ctx["st"]
        done, total = st.get("done", 0), st.get("total", 0)
        left = total - done
        text = "%d of %d checkpoints are inspected" % (done, total)
        if left > 0:
            nxt = self._next_checkpoint(st)
            text += ", %d to go." % left
            if nxt:
                text += " Next is %s." % nxt[1].get("label")
        else:
            text += "."
        elapsed = st.get("elapsed") or 0
        if elapsed > 0:
            text += " Mission time %s, %s travelled." % (_duration_text(elapsed), _metres(st.get("dist") or 0))
        return Reply(text=text)

    def _do_elapsed(self, slots, ctx):
        st = ctx["st"]
        if self.report and st.get("phase") == "COMPLETE":
            return Reply(text="The mission took %s and the robot travelled %s." % (_duration_text(self.report.get("duration", 0)), _metres(self.report.get("distance", 0))))
        if st.get("phase") == "STANDBY":
            return Reply(text="No mission is running yet.")
        return Reply(text="Mission time is %s, with %s travelled so far." % (_duration_text(st.get("elapsed") or 0), _metres(st.get("dist") or 0)))

    def _do_battery(self, slots, ctx):
        st = ctx["st"]
        level = round(st.get("batt") or 0)
        note = " That is low: consider returning to the dock." if level < 25 else ""
        return Reply(text="Robot battery is at %d %%, after %s travelled.%s" % (level, _metres(st.get("dist") or 0), note))

    def _do_robot(self, slots, ctx):
        st = ctx["st"]
        mode = "autonomous mode" if st.get("mode") == "AUTO" else "manual control"
        speed = st.get("spd") or 0
        moving = "moving at %.1f metres per second" % speed if speed > 0.1 else "standing still"
        name = (self.site or {}).get("robot") or "The robot"
        return Reply(text="%s is in %s, %s, battery %d %%. %s" % (name.title() if name.isupper() else name, mode, moving, round(st.get("batt") or 0),
                                                                  (st.get("status") or "").replace(" · ", ", ").rstrip(".") + "."))

    def _do_sensors(self, slots, ctx):
        st = ctx["st"]
        sensors = st.get("sensors") or []
        if not sensors:
            return Reply(text="The robot reports no environmental sensors at this site.")
        wanted = slots.get("sensor")
        chosen = [s for s in sensors if s.get("label") == wanted] or sensors
        parts = ["%s %s %s" % (s.get("label"), ("%.1f" % s.get("v", 0)).rstrip("0").rstrip(".") if isinstance(s.get("v"), float) else s.get("v"), s.get("unit", "")) for s in chosen]
        warn = [s.get("label") for s in sensors if s.get("warn")]
        text = "%s." % ", ".join(parts)
        text += " %s above the warning level." % (_join(warn) + (" is" if len(warn) == 1 else " are")) if warn else " All below warning levels."
        return Reply(text=text)

    def _do_where(self, slots, ctx):
        st = ctx["st"]
        site = self._site_name()
        phase, cp, total = st.get("phase"), st.get("cp", 0), st.get("total", 0)
        assets = st.get("assets") or []
        target = assets[cp] if 0 <= cp < len(assets) else None
        lead = "On the digital twin of %s. " % site
        if phase in ("STANDBY", "COMPLETE"):
            return Reply(text=lead + "The robot is at its dock.")
        if phase in ("INSPECT", "ALERT") and target:
            return Reply(text=lead + "The robot is at %s%s." % ("checkpoint %d of %d, " % (cp + 1, total) if cp < total else "", target.get("label")))
        if phase == "RETURN":
            dock = math.hypot((self.site or {}).get("dockX", 0) - st.get("x", 0), (self.site or {}).get("dockZ", 0) - st.get("z", 0))
            return Reply(text=lead + "The robot is on its way back, %s from the dock." % _metres(dock))
        nearest = min(assets, key=lambda a: a.get("d") or 1e9) if assets else None
        text = lead
        if target:
            text += "The robot is %s from checkpoint %d, %s" % (_metres(self._distance(target, st)), cp + 1, target.get("label"))
            text += ", near %s." % nearest.get("label") if nearest and nearest["id"] != target["id"] and (nearest.get("d") or 99) < 6 else "."
        return Reply(text=text)

    def _do_next(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        total, done = st.get("total", 0), st.get("done", 0)
        nxt = self._next_checkpoint(st)
        if slots.get("count") or alert:
            assets, cps = st.get("assets") or [], st.get("cps") or []
            left = [assets[i].get("label") for i in range(min(total, len(assets), len(cps))) if cps[i].get("s", 0) < 3]
            if alert and not slots.get("count"):
                text, pending = self._next_action(st)
                self._pending = (pending[0], pending[1], self.clock() + 30) if pending else None
                return Reply(text=text)
            if not left:
                return Reply(text="No checkpoints are left: all %d are inspected." % total)
            if len(left) == 1:
                lead = "One checkpoint remains: %s." % left[0]
            elif len(left) <= 3:
                lead = "%d checkpoints remain: %s." % (len(left), _join(left))
            else:
                lead = "%d checkpoints remain, starting with %s." % (len(left), left[0])
            return Reply(text=lead + (" The robot is holding on the alert first." if alert else ""))
        if nxt is None:
            if st.get("phase") == "COMPLETE":
                return Reply(text="Nothing is left: the mission is complete and the report is ready.")
            if st.get("phase") == "INSPECT" and done < total:
                return Reply(text="This is the last checkpoint. After the scan the robot returns to the dock.")
            return Reply(text="All %d checkpoints are inspected. Next is the return to the dock." % total)
        i, asset = nxt
        remaining = total - done - (1 if st.get("phase") == "INSPECT" and (st.get("cps") or [{}])[st.get("cp", 0)].get("s", 0) < 3 else 0)
        text = "Next is checkpoint %d of %d, %s, %s %s." % (i + 1, total, asset.get("label"), _metres(self._distance(asset, st)), self._bearing(asset))
        if remaining > 1:
            text += " %d checkpoints remain." % remaining
        elif remaining == 1:
            text += " It is the last one."
        return Reply(text=text)

    def _do_distance(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        q = ctx["q"]
        if alert and re.search(r"\beta\b|\bcrew\b|\bteam\b|\bthey\b|arrive", q) and not slots.get("asset"):
            stage, crew = alert.get("state"), alert.get("crew") or "The response crew"
            if stage == "DISPATCHED":
                return Reply(text="%s arrives in %s." % (crew, _duration_text(alert.get("eta") or 0)))
            if stage == "ON SCENE":
                return Reply(text="%s is already on scene." % crew)
            return Reply(text="%s has not been dispatched yet. Say dispatch to send them." % crew)
        if re.search(r"\bdock\b|\bhome\b|\bbase\b", q) and self.site:
            dock = math.hypot(self.site.get("dockX", 0) - st.get("x", 0), self.site.get("dockZ", 0) - st.get("z", 0))
            return Reply(text="The dock is %s from the robot." % _metres(dock) if dock > 1.5 else "The robot is at the dock.")
        aid = slots.get("asset")
        if aid and slots.get("how") != "next":
            asset = self._asset(aid, st)
            distance = self._distance(asset, st)
            if distance < 1.5:
                return Reply(text="The robot is at %s." % asset.get("label"))
            return Reply(text="%s is %s from the robot, %s." % (asset.get("label"), _metres(distance), self._bearing(asset)))
        nxt = self._next_checkpoint(st)
        if nxt is None:
            if st.get("phase") == "RETURN" and self.site:
                dock = math.hypot(self.site.get("dockX", 0) - st.get("x", 0), self.site.get("dockZ", 0) - st.get("z", 0))
                return Reply(text="No checkpoints are left. The dock is %s away." % _metres(dock))
            return Reply(text="No checkpoints are left on this mission.")
        i, asset = nxt
        slots["asset"] = asset["id"]
        distance = self._distance(asset, st)
        speed = st.get("spd") or 0
        tail = ", about %s at the current speed" % _duration_text(distance / speed) if speed > 0.4 else ""
        return Reply(text="Checkpoint %d, %s, is %s %s%s." % (i + 1, asset.get("label"), _metres(distance), self._bearing(asset), tail))

    def _alert_short(self, alert):
        stage, name, crew = alert.get("state"), alert.get("asset") or "the asset", alert.get("crew") or "The response crew"
        if stage == "ACTIVE":
            return "Critical alert at %s, awaiting acknowledgement." % name
        if stage == "ACKNOWLEDGED":
            return "The alert at %s is acknowledged, but %s is not dispatched yet." % (name, _lower_first(crew) if crew.startswith("The ") else crew)
        if stage == "DISPATCHED":
            return "%s is on the way to the alert at %s, arriving in %s." % (crew, name, _duration_text(alert.get("eta") or 0))
        return "%s is on scene at %s; the reading is %s against a %s limit." % (crew, name, alert.get("value", ""), alert.get("limit", ""))

    def _do_attention(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        out = self._out_of_band(st)
        listed = ["%s at %s" % (a.get("label"), a.get("value")) for a in out[:3]]
        more = " and %d more" % (len(out) - 3) if len(out) > 3 else ""
        extras = []
        orders = [a for a in st.get("assets") or [] if a.get("o") in (1, 2, 3)]
        if orders:
            step = {1: "waiting for service", 2: "in service", 3: "waiting for verification"}
            extras.append("work order on %s %s" % (orders[0].get("label"), step[orders[0]["o"]]))
        warn = [x for x in st.get("sensors") or [] if x.get("warn")]
        if warn:
            extras.append("%s above its warning level at %s %s" % (warn[0].get("label"), ("%.1f" % warn[0].get("v", 0)).rstrip("0").rstrip("."), warn[0].get("unit", "")))
        if not alert and not out and not extras:
            return Reply(text="Nothing needs attention: all %d monitored assets are within band and there is no active alert." % len(st.get("assets") or []))
        waiting = [a for a in out if a.get("o", 0) == 0]
        if len(waiting) == 1 and not alert:
            self._pending = ("workorder", {"asset": waiting[0]["id"]}, self.clock() + 30)
        if alert:
            second = (["out of band: %s%s" % (_join(listed), more)] if out else []) + extras
            return Reply(text=self._alert_short(alert) + (" Also %s." % "; ".join(second) if second else ""))
        if out:
            first = "One asset is out of band: %s." % listed[0] if len(out) == 1 else "%d assets are out of band: %s%s." % (len(out), _join(listed), more)
            return Reply(text=first + (" Also %s." % "; ".join(extras) if extras else " No active alert."))
        return Reply(text=_upper_first("; ".join(extras)) + ". No active alert, and all assets are within band.")

    def _do_findings(self, slots, ctx):
        st = ctx["st"]
        assets, cps, total = st.get("assets") or [], st.get("cps") or [], st.get("total", 0)
        normal, items = 0, []
        for i, cp in enumerate(cps[:len(assets)]):
            s, label, value = cp.get("s", 0), assets[i].get("label"), cp.get("v") or assets[i].get("value")
            if s == 3:
                normal += 1
            elif s == 4:
                items.append("%s, critical at %s" % (label, value))
            elif s == 5:
                items.append("%s, resolved and verified at %s" % (label, value))
            elif s == 6:
                items.append("%s, out of band at %s" % (label, value))
        done = st.get("done", 0)
        if done == 0:
            return Reply(text="Nothing has been inspected yet on this mission.")
        if not items:
            return Reply(text="No findings so far: %d of %d checkpoints inspected, all within band." % (done, total))
        return Reply(text="%s so far: %s. %s within band." % (_upper_first(_plural(len(items), "finding")), "; ".join(items[:3]), _upper_first(_plural(normal, "checkpoint"))))

    def _do_what_happened(self, slots, ctx):
        st = ctx["st"]
        q = ctx["q"]
        alert = (st.get("alert") or {}) if (st.get("alert") or {}).get("active") else None
        if re.search(r"\bwhy\b", q) and not self._alert_live(st):
            phase = st.get("phase")
            if st.get("paused"):
                return Reply(text="The robot is stopped. Say resume to continue.")
            if phase == "INSPECT":
                return Reply(text="The robot stopped to inspect %s. It moves on when the scan is complete." % (st.get("target") or "the checkpoint"))
            if phase in ("COMPLETE", "STANDBY"):
                return Reply(text="The robot is docked. " + ("The mission is complete." if phase == "COMPLETE" else "No mission is running."))
            if st.get("mode") == "MANUAL":
                return Reply(text="The robot is under manual control and waits for your stick. Say start the patrol to let it drive itself.")
            return Reply(text="The robot is not stopped: " + _lower_first(self._status_text(st)))
        if alert:
            title = str(alert.get("title", ""))
            name = alert.get("asset") or title.split(" · ")[0]
            problem = title.split(" · ", 1)[1] if " · " in title else "alert"
            sentences = [s.strip().rstrip(".") for s in re.split(r"(?<=[.!?])\s+", str(alert.get("detail", ""))) if s.strip()]
            detail = next((s for s in sentences if re.search(r"\d", s)), sentences[0] if sentences else "")
            stage = alert.get("state")
            if stage == "RESOLVED":
                note = (alert.get("note") or "").split(". ")[0].rstrip(".")
                took = alert.get("responseSec") or 0
                text = "%s at %s. Acknowledged in %s; %s, and the reading is back to %s." % (
                    _upper_first(problem), name, _duration_text(took), _lower_first(note) if note else "the crew attended", alert.get("value", "normal"))
                return Reply(text=text)
            tail = {"ACTIVE": "The alert is waiting for acknowledgement.", "ACKNOWLEDGED": "The alert is acknowledged; the crew is not dispatched yet.",
                    "DISPATCHED": "%s arrives in %s." % (alert.get("crew") or "The crew", _duration_text(alert.get("eta") or 0)),
                    "ON SCENE": "%s is on scene." % (alert.get("crew") or "The crew")}.get(stage, "")
            return Reply(text="%s at %s: %s. %s" % (_upper_first(problem), name, _lower_first(detail), tail))
        notable = [text for _, level, text in self.events if level in ("warn", "ok", "ack", "dispatch", "alert")]
        if notable:
            fields = re.sub(r"\b(\d+)/(\d+)\b", r"\1 of \2", notable[-1]).split(" · ")
            last = ", ".join([fields[0][:1].lower() + fields[0][1:]] + [f if re.search(r"[A-Z]-?\d", f.split(" ")[0]) or f.split(" ")[0] in [w for a in st.get("assets") or [] for w in a.get("label", "").split()[:1]] else _lower_first(f) for f in fields[1:]])
            return Reply(text="No incident on this mission so far. Latest event: %s." % last.rstrip("."))
        return Reply(text="No incident so far, and nothing has been inspected yet.")

    def _next_action(self, st, brief=False):
        """The next best action from the alert, work-order and mission state → (text, pending command or None)."""
        alert = self._alert_live(st)
        assets = st.get("assets") or []
        if alert:
            stage, name, crew = alert.get("state"), alert.get("asset") or "the asset", alert.get("crew") or "the response crew"
            if stage == "ACTIVE":
                return "An alert is open at %s. Acknowledge it, then dispatch %s. Do you acknowledge?" % (name, crew), ("ack", {})
            if stage == "ACKNOWLEDGED":
                return "Next, dispatch %s to %s. Shall I dispatch them?" % (crew, name), ("dispatch", {})
            if stage == "DISPATCHED":
                return "%s arrives in %s. Keep the camera on %s; a photo now adds evidence to the report." % (crew, _duration_text(alert.get("eta") or 0), name), ("photo", {})
            return "%s is on scene. Wait until the reading is back under %s; it is %s now." % (crew, alert.get("limit", "the limit"), alert.get("value", "")), None
        for asset in assets:
            order, label = asset.get("o", 0), asset.get("label")
            if order == 1:
                return "A work order is open on %s. Shall I start the service?" % label, ("service", {"asset": asset["id"]})
            if order == 2:
                return "Service is in progress on %s. When it completes, verify the repair with the robot." % label, None
            if order == 3:
                distance = self._distance(asset, st)
                if distance > 12:
                    return "Service is complete on %s, %s away. Shall I send the robot to verify it?" % (label, _metres(distance)), ("goto", {"asset": asset["id"]})
                return "Service is complete on %s. Shall I verify the repair?" % label, ("verify", {"asset": asset["id"]})
        phase, mode = st.get("phase"), st.get("mode")
        cps = st.get("cps") or []
        found = [assets[i] for i, cp in enumerate(cps[:len(assets)]) if cp.get("s") == 6 and assets[i].get("o", 0) == 0]
        if found and not brief:
            return "%s is out of band at %s. Shall I open a work order?" % (found[0].get("label"), found[0].get("value")), ("workorder", {"asset": found[0]["id"]})
        if st.get("paused"):
            return "The robot is stopped. Shall I resume the mission?", ("resume", {})
        if phase == "COMPLETE":
            return "The mission is complete. Shall I open the report?", ("report", {})
        if phase == "STANDBY":
            return "The robot is docked. Drive it with the left stick, or shall I start the patrol?", ("auto", {})
        if phase == "RETURN":
            if mode == "MANUAL":
                return "All checkpoints are done. Shall I take the robot back to the dock?", ("dock", {})
            return "Nothing is needed: the robot is returning to the dock.", None
        if phase == "INSPECT":
            return "Hold still while the robot scans %s." % (st.get("target") or "the checkpoint"), None
        nxt = self._next_checkpoint(st)
        if mode == "MANUAL" and nxt:
            i, asset = nxt
            if brief:
                return "Drive to checkpoint %d, %s, with the left stick, or shall I start the patrol?" % (i + 1, asset.get("label")), ("auto", {})
            return "Drive to checkpoint %d, %s, %s %s, or shall I start the patrol?" % (i + 1, asset.get("label"), _metres(self._distance(asset, st)), self._bearing(asset)), ("auto", {})
        if brief:
            return "The robot is patrolling on its own. Say take control to drive it yourself.", None
        if nxt:
            return "Nothing is needed: the robot is heading to checkpoint %d, %s." % (nxt[0] + 1, nxt[1].get("label")), None
        return "Nothing is needed right now.", None

    def _do_advise(self, slots, ctx):
        st = ctx["st"]
        aid = self._recent_asset(st, 45) if re.search(r"\byou\b|\bit\b|\bthis\b|\bthat\b", ctx["q"]) else None
        asset = self._asset(aid, st) if aid else None
        if asset is not None and not (asset.get("s") == 2 and self._alert_live(st)):
            details, order, label = self._details.get(aid) or {}, asset.get("o", 0), asset.get("label")
            if order == 1:
                self._pending = ("service", {"asset": aid}, self.clock() + 30)
                task = self._task_text(details.get("task")) if details.get("task") else ""
                return Reply(text="Start the service%s. Shall I start it?" % (": %s" % task if task else " on %s" % label))
            if order == 3:
                self._pending = ("verify", {"asset": aid}, self.clock() + 30)
                return Reply(text="Have the robot verify the repair on %s. Shall I?" % label)
            if asset.get("s") == 1 and order == 0:
                self._pending = ("workorder", {"asset": aid}, self.clock() + 30)
                check = self._task_text(details.get("check")) if details.get("check") else ""
                return Reply(text="I would open a work order on %s%s. Shall I open one?" % (label, ", so maintenance can %s" % check if check else ""))
            if asset.get("s") == 0:
                return Reply(text="Nothing for %s: it reads %s, within band." % (label, asset.get("value")))
        text, pending = self._next_action(st)
        self._pending = (pending[0], pending[1], self.clock() + 30) if pending else None
        return Reply(text=text)

    # ---- assets

    def _asset_text(self, asset, st, focus):
        aid, label, value, status = asset["id"], asset.get("label"), asset.get("value", ""), asset.get("s", 0)
        alert = self._alert_live(st)
        if status == 2 and alert:
            lead = "%s: %s %s, critical, against a %s limit." % (label, _lower_first(alert.get("metric") or "reading"), value, alert.get("limit", ""))
            stage = {"ACTIVE": "The alert is waiting for acknowledgement.", "ACKNOWLEDGED": "The alert is acknowledged; the crew is not dispatched yet.",
                     "DISPATCHED": "%s arrives in %s." % (alert.get("crew") or "The crew", _duration_text(alert.get("eta") or 0)),
                     "ON SCENE": "%s is on scene." % (alert.get("crew") or "The crew")}.get(alert.get("state"), "")
            return ("No. " if focus == "ok" else "") + lead + " " + stage
        metric = self._metric(aid, st)
        band = self._band(aid)
        i = self._index(aid, st)
        cps = st.get("cps") or []
        inspected = cps[i] if 0 <= i < len(cps) else {}
        order = asset.get("o", 0)
        reading = "%s %s" % (_lower_first(metric), value) if metric else "reads %s" % value
        if focus == "band":
            if band:
                return "%s: the band is %s. It reads %s, %s." % (label, band, value, "within band" if status == 0 else "out of band")
            return "%s reads %s, %s. I learn its band when the robot inspects it or you select it." % (label, value, "within band" if status == 0 else "out of band")
        if status == 0:
            first = "%s: %s, within band%s." % (label, reading, " (%s)" % band if band and focus != "ok" else "")
            if focus == "ok":
                first = "Yes. %s %s, within band." % (label, "reads %s" % value if not metric else "%s is %s" % (_lower_first(metric), value))
        else:
            first = "%s: %s, out of band%s." % (label, reading, " (%s)" % band if band else "")
            if focus == "ok":
                first = "No. %s %s, %s." % (label, "reads %s" % value if not metric else "%s is %s" % (_lower_first(metric), value), "outside its %s band" % band if band else "out of band")
        second = ""
        if order in (1, 2, 3):
            number = self._order_ids.get(label)
            step = {1: "is open and waiting for service", 2: "is in service", 3: "is serviced and waiting for the robot to verify"}[order]
            second = "%s %s." % (number or "Its work order", step)
        elif status == 1 and order == 0:
            second = "A work order is recommended."
        elif focus in ("full", "ok") or status == 1:
            state = inspected.get("s", 0)
            if state == 5:
                second = "It was restored and verified on this mission%s." % (", work order closed" if order == 4 else "")
            elif state == 3:
                second = "The robot inspected it on this patrol at %s." % inspected.get("v") if focus == "full" else ""
            elif state == 2:
                second = "The robot is inspecting it now."
            elif state == 1:
                second = "The robot is on its way to it."
            elif focus == "full":
                second = "It is %s from the robot and not yet inspected on this patrol." % _metres(self._distance(asset, st)) if i < (st.get("total") or 0) else "It is monitored live and is not on the patrol route."
        if asset.get("flag") and not second:
            second = "It is flagged for follow-up."
        return (first + " " + second).strip()

    def _do_asset(self, slots, ctx):
        st = ctx["st"]
        aid = slots.get("asset")
        if not aid:
            card = st.get("card") or {}
            if card.get("open") and not card.get("instrument"):
                return Reply(text="%s is a visual-only item with no instrument. %s" % (card.get("label"), "It has been checked." if card.get("inspections") else "It has not been checked yet."))
            return Reply(text=FIXED["which_asset"], intent="asset")
        asset = self._asset(aid, st)
        if asset is None:
            card = st.get("card") or {}
            if card.get("open") and card.get("id") == aid:
                return Reply(text="%s is a visual-only item with no instrument. %s" % (card.get("label"), "It has been checked." if card.get("inspections") else "It has not been checked yet."))
            return Reply(text=FIXED["which_asset"], intent="asset")
        if asset.get("s") == 1 and asset.get("o", 0) == 0:
            self._pending = ("workorder", {"asset": aid}, self.clock() + 30)
        return Reply(text=self._asset_text(asset, st, slots.get("focus") or "reading"))

    def _target(self, slots, ctx):
        """Asset an action applies to → (asset dict or None, commands to select it)."""
        st = ctx["st"]
        aid = slots.get("asset") or self._implied_asset(st, ctx)
        if not aid:
            return None, []
        slots["asset"] = aid
        asset = self._asset(aid, st)
        if asset is None:
            return None, []
        selected = ctx.get("sel") or self._selected_id(st)
        ctx["sel"] = aid
        return asset, ([] if selected == aid else [{"cmd": "select", "s": aid}])

    def _view_ui(self, slots):
        names = {"thermal": "thermal view", "uav": "drone overview", "ptz": "inspection camera"}
        view = slots.get("view")
        return ([{"ui": "view", "s": view}], " On the %s." % names[view]) if view else ([], "")

    def _do_select(self, slots, ctx):
        st = ctx["st"]
        asset, commands = self._target(slots, ctx)
        if asset is None:
            return Reply(text=FIXED["which_asset"])
        ui, tail = self._view_ui(slots)
        commands = commands or [{"cmd": "select", "s": asset["id"]}]
        if re.search(r"\bzoom\b|\bclose ?up\b|\bcloser\b", ctx["q"]):
            commands = commands + [{"cmd": "ptz", "a": 0, "b": 0, "c": 0.5}]
            tail += " Zooming in."
        lead = "Selected." if self._named(slots) else "%s selected." % asset.get("label")
        return Reply(text="%s %s%s" % (lead, self._brief_reading(asset, st), tail), commands=commands, ui=ui)

    def _brief_reading(self, asset, st):
        metric = self._metric(asset["id"], st)
        status = asset.get("s", 0)
        alert = self._alert_live(st)
        if status == 2 and alert:
            return "%s %s, critical." % (alert.get("metric") or "Reading", asset.get("value"))
        word = "within band" if status == 0 else "out of band"
        return "%s %s, %s." % (metric or "Reading", asset.get("value"), word)

    def _do_deselect(self, slots, ctx):
        ctx["sel"] = None
        return Reply(text=FIXED["deselect"], commands=[{"cmd": "select", "s": ""}])

    def _do_locate(self, slots, ctx):
        st = ctx["st"]
        asset, commands = self._target(slots, ctx)
        if asset is None:
            return Reply(text=FIXED["which_asset"])
        ui, tail = self._view_ui(slots)
        distance = self._distance(asset, st)
        where = "The robot is at %s." % asset.get("label") if distance < 1.5 else "%s is %s from the robot, %s." % (asset.get("label"), _metres(distance), self._bearing(asset))
        return Reply(text=where + " It is now selected." + tail, commands=commands or [{"cmd": "select", "s": asset["id"]}], ui=ui)

    def _do_goto(self, slots, ctx):
        st = ctx["st"]
        asset, commands = self._target(slots, ctx)
        if asset is None:
            card = st.get("card") or {}
            if card.get("open") and not card.get("instrument") and not slots.get("asset"):
                if self._alert_live(st):
                    return Reply(text=FIXED["goto_alert"])
                return Reply(text="Driving to %s. Touch the stick to take over." % card.get("label"), commands=[{"cmd": "goto"}])
            return Reply(text="Where to? Name an asset, or say go to the next checkpoint.")
        if self._alert_live(st):
            ctx["blocked"] = True
            return Reply(text=FIXED["goto_alert"])
        distance = self._distance(asset, st)
        if distance < 1.2:
            return Reply(text="The robot is already at %s." % asset.get("label"), commands=commands)
        ui, tail = self._view_ui(slots)
        ctx["went"] = asset["id"]
        i = self._index(asset["id"], st)
        cps = st.get("cps") or []
        pending_scan = 0 <= i < len(cps) and cps[i].get("s", 0) < 3 and st.get("phase") in ("TRANSIT", "RETURN", "STANDBY", "COMPLETE")
        where = _metres(distance) if self._named(slots) else "%s, %s" % (asset.get("label"), _metres(distance))
        if st.get("mode") == "AUTO" and st.get("phase") not in ("STANDBY", "COMPLETE"):
            text = "%s Leaving the patrol: %s away. %s" % (self._vary("go"), where, "The scan starts on arrival; then say continue the patrol." if pending_scan else "Say continue the patrol afterwards.")
        else:
            text = "%s %s away. %s" % (self._vary("go"), _upper_first(where), "The scan starts on arrival." if pending_scan else "Touch the stick to take over.")
        return Reply(text=text + tail, commands=commands + [{"cmd": "goto"}], ui=ui)

    def _do_inspect(self, slots, ctx):
        st = ctx["st"]
        asset, commands = self._target(slots, ctx)
        if asset is None:
            card = st.get("card") or {}
            if card.get("open") and not card.get("instrument"):
                return Reply(text="Visual check recorded for %s, with a photo." % card.get("label"), commands=[{"cmd": "inspect"}])
            return Reply(text="Which asset should the robot inspect? Select one, or name it.")
        if ctx.get("went") == asset["id"]:
            i = self._index(asset["id"], st)
            done = (st.get("cps") or [])[i].get("s", 0) >= 3 if 0 <= i < len(st.get("cps") or []) else False
            return Reply(text="" if not done else "Say inspect again when the robot arrives.")
        if self._alert_live(st):
            return Reply(text="" if ctx.get("blocked") else FIXED["inspect_alert"])
        distance = self._distance(asset, st)
        ui, tail = self._view_ui(slots)
        if st.get("phase") == "INSPECT" and (st.get("scan") or 0) < 1 and st.get("target") == asset.get("label") and (st.get("scan") or 0) > 0:
            return Reply(text="The robot is already scanning %s, %d %% complete." % (asset.get("label"), round((st.get("scan") or 0) * 100)), commands=commands, ui=ui)
        if distance > 14:
            if st.get("phase") in ("STANDBY", "COMPLETE"):
                return Reply(text="%s is %s away and the robot is docked. Say go to it first." % (asset.get("label"), _metres(distance)))
            self._start_sweep(st, [asset["id"]], single=True)
            text = "%s %s is %s away; driving there, and the scan starts on arrival." % (self._vary("go"), "It" if self._named(slots) else asset.get("label"), _metres(distance))
            return Reply(text=text + tail, commands=commands + [{"cmd": "goto"}], ui=ui)
        what = "" if self._named(slots) else " " + asset.get("label")
        return Reply(text="Scanning%s now; the reading follows in a few seconds.%s" % (what, tail), commands=commands + [{"cmd": "inspect"}], ui=ui)

    def _do_photo(self, slots, ctx):
        st = ctx["st"]
        commands = []
        aid = slots.get("asset") if slots.get("how") in ("name", "checkpoint") else None
        selected = ctx.get("sel") or self._selected_id(st)
        if aid and aid != selected:
            commands.append({"cmd": "select", "s": aid})
            ctx["sel"] = selected = aid
        photo = self._next_evidence()
        if aid and commands:
            # the camera has to turn to the asset first: the photo follows a moment later
            self._task_line("Photo %s saved." % photo, commands=[{"cmd": "snapshot"}], delay=2.5, priority=2)
            return Reply(text="Turning the camera to it; the photo follows in a moment.", commands=commands)
        text = "Done, photo %s saved." % photo
        if self._alert_live(st):
            text += " It is filed with the incident."
        return Reply(text=text, commands=[{"cmd": "snapshot"}])

    def _do_flag(self, slots, ctx, clear=False):
        st = ctx["st"]
        asset, commands = self._target(slots, ctx)
        if asset is None:
            card = st.get("card") or {}
            if card.get("open") and not slots.get("asset"):
                flagged = bool(card.get("flagged"))
                if flagged != clear:
                    return Reply(text="%s is %s." % (card.get("label"), "already flagged for follow-up" if flagged else "not flagged"))
                return Reply(text="%s %s." % (card.get("label"), "flag cleared" if clear else "flagged for follow-up"), commands=[{"cmd": "flag"}])
            return Reply(text="Which asset should I flag? Select one, or name it.")
        flagged = bool(asset.get("flag"))
        if flagged and not clear:
            return Reply(text="%s is already flagged for follow-up." % asset.get("label"), commands=commands)
        if not flagged and clear:
            return Reply(text="%s is not flagged." % asset.get("label"), commands=commands)
        if clear:
            return Reply(text="Done, the flag is cleared.", commands=commands + [{"cmd": "flag"}])
        what = "" if self._named(slots) else " " + asset.get("label")
        return Reply(text="Flagged%s for follow-up; it will be in the report." % what, commands=commands + [{"cmd": "flag"}])

    def _do_unflag(self, slots, ctx):
        return self._do_flag(slots, ctx, clear=True)

    def _wo_target(self, slots, ctx, step):
        """Asset for a work-order step: the one named or just talked about, else the one the step obviously belongs to."""
        st = ctx["st"]
        assets = st.get("assets") or []
        cps = st.get("cps") or []
        chosen = slots.get("asset") or ctx.get("asset") or ctx.get("sel")
        if not chosen and self._last_asset and self.clock() - self._last_asset[1] < 45 and self._asset(self._last_asset[0], st):
            chosen = self._last_asset[0]
        if not chosen:
            selected = self._asset(self._selected_id(st), st)
            wanted = {"workorder": (0, 4), "service": (1, 0, 4), "verify": (3,)}[step]
            active = [a for a in assets if a.get("o") in (1, 2, 3)]
            found = [assets[i] for i, cp in enumerate(cps[:len(assets)]) if cp.get("s") == 6 and assets[i].get("o", 0) == 0]
            waiting = [a for a in self._out_of_band(st) if a.get("o", 0) == 0]
            in_step = [a for a in active if a.get("o") in wanted]
            if selected and (selected.get("s") == 2 or selected.get("o") in (1, 2, 3) or (selected.get("s") == 1 and step != "verify")):
                chosen = selected["id"]
            elif len(in_step) == 1:
                chosen = in_step[0]["id"]
            elif len(active) == 1:
                chosen = active[0]["id"]
            elif step != "verify" and len(found) == 1:
                chosen = found[0]["id"]
            elif step != "verify" and not found and len(waiting) == 1:
                chosen = waiting[0]["id"]
            elif selected and not (active or found or waiting):
                chosen = selected["id"]
            elif step == "verify" and not active:
                return None, [], "No repair is waiting for verification. A work order is serviced first, then verified by the robot."
            else:
                pool = active or found or waiting
                if pool:
                    return None, [], "Which asset? %s: %s." % ("Open work orders" if active else "Out of band", _join(a.get("label") for a in pool[:3]))
                return None, [], "Which asset? Select one, or name it."
        slots["asset"] = chosen
        asset, commands = self._target(slots, ctx)
        if asset is None:
            return None, [], "Which asset? Select one, or name it."
        return asset, commands, None

    def _do_workorder(self, slots, ctx):
        st = ctx["st"]
        asset, commands, ask = self._wo_target(slots, ctx, "workorder")
        if asset is None:
            return Reply(text=ask)
        label, order = asset.get("label"), asset.get("o", 0)
        if asset.get("s") == 2 and self._alert_live(st):
            alert = self._alert_live(st)
            if alert.get("state") == "ACTIVE":
                ctx["alert"] = "ACKNOWLEDGED"
                return Reply(text="%s is under a critical alert, handled as an incident. Alert acknowledged; say dispatch to send %s." % (label, alert.get("crew") or "the crew"), commands=[{"cmd": "ack"}], intent="ack")
            return Reply(text="%s is under incident response; the crew handles the repair." % label)
        number = self._order_ids.get(label)
        if order == 1:
            self._pending = ("service", {"asset": asset["id"]}, self.clock() + 30)
            return Reply(text="%s is already open on %s. Shall I start the service?" % (number or "A work order", label), commands=commands)
        if order == 2:
            return Reply(text="%s is already in service on %s." % (number or "The work order", label), commands=commands)
        if order == 3:
            self._pending = ("verify", {"asset": asset["id"]}, self.clock() + 30)
            return Reply(text="%s is serviced and waiting for verification. Shall I verify the repair?" % label, commands=commands)
        self._pending = ("service", {"asset": asset["id"]}, self.clock() + 30)
        what = "" if self._named(slots) else " on %s" % label
        note = "" if asset.get("s") == 1 else " It reads within band, so this one is precautionary."
        return Reply(text="%s Work order opened%s.%s Shall I start the service?" % (self._vary("done"), what, note), commands=commands + [{"cmd": "wo", "s": "diagnose"}])

    def _do_service(self, slots, ctx):
        st = ctx["st"]
        asset, commands, ask = self._wo_target(slots, ctx, "service")
        if asset is None:
            return Reply(text=ask)
        label, order = asset.get("label"), asset.get("o", 0)
        alert = self._alert_live(st)
        if asset.get("s") == 2 and alert:
            if alert.get("state") in ("ACTIVE", "ACKNOWLEDGED"):
                return Reply(text="%s is under a critical alert. Dispatching %s." % (label, alert.get("crew") or "the response crew"), commands=[{"cmd": "dispatch"}], intent="dispatch")
            return Reply(text="%s is already handling %s." % (alert.get("crew") or "The response crew", label))
        if order == 2:
            card = st.get("card") or {}
            eta = " About %s left." % _duration_text(card.get("eta")) if card.get("id") == asset["id"] and card.get("eta") else ""
            return Reply(text="Service is already in progress on %s.%s" % (label, eta), commands=commands)
        if order == 3:
            self._pending = ("verify", {"asset": asset["id"]}, self.clock() + 30)
            return Reply(text="Service is already complete on %s. Shall I verify the repair?" % label, commands=commands)
        what = "" if self._named(slots) else " on %s" % label
        lead = "%s Service started%s" % (self._vary("act"), what) if order == 1 else "%s Work order opened and service started%s" % (self._vary("act"), what)
        return Reply(text=lead + ", about 10 seconds. I will tell you when it is ready to verify.", commands=commands + [{"cmd": "wo", "s": "service"}])

    def _do_verify(self, slots, ctx):
        st = ctx["st"]
        asset, commands, ask = self._wo_target(slots, ctx, "verify")
        if asset is None:
            return Reply(text=ask)
        label, order = asset.get("label"), asset.get("o", 0)
        if asset.get("s") == 2 and self._alert_live(st):
            return Reply(text="%s is under incident response. The robot verifies the reading automatically once the crew has finished." % label)
        if order == 2:
            return Reply(text="Service is still in progress on %s. Verify when it completes." % label, commands=commands)
        if order == 4:
            return Reply(text="%s is already verified and its work order is closed." % label, commands=commands)
        if order in (0, 1):
            self._pending = ("service", {"asset": asset["id"]}, self.clock() + 30)
            return Reply(text="There is nothing to verify on %s yet. %s" % (label, "Shall I start the service?" if order == 1 else "Open a work order and service it first."), commands=commands)
        distance = self._distance(asset, st)
        if distance > 12:
            if self._alert_live(st):
                return Reply(text="The robot must be within 12 metres of %s to verify, and it is holding on the alert." % label)
            self._task = {"kind": "verify", "current": asset["id"], "stage": "going", "since": self.clock(), "targets": [], "results": [], "saw_scan": False,
                          "mute": ("arrive", "result", "idle")}
            return Reply(text="%s It is %s away; I will verify as soon as the robot is within 12 metres." % (self._vary("go"), _metres(distance)),
                         commands=commands + [{"cmd": "goto"}])
        what = "it" if self._named(slots) else label
        return Reply(text="Verifying %s now." % what, commands=commands + [{"cmd": "wo", "s": "validate"}])

    def _do_wo_status(self, slots, ctx):
        st = ctx["st"]
        aid = slots.get("asset")
        assets = st.get("assets") or []
        chosen = [self._asset(aid, st)] if aid and slots.get("how") in ("name", "checkpoint") and self._asset(aid, st) else [a for a in assets if a.get("o", 0) > 0]
        chosen = [a for a in chosen if a]
        if not chosen:
            waiting = [a for a in self._out_of_band(st) if a.get("o", 0) == 0]
            if waiting:
                return Reply(text="No work orders are open. %s out of band and would need one: %s." % ("One asset is" if len(waiting) == 1 else "%d assets are" % len(waiting), _join(a.get("label") for a in waiting[:3])))
            return Reply(text="No work orders are open.")
        step = {0: "has no work order", 1: "is diagnosed and waiting for service", 2: "is in service", 3: "is serviced and waiting for verification", 4: "is verified and closed"}
        parts = []
        for asset in chosen[:3]:
            number = self._order_ids.get(asset.get("label"))
            parts.append("%s%s %s" % (asset.get("label"), " (%s)" % number if number and asset.get("o") else "", step[asset.get("o", 0)]))
        return Reply(text="; ".join(parts) + ".")

    # ---- incident

    def _do_ack(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        if not alert:
            return Reply(text=FIXED["no_alert_ack"])
        crew = alert.get("crew") or "the response crew"
        if (ctx.get("alert") or alert.get("state")) != "ACTIVE":
            stage = alert.get("state")
            if stage == "ACKNOWLEDGED":
                self._pending = ("dispatch", {}, self.clock() + 30)
                return Reply(text="The alert is already acknowledged. Shall I dispatch %s?" % crew)
            return Reply(text="The alert is already acknowledged and %s is %s." % (crew, "on scene" if stage == "ON SCENE" else "on the way"))
        ctx["alert"] = "ACKNOWLEDGED"
        if "dispatch" in ctx.get("following", ()):
            return Reply(text="Alert acknowledged.", commands=[{"cmd": "ack"}])
        self._pending = ("dispatch", {}, self.clock() + 30)
        if self._task is not None and self._task.get("kind") == "walk":
            return Reply(text="Alert acknowledged.", commands=[{"cmd": "ack"}])
        return Reply(text="Alert acknowledged. Shall I dispatch %s?" % crew, commands=[{"cmd": "ack"}])

    def _do_dispatch(self, slots, ctx):
        st = ctx["st"]
        alert = self._alert_live(st)
        if not alert:
            waiting = [a for a in self._out_of_band(st) if a.get("o", 0) == 0]
            if waiting:
                self._pending = ("workorder", {"asset": waiting[0]["id"]}, self.clock() + 30)
                return Reply(text="There is no active alert, so no crew is needed. %s is out of band: say open a work order." % waiting[0].get("label"))
            return Reply(text="There is no active alert, so there is nothing to dispatch.")
        crew = alert.get("crew") or "The response crew"
        stage = ctx.get("alert") or alert.get("state")
        if stage == "DISPATCHED":
            return Reply(text="%s is already on the way, arriving in %s." % (crew, _duration_text(alert.get("eta") or 0)))
        if stage == "ON SCENE":
            return Reply(text="%s is already on scene at %s." % (crew, alert.get("asset")))
        walking = self._task is not None and self._task.get("kind") == "walk"
        if stage == "ACKNOWLEDGED":
            lead = "%s is on the way." % crew if walking else "%s %s is on the way." % (self._vary("done"), crew)
        else:
            lead = "Acknowledged, and %s is on the way." % _lower_first(crew) if crew.startswith("The ") else "Acknowledged, and %s is on the way." % crew
        if ctx.get("alert") == "ACKNOWLEDGED":
            lead = "%s is on the way." % crew
        ctx["alert"] = "DISPATCHED"
        if self._task is not None and self._task.get("kind") == "walk":
            return Reply(text=lead, commands=[{"cmd": "dispatch"}])
        return Reply(text=lead[:-1] + "; the robot stays on the source.", commands=[{"cmd": "dispatch"}])

    def _do_crew(self, slots, ctx):
        alert = self._alert_live(ctx["st"])
        if not alert:
            closed = (ctx["st"].get("alert") or {})
            if closed.get("active"):
                return Reply(text="%s has finished at %s and the incident is closed." % (closed.get("crew") or "The crew", closed.get("asset")))
            return Reply(text="No crew has been called: there is no active alert.")
        stage, crew = alert.get("state"), alert.get("crew") or "The response crew"
        if stage == "DISPATCHED":
            return Reply(text="Yes. %s is on the way and arrives in %s." % (crew, _duration_text(alert.get("eta") or 0)))
        if stage == "ON SCENE":
            return Reply(text="%s is on scene at %s." % (crew, alert.get("asset")))
        self._pending = ("dispatch", {}, self.clock() + 30)
        return Reply(text="Not yet. %s has not been dispatched. Shall I send them?" % crew)

    def _do_incident_trigger(self, slots, ctx):
        st = ctx["st"]
        if self._alert_live(st):
            return Reply(text="An incident is already open at %s." % (self._alert_live(st).get("asset")))
        return Reply(text="Staging the incident: the robot moves to the incident checkpoint and detection follows on camera.", commands=[{"cmd": "incident", "s": "trigger"}])

    def _do_incident_clear(self, slots, ctx):
        if not self._alert_live(ctx["st"]):
            return Reply(text=FIXED["no_alert_clear"])
        return Reply(text="Incident cleared by the presenter. The patrol resumes.", commands=[{"cmd": "incident", "s": "clear"}])

    # ---- movement

    def _do_stop(self, slots, ctx):
        st = ctx["st"]
        commands = [{"cmd": "mode", "s": "manual"}, {"cmd": "drive", "a": 0, "b": 0}]
        if str(st.get("status", "")).startswith("Driving to"):
            # A robot sent to an asset only gives way to stick input: a brief, small turn input releases it (it times out by itself).
            commands.append({"cmd": "drive", "a": 0, "b": 0.25})
        if self._alert_live(st) and st.get("phase") == "ALERT":
            return Reply(text=FIXED["stop_alert"])
        if st.get("phase") in ("STANDBY", "COMPLETE"):
            return Reply(text=FIXED["stop_docked"])
        if st.get("mode") == "MANUAL" and abs(st.get("spd") or 0) < 0.08 and len(commands) == 2:
            return Reply(text="The robot is standing still, under your manual control.", commands=commands)
        return Reply(text="Robot stopped. You have manual control; say continue the patrol to resume.", commands=commands)

    def _do_pause(self, slots, ctx):
        st = ctx["st"]
        if st.get("paused"):
            return Reply(text=FIXED["already_paused"])
        self._pending = ("auto", {}, self.clock() + 60)
        return Reply(text=FIXED["paused"], commands=[{"cmd": "mission", "s": "pause"}])

    def _do_manual(self, slots, ctx):
        st = ctx["st"]
        nxt = self._next_checkpoint(st)
        hint = ""
        if self._alert_live(st):
            hint = " The alert at %s is still open." % self._alert_live(st).get("asset")
        elif nxt and st.get("phase") == "TRANSIT":
            hint = " Next is checkpoint %d, %s, %s %s." % (nxt[0] + 1, nxt[1].get("label"), _metres(self._distance(nxt[1], st)), self._bearing(nxt[1]))
        if st.get("mode") == "MANUAL":
            return Reply(text="You already have manual control. The left stick drives." + hint)
        return Reply(text="You have manual control. The left stick drives." + hint, commands=[{"cmd": "mode", "s": "manual"}])

    def _do_auto(self, slots, ctx):
        st = ctx["st"]
        commands = []
        if st.get("paused"):
            commands.append({"cmd": "mission", "s": "resume"})
        phase, mode = st.get("phase"), st.get("mode")
        if self._alert_live(st):
            text, pending = self._next_action(st)
            self._pending = (pending[0], pending[1], self.clock() + 30) if pending else None
            return Reply(text="The robot is holding on the alert and resumes when the incident is closed. " + text.split(". ", 1)[-1] if st.get("phase") == "ALERT" else FIXED["auto_alert"], commands=commands)
        if phase in ("COMPLETE", "STANDBY"):
            if mode == "AUTO":
                commands.append({"cmd": "mission", "s": "restart"})
            else:
                commands.append({"cmd": "mode", "s": "auto"})
            self._muted["brief"] = self.clock() + 8
            return Reply(text="Starting a new autonomous patrol: %s." % _plural(st.get("total", 0), "checkpoint"), commands=commands)
        nxt = self._next_checkpoint(st)
        where = "checkpoint %d of %d, %s" % (nxt[0] + 1, st.get("total", 0), nxt[1].get("label")) if nxt else "the dock"
        if mode == "AUTO" and not st.get("paused"):
            if phase == "INSPECT":
                return Reply(text="The patrol is already running: the robot is inspecting %s." % (st.get("target") or "a checkpoint"))
            return Reply(text="The patrol is already running: the robot is heading to %s." % where)
        if mode == "AUTO":
            return Reply(text="Mission resumed. The robot is heading to %s." % where, commands=commands)
        commands.append({"cmd": "mode", "s": "auto"})
        if phase == "INSPECT":
            return Reply(text="Autonomous patrol engaged. The robot finishes this scan and continues.", commands=commands)
        return Reply(text="Autonomous patrol engaged. The robot is heading to %s." % where, commands=commands)

    def _do_dock(self, slots, ctx):
        st = ctx["st"]
        phase = st.get("phase")
        if phase in ("STANDBY", "COMPLETE"):
            return Reply(text="The robot is already at the dock.")
        alert = self._alert_live(st)
        if alert and not slots.get("force"):
            return Reply(text="The alert at %s is still open, and recalling the robot would close the incident. Finish the response first, or say return to dock anyway." % alert.get("asset"))
        if phase == "RETURN" and st.get("mode") == "AUTO":
            return Reply(text="The robot is already returning to the dock.")
        left = (st.get("total", 0) - st.get("done", 0)) if phase != "RETURN" else 0
        text = "%s Back to the dock." % self._vary("act") if left <= 0 else "%s Back to the dock, with %s not inspected." % (self._vary("act"), _plural(left, "checkpoint"))
        return Reply(text=text + " The report follows when it docks.", commands=[{"cmd": "mission", "s": "dock"}])

    def _do_restart(self, slots, ctx):
        st = ctx["st"]
        mission = (self.site or {}).get("mission") or "the mission"
        tail = "drive to checkpoint 1 or say start the patrol." if st.get("mode") == "MANUAL" else "the patrol starts from checkpoint 1."
        return Reply(text="Restarting %s. The robot is back at the dock; %s" % (mission, tail), commands=[{"cmd": "mission", "s": "restart"}])

    def _do_site(self, slots, ctx):
        sid, name = slots.get("site"), slots.get("name")
        current = (ctx["st"] or {}).get("site") or (self.site or {}).get("id")
        if sid == current:
            return Reply(text="%s is already on screen." % name)
        if sid == "next":
            ids = list((self.site or {}).get("siteIds") or [])
            names = list((self.site or {}).get("siteNames") or [])
            if current in ids and names:
                k = (ids.index(current) + 1) % len(ids)
                sid, name = ids[k], names[k]
        return Reply(text="Switching to %s. The robot there will be online in a few seconds." % name, commands=[{"cmd": "site", "s": sid}])

    # ---- views

    def _do_view(self, slots, ctx):
        view = slots.get("view")
        return Reply(text=FIXED[view], ui=[{"ui": "view", "s": view}])

    def _do_map(self, slots, ctx):
        return Reply(text=FIXED["map"], ui=[{"ui": "map"}])

    def _do_map_off(self, slots, ctx):
        return Reply(text=FIXED["map_off"], ui=[{"ui": "map", "on": False}])

    def _do_zoom(self, slots, ctx):
        step = (1.0 if slots.get("big") else 0.5) * slots.get("step", 1)
        return Reply(text=FIXED["zoom_in" if step > 0 else "zoom_out"], commands=[{"cmd": "ptz", "a": 0, "b": 0, "c": step}])

    def _do_center(self, slots, ctx):
        return Reply(text=FIXED["center"], commands=[{"cmd": "centre"}])

    def _do_look(self, slots, ctx):
        pan, tilt = {"left": (-25, 0), "right": (25, 0), "up": (0, 12), "down": (0, -12)}[slots.get("dir", "left")]
        return Reply(text="Camera %s." % slots.get("dir"), commands=[{"cmd": "ptz", "a": pan, "b": tilt, "c": 0}])

    # ---- reporting

    def _findings(self, st, report=None):
        """The checkpoints that were not simply normal, as short phrases."""
        assets, cps = st.get("assets") or [], st.get("cps") or []
        incident = str((report or {}).get("incident") or "").split(" · ")[0]
        out = []
        for i, cp in enumerate(cps[:min(len(assets), st.get("total", 0) or len(cps))]):
            label, state = assets[i].get("label"), cp.get("s", 0)
            if state == 4:
                out.append("%s, critical at %s" % (label, cp.get("v")))
            elif state == 5 and label == incident and report.get("responseSec"):
                out.append("%s, a critical alert acknowledged in %s and closed in %s" % (label, _duration_text(report.get("responseSec", 0)), _duration_text(report.get("resolveSec", 0))))
            elif state == 5:
                out.append("%s, resolved" % label)
            elif state == 6:
                out.append("%s, out of band at %s" % (label, cp.get("v")))
        return out

    def _summary_text(self, st, final):
        report = self.report
        if report and final:
            text = "Mission complete in %s, %s travelled." % (_duration_text(report.get("duration", 0)), _metres(report.get("distance", 0)))
            findings = self._findings(st, report)
            text += " Of %s, %d were normal" % (_plural(int(report.get("checkpoints", 0)), "checkpoint"), int(report.get("normal", 0)))
            listed = (findings[0] if len(findings) == 1 else "; ".join(findings[:-1]) + "; and " + findings[-1]) if findings else ""
            text += (", with %s: %s." % (_plural(len(findings), "finding"), listed)) if findings else ", with no findings."
            return text
        cps = (st.get("cps") or [])[:st.get("total", 0)]
        findings = sum(1 for cp in cps if cp.get("s", 0) >= 4)
        normal = sum(1 for cp in cps if cp.get("s", 0) == 3)
        lead = "Mission complete" if st.get("phase") == "COMPLETE" else "So far"
        return "%s: %d of %d checkpoints inspected, %d normal, %s, %s travelled in %s." % (
            lead, st.get("done", 0), st.get("total", 0), normal, _plural(findings, "finding"), _metres(st.get("dist") or 0), _duration_text(st.get("elapsed") or 0))

    def _do_report(self, slots, ctx):
        st = ctx["st"]
        if st.get("phase") == "STANDBY" and not self.report:
            return Reply(text="No mission has run yet, so there is nothing to report.", ui=[{"ui": "report"}])
        final = bool(self.report) and st.get("phase") == "COMPLETE"
        text = self._summary_text(st, final)
        if final:
            text += " The report is on screen."
        elif self._alert_live(st):
            text += " An incident is open at %s. The full report is issued when the robot docks." % self._alert_live(st).get("asset")
        else:
            text += " The full report is issued when the robot docks."
        return Reply(text=text, ui=[{"ui": "report"}])

    # ============================================================================ optional LLM fallback

    def _llm_snapshot(self):
        st = self._live()
        if st is None:
            return {"robot": "offline", "note": "digital twin of the site, simulated robot"}
        alert = st.get("alert") or {}
        return {
            "note": "digital twin of the site driven by a simulated robot; all readings are simulated",
            "site": self._site_name(), "mission": (self.site or {}).get("mission"), "robot": (self.site or {}).get("robot"),
            "mode": st.get("mode"), "phase": st.get("phase"), "status": st.get("status"), "paused": st.get("paused"),
            "checkpoints_done": st.get("done"), "checkpoints_total": st.get("total"), "battery_percent": round(st.get("batt") or 0),
            "elapsed_s": round(st.get("elapsed") or 0), "distance_m": round(st.get("dist") or 0), "speed_mps": round(st.get("spd") or 0, 1),
            "alert": {k: alert.get(k) for k in ("state", "severity", "title", "detail", "asset", "metric", "value", "limit", "crew", "eta", "note")} if alert.get("active") else None,
            "assets": [{"name": a.get("label"), "reading": a.get("value"), "status": ("normal", "out of band", "critical")[min(2, a.get("s", 0))],
                        "band": self._band(a["id"]), "work_order": ("none", "diagnosed", "in service", "awaiting verification", "closed")[min(4, a.get("o", 0))],
                        "distance_m": round(self._distance(a, st)), "selected": bool(a.get("sel")), "flagged": bool(a.get("flag"))} for a in st.get("assets") or []],
            "sensors": [{"name": s.get("label"), "value": s.get("v"), "unit": s.get("unit"), "warning": s.get("warn")} for s in st.get("sensors") or []],
            "recent_events": [text for _, _, text in list(self.events)[-6:]],
            "report": {k: v for k, v in (self.report or {}).items() if k not in ("t", "ts")} or None,
        }

    LLM_TIMEOUT = 4.0

    async def _llm(self, question):
        """Two grounded sentences from a local model, or None. Never waits longer than LLM_TIMEOUT seconds."""
        try:
            import aiohttp
        except ImportError:
            return None
        system = ("You are the operations assistant in the control room of a remote inspection robot. The site is a digital twin driven by a simulated robot; never present it as real. "
                  "Answer the operator in at most two short, plain sentences, using only facts in SNAPSHOT and PRODUCT. If they do not contain the answer, say that you do not have that information. "
                  "Never give prices, customers, deployments or dates. No lists, no markdown, no speculation, no marketing language. Give the answer only, without explaining your reasoning.")
        product = {"what_it_is": FIXED["about"], "where_the_ai_runs": KNOWLEDGE["where_ai"], "integration": KNOWLEDGE["integration"], "direction": KNOWLEDGE["roadmap"],
                   "sectors": KNOWLEDGE["sector"]}
        user = "SNAPSHOT:\n%s\n\nPRODUCT:\n%s\n\nOPERATOR: %s" % (json.dumps(self._llm_snapshot(), ensure_ascii=False, separators=(",", ":")),
                                                               json.dumps(product, ensure_ascii=False, separators=(",", ":")), question)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        ollama = ":11434" in self.llm_url
        if ollama:   # the native endpoint is the only one that takes the CPU-only and keep-alive options
            url = re.sub(r"/v1$", "", self.llm_url) + "/api/chat"
            body = {"model": self.llm_model, "messages": messages, "stream": False, "think": False, "keep_alive": os.environ.get("TATWEER_LLM_KEEP_ALIVE", "300s"),
                    "options": {"num_gpu": 0, "num_predict": 90, "temperature": 0.2, "num_ctx": 4096}}
        else:
            url = self.llm_url + "/chat/completions"
            body = {"model": self.llm_model, "messages": messages, "max_tokens": 160, "temperature": 0.2, "stream": False}

        async def call(payload, limit):
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=limit)) as session:
                async with session.post(url, json=payload) as response:
                    if response.status != 200:
                        raise RuntimeError("HTTP %s" % response.status)
                    data = await response.json()
                    return (data["message"].get("content") if ollama else data["choices"][0]["message"].get("content")) or ""

        try:
            content = await asyncio.wait_for(call(body, self.LLM_TIMEOUT), timeout=self.LLM_TIMEOUT)
        except Exception as error:
            log.info("LLM fallback gave no answer in time (%s)", error.__class__.__name__)
            if ollama and (self._llm_warming is None or self._llm_warming.done()):
                # most often the model was not in memory: let it load in the background so the next question is answered
                warm = dict(body, messages=[{"role": "user", "content": "ok"}], options=dict(body["options"], num_predict=1))
                self._llm_warming = self._background(asyncio.wait_for(call(warm, 60.0), timeout=60.0))
            return None
        content = re.sub(r"<think>.*?(?:</think>|$)", " ", content, flags=re.S)
        content = re.sub(r"[*_#`]+", "", content).strip()
        if not content or re.match(r"(?:okay|ok|alright|hmm|let me|let's|first,|we are given|we need|we must|we have|looking at|the (?:user|operator) (?:is|asks|wants|asked))\b", content, re.I):
            return None     # empty, or the model's reasoning instead of an answer
        sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", content) if x.strip()]
        answer = " ".join(sentences[:2])
        return answer[:320] if answer else None

    # ====================================================================================== speech

    def _background(self, coroutine):
        """Run a coroutine on the gateway's loop if there is one; without a loop (plain scripts) do nothing."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            coroutine.close()
            return None
        task = loop.create_task(coroutine)
        task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
        return task

    # ---- text to speech

    def _voice_settings(self):
        return (os.environ.get("TATWEER_VOICE", "af_heart"), float(os.environ.get("TATWEER_VOICE_SPEED", "1.06")))

    def _voice_key(self, said):
        voice, speed = self._voice_settings()
        engine = os.environ.get("TATWEER_TTS", "kokoro")
        return hashlib.sha1(("%s|%s|%.2f|%s" % (engine, voice, speed, said)).encode()).hexdigest()[:20]

    def _load_index(self):
        with self._index_lock:
            if self._voice_index is None:
                self.voice_dir.mkdir(parents=True, exist_ok=True)
                try:
                    self._voice_index = json.loads((self.voice_dir / "index.json").read_text())
                except (OSError, ValueError):
                    self._voice_index = {}
            return self._voice_index

    def _save_index(self):
        with self._index_lock:
            temporary = self.voice_dir / "index.json.tmp"
            temporary.write_text(json.dumps(self._voice_index))
            temporary.replace(self.voice_dir / "index.json")

    def _cached(self, key):
        entry = self._load_index().get(key)
        if entry and (self.voice_dir / entry[0]).exists():
            return "/voice/" + entry[0], int(entry[1])
        return None

    async def speak(self, text: str) -> tuple:
        """Text → ("/voice/<hash>.mp3", duration in ms). Cached by voice and text."""
        said = spoken(text)
        if not said:
            raise ValueError("nothing to say")
        key = self._voice_key(said)
        hit = self._cached(key)
        if hit:
            return hit
        loop = asyncio.get_running_loop()
        future = self._inflight.get(key)
        if future is None:
            future = loop.run_in_executor(self._pool, self._synthesise, said, key)
            self._inflight[key] = future
            future.add_done_callback(lambda f, k=key: self._inflight.pop(k, None))
        return await asyncio.shield(future)

    def _parts(self, text):
        """A line split into the sentences it will be spoken in (very short ones stay with their neighbour)."""
        chunks = []
        for part in [p for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text.strip()) if p]:
            if chunks and (len(chunks[-1].split()) < 3 or len(part.split()) < 3):
                chunks[-1] += " " + part
            else:
                chunks.append(part)
        if chunks and len(chunks[0].split()) > 12:
            # a long opening sentence is spoken from its first clause, so the first sound comes sooner
            m = re.search(r"^((?:\S+\s+){4,}?\S+[:;])\s+(\S.*)$", chunks[0])
            if m and len(m.group(2).split()) >= 3:
                chunks[0:1] = [m.group(1), m.group(2)]
        return chunks

    async def speak_parts(self, text: str):
        """Async generator of (url, ms, sentence): the first sentence is ready to play while the rest is synthesised.
        A line already in the cache comes back whole, as one part."""
        said = spoken(text)
        if not said:
            return
        whole = self._cached(self._voice_key(said))
        parts = self._parts(text)
        if whole or len(parts) <= 1:
            url, ms = whole or await self.speak(text)
            yield url, ms, text
            return
        # the first sentence gets the whole machine; the rest is synthesised together while it plays
        url, ms = await self.speak(parts[0])
        tasks = [asyncio.ensure_future(self.speak(part)) for part in parts[1:]]
        try:
            yield url, ms, parts[0]
            for part, task in zip(parts[1:], tasks):
                url, ms = await task
                yield url, ms, part
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()

    def speak_blocking(self, text: str) -> tuple:
        """Same as speak(), for scripts without an event loop."""
        said = spoken(text)
        key = self._voice_key(said)
        return self._cached(key) or self._synthesise(said, key)

    def _synthesise(self, said, key):
        started = time.perf_counter()
        hit = self._cached(key)
        if hit:
            return hit
        engine = self._tts_engine()
        if engine is None:
            raise RuntimeError("no text-to-speech engine available")
        pcm, rate = self._render(engine, said)
        if self._mp3 is None:
            self._mp3 = self._ffmpeg_has_mp3()
        name = key + (".mp3" if self._mp3 else ".wav")
        path = self.voice_dir / name
        temporary = self.voice_dir / ("." + name + ".%d.tmp" % threading.get_ident())
        if self._mp3:
            done = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
                                   "-codec:a", "libmp3lame", "-b:a", "64k", "-f", "mp3", str(temporary)], input=pcm.tobytes(), capture_output=True, timeout=30)
            if done.returncode != 0:
                raise RuntimeError("ffmpeg: " + done.stderr.decode(errors="replace")[-200:])
        else:
            with wave.open(str(temporary), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(rate)
                out.writeframes(pcm.tobytes())
        temporary.replace(path)
        ms = int(round(len(pcm) * 1000.0 / rate))
        self._load_index()[key] = [name, ms, said[:120]]
        self._save_index()
        took = (time.perf_counter() - started) * 1000
        self.stats["tts_ms"].append(round(took))
        log.debug("tts %.0f ms for %d ms of audio: %s", took, ms, said)
        return "/voice/" + name, ms

    def _render(self, engine, said):
        """Samples for a whole line. Sentences are synthesised in parallel and kept, so a line costs its longest new sentence."""
        import numpy as np

        parts = [p for p in re.split(r"(?<=[.!?])\s+", said) if p]
        chunks = []
        for part in parts:          # a very short sentence ("Yes.") is spoken together with its neighbour
            if chunks and (len(chunks[-1].split()) < 3 or len(part.split()) < 3):
                chunks[-1] += " " + part
            else:
                chunks.append(part)

        def one(chunk):
            hit = self._sentences.get(chunk)
            if hit is None:
                hit = engine(chunk)
                with self._index_lock:
                    self._sentences[chunk] = hit
                    while len(self._sentences) > 240:
                        self._sentences.pop(next(iter(self._sentences)))
            return hit

        rendered = list(self._chunk_pool.map(one, chunks)) if len(chunks) > 1 else [one(chunks[0])]
        rate = rendered[0][1]
        gap = np.zeros(int(rate * 0.30), "<i2")
        lead, tail = np.zeros(int(rate * 0.06), "<i2"), np.zeros(int(rate * 0.14), "<i2")
        pieces = [lead]
        for k, (pcm, _) in enumerate(rendered):
            pieces += [gap, pcm] if k else [pcm]
        return np.concatenate(pieces + [tail]), rate

    @staticmethod
    def _ffmpeg_has_mp3():
        exe = shutil.which("ffmpeg")
        if not exe:
            return False
        try:
            listing = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=10).stdout
        except Exception:
            return False
        return "libmp3lame" in listing

    def _tts_engine(self):
        """Loaded lazily, once. Returns a function said → (int16 samples, rate), or None."""
        with self._tts_lock:
            if self._tts is not None or self.tts_engine == "off":
                return self._tts
            self.voice_dir.mkdir(parents=True, exist_ok=True)
            wanted = os.environ.get("TATWEER_TTS", "kokoro")
            for name, loader in (("kokoro", self._load_kokoro), ("piper", self._load_piper)):
                if wanted in ("off", "none") or (wanted == "piper" and name == "kokoro"):
                    continue
                try:
                    started = time.perf_counter()
                    self._tts = loader()
                    self.tts_engine = name
                    log.info("assistant voice: %s (%s) loaded in %.1f s", name, self._voice_settings()[0] if name == "kokoro" else "piper voice", time.perf_counter() - started)
                    return self._tts
                except Exception as error:
                    log.warning("assistant voice engine %s unavailable: %s", name, error)
            self.tts_engine = "off"
            return None

    def _load_kokoro(self):
        import numpy as np
        import onnxruntime as rt
        from kokoro_onnx import Kokoro

        folder = Path(os.environ.get("TATWEER_KOKORO_DIR", Path.home() / ".cache" / "kokoro-onnx"))
        folder.mkdir(parents=True, exist_ok=True)
        base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
        for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            target = folder / name
            if not target.exists() or target.stat().st_size < 1 << 20:
                log.info("downloading %s", name)
                temporary = folder / (name + ".part")
                with urllib.request.urlopen(base + name, timeout=30) as source, open(temporary, "wb") as out:
                    shutil.copyfileobj(source, out, 1 << 20)
                temporary.replace(target)
        options = rt.SessionOptions()
        options.intra_op_num_threads = int(os.environ.get("TATWEER_TTS_THREADS", "8"))
        options.inter_op_num_threads = 1
        session = rt.InferenceSession(str(folder / "kokoro-v1.0.onnx"), options, providers=["CPUExecutionProvider"])   # CPU only: the GPU is shared
        kokoro = Kokoro.from_session(session, str(folder / "voices-v1.0.bin"))
        voice, speed = self._voice_settings()
        if voice not in kokoro.voices:
            raise RuntimeError("voice %s is not in the Kokoro voice pack" % voice)
        language = "en-gb" if voice[:1] == "b" else "en-us"

        def run(said):
            samples, rate = kokoro.create(said, voice=voice, speed=speed, lang=language)
            samples = _trim_pauses(np.asarray(samples, dtype=np.float32), rate, np)
            peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
            if peak > 0:
                samples = samples * min(0.89 / peak, 2.0)
            edge = int(rate * 0.012)
            if len(samples) > 2 * edge:
                ramp = np.linspace(0.0, 1.0, edge, dtype=np.float32)
                samples[:edge] *= ramp
                samples[-edge:] *= ramp[::-1]
            return (samples * 32767.0).astype("<i2"), rate

        return run

    def _load_piper(self):
        import numpy as np

        exe = shutil.which("piper") or str(Path.home() / ".local/bin/piper")
        if not Path(exe).exists():
            raise RuntimeError("piper is not installed")
        model = os.environ.get("TATWEER_PIPER_VOICE")
        if not model:
            folder = self.data_dir / "piper"
            folder.mkdir(parents=True, exist_ok=True)
            found = sorted(folder.glob("*.onnx"))
            if not found:
                base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/high/"
                for name in ("en_US-lessac-high.onnx", "en_US-lessac-high.onnx.json"):
                    log.info("downloading piper voice %s", name)
                    temporary = folder / (name + ".part")
                    with urllib.request.urlopen(base + name, timeout=30) as source, open(temporary, "wb") as out:
                        shutil.copyfileobj(source, out, 1 << 20)
                    temporary.replace(folder / name)
                found = sorted(folder.glob("*.onnx"))
            model = str(found[0])
        rate = int(json.loads(Path(model + ".json").read_text()).get("audio", {}).get("sample_rate", 22050))

        def run(said):
            done = subprocess.run([exe, "--model", model, "--output-raw", "--length-scale", "1.05", "--sentence-silence", "0.25"], input=said.encode(), capture_output=True, timeout=60)
            if done.returncode != 0 or not done.stdout:
                raise RuntimeError("piper: " + done.stderr.decode(errors="replace")[-200:])
            return np.frombuffer(done.stdout, dtype="<i2"), rate

        return run

    def fixed_lines(self):
        """Every line whose wording never changes: synthesised ahead of time by prewarm()."""
        lines = [text for text in FIXED.values()]
        lines += ["Alert acknowledged.", "Robot stopped. You have manual control; say continue the patrol to resume.", "You have manual control. The left stick drives.",
                  "All checkpoints inspected. Drive back to the dock, or say return to dock.", "All checkpoints inspected. Returning to dock.",
                  "All checkpoints are done. Drive back to the dock, or say return to dock.", "The robot is patrolling on its own. Say take control to drive it yourself.",
                  "The robot is already at the dock.", "No work orders are open.", "Guidance is on.", "I could not process that. Please try again.",
                  "The robot is standing still, under your manual control.", "Camera left.", "Camera right.", "Camera up.", "Camera down."]
        lines.append("I did not understand that. You can say: %s." % self._suggestions(None))
        lines += ["Robot stopped. Say resume when you are ready.", "Turning the camera to it; the photo follows in a moment.", "Thermal view.",
                  "Out of band means the reading is outside the normal range set for this asset. It is not an emergency, but maintenance should look at it, which is what a work order does.",
                  "A critical alert means a reading is past its safety limit. The control room acknowledges it, dispatches the crew, and the robot verifies the reading after the repair.",
                  "Patrol complete, and nothing new is out of band.", "Understood. Back to normal guidance.", "Sweep stopped.", "Walkthrough stopped.", "Watch stopped.",
                  "Sweep stopped. The robot is holding; you have manual control.", "Nothing is out of band right now, so there is nothing to re-inspect.",
                  "Alert acknowledged.", "Skipped.", "Verifying it now.", "Full 360 view.", "Front view.", KNOWLEDGE["ai_how"], KNOWLEDGE["ai_real"],
                  "AI vision is not reporting from the robot at the moment.", "The detector reports nothing it recognises in the inspection camera right now.",
                  "No asset is heading for a band edge at its current rate, so there is nothing to forecast.",
                  "What I report comes straight from the robot's live readings. Forecasts are the exception, and I always say how sure they are."]
        return list(dict.fromkeys(lines))

    def _site_lines(self):
        site = self.site or {}
        lines = ["This is a digital twin of %s, driven by a simulated robot, and every reading is simulated. The control room, the video link and the workflow are what an operator would use." % self._site_name()]
        checkpoints = site.get("checkpoints") or []
        if checkpoints:
            lines.append("Drive with the left stick to checkpoint 1, %s, or say start the patrol." % checkpoints[0].get("label"))
            for i, cp in enumerate(checkpoints):
                lines.append("Checkpoint %d, %s. Scanning, hold still." % (i + 1, cp.get("label")))
        return lines

    def _schedule_site_prewarm(self):
        if self.speech and self._tts is not None:
            self._background(self._prewarm_lines(self._site_lines()))

    async def _prewarm_lines(self, lines):
        done = 0
        for text in lines:
            try:
                await self.speak(text)
                done += 1
            except Exception as error:
                log.warning("prewarm stopped: %s", error)
                break
            await asyncio.sleep(0)
        return done

    def load(self, tts: bool = True, stt: bool = True) -> dict:
        """Load the speech models now, blocking (about 4 s). Call it once at start-up, before the gateway serves anyone.

        Everything else runs in worker threads and does not hold up the event loop, but creating the models does for a moment
        (measured: about 0.5 s for the voice, 0.2 s for the recogniser) when it is left to the first request or to prewarm().
        """
        started = time.perf_counter()
        if tts:
            engine = self._tts_engine()
            if engine is not None:
                try:
                    engine("Ready.")
                except Exception as error:
                    log.warning("voice warm-up failed: %s", error)
        if stt:
            self._warm_stt()
            try:
                self._vad_session()
            except Exception as error:
                log.warning("turn detector unavailable: %s", error)
        return {"tts": self.tts_engine, "stt": self.stt_model, "vad": self._vad is not None, "seconds": round(time.perf_counter() - started, 2)}

    def prewarm(self, stt: bool = True):
        """Synthesise all fixed guidance lines in the background (loading the models first if load() was not called).
        Returns the task (or a thread when there is no event loop)."""
        async def work():
            started = time.perf_counter()
            loop = asyncio.get_running_loop()
            if stt:
                loop.run_in_executor(self._stt_pool, self._warm_stt)
            count = await self._prewarm_lines(self.fixed_lines() + (self._site_lines() if self.site else []))
            log.info("assistant voice ready: %d lines cached in %.1f s", count, time.perf_counter() - started)
            return count

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            thread = threading.Thread(target=lambda: asyncio.run(work()), name="assistant-prewarm", daemon=True)
            thread.start()
            return thread
        return self._background(work())

    # ---- speech to text

    def _stt_model(self):
        with self._stt_lock:
            if self._stt is None:
                from faster_whisper import WhisperModel

                threads = int(os.environ.get("TATWEER_STT_THREADS", "16"))
                wanted = os.environ.get("TATWEER_STT_MODEL", "small")
                started = time.perf_counter()
                last = None
                for name, local in ((wanted, True), ("base", True), (wanted, False)):
                    try:
                        self._stt = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads, local_files_only=local)   # CPU only: the GPU is shared
                        self.stt_model = name
                        break
                    except Exception as error:
                        last = error
                if self._stt is None:
                    raise RuntimeError("no speech-to-text model available: %s" % last)
                log.info("assistant hearing: faster-whisper %s int8 on %d threads, loaded in %.1f s", self.stt_model, threads, time.perf_counter() - started)
            return self._stt

    def _warm_stt(self):
        try:
            import numpy as np

            model = self._stt_model()
            if not self._stt_warm:      # first pass through the recogniser and through its voice-activity filter
                noise = (np.random.default_rng(0).standard_normal(24000) * 0.05).astype(np.float32)
                list(model.transcribe(noise, language="en", beam_size=5, without_timestamps=True)[0])
                list(model.transcribe(noise, language="en", beam_size=1, without_timestamps=True, vad_filter=True)[0])
                self._stt_warm = True
        except Exception as error:
            log.warning("speech-to-text warm-up failed: %s", error)

    def stt_prompt(self):
        """(initial prompt, hotwords) biased to the current site's vocabulary."""
        st = self.state or {}
        assets = st.get("assets") or (self.site or {}).get("checkpoints") or []
        labels = [a.get("label", "") for a in assets]
        codes = []
        for label in labels:
            codes += re.findall(r"\b[A-Z]{1,2}-?\d{1,3}\b", label)
        site = self._site_name() if self.site else "the site"
        prompt = ("Control room voice commands for the inspection robot at %s. Assets: %s. "
                  "Acknowledge the alert. Dispatch the crew. Start the patrol. Return to dock. Open a work order. Verify the repair. "
                  "Which assets are out of band? Thermal view. How far to the next checkpoint?") % (site, ", ".join(labels) if labels else "none yet")
        hotwords = " ".join(dict.fromkeys(codes + ["acknowledge", "dispatch", "patrol", "checkpoint", "thermal", "work order", "out of band", "Civil Defence", "ADNOC"]))
        return prompt, hotwords

    async def transcribe(self, pcm16: bytes, rate: int) -> str:
        """PCM16LE mono → text. Runs in a worker thread."""
        prompt, hotwords = self.stt_prompt()
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._stt_pool, self._transcribe, bytes(pcm16), int(rate), prompt, hotwords)

    def _transcribe(self, pcm16, rate, prompt, hotwords):
        import numpy as np

        started = time.perf_counter()
        audio = np.frombuffer(pcm16[:len(pcm16) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        if rate != 16000 and len(audio):
            try:
                from math import gcd

                from scipy.signal import resample_poly

                g = gcd(16000, rate)
                audio = resample_poly(audio, 16000 // g, rate // g).astype(np.float32)
            except Exception:
                audio = np.interp(np.arange(0, len(audio), rate / 16000.0), np.arange(len(audio)), audio).astype(np.float32)
        audio = audio[:16000 * 20]
        seconds = len(audio) / 16000.0
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        if seconds < 0.3 or peak < 0.01:
            return ""
        if peak < 0.5:
            audio = audio * min(0.7 / peak, 12.0)
        model = self._stt_model()
        segments, _ = model.transcribe(audio, language="en", beam_size=5, temperature=0.0, initial_prompt=prompt, hotwords=hotwords,
                                       condition_on_previous_text=False, without_timestamps=True, no_speech_threshold=0.6,
                                       vad_filter=seconds > 1.0, vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 250})
        kept = [s.text.strip() for s in segments if not (s.no_speech_prob > 0.6 and s.avg_logprob < -0.8)]
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        bare = re.sub(r"[^a-z ]", "", text.lower()).strip()
        if bare in ("thank you", "thanks for watching", "thank you for watching", "you", "bye", "so", "the", "okay", "") and seconds < 1.2:
            text = ""        # what the model writes for noise
        if text and len(bare) > 40 and bare in re.sub(r"[^a-z ]", "", prompt.lower()):
            text = ""        # an echo of the prompt, not speech
        took = (time.perf_counter() - started) * 1000
        self.stats["stt_ms"].append(round(took))
        log.info("heard (%.1f s of audio, %.0f ms): %s", seconds, took, text or "(nothing)")
        return text

    # ---- turn-taking

    def _vad_session(self):
        """Silero voice-activity model through onnxruntime (no torch import), one thread, shared by all endpointers."""
        with self._stt_lock:
            if self._vad is None:
                import importlib.util

                import onnxruntime as rt

                candidates = []
                spec = importlib.util.find_spec("silero_vad")
                if spec and spec.submodule_search_locations:
                    folder = Path(list(spec.submodule_search_locations)[0]) / "data"
                    candidates += [folder / "silero_vad_op18_ifless.onnx", folder / "silero_vad.onnx", folder / "silero_vad_16k_op15.onnx"]
                options = rt.SessionOptions()
                options.intra_op_num_threads = options.inter_op_num_threads = 1
                options.log_severity_level = 3
                for path in candidates:
                    if path.exists():
                        self._vad = rt.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
                        break
                if self._vad is None:
                    raise RuntimeError("silero-vad is not installed (pip install --user silero-vad)")
            return self._vad

    def endpointer(self, rate: int = 16000, silence: float = 0.7, max_seconds: float = 12.0, start_timeout: float = 5.0) -> Endpointer:
        """A fresh turn detector for one microphone turn. See Endpointer."""
        return Endpointer(self._vad_session(), rate, silence, max_seconds, start_timeout, ambient=self.ambient, learned=self._hall_heard)

    def _hall_heard(self, level):
        # the hall's loudness drifts through the day: follow it, faster downwards than upwards
        if self.ambient is None:
            self.ambient = level
        else:
            self.ambient += (level - self.ambient) * (0.5 if level < self.ambient else 0.3)

    def close(self):
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._chunk_pool.shutdown(wait=False, cancel_futures=True)
        self._stt_pool.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    # Small manual check: python3 gateway/assistant.py "text to speak"
    import sys

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    helper = Assistant(os.environ.get("TATWEER_LIVEOPS_DATA", Path.home() / ".local/share/TatweerXR/LiveOps"))
    line = " ".join(sys.argv[1:]) or "Critical alert: Transfer pump P-14, bearing temperature 96 °C. Press A or say acknowledge."
    print(spoken(line))
    print(helper.speak_blocking(line))
