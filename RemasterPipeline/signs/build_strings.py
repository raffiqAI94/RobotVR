#!/usr/bin/env python3
"""Build the single UTF-8 sign-string source  RemasterPipeline/signs/strings.json  from the design spec.

Usage:  python3 -I RemasterPipeline/signs/build_strings.py [--check]

Reads   docs/uae-remaster/design/signage.md   (§1.2 frozen texts, §2 glossary, §3 all signs, §4 existing graphics)
Writes  RemasterPipeline/signs/strings.json

Every English / Arabic string is copied verbatim from the spec tables (parsed, never retyped). The only
hand-written part is RENDER below: per-sign style, pictograms, face/variant split and size rules, i.e.
how a sign is drawn, never what it says. --check re-parses and fails if strings.json is stale.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SPEC = ROOT / "docs" / "uae-remaster" / "design" / "signage.md"
OUT = HERE / "strings.json"

SITES = {"3.1": "adnoc", "3.2": "civildefence", "3.3": "police"}
# §4 real names (agency / place) that must never appear in a rendered string.
REAL_NAMES = ["ADNOC", "ABU DHABI", "ABUDHABI", "CIVIL DEFENCE", "CIVIL DEFENSE", "POLICE",
              "الدفاع المدني", "أبوظبي", "أبو ظبي", "ابوظبي", "ابو ظبي", "شرطة", "أدنوك", "ادنوك"]

ID_RE = re.compile(r"^[A-Z]{1,3}-?\d+[A-Z]?$")          # V-107, P-203, A2, M4, G-02 ...
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"

# ----------------------------------------------------------------------------------------------------------
# RENDER overlay: drawing decisions only.  Keys per sign:
#   style      wayfinding | monument | mandatory | prohibition | warning | safe_condition | fire | regulatory |
#              road_guide | id_tag | id_stencil | floor_stencil | fascia_letters | fascia_panel | livery_decal |
#              pipe_marker
#   faces      list of faces (textures). Default: one face, the whole sign string, spec size.
#              face keys: variant, size (override "w×h" string), size_rule, shape, layout, pictograms, text
#              ("full" | "split:<i>" | "expand:<n>" | "en_only:<str>" | {"en":..,"ar":..,"derived":..}), notes
#   picto      pictograms [(name, source)] with source "spec" or "inferred"
#   paint      floor/stencil paint colour key
# ----------------------------------------------------------------------------------------------------------
P_SPEC, P_INF = "spec", "inferred from style (spec names no pictogram)"
RENDER = {
    # ------------------------------------------------------------------ ADNOC
    "S-A01": {"style": "monument", "layout": "monument", "faces": [{"variant": None, "size": "4.64 × 1.19", "size_basis": "coordinator V-049: real board face 4.64 × 1.19 m (4.8 × 1.35 incl. frame)"}]},
    "S-A02": {"style": "mandatory", "layout": "symbol_row",
              "picto": [("helmet", P_SPEC), ("glasses", P_SPEC), ("safety_shoe", P_SPEC)]},
    "S-A03": {"style": "prohibition", "layout": "symbol_top", "picto": [("no_smoking", P_INF)]},
    "S-A04": {"style": "wayfinding", "count": 2,
              "faces": [{"variant": None, "size": "0.8 × 0.27",
                         "size_basis": "coordinator V-049: hangs on 0.25 m rack flanges (1.2 m read as a flag)"}]},
    "S-A05": {"style": "id_stencil", "paint": "black"},
    "S-A06": {"style": "id_tag", "faces": [{"variant": v, "text": f"split:{i}"} for i, v in
                                           enumerate(["V-107", "P-14", "P-15", "E-08", "M-01", "D-01"])]},
    "S-A07": {"style": "id_stencil", "paint": "black",
              "faces": [{"variant": None, "size": "0.8 × 0.3",
                         "notes": ["'+ plate' read as the existing functional TankTag (T-101), which stays unchanged "
                                   "(§1.2 frozen); only the new shell stencil is rendered"]}]},
    "S-A08": {"style": "safe_condition", "layout": "symbol_top", "picto": [("assembly_point", P_INF)], "count": 2},
    "S-A09": {"style": "floor_stencil", "paint": "yellow"},
    "S-A10": {"style": "floor_stencil", "paint": "white", "count": 2},
    "S-A11": {"style": "wayfinding",
              "faces": [{"variant": None, "size": "5.02 × 1.0",
                         "size_basis": "coordinator V-055: covers the gantry's whole sign box incl. the old 'B' box"}]},
    "S-A12": {"style": "fascia_letters", "finish": "light_outlined",
              "notes": ["V-054: letters sit on dark tinted glazing: near-white letters with a dark outline "
                        "(3.5 % of the cap height)"],
              "faces": [{"variant": None, "size_rule": {"type": "letters", "cap_height_m": 0.45, "length_m": 3.5}}]},
    "S-A13": {"style": "prohibition", "layout": "text_only"},
    "S-A14": {"style": "wayfinding"},
    "S-A15": {"style": "wayfinding"},
    "S-A16": {"style": "wayfinding"},
    "S-A17": {"style": "regulatory", "shape": "octagon", "layout": "stop"},
    "S-A18": {"style": "prohibition", "layout": "symbol_left", "picto": [("no_entry_person", P_INF)],
              "count": "every 50 m"},
    "S-A19": {"style": "wayfinding"},
    "S-A20": {"style": "warning", "layout": "symbol_top", "picto": [("lightning", P_INF)]},
    "S-A21": {"style": "fascia_letters",
              "faces": [{"variant": None, "size_rule": {"type": "letters", "cap_height_m": 0.5, "length_m": None}}]},
    "S-A22": {"style": "wayfinding"},
    "S-A23": {"style": "prohibition", "layout": "symbol_left", "picto": [("no_entry_person", P_INF)]},
    "S-A24": {"style": "wayfinding",
              "notes": ["V-049: inferred P pictogram dropped so the text can meet the 18 % cap target"]},
    "S-A25": {"style": "regulatory",
              "faces": [{"variant": "disc", "size": "0.6 × 0.6", "size_basis": "spec (Ø0.6)", "shape": "disc", "layout": "speed_disc",
                         "text": {"en": "15", "ar": "١٥", "derived": "number of G25 (substring of both lines)"}},
                        {"variant": "plate", "size": "0.6 × 0.2", "size_basis": "spec (plate 0.6 × 0.2)", "layout": "auto"}]},
    "S-A26": {"style": "fire", "layout": "symbol_top", "picto": [("fire_extinguisher", P_INF)]},
    "S-A27": {"style": "pipe_marker",
              "faces": [{"variant": "PW-201", "size": "0.3 × 0.3", "size_basis": "assumed (see notes)",
                         "size_rule": {"type": "band_tile"},
                         "text": {"en": "PW-201 →", "ar": None, "derived": "the spec's example code"},
                         "notes": ["spec gives only the example 'PW-201 →'; further service codes are not specified",
                                   "band 0.3 m along the pipe; v repeats around the circumference every 0.3 m"]}]},
    # ------------------------------------------------------------------ Civil Defence
    "S-C01": {"style": "fascia_letters", "gate": "replaces RescueHallCrest (real-agency graphic, §4): integrate only "
                                                 "after the user's decision"},
    "S-C02": {"style": "monument", "layout": "monument",
              "faces": [{"variant": None, "size": "4.64 × 1.19",
                         "size_basis": "V-049: StationIDBoard mesh is identical to PlantIDBoard / TrafficIDBoard "
                                       "(ShowcaseV8 mesh AABB 4.8 × 3.345 m), so the same 4.64 × 1.19 m face"}],
              "gate": "replaces StationIDBoard / StationID.jpg (real-agency name, §4): integrate only after the user's decision"},
    "S-C03": {"style": "wayfinding",
              "faces": [{"variant": f"BAY{n}", "text": f"expand:{n}", "size": "2.12 × 0.65", "layout": "bay",
                         "size_basis": "coordinator V-050: exactly covers the hall's existing 2.12 × 0.65 m bay-number tile"}
                        for n in (1, 2, 3, 4)]},
    "S-C04": {"style": "floor_stencil", "paint": "yellow", "count": 4},
    "S-C05": {"style": "floor_stencil", "paint": "yellow"},
    "S-C06": {"style": "fascia_panel", "palette": "slate"},
    "S-C07": {"style": "wayfinding"},
    "S-C08": {"style": "wayfinding"},
    "S-C09": {"style": "wayfinding"},
    "S-C10": {"style": "fire", "layout": "text_only", "count": 2},
    "S-C11": {"style": "safe_condition", "layout": "symbol_top", "picto": [("assembly_point", P_INF)]},
    "S-C12": {"style": "safe_condition", "layout": "symbol_left", "picto": [("fire_exit", P_INF)], "illuminated": True},
    "S-C13": {"style": "mandatory", "layout": "text_only"},
    "S-C14": {"style": "fire", "layout": "symbol_left", "picto": [("hose_reel", P_INF)]},
    "S-C15": {"style": "fire", "layout": "symbol_top", "picto": [("fire_extinguisher", P_INF)]},
    "S-C16": {"style": "warning", "layout": "symbol_left", "picto": [("lightning", P_INF)]},
    "S-C17": {"style": "prohibition", "layout": "symbol_top", "picto": [("no_smoking", P_INF)]},
    "S-C18": {"style": "warning", "layout": "symbol_left", "picto": [("lightning", P_INF)]},
    "S-C19": {"style": "wayfinding"},
    "S-C20": {"style": "wayfinding"},
    "S-C21": {"style": "wayfinding"},
    "S-C22": {"style": "wayfinding"},
    "S-C23": {"style": "wayfinding", "layout": "symbol_left", "picto": [("parking_p", P_INF)]},
    "S-C24": {"style": "warning", "layout": "hazard_band"},
    "S-C25": {"style": "wayfinding"},
    "S-C26": {"style": "regulatory", "layout": "symbol_left", "picto": [("no_parking", P_INF)]},
    "S-C27": {"style": "wayfinding"},
    "S-C28": {"style": "fascia_panel",
              "faces": [{"variant": v, "text": f"split:{i}", "palette": p} for i, (v, p) in
                        enumerate([("PHARMACY", "green"), ("CAFE", "brown"), ("BAKERY", "terracotta"),
                                   ("LAUNDRY", "steel")])]},
    "S-C29": {"style": "wayfinding",
              "notes": ["V-049: inferred P pictogram dropped so the text can meet the 18 % cap target"]},
    # ------------------------------------------------------------------ Police
    "S-P01": {"style": "fascia_letters", "gate": "replaces the PoliceID.jpg place-name prefix (§4): integrate only "
                                                 "after the user's decision"},
    "S-P02": {"style": "wayfinding", "gate": "replaces PoliceID.jpg lines (§4, needs user decision)"},
    "S-P03": {"style": "monument", "layout": "monument", "faces": [{"variant": None, "size": "4.64 × 1.19", "size_basis": "coordinator V-049: real board face 4.64 × 1.19 m (4.8 × 1.35 incl. frame)"}]},
    "S-P04": {"style": "road_guide", "faces": [{"variant": "AL-SAHIL", "text": "split:0"},
                                               {"variant": "AL-WAHA", "text": "split:1"}]},
    "S-P05": {"style": "road_guide", "layout": "pairs"},
    "S-P06": {"style": "wayfinding"},
    "S-P07": {"style": "regulatory", "shape": "octagon", "layout": "stop"},
    "S-P08": {"style": "prohibition", "layout": "text_only"},
    "S-P09": {"style": "regulatory",
              "faces": [{"variant": "disc", "size": "0.75 × 0.75", "size_basis": "spec (Ø0.75)", "shape": "disc",
                         "layout": "no_entry_disc",
                         "text": {"en": None, "ar": None, "derived": "symbol only (road no-entry disc)"}},
                        {"variant": "plate", "size": "0.75 × 0.25", "size_basis": "assumed (see notes)", "layout": "auto",
                         "notes": ["plate size not given in the spec; assumed 0.75 × 0.25 (disc width)"]}]},
    "S-P10": {"style": "wayfinding"},
    "S-P11": {"style": "wayfinding", "count": 3},
    "S-P12": {"style": "fascia_panel", "palette": "teal"},
    "S-P13": {"style": "livery_decal"},
    "S-P14": {"style": "livery_decal", "count": 2,
              "notes": ["same texture on both doors; keep UVs un-mirrored on the left side"]},
    "S-P15": {"style": "warning", "layout": "hazard_band"},
    "S-P16": {"style": "wayfinding", "notes": ["spec: numbers vary; only the spec string 'BUILDING 14' is rendered"]},
    "S-P17": {"style": "fascia_panel",
              "faces": [{"variant": v, "text": f"split:{i}", "palette": p} for i, (v, p) in
                        enumerate([("PHARMACY", "green"), ("CAFE", "brown"), ("SUPERMARKET", "olive"),
                                   ("OPTICIAN", "charcoal")])]},
    "S-P18": {"style": "regulatory", "layout": "info_square", "picto": [("parking_p", P_SPEC)]},
    "S-P19": {"style": "regulatory", "layout": "crossing_square", "picto": [("pedestrian_crossing", P_SPEC)],
              "faces": [{"variant": None, "text": {"en": None, "ar": None, "derived": "symbol only (spec: no text)"}}]},
    "S-P20": {"style": "regulatory", "shape": "triangle_down", "layout": "give_way",
              "faces": [{"variant": None, "size": "0.9 × 0.7794", "size_basis": "derived (see notes)",
                         "notes": ["equilateral inverted triangle, side 0.9 m: face height 0.9·√3/2 = 0.7794 m"]}]},
}

# Signs requested by the coordinator that are NOT in signage.md §3 (kept apart from the parsed spec rows).
EXTENSIONS = [{
    "id": "S-C30", "site": "civildefence", "style": "id_tag", "finish": "laminate_red",
    "source": "extension: coordinator request V-018, not in signage.md §3",
    "spec": {"placement": "remastered breathing-apparatus (SCBA) rack: its existing blank header plates; "
                          "the coordinator places them from the rack recipe's plate positions",
             "english": "SCBA-R2 · 1 … 8", "arabic": "— (ID only)", "size": "0.50 × 0.12; 0.12 × 0.08 each",
             "status": "ID only"},
    "faces": [{"variant": "SCBA-R2", "en": "SCBA-R2", "size": "0.50 × 0.12", "derived": "extension: rack ID plate"}]
    + [{"variant": f"SET{n}", "en": str(n), "size": "0.12 × 0.08", "derived": f"extension: set-number plate {n}"}
       for n in range(1, 9)],
    "notes": ["extends the spec (not in signage.md §3): header plates for the remastered SCBA rack (V-018); "
              "Civil Defence ID tag, white on red, engraved laminate"],
}]

STYLE_STATUS = {"id_tag": "ID only", "id_stencil": "ID only", "pipe_marker": "ID only"}


# ---------------------------------------------------------------------------------------------------- parsing
def cells(line):
    s = line.strip()
    assert s.startswith("|") and s.endswith("|"), line
    return [c.strip() for c in s[1:-1].split("|")]


def sec_lines(text, start_pat, end_pat):
    lines = text.split("\n")
    i0 = next(i for i, l in enumerate(lines) if re.match(start_pat, l))
    i1 = next((i for i in range(i0 + 1, len(lines)) if re.match(end_pat, lines[i])), len(lines))
    return lines[i0:i1]


def parse_spec(text):
    # §1.2 frozen functional texts
    m = re.search(r"plate texts:\s*(.+?);\s*$", text, re.M)
    frozen = [t.strip() for t in m.group(1).split(",")]
    # §2 glossary
    gl = []
    for l in sec_lines(text, r"^## 2\.", r"^## 3\."):
        if re.match(r"^\| G\d\d ", l):
            c = cells(l)
            gl.append({"id": c[0], "en": c[1], "ar": c[2], "used_by": [u.strip() for u in c[3].split(",")],
                       "status": c[4]})
    points = []
    for l in sec_lines(text, r"^\*\*Points for the reviewer", r"^## 3\."):
        mm = re.match(r"^- \*\*(.+?):\*\*\s*(.*)$", l)
        if mm:
            quoted = re.findall(r'"([^"]+)"', mm.group(2))
            points.append({"topic": mm.group(1), "text": mm.group(2),
                           "arabic_quoted": [q for q in quoted if re.search(r"[\u0600-\u06ff]", q)]})
    m = re.search(r"The glossary holds (\d+) phrases", text)
    gl_declared = int(m.group(1))
    m = re.search(r"There are (\d+) signs in total: (\d+) at ADNOC, (\d+) at Civil Defence and (\d+) at Police", text)
    declared = {"total": int(m.group(1)), "adnoc": int(m.group(2)), "civildefence": int(m.group(3)),
                "police": int(m.group(4))}
    # §3 signs
    signs, site = [], None
    for l in sec_lines(text, r"^## 3\.", r"^## 4\."):
        h = re.match(r"^### (3\.\d) ", l)
        if h:
            site = SITES[h.group(1)]
        if re.match(r"^\| S-[ACP]\d\d ", l):
            c = cells(l)
            signs.append({"id": c[0], "site": site, "placement": c[1], "english": c[2], "arabic": c[3],
                          "size": c[4], "status": c[5]})
    # §4 existing graphics
    s4 = []
    for l in sec_lines(text, r"^## 4\.", r"^## 5\."):
        if l.startswith("|") and not l.startswith("|---") and not l.startswith("| Texture"):
            c = cells(l)
            s4.append({"texture": c[0], "current_text": c[1], "seen_on": c[2], "issue": c[3], "proposal": c[4],
                       "decision": c[5]})
    return frozen, gl, gl_declared, declared, signs, s4, points


def strip_note(s):
    m = re.match(r"^(.*?)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$", s)
    return (m.group(1).strip(), m.group(2).strip()) if m else (s.strip(), None)


def parse_size(s):
    """'1.2 × 0.4', '1.2 × 0.9 panel', 'fascia 3.0 × 0.6 each', 'Ø0.75 octagon' -> [w, h] or None."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*×\s*(\d+(?:\.\d+)?)", s)
    if m:
        return [float(m.group(1)), float(m.group(2))]
    m = re.match(r"^Ø(\d+(?:\.\d+)?)", s)
    if m:
        return [float(m.group(1))] * 2
    return None


