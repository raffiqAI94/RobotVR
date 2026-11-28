#!/usr/bin/env python3
"""Deterministic bilingual (Arabic / English) sign-face texture renderer for the TatweerXR UAE remaster.

Usage:  python3 -I RemasterPipeline/signs/render_signs.py [--out DIR] [--only S-A01,S-C03_BAY2] [--no-sheets]

Reads   RemasterPipeline/signs/strings.json          (single UTF-8 string source; built by build_strings.py)
Writes  <out>/<site>/<SIGN-ID>/<TEX-ID>_BaseColor.png         sRGB, RGB (RGBA = cut-out / decal coverage)
                               <TEX-ID>_MetallicSmoothness.png linear RGBA: R metallic, G occlusion, B metallic, A smoothness
                               <TEX-ID>_Normal.png             linear, tangent space, OpenGL / Y+ (panels only)
                               <TEX-ID>_Emission.png           sRGB (illuminated signs only)
                               <TEX-ID>.json                   size, px/m, UV, strings, legibility, font, Unity import
        <out>/manifest.json, contact_sheet.jpg, proof_sheet_ar.png, proof_sheet_ar.pdf
        (default out = RemasterPipeline/out/signs).  TEX-ID = SIGN-ID or SIGN-ID_<variant>.

Arabic is shaped and bidi-ordered only by libraqm (Pillow LAYOUT_RAQM, direction="rtl", language="ar").
Nothing here reverses, re-orders or substitutes Arabic characters. All drawing is procedural (no artwork).
Same inputs -> byte-identical outputs (seeded noise, no timestamps).
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))          # python3 -I drops the script dir; pictograms.py lives beside this file
import pictograms as PG                 # noqa: E402

ROOT = HERE.parent.parent
STRINGS = HERE / "strings.json"
OUT_DEFAULT = HERE.parent / "out" / "signs"

# ================================================================================================ CONFIG
# Fonts. Arabic: OFL Noto (approved 2026-11-28), local copies in RemasterPipeline/signs/fonts/ (see licences.md).
# Latin: local permissive DejaVu. One-line fallback: ARABIC_SET = "dejavu" (DejaVu Sans Bold covers Arabic).
DEJAVU = Path("/usr/share/fonts/truetype/dejavu")
NOTO = HERE / "fonts"
DV_LIC = "Bitstream Vera Fonts licence (permissive) + DejaVu changes public domain"
OFL = "SIL Open Font License 1.1 (RemasterPipeline/signs/fonts/OFL.txt)"
ARABIC_SET = "noto"             # "noto" (default) | "dejavu" (documented fallback)
ENGLISH_ONLY = False            # --english-only: textures without the Arabic lines (production until the Arabic review)
FONT_SETS = {
    "noto": {
        "arabic": {"file": NOTO / "NotoSansArabic-Bold.ttf", "family": "Noto Sans Arabic Bold", "version": "2.013",
                   "licence": OFL, "source": "https://github.com/notofonts/arabic/releases/tag/NotoSansArabic-v2.013 (full/ttf)",
                   "augment": [0x2190, 0x2191, 0x2192, 0x2193], "latin_override": True},
        "arabic_title": {"file": NOTO / "NotoKufiArabic-Bold.ttf", "family": "Noto Kufi Arabic Bold", "version": "2.110",
                         "licence": OFL, "source": "https://github.com/notofonts/arabic/releases/tag/NotoKufiArabic-v2.110 (full/ttf)",
                         "augment": [0x2190, 0x2191, 0x2192, 0x2193], "latin_override": True},
    },
    "dejavu": {
        "arabic": {"file": DEJAVU / "DejaVuSans-Bold.ttf", "family": "DejaVu Sans Bold", "version": "2.37", "licence": DV_LIC,
                   "source": "Ubuntu package fonts-dejavu-core 2.37"},
        "arabic_title": {"file": DEJAVU / "DejaVuSans-Bold.ttf", "family": "DejaVu Sans Bold", "version": "2.37",
                         "licence": DV_LIC, "source": "Ubuntu package fonts-dejavu-core 2.37"},
    },
}
FONTS = {
    "latin":   {"file": DEJAVU / "DejaVuSans-Bold.ttf", "family": "DejaVu Sans Bold", "version": "2.37",
                "licence": DV_LIC, "source": "Ubuntu package fonts-dejavu-core 2.37"},
    "caption": {"file": DEJAVU / "DejaVuSans.ttf", "family": "DejaVu Sans", "version": "2.37",
                "licence": DV_LIC, "source": "Ubuntu package fonts-dejavu-core 2.37"},
    **FONT_SETS[ARABIC_SET],
}
# "augment": code points missing from the Arabic font (the arrows in G63 / G64) are copied, in memory only, from the
# Latin font and scaled to the Latin line's size, so raqm still lays out the whole Arabic line (bidi included).
# "latin_override": the Noto Arabic fonts carry regular-weight Latin capitals next to bold digits, so Latin IDs inside
# Arabic lines (A2, G-02, M4) looked mixed; ASCII letters / digits / '-' / '.' are remapped the same way to the Latin
# font, so an ID looks identical in the Arabic and the English line. Nothing is written to disk.
LATIN_OVERRIDE = list(range(0x30, 0x3A)) + list(range(0x41, 0x5B)) + list(range(0x61, 0x7B)) + [0x2D, 0x2E]
TITLE_STYLES = {"monument", "fascia_letters", "fascia_panel"}     # building / shop names -> Noto Kufi Arabic
AR_TO_CAP = 1.2                 # §1.7: Arabic line height (alef ink height) = 1.2 x Latin cap height (H ink height)
PPM_FACE, PPM_TAG = 1024, 2048  # §1.7 texel density targets (px per metre)
TAG_MAX_LONG_M = 0.6            # faces whose long side <= this are close-range tags -> 2048 px/m
MAX_PX = 4096                   # hard cap on the long side
PTZ_PX_PER_DEG, SURROUND_PX_PER_DEG, MIN_CAP_PX = 25.6, 13.0, 12     # §1.7 camera legibility
CAP_AT_10M_PTZ, CAP_AT_10M_SURROUND = 0.08, 0.16                      # §1.7 thresholds (m) at 10 m
GENERATOR = "RemasterPipeline/signs/render_signs.py v1"

# Pillow 9.0 exposes LAYOUT_*; Pillow >= 9.1 also has ImageFont.Layout.*
RAQM = ImageFont.Layout.RAQM if hasattr(ImageFont, "Layout") else ImageFont.LAYOUT_RAQM
BASIC = ImageFont.Layout.BASIC if hasattr(ImageFont, "Layout") else ImageFont.LAYOUT_BASIC

# ------------------------------------------------------------------------------------------------ colours (sRGB)
C = {
    "panel_white": (238, 237, 231), "ink": (27, 35, 46), "black": (24, 24, 24), "white": (240, 240, 236),
    "red": (192, 32, 42), "blue": (18, 84, 152), "yellow": (243, 182, 0), "green": (18, 122, 78),
    "road_blue": (20, 72, 140), "stainless": (176, 178, 180), "screw": (150, 152, 154),
    "letters": (54, 51, 48), "livery": (24, 46, 92), "pipe_green": (36, 118, 70), "sand": (196, 170, 130),
    "paint_yellow": (232, 182, 22), "paint_white": (236, 236, 228), "paint_black": (26, 26, 26),
    # V-049: ADNOC gantry green measured from ShowcaseV8/Surfaces/GraphicsAtlas.jpg (uniform 20,66,63)
    "adnoc_green": (20, 66, 63), "police_blue": (24, 52, 104), "near_black": (18, 20, 24),
    "letters_light": (240, 240, 236),    # V-054: built-up letters on dark glazing
}
OUTLINE_F = 0.035               # V-054: dark outline width / Latin cap height (light_outlined letters)
BAND_F = 0.07                   # header band height / panel height (Civil Defence, Police, monuments)
PANEL_STYLES = {"wayfinding", "fascia_panel", "monument", "road_guide"}
CAP_TARGET = {1: 0.18, 2: 0.14}  # V-049: Latin cap >= 18 % (one phrase) / 14 % (two or more) of the panel height
PALETTES = {  # fascia panels: (background, text)
    "slate": ((62, 74, 86), (240, 238, 230)), "teal": ((24, 92, 98), (240, 240, 234)),
    "green": ((38, 104, 72), (242, 242, 236)), "brown": ((104, 74, 52), (244, 232, 210)),
    "terracotta": ((150, 78, 52), (246, 238, 226)), "steel": ((58, 100, 136), (242, 242, 238)),
    "olive": ((92, 100, 52), (244, 242, 228)), "charcoal": ((46, 46, 52), (238, 236, 230)),
}
SAFETY = {  # style -> (symbol-area bg, text-panel bg, text colour, border colour)
    "prohibition": ("panel_white", "panel_white", "black", "red"),
    "mandatory": ("panel_white", "blue", "white", "blue"),
    "warning": ("panel_white", "yellow", "black", "black"),
    "safe_condition": ("green", "green", "white", "white"),
    "fire": ("red", "red", "white", "white"),
}
SMOOTH = {  # style -> (metallic, smoothness) of the face surface
    "wayfinding": (0.0, 0.35), "monument": (0.0, 0.35), "fascia_panel": (0.0, 0.40),
    "mandatory": (0.0, 0.35), "prohibition": (0.0, 0.35), "warning": (0.0, 0.35), "safe_condition": (0.0, 0.35),
    "fire": (0.0, 0.35), "regulatory": (0.0, 0.50), "road_guide": (0.0, 0.50), "id_tag": (1.0, 0.55),
    "id_stencil": (0.0, 0.30), "floor_stencil": (0.0, 0.20), "fascia_letters": (0.0, 0.45),
    "livery_decal": (0.0, 0.60), "pipe_marker": (0.0, 0.45),
}
SURFACE_NOTE = {
    "wayfinding": "painted / printed aluminium panel", "monument": "painted aluminium monument face",
    "fascia_panel": "painted aluminium fascia panel", "regulatory": "retroreflective sheeting on aluminium",
    "road_guide": "retroreflective sheeting on aluminium", "id_tag": "brushed stainless plate, engraved black-filled text",
    "id_stencil": "stencilled paint (decal / alpha)", "id_tag_laminate": "engraved red / white-core laminate plate", "floor_stencil": "floor paint (decal / alpha)",
    "fascia_letters": "built-up painted letters (alpha cut-out)", "livery_decal": "vehicle vinyl (decal / alpha)",
    "pipe_marker": "self-adhesive pipe-marker band (wraps the pipe)",
}
for _s in ("mandatory", "prohibition", "warning", "safe_condition", "fire"):
    SURFACE_NOTE[_s] = "printed safety sign on aluminium / rigid PVC"
DECAL_STYLES = {"id_stencil", "floor_stencil", "fascia_letters", "livery_decal"}
NORMAL_STYLES = {"wayfinding", "monument", "fascia_panel", "mandatory", "prohibition", "warning", "safe_condition",
                 "fire", "regulatory", "road_guide", "id_tag"}
PUNCT = {"·", "–", "/", "…", "←", "→", "↑", "↓"}


def col(k):
    return C[k] if isinstance(k, str) else k


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def seed_of(s):
    return int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:8], 16)


def is_ar(text):
    return any("؀" <= ch <= "ۿ" for ch in text)


# ================================================================================================ text engine
def _font_bytes(role):
    """Font file bytes; for roles with 'augment', missing code points are added from the Latin font (in memory)."""
    cfg = FONTS[role]
    raw = Path(cfg["file"]).read_bytes()
    if not cfg.get("augment") and not cfg.get("latin_override"):
        return raw, []
    from io import BytesIO
    from fontTools.ttLib import TTFont
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    f = TTFont(BytesIO(raw), recalcTimestamp=False)
    cm = f.getBestCmap()
    need = [cp for cp in cfg.get("augment", []) if cp not in cm]
    if cfg.get("latin_override"):
        need += [cp for cp in LATIN_OVERRIDE if cp not in need]
    if not need:
        return raw, []
    src = TTFont(str(FONTS["latin"]["file"]))
    scm, sgs = src.getBestCmap(), src.getGlyphSet()
    up_d, up_s = f["head"].unitsPerEm, src["head"].unitsPerEm
    gl = f["glyf"]
    k_ar = gl[cm[0x0627]].yMax / up_d if hasattr(gl[cm[0x0627]], "yMax") else 0.75
    sg = src["glyf"][scm[ord("H")]]
    k_lat = sg.yMax / up_s
    scale = (up_d / up_s) * (k_ar / (AR_TO_CAP * k_lat))   # same printed size as in the Latin line
    order = list(f.getGlyphOrder())
    added = []
    for cp in need:
        sname = scm[cp]
        rec = DecomposingRecordingPen(sgs)
        sgs[sname].draw(rec)
        tp = TTGlyphPen(None)
        rec.replay(TransformPen(tp, (scale, 0, 0, scale, 0, 0)))
        name = f"uni{cp:04X}.latin"
        g = tp.glyph()
        order.append(name)
        f.setGlyphOrder(order)
        gl.glyphOrder = order
        gl[name] = g
        g.recalcBounds(gl)
        f["hmtx"][name] = (round(src["hmtx"][sname][0] * scale), getattr(g, "xMin", 0))
        for t in f["cmap"].tables:
            if t.isUnicode():
                t.cmap[cp] = name
        added.append(f"U+{cp:04X}" + ("" if cp in cm else " (missing)"))
    out = BytesIO()
    f.save(out)
    return out.getvalue(), added


class TextEngine:
    """All text goes through here: RAQM layout, rtl + ar for Arabic, ltr + en for Latin.
    The Arabic role ('arabic' or 'arabic_title') is switched per face with set_title()."""

    def __init__(self):
        if not features.check("raqm"):
            raise SystemExit("libraqm not available to Pillow: Arabic cannot be shaped, refusing to render")
        self._cache, self._bytes, self.augmented, self.cmaps = {}, {}, {}, {}
        from io import BytesIO
        from fontTools.ttLib import TTFont
        for role in FONTS:
            b, added = _font_bytes(role)
            self._bytes[role] = b
            self.augmented[role] = added
            self.cmaps[role] = set(TTFont(BytesIO(b)).getBestCmap())
        f = self.font("latin", 1000)
        b = f.getbbox("H", anchor="ls", **self.kw("en"))
        self.k_lat = -b[1] / 1000.0                       # cap height / em
        self.k_ar, self.ar_desc = {}, {}
        for role in ("arabic", "arabic_title"):
            f = self.font(role, 1000)
            b = f.getbbox("ا", anchor="ls", **self.kw("ar"))
            self.k_ar[role] = -b[1] / 1000.0              # alef height / em
            b = f.getbbox("ي", anchor="ls", **self.kw("ar"))
            self.ar_desc[role] = b[3] / 1000.0            # nominal Arabic descent / em
        self.ar_role = "arabic"
        self.ppm_ss = None          # canvas px per metre of the face being drawn (enables size-based tracking)
        self._mcache = {}

    def set_title(self, title):
        self.ar_role = "arabic_title" if title else "arabic"

    def font(self, role, size):
        from io import BytesIO
        key = (role, int(size))
        if key not in self._cache:
            self._cache[key] = ImageFont.truetype(BytesIO(self._bytes[role]), int(size), layout_engine=RAQM)
        return self._cache[key]

    @staticmethod
    def kw(lang):
        return {"direction": "rtl", "language": "ar"} if lang == "ar" else {"direction": "ltr", "language": "en"}

    def size_for(self, lang, cap):
        return max(4, round((AR_TO_CAP * cap / self.k_ar[self.ar_role]) if lang == "ar" else (cap / self.k_lat)))

    def role(self, lang):
        return self.ar_role if lang == "ar" else "latin"

    def missing(self, text, lang):
        cm = self.cmaps[self.role(lang)]
        return sorted({ch for ch in text if ord(ch) not in cm and ch != " "})

    def track_px(self, lang, cap, size):
        """Latin letter spacing (never Arabic: it is cursive). Generous at small physical sizes, none when large."""
        if lang == "ar" or not self.ppm_ss:
            return 0.0
        cap_m = cap / self.ppm_ss
        em = TRACK_SMALL if cap_m < TRACK_SMALL_CAP_M else (TRACK_MID if cap_m < TRACK_MID_CAP_M else 0.0)
        return round(em * size, 2)

    def _glyph_pos(self, f, text, lang, track):
        """x offset of every character (cumulative advances incl. kerning + tracking)."""
        kw = self.kw(lang)
        return [f.getlength(text[:i], **kw) + i * track for i in range(len(text))]

    def measure(self, text, lang, cap):
        size = self.size_for(lang, cap)
        track = self.track_px(lang, cap, size)
        key = (text, lang, self.role(lang), size, track)
        b = self._mcache.get(key)
        if b is None:
            f = self.font(self.role(lang), size)
            if track:
                xs = self._glyph_pos(f, text, lang, track)
                bbs = [(x, f.getbbox(ch, anchor="ls", **self.kw(lang))) for x, ch in zip(xs, text) if ch != " "]
                b = (min(x + bb[0] for x, bb in bbs), min(bb[1] for _, bb in bbs),
                     max(x + bb[2] for x, bb in bbs), max(bb[3] for _, bb in bbs))
            else:
                b = f.getbbox(text, anchor="ls", **self.kw(lang))
            self._mcache[key] = b
        # vertical extents from the ink, with floors so lines without tall letters keep a steady rhythm
        top_min = AR_TO_CAP * cap if lang == "ar" else cap
        bot_min = 0.15 * cap if lang == "ar" else 0.0
        return {"size": size, "track": track, "x0": b[0], "x1": b[2], "w": b[2] - b[0],
                "top": max(-b[1], top_min), "bottom": max(b[3], bot_min)}

    def draw(self, draws, text, lang, cap, cx, baseline, fills, stroke=0):
        """Draw centred on cx at baseline into every (ImageDraw, fill) pair; returns the measure dict.
        A whole line is always one raqm call, except tracked Latin, drawn glyph by glyph at the measured advances."""
        m = self.measure(text, lang, cap)
        f = self.font(self.role(lang), m["size"])
        x = cx - (m["x0"] + m["x1"]) / 2.0
        for d, fill in zip(draws, fills):
            if m["track"]:
                for gx, ch in zip(self._glyph_pos(f, text, lang, m["track"]), text):
                    if ch != " ":
                        d.text((x + gx, baseline), ch, font=f, fill=fill, anchor="ls", stroke_width=stroke,
                               stroke_fill=fill, **self.kw(lang))
            else:
                d.text((x, baseline), text, font=f, fill=fill, anchor="ls", stroke_width=stroke, stroke_fill=fill,
                       **self.kw(lang))
        return m

    def actual_caps(self, lang, size):
        """(Latin cap px, Arabic alef px) actually produced at this font size."""
        if lang == "ar":
            b = self.font(self.ar_role, size).getbbox("ا", anchor="ls", **self.kw("ar"))
        else:
            b = self.font("latin", size).getbbox("H", anchor="ls", **self.kw("en"))
        return -b[1]


TE = None


# ================================================================================================ layout
GAP_WRAP, GAP_AR_EN, GAP_PHRASE, MID_SBS, COL_GAP = 0.30, 0.45, 0.95, 1.6, 0.8
TRACK_SMALL, TRACK_SMALL_CAP_M = 0.08, 0.04     # Latin letter spacing (em) below a 4 cm cap
TRACK_MID, TRACK_MID_CAP_M = 0.05, 0.08         # ... below an 8 cm cap; none above


GLUE_RE = re.compile(r"^([0-9٠-٩]+([.,٫][0-9٠-٩]+)?|[A-Z]{1,2}-?[0-9]+|m|م|.)$")


def can_start_line(tok):
    """A wrapped line never starts with punctuation, a number, a unit, a single letter or a short ID
    (keeps '4', 'B', 'ب', 'A2', 'G-02', '2.2 m', '↑' with the word before them)."""
    return tok not in PUNCT and not GLUE_RE.match(tok)


def wrap_options(text, lang, kmax):
    """Balanced line breaks at spaces (minimise the widest line), preferring breaks right after a dash.
    Returns {k: [lines]}."""
    toks = text.split(" ")
    ok_break = [i for i in range(1, len(toks)) if can_start_line(toks[i])]
    out = {1: [text]}
    for k in range(2, kmax + 1):
        best = None
        for combo in _combos(ok_break, k - 1):
            cuts = [0] + list(combo) + [len(toks)]
            lines = [" ".join(toks[a:b]) for a, b in zip(cuts, cuts[1:])]
            w = max(TE.measure(l, lang, 100)["w"] for l in lines)
            after_dash = sum(1 for c in combo if toks[c - 1] == "–") / len(combo)
            w *= 1.0 - 0.18 * after_dash
            if best is None or w < best[0] - 1e-6:
                best = (w, lines)
        if best:
            out[k] = best[1]
    return out


def _combos(items, r):
    if r == 0:
        yield ()
        return
    for i, it in enumerate(items):
        for rest in _combos(items[i + 1:], r - 1):
            yield (it,) + rest


def build_lines(groups, lang, sep, scales):
    """groups: list of lists of strings (one group per phrase or one joined group) -> line dicts."""
    lines = []
    for gi, g in enumerate(groups):
        for li, t in enumerate(g):
            last_in_group = li == len(g) - 1
            sep_after = (" " if not last_in_group else (sep if gi < len(groups) - 1 else None))
            lines.append({"lang": lang, "text": t, "scale": scales[gi], "group": gi, "sep_after": sep_after})
    return lines


def candidates(face, modes, scales_fn, sep, kmax=3):
    """Arrangements for a face. modes subset of {'stack', 'sbs', 'pairs_stack', 'pairs_sbs'}."""
    en, ar = face["en"], face["ar"]
    en_parts = en.split(sep) if en else []
    ar_parts = ar.split(sep) if ar else []
    n = max(len(en_parts), len(ar_parts))
    cands = []

    def groups_for(parts, joined, lang, k):
        if k == "joined":
            return [[joined]]
        return [wrap_options(p, lang, k).get(k, None) or [p] for p in parts]

    kinds = []
    if n > 1:
        kinds.append("joined")
    kinds += list(range(1, kmax + 1))
    for ka in (kinds if ar else [None]):
        for ke in (kinds if en else [None]):
            if ka is not None and ke is not None:
                if (ka == "joined") != (ke == "joined"):
                    continue
                if ka != "joined" and abs(ka - ke) > 1:
                    continue
            ga = groups_for(ar_parts, ar, "ar", ka) if ar else []
            ge = groups_for(en_parts, en, "en", ke) if en else []
            # a phrase that cannot wrap (e.g. 'GATE 1') keeps fewer lines; skip only exact duplicates of a smaller k
            if ka not in (None, "joined") and ka > 1 and not any(len(g) == ka for g in ga):
                continue
            if ke not in (None, "joined") and ke > 1 and not any(len(g) == ke for g in ge):
                continue
            joined = "joined" in (ka, ke) or n == 1
            sc = scales_fn(1 if (joined and n > 1) else max(len(ga), len(ge)))
            la = build_lines(ga, "ar", sep, sc) if ar else []
            le = build_lines(ge, "en", sep, sc) if en else []
            if "stack" in modes and (joined or n == 1):
                cands.append({"kind": "stack", "lines": la + le, "tag": f"stack ar{ka} en{ke}"})
            if "pairs_stack" in modes and not joined and n > 1:
                rows = []
                for gi in range(n):
                    rows += [l for l in la if l["group"] == gi] + [l for l in le if l["group"] == gi]
                cands.append({"kind": "stack", "lines": rows, "tag": f"pairs ar{ka} en{ke}"})
            if "stack" in modes and not joined and n > 1 and "pairs_stack" not in modes:
                rows = []
                for gi in range(n):
                    rows += [l for l in la if l["group"] == gi] + [l for l in le if l["group"] == gi]
                cands.append({"kind": "stack", "lines": rows, "tag": f"pairs ar{ka} en{ke}"})
            if "sbs" in modes and ar and en and (joined or n == 1):
                cands.append({"kind": "sbs", "rows": [{"left": le, "right": la}], "tag": f"sbs ar{ka} en{ke}"})
            if "columns" in modes and not joined and n > 1:
                cols = [[l for l in la if l["group"] == gi] + [l for l in le if l["group"] == gi] for gi in range(n)]
                cands.append({"kind": "cols", "cols": cols, "tag": f"columns ar{ka} en{ke}"})
            if "pairs_sbs" in modes and ar and en and not joined and n > 1:
                rows = [{"left": [l for l in le if l["group"] == gi], "right": [l for l in la if l["group"] == gi]}
                        for gi in range(n)]
                cands.append({"kind": "sbs", "rows": rows, "tag": f"pairs-sbs ar{ka} en{ke}"})
    return cands


def _gap(a, b):
    s = max(a["scale"], b["scale"])
    if a["group"] != b["group"]:
        return GAP_PHRASE * s
    if a["lang"] == b["lang"]:
        return GAP_WRAP * s
    return GAP_AR_EN * s


def measure_col(lines, c):
    ms = [TE.measure(l["text"], l["lang"], c * l["scale"]) for l in lines]
    h = sum(m["top"] + m["bottom"] for m in ms) + sum(_gap(a, b) * c for a, b in zip(lines, lines[1:]))
    w = max((m["w"] for m in ms), default=0)
    return w, h, ms


def col_blocks(arr, c):
    """Columns: every column's Arabic lines share one Arabic block and its English lines one English block,
    so English baselines line up across columns even when a phrase wraps and its neighbour does not."""
    out = []
    for col in arr["cols"]:
        parts = []
        for lang in ("ar", "en"):
            ls = [l for l in col if l["lang"] == lang]
            ms = [TE.measure(l["text"], l["lang"], c * l["scale"]) for l in ls]
            h = sum(m["top"] + m["bottom"] for m in ms) + sum(_gap(a, b) * c for a, b in zip(ls, ls[1:]))
            parts.append((ls, ms, h))
        out.append(parts)
    A = max(p[0][2] for p in out)
    E = max(p[1][2] for p in out)
    gap = GAP_AR_EN * c if A and E else 0.0
    colw = max(max([m["w"] for m in p[0][1] + p[1][1]] or [0]) for p in out)
    return out, A, E, gap, colw


def measure_arr(arr, c):
    if arr["kind"] == "stack":
        w, h, _ = measure_col(arr["lines"], c)
        return w, h
    if arr["kind"] == "cols":
        _, A, E, gap, colw = col_blocks(arr, c)
        n = len(arr["cols"])
        return n * colw + (n - 1) * COL_GAP * c, A + gap + E
    W, Hs = 0, []
    for r in arr["rows"]:
        wl, hl, _ = measure_col(r["left"], c)
        wr, hr, _ = measure_col(r["right"], c)
        W = max(W, 2 * max(wl, wr) + MID_SBS * c)
        Hs.append(max(hl, hr))
    gaps = GAP_PHRASE * c * (len(arr["rows"]) - 1)
    return W, sum(Hs) + gaps


def fit(arr, bw, bh, cmax=None):
    c0 = 200.0
    w0, h0 = measure_arr(arr, c0)
    c = min(bw / max(w0, 1e-6), bh / max(h0, 1e-6)) * c0
    if cmax:
        c = min(c, cmax)
    for _ in range(80):
        w, h = measure_arr(arr, c)
        if w <= bw and h <= bh:
            break
        c *= 0.985
    return c


def n_rows(arr):
    if arr["kind"] == "stack":
        return len(arr["lines"])
    if arr["kind"] == "cols":
        return max(len(c) for c in arr["cols"])
    return sum(max(len(r["left"]), len(r["right"])) for r in arr["rows"])


def choose(face, box, modes, sep=" · ", scales_fn=lambda n: [1.0] * n, cmax=None, sbs_bonus=0.87, kmax=3):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    cands = candidates(face, modes, scales_fn, sep, kmax)
    if not cands:
        cands = candidates(face, ("stack",), scales_fn, sep, kmax)
    scored = []
    min_rows = min(n_rows(a) for a in cands)
    for i, a in enumerate(cands):
        c = fit(a, bw, bh, cmax)
        bonus = (sbs_bonus if a["kind"] == "sbs" else 1.0) * (0.965 ** (n_rows(a) - min_rows))
        scored.append((c * bonus, -i, c, a))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    _, _, c, a = scored[0]
    return a, c


def draw_arr(ctx, arr, c, box, fills, rule=None, valign="center"):
    """Draw an arrangement centred in box. fills: list of colours matching ctx draw targets."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2.0
    W, H = measure_arr(arr, c)
    y = y0 + ((y1 - y0) - H) / 2.0 if valign == "center" else y0
    recs = []
    if arr["kind"] == "cols":
        blocks, A, E, gap, colw = col_blocks(arr, c)
        n = len(arr["cols"])
        cw = (x1 - x0) / n                                # columns spread over the whole box
        for ci, parts in enumerate(blocks):
            ccx = x0 + (ci + 0.5) * cw
            for k, ((ls, ms, h), (b0, bh)) in enumerate(zip(parts, ((y, A), (y + A + gap, E)))):
                yy = b0 + (bh - h) if k == 0 else b0      # Arabic sits on the English block, English hangs below it
                for i, (l, m) in enumerate(zip(ls, ms)):
                    if i:
                        yy += _gap(ls[i - 1], l) * c
                    base = yy + m["top"]
                    ctx.text(l, c * l["scale"], ccx, base, fills)
                    yy = base + m["bottom"]
            if ci:                                        # thin divider between columns
                dw = max(1.0, 0.05 * c)
                xd = x0 + ci * cw
                for d, f in zip(ctx.draws(), fills):
                    d.rectangle([xd - dw / 2, y + 0.04 * H, xd + dw / 2, y + 0.96 * H], fill=f)
        return recs
    if arr["kind"] == "stack":
        _, _, ms = measure_col(arr["lines"], c)
        for i, (l, m) in enumerate(zip(arr["lines"], ms)):
            if i:
                g = _gap(arr["lines"][i - 1], l) * c
                if rule and arr["lines"][i - 1]["group"] != l["group"]:
                    ry = y + g / 2.0
                    hw = min((x1 - x0) * 0.42, W * 0.55)
                    for d, f in zip(ctx.draws(), fills):
                        d.rectangle([cx - hw, ry - rule * c / 2, cx + hw, ry + rule * c / 2], fill=f)
                y += g
            base = y + m["top"]
            ctx.text(l, c * l["scale"], cx, base, fills)
            recs.append(l)
            y = base + m["bottom"]
    else:
        for ri, r in enumerate(arr["rows"]):
            if ri:
                y += GAP_PHRASE * c
            wl, hl, msl = measure_col(r["left"], c)
            wr, hr, msr = measure_col(r["right"], c)
            hrow = max(hl, hr)
            half = max(wl, wr) + MID_SBS * c / 2
            for side, lines, ms, hh, ccx in (("left", r["left"], msl, hl, cx - half / 2 - MID_SBS * c / 4),
                                             ("right", r["right"], msr, hr, cx + half / 2 + MID_SBS * c / 4)):
                yy = y + (hrow - hh) / 2.0
                for i, (l, m) in enumerate(zip(lines, ms)):
                    if i:
                        yy += _gap(lines[i - 1], l) * c
                    base = yy + m["top"]
                    ctx.text(l, c * l["scale"], ccx, base, fills)
                    yy = base + m["bottom"]
            # divider between halves
            dw = max(1.0, 0.06 * c)
            for d, f in zip(ctx.draws(), fills):
                d.rectangle([cx - dw / 2, y + 0.05 * hrow, cx + dw / 2, y + 0.95 * hrow], fill=f)
            y += hrow
    return recs


# ================================================================================================ face context
class Ctx:
    def __init__(self, sign, face, W, H, ppm, ss, bg, decal):
        self.sign, self.face, self.W, self.H, self.ppm, self.ss = sign, face, W, H, ppm, ss
        self.Ws, self.Hs = W * ss, H * ss
        self.decal = decal
        self.col = Image.new("RGB", (self.Ws, self.Hs), col(bg))
        self.ink = Image.new("L", (self.Ws, self.Hs), 0)          # text + pictogram coverage
        self.alpha = Image.new("L", (self.Ws, self.Hs), 0 if decal else 255)
        self.dc, self.di, self.da = ImageDraw.Draw(self.col), ImageDraw.Draw(self.ink), ImageDraw.Draw(self.alpha)
        self.lines = []
        self.screws = []          # (x_px_final, y_px_final)
        self.shape_alpha = False
        self.emissive = False

    def m(self, metres):
        return metres * self.ppm[0] * self.ss

    def draws(self):
        return [self.dc] if not self.decal else [self.da]

    def text(self, line, cap, cx, base, fills):
        if self.decal and self.sign.get("finish") == "light_outlined":
            # coverage = letter + outline ring; ink = letter interior (light), ring stays dark
            TE.draw([self.da], line["text"], line["lang"], cap, cx, base, [255], stroke=round(OUTLINE_F * cap))
            TE.draw([self.di], line["text"], line["lang"], cap, cx, base, [255])
        elif self.decal:
            TE.draw([self.da], line["text"], line["lang"], cap, cx, base, [255])
        else:
            TE.draw([self.dc, self.di], line["text"], line["lang"], cap, cx, base, [fills[0], 255])
        size = TE.size_for(line["lang"], cap)
        self.lines.append(dict(line, size_px_ss=size, cap_req_ss=cap))

    def rect(self, box, fill, ink=False):
        self.dc.rectangle(box, fill=col(fill))
        if ink:
            self.di.rectangle(box, fill=255)