def attach_names(placement):
    return re.findall(r"`([^`]+)`", placement)


def ar_digits(s):
    return "".join(AR_DIGITS[int(ch)] for ch in s)


def build():
    raw = SPEC.read_bytes()
    text = raw.decode("utf-8")
    frozen, gl, gl_declared, declared, signs, s4, points = parse_spec(text)
    for pt in points:      # quoted Arabic that is in no glossary phrase = an alternative wording for the reviewer
        pt["alternatives"] = [q for q in pt["arabic_quoted"] if not any(q in g["ar"] for g in gl)]
    gl_by_pair = {(g["en"], g["ar"]): g for g in gl}
    problems = []
    if len(gl) != gl_declared:
        problems.append(f"glossary rows {len(gl)} != declared {gl_declared}")
    for k, v in declared.items():
        n = len(signs) if k == "total" else sum(1 for s in signs if s["site"] == k)
        if n != v:
            problems.append(f"sign count {k}: {n} rows != declared {v}")
    if set(RENDER) != {s["id"] for s in signs}:
        problems.append(f"RENDER overlay ids differ from spec: {sorted(set(RENDER) ^ {s['id'] for s in signs})}")

    out_signs, used_by_actual = [], {}
    for s in signs:
        r = RENDER[s["id"]]
        en, en_note = strip_note(s["english"])
        ar_raw = s["arabic"]
        ar = None if ar_raw.startswith("—") else ar_raw
        size_txt, size_note = strip_note(s["size"])
        style = r["style"]
        st_raw = s["status"].replace("**", "")
        base = "needs fluent reviewer" if st_raw.startswith("needs fluent reviewer") else st_raw.split(";")[0].strip()
        status_note = st_raw[len(base):].strip(" ;") or None
        status = STYLE_STATUS.get(style, base)
        if s["id"] == "S-P19":
            en, status = None, "symbol only"
        if s["id"] == "S-A27":
            en = None                                   # 'service code + flow arrow' is a description, not text
        # phrase decomposition against the glossary
        sep = " / " if s["id"] == "S-P04" else " · "
        phrases, en_parts, ar_parts = [], [], []
        if en is not None and ar is not None:
            en_parts, ar_parts = en.split(sep), ar.split(sep)
            if len(en_parts) != len(ar_parts):
                problems.append(f"{s['id']}: {len(en_parts)} English vs {len(ar_parts)} Arabic phrases")
            for e, a in zip(en_parts, ar_parts):
                g = gl_by_pair.get((e, a))
                if g is None:
                    problems.append(f"{s['id']}: phrase not in glossary: {e!r} / {a!r}")
                else:
                    phrases.append(g["id"])
                    used_by_actual.setdefault(g["id"], []).append(s["id"])
        elif en is not None:
            en_parts = en.split(sep)
        # faces
        faces = []
        for f in r.get("faces", [{"variant": None}]):
            t = f.get("text", "full")
            if isinstance(t, dict):
                fen, far, derived = t["en"], t["ar"], t["derived"]
                fph = phrases if t["en"] and phrases else []
            elif t == "full":
                fen, far, derived, fph = en, ar, None, list(phrases)
            elif t.startswith("split:"):
                i = int(t.split(":")[1])
                fen = en_parts[i]
                far = ar_parts[i] if ar_parts else None
                fph = [phrases[i]] if phrases else []
                derived = f"phrase {i + 1} of the sign string (split at {sep.strip()!r})"
            elif t.startswith("expand:"):
                n = t.split(":")[1]
                fen = en.replace("1 … 4", n)
                far = ar.replace("١ … ٤", ar_digits(n))
                fph, derived = list(phrases), f"range '1 … 4' expanded to {n}"
                if fen == en or far == ar:
                    problems.append(f"{s['id']}: range expansion failed")
            else:
                raise ValueError(t)
            size = parse_size(f.get("size", size_txt))
            size_basis = f.get("size_basis", "spec")
            rule = f.get("size_rule")
            if rule and rule["type"] == "letters":
                size, size_basis = None, f"derived from spec '{s['size']}' by the renderer (letter fit)"
            if size is None and not rule:
                problems.append(f"{s['id']}: no size parsed from {s['size']!r}")
            shape = f.get("shape", r.get("shape", "rect"))
            faces.append({
                "variant": f.get("variant"),
                "tex_id": s["id"] + (f"_{f['variant']}" if f.get("variant") else ""),
                "en": fen, "ar": far, "phrases": fph, "derived": derived,
                "size_m": size, "size_basis": size_basis, "size_rule": rule, "shape": shape,
                "layout": f.get("layout", r.get("layout", "auto")),
                "palette": f.get("palette", r.get("palette")),
                "notes": f.get("notes", []),
            })
        out_signs.append({
            "id": s["id"], "site": s["site"], "source": "spec",
            "spec": {k: s[k] for k in ("placement", "english", "arabic", "size", "status")},
            "attach_to": attach_names(s["placement"]),
            "en": en, "en_note": en_note, "ar": ar, "phrases": phrases, "size_note": size_note,
            "review_status": status, "status_note": status_note,
            "style": style,
            "pictograms": [{"name": n, "source": src} for n, src in r.get("picto", [])],
            "paint": r.get("paint"), "illuminated": bool(r.get("illuminated")), "finish": r.get("finish"),
            "count": r.get("count", 1),
            "integration_gate": r.get("gate"),
            "frozen_texts": [ft for ft in frozen if re.search(r"(?<![\w-])" + re.escape(ft) + r"(?![\w-])", s["english"])],
            "quiz_link": "must match the quiz" in s["status"],
            "notes": r.get("notes", []),
            "faces": faces,
        })
    for e in EXTENSIONS:
        out_signs.append({
            "id": e["id"], "site": e["site"], "source": e["source"], "spec": e["spec"], "attach_to": [],
            "en": None, "en_note": None, "ar": None, "phrases": [], "size_note": None,
            "review_status": "ID only", "status_note": e["source"], "style": e["style"], "pictograms": [],
            "paint": None, "illuminated": False, "finish": e["finish"], "count": 1, "integration_gate": None,
            "frozen_texts": [], "quiz_link": False, "notes": e["notes"],
            "faces": [{"variant": f["variant"], "tex_id": f"{e['id']}_{f['variant']}", "en": f["en"], "ar": None,
                       "phrases": [], "derived": f["derived"], "size_m": parse_size(f["size"]), "size_basis":
                       "coordinator V-018 (extension)", "size_rule": None, "shape": "rect", "layout": "auto",
                       "palette": None, "notes": []} for f in e["faces"]],
        })
    for g in gl:
        if sorted(g["used_by"]) != sorted(used_by_actual.get(g["id"], [])):
            problems.append(f"{g['id']} 'Used by' {g['used_by']} != signs using it {used_by_actual.get(g['id'], [])}")

    section4 = []
    for e in s4:
        dec = e["decision"].replace("*", "")
        frozen_row = "frozen" in e["issue"]
        section4.append(dict(e, rendered=False, reason=(
            "frozen mission content (§1.2): existing graphic stays unchanged, not re-rendered" if frozen_row else
            "real-name graphic / replacement proposal: pending user decision (§1.1, §4), not rendered" if "user decision" in dec else
            "not re-rendered here: review-only row; the new bilingual text is carried by the §3 sign(s) named in "
            "the proposal" if "S-" in e["proposal"] else
            "existing graphic kept as is (spec: keep)")))
    doc = {
        "schema": 1,
        "about": "Single UTF-8 source for every sign string (TatweerXR UAE remaster). Strings are parsed verbatim "
                 "from the spec by build_strings.py; edit the spec, then rebuild. Never edit Arabic here by hand.",
        "source": {"file": str(SPEC.relative_to(ROOT)), "sha256": hashlib.sha256(raw).hexdigest()},
        "frozen_texts": frozen,
        "real_names_blocklist": REAL_NAMES,
        "glossary": gl,
        "reviewer_points": points,
        "signs": out_signs,
        "section4_existing_graphics": section4,
        "counts": {"glossary": len(gl), "signs": len(signs), "extension_signs": len(EXTENSIONS),
                   "faces": sum(len(s["faces"]) for s in out_signs),
                   "declared": declared},
        "parse_problems": problems,
    }
    return doc


def dump(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def main():
    doc = build()
    s = dump(doc)
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == s
        print("strings.json up to date" if ok else "strings.json STALE: rerun build_strings.py")
        sys.exit(0 if ok and not doc["parse_problems"] else 1)
    OUT.write_text(s, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {doc['counts']}")
    for p in doc["parse_problems"]:
        print("PROBLEM:", p)
    sys.exit(1 if doc["parse_problems"] else 0)


if __name__ == "__main__":
    main()