def pen(ctx, x0, y0, s, fill):
    return PG.Pen(ctx.dc, x0, y0, s, col(fill))


# ================================================================================================ painters
def panel_frame(ctx, bg, line_col, radius_f=0.05, line_f=0.012, inset_f=0.035, screws=True, band=None, pad_f=0.06):
    """Panel background, optional header band (BAND_F of the height), inset border line, screws.
    Returns the text box (ss px)."""
    W, H = ctx.Ws, ctx.Hs
    mn = min(W, H)
    ctx.dc.rectangle([0, 0, W, H], fill=col(bg))
    bh = 0.0
    if band:
        bh = BAND_F * H
        ctx.dc.rectangle([0, 0, W, bh], fill=col(band))
    inset, lw = max(ctx.m(0.008), inset_f * mn), max(ctx.m(0.003), line_f * mn)
    if line_col is not None:
        ctx.dc.rounded_rectangle([inset, inset, W - inset, H - inset], radius=radius_f * mn, outline=col(line_col),
                                 width=round(lw))
    pad = inset + lw + pad_f * mn
    padx, top = pad, max(pad, bh + pad_f * mn)
    if screws and min(ctx.face["size_m"]) >= 0.4:      # smaller panels: bonded / rivets behind, no face screws
        sx = ctx.m(0.035)
        xs = [sx, W - sx]
        long_m = ctx.face["size_m"][0]
        nmid = int(math.ceil(long_m / 1.3)) - 1
        xs += [W * (i + 1) / (nmid + 1) for i in range(max(0, nmid))]
        for x in xs:
            for y in (sx, H - sx):
                ctx.screws.append((x / ctx.ss, y / ctx.ss))
        padx = max(pad, sx + ctx.m(0.025))
    return (padx, top, W - padx, H - pad)


def text_block(ctx, box, fill, modes=("stack", "sbs"), sep=" · ", scales_fn=lambda n: [1.0] * n, cmax=None,
               rule=None, sbs_bonus=0.87, kmax=3):
    face = ctx.face
    if not (face["en"] or face["ar"]):
        return None
    arr, c = choose(face, box, modes, sep, scales_fn, cmax, sbs_bonus, kmax)
    draw_arr(ctx, arr, c, box, [col(fill)], rule=rule)
    ctx.arrangement = arr["tag"]
    return c


def site_panel(ctx):
    """(background, text, border line, header band) for wayfinding / monument faces (V-049 legibility pass)."""
    site, st = ctx.sign["site"], ctx.sign["style"]
    if site == "adnoc" and st == "wayfinding":
        return C["adnoc_green"], C["white"], C["white"], None
    band = {"adnoc": C["adnoc_green"], "civildefence": C["red"], "police": C["police_blue"]}[site]
    return C["panel_white"], C["near_black"], band, band


def n_phrases(face):
    return max(1, len(face["phrases"])) if face["derived"] is None else 1


def bay_layout(ctx, box, fg):
    """S-C03: bay number split off each line (at its last space) and shown large, Arabic-Indic above Western,
    beside 'موقف الآليات' / 'APPLIANCE BAY'. The recorded lines still re-join to the unchanged strings."""
    face = ctx.face
    ar_w, ar_n = face["ar"].rsplit(" ", 1) if face["ar"] else ("", "")
    en_w, en_n = face["en"].rsplit(" ", 1)
    L = lambda lang, t, sep: {"lang": lang, "text": t, "scale": 1.0, "group": 0, "sep_after": sep}
    x0, y0, x1, y1 = box
    badge = {"kind": "stack", "lines": ([L("ar", ar_n, None)] if ar_n else []) + [L("en", en_n, None)], "tag": "bay number"}
    cn = fit(badge, (x1 - x0) * 0.3, y1 - y0)
    bw, _ = measure_arr(badge, cn)
    bw += 0.9 * cn
    text = {"kind": "stack", "lines": ([L("ar", ar_w, " ")] if ar_w else []) + [L("en", en_w, " ")], "tag": "bay text"}
    tbox = (x0 + bw + 0.35 * cn, y0, x1, y1)
    ct = fit(text, tbox[2] - tbox[0], y1 - y0)
    draw_arr(ctx, text, ct, tbox, [col(fg)])
    draw_arr(ctx, badge, cn, (x0, y0, x0 + bw, y1), [col(fg)])
    dw = max(2.0, 0.035 * cn)
    xd = x0 + bw + 0.175 * cn
    ctx.dc.rectangle([xd - dw / 2, y0 + 0.04 * (y1 - y0), xd + dw / 2, y1 - 0.04 * (y1 - y0)], fill=C["red"])
    ctx.arrangement = f"bay: number cap x{cn / ct:.2f} of text cap"


def p_wayfinding(ctx):
    st = ctx.sign["style"]
    road = st == "road_guide"
    if st == "fascia_panel":
        bg, fg = PALETTES[ctx.face["palette"] or "slate"]
        lt = tuple(min(255, int(v * 0.55 + fg[i] * 0.45)) for i, v in enumerate(bg))
        box = panel_frame(ctx, bg, lt, radius_f=0.0, line_f=0.008, inset_f=0.04, screws=False, pad_f=0.035)
    elif road:
        bg, fg = C["road_blue"], C["white"]
        box = panel_frame(ctx, bg, fg, radius_f=0.07, line_f=0.022, inset_f=0.03, screws=False, pad_f=0.04)
    else:
        bg, fg, line, band = site_panel(ctx)
        mono = st == "monument"
        box = panel_frame(ctx, bg, line, line_f=0.010, inset_f=0.025, screws=not mono, band=band, pad_f=0.025)
    picto = [p["name"] for p in ctx.sign["pictograms"]]
    if "parking_p" in picto:
        x0, y0, x1, y1 = box
        s = (y1 - y0)
        p = pen(ctx, x0, y0, s, C["white"])
        PG.parking_p(p, C["white"], C["blue"], lambda sz: TE.font("latin", sz))
        ctx.di.rectangle([x0, y0, x0 + s, y1], fill=255)
        box = (x0 + s + 0.2 * s, y0, x1, y1)
    if ctx.face["layout"] == "bay":
        bay_layout(ctx, box, fg)
    elif n_phrases(ctx.face) > 1:          # legibility first: one phrase per column, Arabic above English
        text_block(ctx, box, fg, modes=("columns",), kmax=2 if road else 3)
    else:
        text_block(ctx, box, fg, modes=("stack", "sbs"), sbs_bonus=0.97, kmax=1 if road else 3)


def safety_symbol(ctx, style, name, x0, y0, s):
    """ISO-7010-style symbol in the square (x0, y0, s) ss px."""
    if style == "prohibition":
        r = 0.46 * s
        cx, cy = x0 + s / 2, y0 + s / 2
        inner = 0.62 * s
        if name in PG.DRAW:
            PG.DRAW[name](pen(ctx, cx - inner / 2, cy - inner / 2, inner, C["black"]), C["black"], C["panel_white"])
        rw = 0.09 * s
        d = (r - rw / 2) * math.cos(math.pi / 4)
        ctx.dc.line([(cx - d, cy - d), (cx + d, cy + d)], fill=C["red"], width=round(rw))
        ctx.dc.ellipse([cx - r, cy - r, cx + r, cy + r], outline=C["red"], width=round(rw))
    elif style == "mandatory":
        r = 0.46 * s
        cx, cy = x0 + s / 2, y0 + s / 2
        ctx.dc.ellipse([cx - r, cy - r, cx + r, cy + r], fill=C["blue"])
        inner = 0.60 * s
        PG.DRAW[name](pen(ctx, cx - inner / 2, cy - inner / 2, inner, C["white"]), C["white"], C["blue"])
    elif style == "warning":
        side = 0.94 * s
        h = side * math.sqrt(3) / 2
        cx, ty = x0 + s / 2, y0 + (s - h) / 2 + 0.02 * s
        tri = [(cx, ty), (cx + side / 2, ty + h), (cx - side / 2, ty + h)]
        ctx.dc.polygon(tri, fill=C["black"])
        ctx.dc.line(tri + [tri[0]], fill=C["black"], width=round(0.04 * s), joint="curve")
        k = 0.80
        gx, gy = cx, ty + h * 2 / 3
        tri2 = [(gx + (x - gx) * k, gy + (y - gy) * k) for x, y in tri]
        ctx.dc.polygon(tri2, fill=C["yellow"])
        inner = 0.40 * s
        PG.DRAW[name](pen(ctx, gx - inner / 2, gy - inner * 0.52, inner, C["black"]), C["black"], C["yellow"])
    else:  # safe_condition / fire: white pictogram on the coloured square
        bgk = "green" if style == "safe_condition" else "red"
        inner = 0.80 * s
        PG.DRAW[name](pen(ctx, x0 + (s - inner) / 2, y0 + (s - inner) / 2, inner, C["white"]), C["white"], C[bgk])
    ctx.di.rectangle([x0, y0, x0 + s, y0 + s], fill=255)


def p_safety(ctx):
    st, lay = ctx.sign["style"], ctx.face["layout"]
    sym_bg, txt_bg, txt_fg, border = SAFETY[st]
    W, H = ctx.Ws, ctx.Hs
    mn = min(W, H)
    lw = max(ctx.m(0.002), 0.012 * mn)
    picto = [p["name"] for p in ctx.sign["pictograms"]]
    ctx.dc.rectangle([0, 0, W, H], fill=col(sym_bg))
    pad = 0.07 * mn
    if lay == "text_only":
        ctx.dc.rectangle([0, 0, W, H], fill=col(txt_bg))
        bw = 0.06 * mn if st == "prohibition" else lw
        bcol = C["red"] if st == "prohibition" else col(border)
        ins = 0.03 * mn if st != "prohibition" else 0.0
        ctx.dc.rectangle([ins, ins, W - ins, H - ins], outline=bcol, width=round(bw))
        box = (ins + bw + pad, ins + bw + pad, W - ins - bw - pad, H - ins - bw - pad)
    elif lay == "symbol_top":
        s = W
        ctx.dc.rectangle([0, s, W, H], fill=col(txt_bg))
        m = 0.08 * s
        safety_symbol(ctx, st, picto[0], m, m, s - 2 * m)
        if sym_bg == txt_bg:
            ctx.dc.rectangle([0.06 * W, s - lw / 2, 0.94 * W, s + lw / 2], fill=col(txt_fg))
        box = (pad, s + pad * 0.7, W - pad, H - pad)
    elif lay == "symbol_left":
        s = min(H, 0.45 * W)
        ctx.dc.rectangle([s, 0, W, H], fill=col(txt_bg))
        m = 0.08 * s
        safety_symbol(ctx, st, picto[0], m, (H - s) / 2 + m, s - 2 * m)
        if sym_bg == txt_bg:
            ctx.dc.rectangle([s - lw / 2, 0.08 * H, s + lw / 2, 0.92 * H], fill=col(txt_fg))
        box = (s + pad * 0.7, pad, W - pad, H - pad)
    elif lay == "symbol_row":
        rh = 0.52 * H
        ctx.dc.rectangle([0, rh, W, H], fill=col(txt_bg))
        n = len(picto)
        s = min(rh * 0.92, W / n * 0.92)
        gapx = (W - n * s) / (n + 1)
        for i, name in enumerate(picto):
            safety_symbol(ctx, st, name, gapx + i * (s + gapx), (rh - s) / 2, s)
        box = (pad * 1.5, rh + pad, W - pad * 1.5, H - pad)
    elif lay == "hazard_band":
        ctx.dc.rectangle([0, 0, W, H], fill=C["yellow"])
        z = min(0.16 * W, 1.1 * H)
        stripe = H * 0.32
        for zx0 in (0, W - z):
            k = -int(H / stripe) - 2
            while k * stripe < z + H:
                xa = zx0 + k * stripe
                ctx.dc.polygon([(xa, H), (xa + stripe / 2, H), (xa + stripe / 2 + H, 0), (xa + H, 0)], fill=C["black"])
                k += 1
        # clear stripes outside the end zones
        ctx.dc.rectangle([z, 0, W - z, H], fill=C["yellow"])
        ctx.dc.rectangle([0, 0, W, H], outline=C["black"], width=round(lw * 1.2))
        ctx.dc.rectangle([z - lw / 2, 0, z + lw / 2, H], fill=C["black"])
        ctx.dc.rectangle([W - z - lw / 2, 0, W - z + lw / 2, H], fill=C["black"])
        box = (z + pad, pad, W - z - pad, H - pad)
        txt_fg = "black"
    else:
        raise ValueError(lay)
    if lay != "text_only" and lay != "hazard_band":
        if sym_bg == "panel_white":
            ctx.dc.rectangle([0, 0, W, H], outline=col(border), width=round(lw))
        else:
            i = 0.025 * mn
            ctx.dc.rectangle([i, i, W - i, H - i], outline=col(border), width=round(lw * 0.8))
    if min(ctx.face["size_m"]) >= 0.4:
        sx = ctx.m(0.025)
        for x in (sx, W - sx):
            for y in (sx, H - sx):
                ctx.screws.append((x / ctx.ss, y / ctx.ss))
    ctx.emissive = ctx.sign["illuminated"]
    text_block(ctx, box, txt_fg)


def octagon(cx, cy, flat):
    R = flat / 2 / math.cos(math.pi / 8)
    return [(cx + R * math.cos(math.pi / 8 + k * math.pi / 4), cy + R * math.sin(math.pi / 8 + k * math.pi / 4))
            for k in range(8)]


def p_regulatory(ctx):
    lay = ctx.face["layout"]
    W, H = ctx.Ws, ctx.Hs
    mn = min(W, H)
    cx, cy = W / 2, H / 2
    if lay == "stop":
        ctx.dc.rectangle([0, 0, W, H], fill=C["red"])
        ctx.da.rectangle([0, 0, W, H], fill=0)
        ctx.da.polygon(octagon(cx, cy, W * 0.999), fill=255)
        ctx.dc.polygon(octagon(cx, cy, W), fill=C["white"])
        ctx.dc.polygon(octagon(cx, cy, W * 0.93), fill=C["red"])
        ctx.shape_alpha = True
        box = (0.13 * W, 0.24 * H, 0.87 * W, 0.76 * H)
        text_block(ctx, box, C["white"], modes=("stack",))
    elif lay in ("speed_disc", "no_entry_disc"):
        ctx.da.rectangle([0, 0, W, H], fill=0)
        ctx.da.ellipse([0, 0, W - 1, H - 1], fill=255)
        ctx.shape_alpha = True
        ctx.dc.ellipse([0, 0, W, H], fill=C["white"])
        if lay == "speed_disc":
            r1 = 0.015 * W
            ctx.dc.ellipse([r1, r1, W - r1, H - r1], fill=C["red"])
            r2 = r1 + 0.10 * W
            ctx.dc.ellipse([r2, r2, W - r2, H - r2], fill=C["white"])
            box = (0.24 * W, 0.22 * H, 0.76 * W, 0.78 * H)
            text_block(ctx, box, C["black"], modes=("stack",))
        else:
            r1 = 0.02 * W
            ctx.dc.ellipse([r1, r1, W - r1, H - r1], fill=C["red"])
            ctx.dc.rectangle([0.16 * W, 0.40 * H, 0.84 * W, 0.60 * H], fill=C["white"])
            ctx.di.rectangle([0.16 * W, 0.40 * H, 0.84 * W, 0.60 * H], fill=255)
    elif lay == "give_way":
        tri = [(0, 0), (W, 0), (W / 2, H)]
        ctx.da.rectangle([0, 0, W, H], fill=0)
        ctx.da.polygon(tri, fill=255)
        ctx.shape_alpha = True
        ctx.dc.polygon(tri, fill=C["red"])
        g = (W / 2, H / 3)
        k = 0.72
        tri2 = [(g[0] + (x - g[0]) * k, g[1] + (y - g[1]) * k) for x, y in tri]
        ctx.dc.polygon(tri2, fill=C["white"])
        top = tri2[0][1]
        inner_w = tri2[1][0] - tri2[0][0]
        inner_h = tri2[2][1] - top
        yb = top + 0.44 * inner_h
        wb = inner_w * (1 - (yb - top) / inner_h)
        box = (cx - wb * 0.47, top + 0.05 * inner_h, cx + wb * 0.47, yb)
        text_block(ctx, box, C["black"], modes=("stack",))
    elif lay == "info_square":
        ctx.dc.rectangle([0, 0, W, H], fill=C["blue"])
        ctx.dc.rounded_rectangle([0.04 * W, 0.04 * H, 0.96 * W, 0.96 * H], radius=0.06 * W, outline=C["white"],
                                 width=round(0.02 * W))
        s = 0.56 * H
        p = pen(ctx, cx - s / 2, 0.08 * H, s, C["white"])
        PG.parking_p(p, C["white"], C["blue"], lambda sz: TE.font("latin", sz))
        ctx.di.rectangle([cx - s / 2, 0.08 * H, cx + s / 2, 0.08 * H + s], fill=255)
        box = (0.10 * W, 0.08 * H + s + 0.03 * H, 0.90 * W, 0.90 * H)
        text_block(ctx, box, C["white"], modes=("stack",))
    elif lay == "crossing_square":
        p = pen(ctx, 0, 0, W, C["white"])
        PG.pedestrian_crossing(p, C["white"], C["blue"], C["black"])
        ctx.di.rectangle([0, 0, W, H], fill=255)
    elif lay == "symbol_left":                          # no-parking + text on a white plate
        ctx.dc.rectangle([0, 0, W, H], fill=C["panel_white"])
        lw = 0.03 * mn
        ctx.dc.rectangle([0, 0, W, H], outline=C["red"], width=round(lw))
        s = min(H, 0.45 * W)
        m = 0.10 * s
        x0, y0, ss_ = m, (H - s) / 2 + m, s - 2 * m
        r = ss_ / 2
        ccx, ccy = x0 + r, y0 + r
        ctx.dc.ellipse([ccx - r, ccy - r, ccx + r, ccy + r], fill=C["red"])
        ctx.dc.ellipse([ccx - 0.80 * r, ccy - 0.80 * r, ccx + 0.80 * r, ccy + 0.80 * r], fill=C["blue"])
        d = 0.80 * r * math.cos(math.pi / 4)
        ctx.dc.line([(ccx - d, ccy - d), (ccx + d, ccy + d)], fill=C["red"], width=round(0.2 * r))
        ctx.di.rectangle([x0, y0, x0 + ss_, y0 + ss_], fill=255)
        box = (s + 0.05 * W, lw + 0.08 * mn, W - lw - 0.06 * mn, H - lw - 0.08 * mn)
        text_block(ctx, box, C["black"])
    else:                                               # white regulatory plate, black text
        ctx.dc.rectangle([0, 0, W, H], fill=C["panel_white"])
        lw = 0.035 * mn
        i = 0.03 * mn
        ctx.dc.rounded_rectangle([i, i, W - i, H - i], radius=0.08 * mn, outline=C["black"], width=round(lw))
        p = i + lw + 0.07 * mn
        text_block(ctx, (p, p, W - p, H - p), C["black"])


def p_id_tag(ctx):
    """Engraved equipment tag: brushed stainless with black fill (default) or red / white-core laminate
    (finish 'laminate_red', Civil Defence). Screws at the ends only on plates >= 0.2 m wide."""
    W, H = ctx.Ws, ctx.Hs
    mn = min(W, H)
    lam = ctx.sign.get("finish") == "laminate_red"
    bg, fg = (C["red"], C["white"]) if lam else (C["stainless"], C["black"])
    ctx.dc.rectangle([0, 0, W, H], fill=bg)
    i, lw = 0.07 * mn, max(1, 0.025 * mn)
    ctx.dc.rounded_rectangle([i, i, W - i, H - i], radius=0.06 * mn, outline=fg, width=round(lw))
    ctx.di.rounded_rectangle([i, i, W - i, H - i], radius=0.06 * mn, outline=255, width=round(lw))
    pad = i + lw + 0.08 * mn
    if ctx.face["size_m"][0] >= 0.2:
        sx = ctx.m(0.016)
        for x in (sx, W - sx):
            ctx.screws.append((x / ctx.ss, H / 2 / ctx.ss))
        box = (sx + ctx.m(0.016), pad, W - sx - ctx.m(0.016), H - pad)
    else:
        box = (pad, pad, W - pad, H - pad)
    text_block(ctx, box, fg, modes=("stack",))


def p_decal(ctx):
    st = ctx.sign["style"]
    W, H = ctx.Ws, ctx.Hs
    mn = min(W, H)
    if st == "fascia_letters":
        mg = ctx.m(0.04)
        text_block(ctx, (mg, mg, W - mg, H - mg), 255, modes=("stack",), cmax=ctx.cmax_ss)
    elif st == "floor_stencil":
        mg = 0.06 * mn
        text_block(ctx, (mg, mg, W - mg, H - mg), 255, modes=("stack", "sbs"), sbs_bonus=0.8)
    elif st == "id_stencil":
        mg = 0.08 * mn
        text_block(ctx, (mg, mg, W - mg, H - mg), 255, modes=("stack",))
    else:  # livery
        mg = 0.08 * mn
        text_block(ctx, (mg, mg, W - mg, H - mg), 255, modes=("stack", "sbs"))


def p_pipe(ctx):
    W, H = ctx.Ws, ctx.Hs
    ctx.dc.rectangle([0, 0, W, H], fill=C["pipe_green"])
    e = 0.04 * W
    ctx.dc.rectangle([0, 0, e, H], fill=C["white"])
    ctx.dc.rectangle([W - e, 0, W, H], fill=C["white"])
    mg = e + 0.05 * W
    cy = H / 2
    text_block(ctx, (mg, cy - ctx.m(0.04), W - mg, cy + ctx.m(0.04)), C["white"], modes=("stack",))


PAINTERS = {"wayfinding": p_wayfinding, "monument": p_wayfinding, "fascia_panel": p_wayfinding,
            "road_guide": p_wayfinding, "mandatory": p_safety, "prohibition": p_safety, "warning": p_safety,
            "safe_condition": p_safety, "fire": p_safety, "regulatory": p_regulatory, "id_tag": p_id_tag,
            "id_stencil": p_decal, "floor_stencil": p_decal, "fascia_letters": p_decal, "livery_decal": p_decal,
            "pipe_marker": p_pipe}


# ================================================================================================ sizing
def letters_size(face):
    """Fascia letters: size from the letter rule ('letters 0.45 high, 3.5 m long' / 'letters 0.5 high')."""
    rule = face["size_rule"]
    margin = 0.04
    arr = candidates(face, ("stack",), lambda n: [1.0] * n, " · ", kmax=1)[0]
    w0, h0 = measure_arr(arr, 200.0)                   # px per 200 px cap
    cap = rule["cap_height_m"]
    note = f"Latin cap height {cap} m as specified"
    if rule.get("length_m"):
        cap_fit = (rule["length_m"] - 2 * margin) / (w0 / 200.0)
        if cap_fit < cap:
            note = (f"'letters {cap} high' and '{rule['length_m']} m long' cannot both hold for this text in "
                    f"{FONTS['latin']['family']}: fitted to the {rule['length_m']} m length, Latin cap "
                    f"{cap_fit:.3f} m (at cap {cap} m the English line would need {w0 / 200.0 * cap + 2 * margin:.2f} m)")
            cap = cap_fit
        w = rule["length_m"]
    else:
        w = w0 / 200.0 * cap + 2 * margin
    h = h0 / 200.0 * cap + 2 * margin
    return [round(w, 3), round(h, 3)], cap, note


def tex_dims(size_m):
    w, h = size_m
    long_m = max(w, h)
    target = PPM_TAG if long_m <= TAG_MAX_LONG_M else PPM_FACE
    ppm = min(target, MAX_PX / long_m)
    W = min(MAX_PX, int(math.ceil(w * ppm / 4.0) * 4))
    H = min(MAX_PX, int(math.ceil(h * ppm / 4.0) * 4))
    return W, H, target, ppm


# ================================================================================================ material maps
def lowfreq(rng, H, W, cell):
    gh, gw = max(2, H // cell + 2), max(2, W // cell + 2)
    a = rng.rand(gh, gw).astype(np.float32)
    return np.asarray(Image.fromarray(a, "F").resize((W, H), Image.BICUBIC), dtype=np.float32)


def finish(ctx):
    sign, face, st = ctx.sign, ctx.face, ctx.sign["style"]
    W, H, ss = ctx.W, ctx.H, ctx.ss
    colr = np.asarray(ctx.col.reduce(ss), dtype=np.float32) / 255.0
    ink = np.asarray(ctx.ink.reduce(ss), dtype=np.float32) / 255.0
    alpha = np.asarray(ctx.alpha.reduce(ss), dtype=np.float32) / 255.0
    rng = np.random.RandomState(seed_of(face["tex_id"]))
    ppm = (ctx.ppm[0] + ctx.ppm[1]) / 2.0
    met0, sm0 = SMOOTH[st]
    metal = np.full((H, W), met0, np.float32)
    smooth = np.full((H, W), sm0, np.float32)
    ao = np.ones((H, W), np.float32)
    height = np.zeros((H, W), np.float32)               # metres

    if st in DECAL_STYLES:
        paint = {"fascia_letters": C["letters"], "livery_decal": C["livery"]}.get(st) or C["paint_" + (sign["paint"] or "white")]
        colr = np.broadcast_to(np.array(paint, np.float32) / 255.0, (H, W, 3)).copy()
        if sign.get("finish") == "light_outlined":
            light = np.array(C["letters_light"], np.float32) / 255.0
            dark = np.array(C["near_black"], np.float32) / 255.0
            colr = dark + (light - dark) * ink[..., None]
        if st in ("floor_stencil", "id_stencil"):
            wear = lowfreq(rng, H, W, max(8, int(0.05 * ppm)))
            k = 0.22 if st == "floor_stencil" else 0.10
            a = alpha * (1.0 - k + k * wear)
            speck = np.asarray(Image.fromarray((rng.rand(max(1, H // 3), max(1, W // 3)) > 0.992).astype(np.uint8) * 255)
                               .resize((W, H), Image.NEAREST), dtype=np.float32) / 255.0
            alpha = a * (1.0 - 0.65 * speck)
            colr *= (0.97 + 0.03 * lowfreq(rng, H, W, max(8, int(0.02 * ppm))))[..., None]
        smooth[:] = sm0
    else:
        # restrained print / paint variation and a little desert dust toward the bottom edge
        n = lowfreq(rng, H, W, max(16, int(0.12 * ppm)))
        colr *= (0.985 + 0.03 * n)[..., None]
        if st == "id_tag" and sign.get("finish") == "laminate_red":
            metal[:] = 0.0                                 # engraved laminate: glossy red skin, matte white core
            smooth = 0.52 * (1 - ink) + 0.30 * ink + 0.02 * (n - 0.5)
            height -= 0.0003 * ink
        elif st == "id_tag":
            streak = np.asarray(Image.fromarray(rng.rand(H, max(2, W // 48)).astype(np.float32), "F")
                                .resize((W, H), Image.BILINEAR), dtype=np.float32)
            colr *= (0.95 + 0.08 * streak)[..., None] * (1 - ink[..., None]) + ink[..., None]
            metal = 1.0 - ink
            smooth = (0.50 + 0.08 * streak) * (1 - ink) + 0.30 * ink
            height -= 0.0003 * ink
        else:
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
            dust = np.clip((yy - 0.55) / 0.45, 0, 1) * lowfreq(rng, H, W, max(16, int(0.08 * ppm))) * 0.05
            sand = np.array(C["sand"], np.float32) / 255.0
            colr = colr * (1 - dust[..., None]) + sand * dust[..., None]
            smooth = smooth * (1 - 2.0 * dust) + 0.03 * (n - 0.5)
            smooth = np.where(ink > 0.5, smooth + 0.03, smooth)
        # edge bevel (folded aluminium edge) from the face outline
        if ctx.shape_alpha:
            dist = ndimage.distance_transform_edt(alpha > 0.5).astype(np.float32)
        else:
            x = np.arange(W, dtype=np.float32)
            y = np.arange(H, dtype=np.float32)
            dist = np.minimum(np.minimum(x[None, :], W - 1 - x[None, :]), np.minimum(y[:, None], H - 1 - y[:, None]))
        bev = max(2.0, 0.004 * ppm)
        t = np.clip(dist / bev, 0, 1)
        height += 0.0012 * (t * t * (3 - 2 * t))
    # screws / rivets
    r = max(3.0, 0.007 * ppm) if st != "id_tag" else max(3.0, 0.0045 * ppm)
    for (sx, sy) in ctx.screws:
        x0, x1 = int(max(0, sx - 1.4 * r)), int(min(W, sx + 1.4 * r + 1))
        y0, y1 = int(max(0, sy - 1.4 * r)), int(min(H, sy + 1.4 * r + 1))
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = xx + 0.5 - sx, yy + 0.5 - sy
        rr = np.sqrt(dx * dx + dy * dy) / r
        m = np.clip((1.0 - rr) * r, 0, 1)                  # 1-px anti-aliased disc
        dome = np.sqrt(np.clip(1 - rr * rr, 0, 1))
        slot = ((np.abs(dx) < 0.14 * r) | (np.abs(dy) < 0.14 * r)) & (rr < 0.62) if st != "id_tag" else np.zeros_like(m, bool)
        g = (0.42 + 0.30 * dome) * np.where(slot, 0.55, 1.0)
        sc = np.array(C["screw"], np.float32) / 255.0 / 0.6
        for k in range(3):
            colr[y0:y1, x0:x1, k] = colr[y0:y1, x0:x1, k] * (1 - m) + np.clip(g * sc[k], 0, 1) * m
        metal[y0:y1, x0:x1] = metal[y0:y1, x0:x1] * (1 - m) + 1.0 * m
        smooth[y0:y1, x0:x1] = smooth[y0:y1, x0:x1] * (1 - m) + 0.50 * m
        ring = np.clip(1 - np.abs(rr - 1.12) / 0.15, 0, 1)
        ao[y0:y1, x0:x1] *= 1 - 0.25 * ring
        height[y0:y1, x0:x1] += 0.0015 * dome * m - 0.0003 * slot
    smooth = np.clip(smooth, 0.05, 0.95)
    files = {}
    tid = face["tex_id"]
    od = ctx.out_dir
    a8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    has_alpha = st in DECAL_STYLES or ctx.shape_alpha
    if has_alpha:
        bc = np.dstack([a8(colr), a8(alpha)[..., None]])
        img = Image.fromarray(bc, "RGBA")
    else:
        img = Image.fromarray(a8(colr), "RGB")
    files["BaseColor"] = save_png(img, od / f"{tid}_BaseColor.png", "sRGB",
                                  "RGBA, A = " + ("coverage (decal)" if st in DECAL_STYLES else "shape cut-out")
                                  if has_alpha else "RGB")
    ms = np.dstack([a8(metal), a8(ao), a8(metal), a8(smooth)])
    files["MetallicSmoothness"] = save_png(Image.fromarray(ms, "RGBA"), od / f"{tid}_MetallicSmoothness.png", "linear",
                                           "R metallic, G occlusion (restrained), B metallic copy, A smoothness")
    if st in NORMAL_STYLES:
        gy, gx = np.gradient(height * ppm)
        nx, ny, nz = -gx, gy, np.ones_like(gx)
        L = np.sqrt(nx * nx + ny * ny + nz * nz)
        nrm = np.dstack([nx / L, ny / L, nz / L]) * 0.5 + 0.5
        files["Normal"] = save_png(Image.fromarray(a8(nrm), "RGB"), od / f"{tid}_Normal.png", "linear",
                                   "tangent space, OpenGL / Y+ (green up)")
    if ctx.emissive:
        files["Emission"] = save_png(Image.fromarray(a8(colr), "RGB"), od / f"{tid}_Emission.png", "sRGB",
                                     "RGB emission colour (= lit face)")
    return files, has_alpha


def save_png(img, path, cs, channels):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", compress_level=6, optimize=False)
    b = path.read_bytes()
    return {"file": path.name, "colour_space": cs, "channels": channels, "sha256": sha256_bytes(b),
            "bytes": len(b), "px": list(img.size)}


# ================================================================================================ per-face render
def legibility(ctx):
    recs = []
    for l in ctx.lines:
        size = TE.size_for(l["lang"], l["cap_req_ss"])
        px_ss = TE.actual_caps(l["lang"], size)
        h_m = px_ss / ctx.ss / ctx.ppm[1]
        tr = TE.measure(l["text"], l["lang"], l["cap_req_ss"])["track"]
        recs.append({"lang": l["lang"], "text": l["text"], "sep_after": l["sep_after"], "group": l["group"],
                     ("latin_cap_height_m" if l["lang"] == "en" else "arabic_alef_height_m"): round(h_m, 4),
                     "texture_px": round(px_ss / ctx.ss, 1), "font_size_px": round(size / ctx.ss, 1),
                     "letter_spacing_em": round(tr / size, 3)})
    en = [r["latin_cap_height_m"] for r in recs if r["lang"] == "en"]
    if not en:
        return recs, None
    cap = min(en)
    tp = math.tan(math.radians(MIN_CAP_PX / PTZ_PX_PER_DEG))
    tsur = math.tan(math.radians(MIN_CAP_PX / SURROUND_PX_PER_DEG))
    ar = [r["arabic_alef_height_m"] for r in recs if r["lang"] == "ar"]
    panel = {}
    if ctx.sign["style"] in PANEL_STYLES:
        n = min(2, n_phrases(ctx.face))
        pct = cap / ctx.face["size_m"][1]
        panel = {"cap_pct_of_panel_height": round(100 * pct, 1), "cap_target_pct": round(100 * CAP_TARGET[n], 1),
                 "meets_panel_target": pct >= CAP_TARGET[n] - 1e-9, "phrases": n_phrases(ctx.face)}
    return recs, {**panel,
        "latin_cap_height_m": round(cap, 4), "latin_cap_height_max_m": round(max(en), 4),
        "arabic_alef_height_m": round(min(ar), 4) if ar else None,
        "arabic_to_latin_ratio": round(min(ar) / cap, 3) if ar else None,
        "texture_cap_px": round(min(r["texture_px"] for r in recs if r["lang"] == "en"), 1),
        "meets_ptz_8cm_at_10m": cap >= CAP_AT_10M_PTZ, "meets_surround_16cm_at_10m": cap >= CAP_AT_10M_SURROUND,
        "max_read_distance_ptz_m": round(cap / tp, 2), "max_read_distance_surround_m": round(cap / tsur, 2),
        "rule": f"{MIN_CAP_PX} px cap at {PTZ_PX_PER_DEG} px/deg (PTZ) / {SURROUND_PX_PER_DEG} px/deg (surround)",
    }


def font_rec(role):
    d = {k: (str(Path(v).relative_to(ROOT)) if k == "file" and str(v).startswith(str(ROOT)) else str(v))
         for k, v in FONTS[role].items() if k != "augment"}
    d["role"] = role
    if TE.augmented.get(role):
        aug = TE.augmented[role]
        d["augmented_in_memory"] = {
            "from": FONTS["latin"]["family"], "scaled_to": "Latin line cap height",
            "missing_added": [c.split()[0] for c in aug if "missing" in c],
            "latin_remapped": "ASCII 0-9 A-Z a-z - . (so Latin IDs inside Arabic lines match the English line)"
            if any("missing" not in c for c in aug) else None}
    return d


def uv_info(sign, face, shape):
    st = sign["style"]
    u = "u = 0 left edge -> 1 right edge of the face as read"
    v = "v = 0 bottom edge -> 1 top edge (text upright); PNG row 0 = v 1"
    d = {"u": u, "v": v, "covers": "the whole face 0..1 (no atlas, no padding)", "wrap": "Clamp"}
    if st == "floor_stencil":
        d["v"] += "; on the floor v = 1 is the edge far from an approaching reader"
    if st == "pipe_marker":
        d.update(u="u = 0..1 along the pipe axis over 0.3 m; arrow points +u = flow direction",
                 v="v around the circumference, repeat every 0.3 m (wrap V = Repeat, tiling = circumference / 0.3)",
                 wrap="U Clamp, V Repeat")
    if shape != "rect":
        d["shape"] = {"octagon": "regular octagon, flats touch the texture edges (alpha cut-out)",
                      "disc": "circle inscribed in the square (alpha cut-out)",
                      "triangle_down": "inverted equilateral triangle, top edge = texture top, apex = bottom centre (alpha cut-out)"}[shape]
    return d


def unity_info(sign, face, files, W, H, has_alpha):
    st = sign["style"]
    mx = 1 << int(math.ceil(math.log2(max(W, H))))
    imp = {"BaseColor": {"textureType": "Default", "sRGB": True, "alphaSource": "Input Texture Alpha" if has_alpha else "None",
                         "alphaIsTransparency": has_alpha, "mipmaps": True, "npotScale": "None (keep exact px/m)",
                         "wrapMode": "Clamp" if st != "pipe_marker" else "U Clamp, V Repeat", "maxSize": mx,
                         "anisoLevel": 16 if st == "floor_stencil" else 8, "compression": "BC7 (High Quality)"},
           "MetallicSmoothness": {"textureType": "Default", "sRGB": False, "mipmaps": True, "npotScale": "None",
                                  "maxSize": mx, "compression": "BC7"}}
    if "Normal" in files:
        imp["Normal"] = {"textureType": "NormalMap", "sRGB": False, "flipGreen": False, "npotScale": "None",
                         "maxSize": mx, "compression": "BC5"}
    if "Emission" in files:
        imp["Emission"] = {"textureType": "Default", "sRGB": True, "npotScale": "None", "maxSize": mx}
    urp = {"shader": "Universal Render Pipeline/Lit", "workflow_mode": "Metallic",
           "base_map": files["BaseColor"]["file"], "metallic_map": files["MetallicSmoothness"]["file"],
           "smoothness_source": "Metallic Alpha", "occlusion_map": files["MetallicSmoothness"]["file"] + " (G)"}
    if "Normal" in files:
        urp.update(normal_map=files["Normal"]["file"], normal_scale=1.0)
    if "Emission" in files:
        urp.update(emission_map=files["Emission"]["file"], emission_note="illuminated sign: emission colour white x 1.5-3 (tune in capture)")
    if st in ("floor_stencil",):
        urp = {"component": "URP Decal Projector (Decal renderer feature) or a 2 mm-raised quad with alpha clip",
               "shader": "Shader Graphs/Decal", "base_map": files["BaseColor"]["file"] + " (alpha = coverage)",
               "projector_size_m": [face["size_m"][0], face["size_m"][1], 0.3],
               "mask_note": "MetallicSmoothness A = smoothness for a MAOS decal graph"}
    elif st in DECAL_STYLES:
        urp.update(surface_type="Opaque", alpha_clipping=True, alpha_threshold=0.5,
                   note="quad 2-5 mm proud of the host surface (or URP Decal Projector); letters are cut-outs")
    elif has_alpha:
        urp.update(alpha_clipping=True, alpha_threshold=0.5, render_face="Front (sign back is a separate plain mesh)")
    return {"import": imp, "urp_material": urp}


def render_face(sign, face, out_root):
    st = sign["style"]
    f = dict(face)
    TE.set_title(st in TITLE_STYLES)
    for lang in ("en", "ar"):
        if f[lang]:
            miss = TE.missing(f[lang], lang)
            if miss:
                raise SystemExit(f"{f['tex_id']}: font {FONTS[TE.role(lang)]['family']} lacks {miss} - no tofu allowed")
    size_note = None
    cmax_m = None
    if f["size_rule"] and f["size_rule"]["type"] == "letters":
        f["size_m"], cmax_m, size_note = letters_size(f)
    if ENGLISH_ONLY:
        # Until the fluent reviewer approves the Arabic (proof_sheet_ar.pdf), production textures carry English only.
        # Sizes are decided above from the bilingual text, so every texture keeps its dimensions and placement.
        f["ar"] = ""
    W, H, target, ppm = tex_dims(f["size_m"])
    ppm_xy = (W / f["size_m"][0], H / f["size_m"][1])
    ss = 4 if max(W, H) <= 1300 else (3 if max(W, H) <= 2100 else 2)
    bg = "panel_white"
    ctx = Ctx(sign, f, W, H, ppm_xy, ss, bg, st in DECAL_STYLES)
    ctx.cmax_ss = (cmax_m * ppm_xy[1] * ss) if cmax_m else None
    TE.ppm_ss = ppm_xy[1] * ss                         # enables size-based Latin letter spacing for this face
    ctx.arrangement = None
    ctx.out_dir = out_root / sign["site"] / sign["id"]
    PAINTERS[st](ctx)
    files, has_alpha = finish(ctx)
    lines, leg = legibility(ctx)
    TE.ppm_ss = None
    meta = {
        "tex_id": f["tex_id"], "sign_id": sign["id"], "variant": f["variant"], "site": sign["site"],
        "style": st, "surface": SURFACE_NOTE["id_tag_laminate" if sign.get("finish") == "laminate_red" else st], "shape": f["shape"], "layout": f["layout"],
        "arrangement": ctx.arrangement,
        "size_m": f["size_m"], "size_basis": f["size_basis"], "size_note": size_note, "size_spec": sign["spec"]["size"],
        "px": [W, H], "px_per_m": [round(ppm_xy[0], 2), round(ppm_xy[1], 2)], "px_per_m_target": target,
        "density_ok": min(ppm_xy) >= target - 0.5,
        "density_note": None if min(ppm_xy) >= target - 0.5 else
        f"long side {max(f['size_m'])} m x {target} px/m exceeds the {MAX_PX} px cap; baked at {min(ppm_xy):.0f} px/m",
        "uv": uv_info(sign, f, f["shape"]),
        "strings": {"en": f["en"], "ar": f["ar"], "phrases": f["phrases"], "derived": f["derived"],
                    "sign_en": sign["en"], "sign_ar": sign["ar"]},
        "rendered_lines": lines,
        "review_status": sign["review_status"], "status_note": sign["status_note"],
        "legibility": leg,
        "font": {"latin": font_rec("latin"),
                 "arabic": font_rec(TE.ar_role) if f["ar"] else None,
                 "layout_engine": "libraqm " + str(features.version("raqm")) + " via Pillow " + Image.__version__,
                 "arabic_to_latin": f"Arabic alef height = {AR_TO_CAP} x Latin cap height"},
        "pictograms": sign["pictograms"],
        "placement": sign["spec"]["placement"], "attach_to": sign["attach_to"], "count": sign["count"],
        "frozen_texts": sign["frozen_texts"], "quiz_link": sign["quiz_link"],
        "integration_gate": sign["integration_gate"],
        "illuminated": sign["illuminated"],
        "finish": sign.get("finish"), "source": sign.get("source", "spec"),
        "notes": sign["notes"] + f["notes"],
        "files": files,
        "unity": unity_info(sign, f, files, W, H, has_alpha),
    }
    jp = ctx.out_dir / f"{f['tex_id']}.json"
    jp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return meta


# ================================================================================================ sheets
def contact_sheet(metas, out):
    cw, chh, lab = 300, 210, 44
    cols = 10
    rows = int(math.ceil(len(metas) / cols))
    sheet = Image.new("RGB", (cols * cw, rows * (chh + lab) + 60), (72, 74, 78))
    d = ImageDraw.Draw(sheet)
    fcap = TE.font("caption", 15)
    d.text((12, 18), "TatweerXR UAE remaster - sign faces (BaseColor; alpha shown over grey; NOT REVIEWED - Arabic needs a fluent reviewer)",
           font=TE.font("caption", 20), fill=(235, 235, 235))
    for i, m in enumerate(metas):
        r, c = divmod(i, cols)
        x0, y0 = c * cw, 60 + r * (chh + lab)
        im = Image.open(out / m["site"] / m["sign_id"] / m["files"]["BaseColor"]["file"])
        im.thumbnail((cw - 16, chh - 12), Image.LANCZOS)
        bgc = (150, 150, 146) if m["style"] == "floor_stencil" else (205, 196, 178)
        tile = Image.new("RGB", im.size, bgc)
        if im.mode == "RGBA":
            tile.paste(im, (0, 0), im)
        else:
            tile.paste(im)
        sheet.paste(tile, (x0 + (cw - im.size[0]) // 2, y0 + (chh - im.size[1]) // 2))
        leg = m["legibility"]
        flag = "" if (leg is None or leg["meets_ptz_8cm_at_10m"]) else "  [<8cm]"
        d.text((x0 + 8, y0 + chh + 2), m["tex_id"] + flag, font=fcap, fill=(255, 228, 150) if flag else (240, 240, 240))
        d.text((x0 + 8, y0 + chh + 21), f"{m['size_m'][0]}x{m['size_m'][1]} m  {m['px'][0]}x{m['px'][1]}",
               font=TE.font("caption", 13), fill=(200, 200, 200))
    p = out / "contact_sheet.jpg"
    sheet.save(p, quality=88, optimize=False)
    return p


def proof_sheet(doc, metas, out):
    """Reviewer proof (§1.8): every glossary phrase + every derived Arabic string, shaped exactly as on the signs
    (same TextEngine, same fonts, alef = 1.2 x cap), in each Arabic font the phrase is rendered with. Empty OK / Fix."""
    roles_of = {}                                        # phrase id / derived text -> set of Arabic roles used
    gl_ar = {g["ar"]: g["id"] for g in doc["glossary"]}
    for m in metas:
        ar = m["strings"]["ar"]
        if not ar:
            continue
        role = m["font"]["arabic"]["role"]
        if ar in gl_ar:                                  # whole phrase (incl. split variants like PHARMACY)
            roles_of.setdefault(("g", gl_ar[ar]), set()).add(role)
        elif m["strings"]["derived"]:                    # text not in the glossary (range expansion, disc digits)
            roles_of.setdefault(("d", ar), set()).add(role)
        else:
            for g in m["strings"]["phrases"]:
                roles_of.setdefault(("g", g), set()).add(role)
    rows = [(g["id"], g["en"], g["ar"], ", ".join(g["used_by"]), roles_of.get(("g", g["id"]), set()))
            for g in doc["glossary"]]
    seen = set()
    for m in metas:
        ar = m["strings"]["ar"]
        if ar and m["strings"]["derived"] and ar not in seen and ar not in gl_ar:
            rows.append(("derived", m["strings"]["en"], ar, m["tex_id"], roles_of[("d", ar)]))
            seen.add(ar)
    for pt in doc["reviewer_points"]:                  # spec §2 alternative wordings, in the final fonts
        for alt in pt["alternatives"]:
            rows.append(("alt", f"alternative ({pt['topic']})", alt, "§2 reviewer point", {"arabic", "arabic_title"}))
    Wp, Hp_page, row_h, cap = 3508, 2480, 100, 30          # A4 landscape at 300 dpi; Arabic at Latin-cap 30 px
    X = {"id": 50, "en": 230, "sans": 1130, "kufi": 2290, "used": 3030, "ok": 3260, "fix": 3370, "end": 3470}
    head_h = 600
    fh, fs, fb = TE.font("caption", 28), TE.font("caption", 24), TE.font("latin", 28)
    fen_ref = TE.font("caption", 28)
    a_s, a_k = FONTS["arabic"], FONTS["arabic_title"]
    notes = [
        "Proof sheet for the fluent Arabic reviewer (signage.md §1.8). Mark each line OK or Fix and write the correction in the Fix box.",
        f"Arabic shaped by libraqm {features.version('raqm')} via Pillow {Image.__version__} (direction rtl, language ar), exactly as on the sign textures,",
        f"alef height = {AR_TO_CAP} x Latin cap. Signs: {a_s['family']} {a_s['version']}; titles (monuments, fascias): {a_k['family']} {a_k['version']}. "
        "A phrase is shown in each font it is rendered with ('-' = not used in that font).",
        "Spec points to confirm (§2): definite G36 vs indefinite form inside G51 (emergency exit); G69 vs the existing tile's "
        "wording (row 'alt', Mobility point); G20 vs the common Gulf form (row 'alt', High voltage); G08 / G34 wording on floor and exit signs;",
        "Arabic-Indic digits in every Arabic line (G01, G15, G25, G27, G29, G47, G71, G73 and the derived rows); bidi placement "
        "of the Latin IDs in G06 (A2), G40 (G-02), G69 (M4).",
        "Bidi note G63 / G64: arrows are neutral characters, so in the right-to-left line the English order 'left, right' is "
        "displayed 'right, left' (arrows face inward). Decide: keep, swap the arrow order in the Arabic source, or draw arrows as graphics.",
        f"Strings: RemasterPipeline/signs/strings.json, from {doc['source']['file']} (sha256 {doc['source']['sha256'][:16]}). "
        "Status of every line: needs fluent reviewer.",
    ]
    first_n = (Hp_page - head_h - 80) // row_h
    rest_n = (Hp_page - 230 - 80) // row_h
    chunks, i0 = [], 0
    while i0 < len(rows):
        n = first_n if i0 == 0 else rest_n
        chunks.append((i0, rows[i0:i0 + n]))
        i0 += n
    scaled, pages = [], []
    for p0, chunk in chunks:
        im = Image.new("RGB", (Wp, Hp_page), (255, 255, 255))
        d = ImageDraw.Draw(im)
        y = 40
        d.text((X["id"], y), f"Sign strings - Arabic proof sheet   (page {len(pages) + 1} of {len(chunks)})",
               font=TE.font("latin", 40), fill=(20, 20, 20))
        y += 70
        if p0 == 0:
            for n in notes:
                d.text((X["id"], y), n, font=fs, fill=(50, 50, 50))
                y += 40
            y += 26
        top = y
        for key, t in (("id", "#"), ("en", "English (reference)"), ("sans", f"Arabic - {a_s['family']}"),
                       ("kufi", f"Arabic - {a_k['family']}"), ("used", "Used by"), ("ok", "OK"), ("fix", "Fix")):
            d.text((X[key], y), t, font=fb, fill=(20, 20, 20))
        y += 52
        d.line([(X["id"], y), (X["end"], y)], fill=(0, 0, 0), width=3)
        for gid, en, ar, used, roles in chunk:
            mid = y + row_h / 2
            d.text((X["id"], mid), gid, font=fh, fill=(20, 20, 20), anchor="lm")
            d.text((X["en"], mid), en, font=fen_ref if fen_ref.getlength(en) < X["sans"] - X["en"] - 40
                   else TE.font("caption", 21), fill=(40, 40, 40), anchor="lm")
            for key, role, right in (("sans", "arabic", X["kufi"] - 50), ("kufi", "arabic_title", X["used"] - 40)):
                if role not in roles:
                    d.text((right, mid), "-", font=fh, fill=(150, 150, 150), anchor="rm")
                    continue
                TE.set_title(role == "arabic_title")
                k, avail = 1.0, right - X[key] - 10
                while TE.measure(ar, "ar", cap * k)["w"] > avail:
                    k *= 0.96
                if k < 1.0:
                    scaled.append({"row": gid, "font": FONTS[role]["family"], "scale": round(k, 3)})
                m = TE.measure(ar, "ar", cap * k)
                base = mid + (m["top"] - m["bottom"]) / 2
                d.text((right, base), ar, font=TE.font(role, m["size"]), fill=(0, 0, 0), anchor="rs", **TE.kw("ar"))
            TE.set_title(False)
            d.text((X["used"], mid), used, font=fs if fs.getlength(used) < X["ok"] - X["used"] - 20 else TE.font("caption", 18),
                   fill=(60, 60, 60), anchor="lm")
            for bx in (X["ok"] + 10, X["fix"] + 10):
                d.rectangle([bx, mid - 28, bx + 56, mid + 28], outline=(0, 0, 0), width=3)
            y += row_h
            d.line([(X["id"], y), (X["end"], y)], fill=(170, 170, 170), width=1)
        for key in ("en", "sans", "kufi", "used", "ok", "fix"):
            d.line([(X[key] - 14, top - 6), (X[key] - 14, y)], fill=(205, 205, 205), width=1)
        pages.append(im)
    tall = Image.new("RGB", (Wp, Hp_page * len(pages)), (255, 255, 255))
    for i, pg in enumerate(pages):
        tall.paste(pg, (0, i * Hp_page))
    png = out / "proof_sheet_ar.png"
    tall.save(png, optimize=False, compress_level=6)
    pdf = out / "proof_sheet_ar.pdf"
    import time
    fixed = time.strptime("2026-11-28", "%Y-%m-%d")      # fixed dates keep the PDF byte-identical
    pages[0].save(pdf, "PDF", resolution=300.0, save_all=True, append_images=pages[1:], title="Sign strings - Arabic proof",
                  author="TatweerXR remaster pipeline", producer="render_signs.py", creator="render_signs.py",
                  creationDate=fixed, modDate=fixed)
    return png, pdf, len(rows), scaled


# ================================================================================================ main
def main():
    global TE
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--only", default="")
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--english-only", action="store_true", help="omit Arabic lines (sizes unchanged); implies --no-sheets")
    a = ap.parse_args()
    global ENGLISH_ONLY
    ENGLISH_ONLY = a.english_only
    a.no_sheets = a.no_sheets or a.english_only
    out = Path(a.out).resolve()
    TE = TextEngine()
    raw = STRINGS.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if doc["parse_problems"]:
        raise SystemExit(f"strings.json has parse problems: {doc['parse_problems']}")
    only = {s for s in a.only.split(",") if s}
    metas, skipped = [], []
    for sign in doc["signs"]:
        for face in sign["faces"]:
            if only and face["tex_id"] not in only and sign["id"] not in only:
                continue
            m = render_face(sign, face, out)
            metas.append(m)
            leg = m["legibility"]
            print(f"{m['tex_id']:18s} {m['style']:15s} {m['size_m'][0]:>5}x{m['size_m'][1]:<6} {m['px'][0]:>4}x{m['px'][1]:<4} "
                  f"cap {leg['latin_cap_height_m'] if leg else '-':>6} {'' if (leg is None or leg['meets_ptz_8cm_at_10m']) else '<8cm'} "
                  f"{m['arrangement'] or ''}")
    if only or a.no_sheets:
        return
    for e in doc["section4_existing_graphics"]:
        skipped.append({"what": "§4 existing graphic: " + e["texture"], "current_text": e["current_text"],
                        "decision": e["decision"], "reason": e["reason"]})
    skipped.append({"what": "S-A07 plate part ('0.8 × 0.3 stencil + plate')", "reason":
                    "read as the existing functional TankTag (T-101), frozen by §1.2 and adnoc-zones §5; only the stencil is rendered"})
    cs = contact_sheet(metas, out)
    png, pdf, nrows, proof_scaled = proof_sheet(doc, metas, out)
    leg_fail = [{"tex_id": m["tex_id"], "latin_cap_height_m": m["legibility"]["latin_cap_height_m"],
                 "max_read_distance_ptz_m": m["legibility"]["max_read_distance_ptz_m"], "size_m": m["size_m"]}
                for m in metas if m["legibility"] and not m["legibility"]["meets_ptz_8cm_at_10m"]]
    manifest = {
        "generator": GENERATOR,
        "strings_source": {"file": str(STRINGS.relative_to(ROOT)), "sha256": sha256_bytes(raw),
                           "spec": doc["source"]},
        "target": "Unity 6000.3 URP 17.3 Lit, Linear colour space",
        "conventions": {
            "BaseColor": "sRGB 8-bit; RGB for opaque panels, RGBA where A = decal coverage (stencils, letters, livery) or shape cut-out (octagon, disc, triangle)",
            "MetallicSmoothness": "linear RGBA: R metallic, G occlusion (restrained), B metallic copy, A smoothness; URP Lit Smoothness Source = Metallic Alpha (same packing as out/materials)",
            "Normal": "linear tangent space, OpenGL / Y+ (Unity), import as Normal map, no green flip; panels only",
            "UV": "each texture covers its whole face 0..1: u left->right as read, v bottom->top (text upright); no atlas",
            "size": "size_m = physical face size; px_per_m per axis; textures are NPOT multiples of 4: set Non-Power-of-2 = None",
            "Arabic": f"shaped + bidi by libraqm (Pillow RAQM, rtl, ar); alef height = {AR_TO_CAP} x Latin cap; "
                      f"{FONTS['arabic']['family']} on signs, {FONTS['arabic_title']['family']} on {sorted(TITLE_STYLES)}",
            "review": "every Arabic string: needs fluent reviewer; do not ship before review (signage.md)",
        },
        "fonts": {k: font_rec(k) | {"sha256": sha256_bytes(Path(v["file"]).read_bytes())} for k, v in FONTS.items()},
        "arabic_font_set": ARABIC_SET, "title_styles_use_arabic_title": sorted(TITLE_STYLES),
        "counts": {"textures": len(metas), "signs": len({m["sign_id"] for m in metas}),
                   "spec_signs": sum(1 for s in doc["signs"] if s.get("source", "spec") == "spec"),
                   "extension_signs": [s["id"] for s in doc["signs"] if s.get("source", "spec") != "spec"],
                   "skipped_items": len(skipped),
                   "legibility_below_8cm_at_10m": len(leg_fail),
                   "density_below_target": sum(1 for m in metas if not m["density_ok"]),
                   "proof_rows": nrows},
        "textures": [{"tex_id": m["tex_id"], "sign_id": m["sign_id"], "site": m["site"], "style": m["style"],
                      "dir": f"{m['site']}/{m['sign_id']}", "json": f"{m['site']}/{m['sign_id']}/{m['tex_id']}.json",
                      "size_m": m["size_m"], "px": m["px"], "px_per_m": m["px_per_m"], "shape": m["shape"],
                      "alpha": m["files"]["BaseColor"]["channels"].startswith("RGBA"),
                      "attach_to": m["attach_to"], "placement": m["placement"], "count": m["count"],
                      "review_status": m["review_status"], "integration_gate": m["integration_gate"],
                      "source": m["source"],
                      "latin_cap_height_m": m["legibility"]["latin_cap_height_m"] if m["legibility"] else None,
                      "files": {k: v["sha256"] for k, v in m["files"].items()}} for m in metas],
        "skipped": skipped,
        "legibility_failures_ptz_8cm_at_10m": leg_fail,
        "density_below_target": [{"tex_id": m["tex_id"], "px_per_m": m["px_per_m"], "note": m["density_note"]}
                                 for m in metas if not m["density_ok"]],
        "sheets": {"contact_sheet": cs.name, "proof_sheet_png": png.name, "proof_sheet_pdf": pdf.name,
                   "proof_rows_scaled_to_fit": proof_scaled},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n{len(metas)} textures, {len(leg_fail)} below 8 cm cap at 10 m, {len(skipped)} skipped items -> {out}")


if __name__ == "__main__":
    main()
