#!/usr/bin/env python3
"""Self-checks for the sign-texture pipeline.

Usage:  python3 -I RemasterPipeline/signs/check_signs.py [--scratch DIR] [--skip-determinism]

Checks (hard = exit 1 on failure):
  strings_source      strings.json is current with signage.md; every glossary / sign row appears verbatim in the spec
  coverage            every spec sign has >= 1 rendered texture, or an explicit skip with a reason; every face rendered
  outputs_match       files exist, sha256 = manifest = per-face json; PNG size = px; px/m = px / size_m
  strings_in_outputs  rendered lines re-join (with their recorded separators) to the face strings = strings.json
  frozen_texts        §1.2 frozen texts reproduced exactly (P-203, T-101, the 12 of P-12) and never altered
  digits              Arabic lines: Arabic-Indic digits (Western only inside Latin IDs); English lines: Western only
  glyph_coverage      every character of every rendered string exists in the font used (no tofu)
  shaping             RAQM differs from BASIC for every Arabic phrase; joined-form oracle for 3 words in every
                      Arabic font; bidi placement of Latin IDs (A2, G-02, M4) and the G64 arrow order (reported)
  real_names          none of the §4 real agency / place names in any string or rendered line
  material_maps       MetallicSmoothness R = B, smoothness in the style's range; Normal maps unit length, mostly flat
  determinism         full re-render into a scratch dir is byte-identical to out/signs
Writes RemasterPipeline/out/signs/check_report.json
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))            # python3 -I drops the script dir
import build_strings as BS               # noqa: E402
import render_signs as RS                # noqa: E402

ROOT = HERE.parent.parent
OUT = HERE.parent / "out" / "signs"
RES = {}


def check(name, ok, detail=None, hard=True):
    RES[name] = {"ok": bool(ok), "hard": hard, "detail": detail}
    print(f"[{'PASS' if ok else ('FAIL' if hard else 'WARN')}] {name}" + (f": {detail}" if detail and not ok else ""))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------ helpers
def rejoin(lines, lang):
    ls = [l for l in lines if l["lang"] == lang]
    return "".join(l["text"] + (l["sep_after"] or "") for l in ls) if ls else None


def render(font_bytes, size, text, engine, **kw):
    """Render on a fixed-height canvas with a fixed baseline (so renders align vertically); crop columns only."""
    from io import BytesIO
    f = ImageFont.truetype(BytesIO(font_bytes), size, layout_engine=engine)
    bb = f.getbbox(text, anchor="ls", **kw)
    im = Image.new("L", (bb[2] - bb[0] + 2 * size, int(2.2 * size)), 0)
    ImageDraw.Draw(im).text((size - bb[0], int(1.5 * size)), text, font=f, fill=255, anchor="ls", **kw)
    a = np.asarray(im, dtype=np.float32) / 255.0
    cols = np.nonzero(a.max(0) > 0.05)[0]
    return a[:, cols.min():cols.max() + 1]


def sim(a, b):
    """Best normalised correlation over small shifts (inks padded to a common size)."""
    H, W = max(a.shape[0], b.shape[0]) + 4, max(a.shape[1], b.shape[1]) + 4
    A = np.zeros((H, W), np.float32)
    A[2:2 + a.shape[0], 2:2 + a.shape[1]] = a
    best = -1.0
    for dy in range(-2, 3):
        for dx in range(-3, 4):
            B = np.zeros((H, W), np.float32)
            y0, x0 = 2 + dy, 2 + dx
            B[max(0, y0):y0 + b.shape[0], max(0, x0):x0 + b.shape[1]] = b[max(0, -y0):, max(0, -x0):][:H - max(0, y0), :W - max(0, x0)]
            av, bv = A - A.mean(), B - B.mean()
            c = float((av * bv).sum() / (np.sqrt((av * av).sum() * (bv * bv).sum()) + 1e-9))
            best = max(best, c)
    return best


# ------------------------------------------------------------------------------------------ checks
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", default=None)
    ap.add_argument("--skip-determinism", action="store_true")
    a = ap.parse_args()

    spec_text = BS.SPEC.read_text(encoding="utf-8")
    doc = json.loads((HERE / "strings.json").read_text(encoding="utf-8"))
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    # 1. strings source -----------------------------------------------------------------------------------
    fresh = BS.dump(BS.build()) == (HERE / "strings.json").read_text(encoding="utf-8")
    spec_lines = set(l.strip() for l in spec_text.split("\n"))
    missing_rows = []
    for g in doc["glossary"]:
        row = f"| {g['id']} | {g['en']} | {g['ar']} | {', '.join(g['used_by'])} | {g['status']} |"
        if row not in spec_lines:
            missing_rows.append(g["id"])
    spec_signs = [s for s in doc["signs"] if s.get("source", "spec") == "spec"]
    ext_signs = [s for s in doc["signs"] if s.get("source", "spec") != "spec"]
    for s in spec_signs:
        sp = s["spec"]
        row = f"| {s['id']} | {sp['placement']} | {sp['english']} | {sp['arabic']} | {sp['size']} | {sp['status']} |"
        if row not in spec_lines:
            missing_rows.append(s["id"])
    check("strings_source", fresh and not missing_rows and not doc["parse_problems"]
          and len(doc["glossary"]) == 77 and len(spec_signs) == 76
          and all(e["review_status"] == "ID only" and e["ar"] is None and all(f["ar"] is None for f in e["faces"])
                  and e["source"].startswith("extension") for e in ext_signs),
          {"strings_json_current": fresh, "rows_not_verbatim_in_spec": missing_rows,
           "parse_problems": doc["parse_problems"], "glossary": len(doc["glossary"]), "spec_signs": len(spec_signs),
           "extension_signs (ID only, not in the spec)": [e["id"] for e in ext_signs]})

    # 2. coverage -----------------------------------------------------------------------------------------
    tex = {t["tex_id"]: t for t in manifest["textures"]}
    faces = {f["tex_id"]: (s, f) for s in doc["signs"] for f in s["faces"]}
    unrendered_faces = sorted(set(faces) - set(tex))
    extra = sorted(set(tex) - set(faces))
    signs_rendered = {t["sign_id"] for t in manifest["textures"]}
    skipped_sign_ids = {re.match(r"(S-[ACP]\d\d)", k["what"]).group(1) for k in manifest["skipped"]
                        if re.match(r"S-[ACP]\d\d", k["what"]) and k.get("reason")}
    no_cover = sorted({s["id"] for s in doc["signs"]} - signs_rendered - skipped_sign_ids)
    s4 = [k for k in manifest["skipped"] if k["what"].startswith("§4")]
    check("coverage", not unrendered_faces and not extra and not no_cover
          and len(s4) == len(doc["section4_existing_graphics"]) and all(k["reason"] for k in manifest["skipped"]),
          {"spec_signs": len(doc["signs"]), "signs_rendered": len(signs_rendered), "faces": len(faces),
           "textures": len(tex), "unrendered_faces": unrendered_faces, "unexpected": extra,
           "signs_neither_rendered_nor_skipped": no_cover, "skipped": len(manifest["skipped"])})

    # 3/4. outputs match + strings in outputs ---------------------------------------------------------------
    bad_files, bad_px, bad_str, metas = [], [], [], {}
    for tid, t in tex.items():
        m = json.loads((OUT / t["json"]).read_text(encoding="utf-8"))
        metas[tid] = m
        for k, f in m["files"].items():
            p = OUT / t["dir"] / f["file"]
            if not p.exists() or sha(p) != f["sha256"] or t["files"].get(k) != f["sha256"]:
                bad_files.append(f"{tid}:{k}")
                continue
            im = Image.open(p)
            if list(im.size) != m["px"]:
                bad_px.append(f"{tid}:{k} size {im.size} != {m['px']}")
        for i in (0, 1):
            ppm = m["px"][i] / m["size_m"][i]
            if abs(ppm - m["px_per_m"][i]) > 0.5:
                bad_px.append(f"{tid}: px/m {m['px_per_m'][i]} != {ppm:.2f}")
        if not m["density_ok"] and not (max(m["px"]) >= RS.MAX_PX - 4 and m["density_note"]):
            bad_px.append(f"{tid}: density {m['px_per_m']} below {m['px_per_m_target']} without the 4096 cap")
        if max(m["px"]) > RS.MAX_PX:
            bad_px.append(f"{tid}: {m['px']} exceeds {RS.MAX_PX}")
        s, f = faces[tid]
        if f["size_m"] is not None and [round(v, 4) for v in f["size_m"]] != [round(v, 4) for v in m["size_m"]]:
            bad_px.append(f"{tid}: size {m['size_m']} != strings.json {f['size_m']}")
        st = m["strings"]
        if st["en"] != f["en"] or st["ar"] != f["ar"] or st["sign_en"] != s["en"] or st["sign_ar"] != s["ar"]:
            bad_str.append(f"{tid}: strings differ from strings.json")
        for lang in ("en", "ar"):
            if rejoin(m["rendered_lines"], lang) != f[lang]:
                bad_str.append(f"{tid}:{lang} rendered {rejoin(m['rendered_lines'], lang)!r} != {f[lang]!r}")
        # derivations
        if f["derived"]:
            d = f["derived"]
            if d.startswith("range"):
                n = re.search(r"expanded to (\d)", d).group(1)
                ok = f["en"] == s["en"].replace("1 … 4", n) and f["ar"] == s["ar"].replace("١ … ٤", BS.ar_digits(n))
            elif d.startswith("phrase"):
                sep = " / " if s["id"] == "S-P04" else " · "
                ok = f["en"] in s["en"].split(sep) and (f["ar"] is None or f["ar"] in s["ar"].split(sep))
            elif d.startswith("number of"):
                ok = f["en"] in s["en"] and f["ar"] in s["ar"]
            elif d.startswith("extension"):
                ok = s.get("source", "spec").startswith("extension") and f["ar"] is None and bool(f["en"])
            elif d.startswith("the spec's example"):
                ok = f'"{f["en"]}"' in s["spec"]["english"]
            else:
                ok = f["en"] is None and f["ar"] is None
            if not ok:
                bad_str.append(f"{tid}: derivation '{d}' not reproducible")
        elif f["en"] != s["en"] or f["ar"] != s["ar"]:
            bad_str.append(f"{tid}: face strings differ from the sign strings without a derivation")
        if m["review_status"] not in ("needs fluent reviewer", "ID only", "symbol only"):
            bad_str.append(f"{tid}: review status {m['review_status']!r}")
        if f["ar"] and m["review_status"] != "needs fluent reviewer":
            bad_str.append(f"{tid}: Arabic present but status {m['review_status']!r}")
    check("outputs_match", not bad_files and not bad_px, {"bad_files": bad_files, "bad_px_or_size": bad_px})
    check("strings_in_outputs", not bad_str, {"problems": bad_str})

    # 5. frozen texts -------------------------------------------------------------------------------------
    frozen = doc["frozen_texts"]
    probs = []
    if frozen != ["4.2 bar", "P-203", "T-101", "R-01", "H-3", "AMBER", "P-12", "BLUE", "B-02"]:
        probs.append(f"frozen list parsed as {frozen}")
    if metas["S-A05"]["strings"]["en"] != "P-203" or rejoin(metas["S-A05"]["rendered_lines"], "en") != "P-203":
        probs.append("S-A05 is not exactly P-203")
    if metas["S-A07"]["strings"]["en"] != "T-101" or rejoin(metas["S-A07"]["rendered_lines"], "en") != "T-101":
        probs.append("S-A07 is not exactly T-101")
    if not (re.search(r"\b12\b", metas["S-P14"]["strings"]["en"]) and "١٢" in metas["S-P14"]["strings"]["ar"]):
        probs.append("S-P14 lost the 12 of P-12")
    all_lines = [l["text"] for m in metas.values() for l in m["rendered_lines"]]
    for fz in frozen:
        core = re.sub(r"[^A-Z0-9.]", "", fz.upper())
        for t in all_lines:
            for tok in re.findall(r"[A-Za-z0-9.\-–]+", t):
                if re.sub(r"[^A-Z0-9.]", "", tok.upper()) == core and tok != fz.split()[0] and len(core) >= 3:
                    probs.append(f"altered frozen text {tok!r} (expected {fz!r})")
    check("frozen_texts", not probs, {"problems": probs, "frozen": frozen,
                                      "rendered_on": {"P-203": "S-A05", "T-101": "S-A07", "12 (P-12)": "S-P14"}})

    # 6. digits -------------------------------------------------------------------------------------------
    dprobs = []
    for tid, m in metas.items():
        for l in m["rendered_lines"]:
            if l["lang"] == "ar":
                rest = re.sub(r"[A-Z]{1,3}-?[0-9]+", "", l["text"])
                if re.search(r"[0-9]", rest):
                    dprobs.append(f"{tid}: Western digit in Arabic line {l['text']!r}")
            elif re.search(r"[٠-٩]", l["text"]):
                dprobs.append(f"{tid}: Arabic-Indic digit in English line {l['text']!r}")
    check("digits", not dprobs, {"problems": dprobs})

    # 7. glyph coverage -----------------------------------------------------------------------------------
    RS.TE = te = RS.TextEngine()
    gprobs = []
    for tid, m in metas.items():
        te.set_title(m["style"] in RS.TITLE_STYLES)
        for l in m["rendered_lines"]:
            miss = te.missing(l["text"], l["lang"])
            if miss:
                gprobs.append(f"{tid}: {miss}")
        if m["strings"]["ar"] and m["font"]["arabic"]["family"] != RS.FONTS[te.ar_role]["family"]:
            gprobs.append(f"{tid}: json font {m['font']['arabic']['family']} != config")
    te.set_title(False)
    check("glyph_coverage", not gprobs, {"problems": gprobs, "arabic_set": RS.ARABIC_SET,
                                         "augmented": te.augmented})

    # 8. shaping ------------------------------------------------------------------------------------------
    sprobs, sdet = [], {}
    for role in ("arabic", "arabic_title"):
        fb = te._bytes[role]
        same = []
        for g in doc["glossary"]:
            r = render(fb, 64, g["ar"], RS.RAQM, direction="rtl", language="ar")
            b = render(fb, 64, g["ar"], RS.BASIC)
            if r.shape == b.shape and np.abs(r - b).max() < 0.02:
                same.append(g["id"])
        if same:
            sprobs.append(f"{role}: RAQM == BASIC (unshaped) for {same}")
        # joined-form oracle: shaped word vs presentation forms in visual order, vs isolated / logical
        oracle = {}
        for word, joined_visual, isolated_visual in (("قف", "ﻒﻗ", "ﻑﻕ"),
                                                     ("مخرج", "ﺝﺮﺨﻣ", "ﺝﺭﺥﻡ"),
                                                     ("للآليات", None, None)):
            r = render(fb, 96, word, RS.RAQM, direction="rtl", language="ar")
            if joined_visual:
                sj = sim(r, render(fb, 96, joined_visual, RS.BASIC))
                si = sim(r, render(fb, 96, isolated_visual, RS.BASIC))
                sl = sim(r, render(fb, 96, word, RS.BASIC))
                oracle[word] = {"joined_forms": round(sj, 3), "isolated_forms": round(si, 3), "unshaped_logical": round(sl, 3)}
                if not (sj > 0.9 and sj > si + 0.1 and sj > sl + 0.1):
                    sprobs.append(f"{role}: '{word}' does not match its joined forms ({oracle[word]})")
            else:
                wr = r.shape[1]
                wb = render(fb, 96, word, RS.BASIC).shape[1]
                oracle[word] = {"raqm_width": wr, "basic_width": wb}
                if wr >= wb:
                    sprobs.append(f"{role}: '{word}' not narrower when shaped (lam-alef ligature missing?)")
        sdet[role] = {"raqm_eq_basic": same, "oracle": oracle}
    # bidi: Latin ID stays at the visual left end of the RTL line, as a left-to-right run
    bidi = {}
    for role, line, arabic_part, latin in (("arabic", "نقطة التجمع A2", "نقطة التجمع", "A2"),
                                           ("arabic", "مولد احتياطي G-02", "مولد احتياطي", "G-02"),
                                           ("arabic_title", "نقطة التنقل M4", "نقطة التنقل", "M4")):
        fb = te._bytes[role]
        full = render(fb, 96, line, RS.RAQM, direction="rtl", language="ar")
        arr = render(fb, 96, arabic_part, RS.RAQM, direction="rtl", language="ar")
        lat = render(fb, 96, latin, RS.RAQM, direction="ltr")
        lat_rev = render(fb, 96, latin[::-1], RS.RAQM, direction="ltr")
        right = full[:, full.shape[1] - arr.shape[1]:]
        left = full[:, :lat.shape[1]]
        s_ar, s_lat, s_rev = sim(right, arr), sim(left, lat), sim(left, lat_rev)
        bidi[line] = {"arabic_at_right": round(s_ar, 3), "latin_at_left_ltr": round(s_lat, 3),
                      "latin_reversed": round(s_rev, 3)}
        if not (s_ar > 0.9 and s_lat > 0.9 and s_lat > s_rev + 0.05):
            sprobs.append(f"bidi {line!r}: {bidi[line]}")
    # G64 arrows: which visual order does the RTL line produce? (reported, not a failure: the reviewer decides)
    fb = te._bytes["arabic"]
    full = render(fb, 96, "شارع الواحة ← →", RS.RAQM, direction="rtl", language="ar")
    in_ = render(fb, 96, "→ ←", RS.RAQM, direction="ltr")
    out_ = render(fb, 96, "← →", RS.RAQM, direction="ltr")
    lp = full[:, :max(in_.shape[1], out_.shape[1])]
    s_in, s_out = sim(lp[:, :in_.shape[1]], in_), sim(lp[:, :out_.shape[1]], out_)
    bidi["G64 arrows"] = {"visual_matches_'→ ←'": round(s_in, 3), "visual_matches_'← →'": round(s_out, 3),
                          "result": "displayed '→ ←' (arrows face inward)" if s_in > s_out else "displayed '← →'"}
    sdet["bidi"] = bidi
    check("shaping", not sprobs, {"problems": sprobs, **sdet})
    RES["shaping"]["evidence"] = sdet

    # 9. real names ---------------------------------------------------------------------------------------
    texts = [g["en"] for g in doc["glossary"]] + [g["ar"] for g in doc["glossary"]]
    for s in doc["signs"]:
        texts += [s["en"] or "", s["ar"] or ""] + [x for f in s["faces"] for x in (f["en"] or "", f["ar"] or "")]
    texts += all_lines
    hits = sorted({(n, t) for n in doc["real_names_blocklist"] for t in texts if n.lower() in t.lower()})
    s4_texts = [e["current_text"] for e in doc["section4_existing_graphics"]]
    s4_hits = [t for t in s4_texts if any(t.strip('"') in x for x in all_lines)]
    check("real_names", not hits and not s4_hits, {"hits": hits, "section4_text_rendered": s4_hits,
                                                    "blocklist": doc["real_names_blocklist"]})

    # 10. material maps -----------------------------------------------------------------------------------
    mprobs = []
    for tid, m in metas.items():
        d = OUT / m["site"] / m["sign_id"]
        ms = np.asarray(Image.open(d / m["files"]["MetallicSmoothness"]["file"]), dtype=np.float32) / 255.0
        if np.abs(ms[..., 0] - ms[..., 2]).max() > 0.01:
            mprobs.append(f"{tid}: R != B")
        met0, sm0 = RS.SMOOTH[m["style"]]
        if m.get("finish") == "laminate_red":
            sm0 = 0.52
        med = float(np.median(ms[..., 3]))
        if abs(med - sm0) > 0.08:
            mprobs.append(f"{tid}: median smoothness {med:.2f} vs {sm0}")
        if "Normal" in m["files"]:
            n = np.asarray(Image.open(d / m["files"]["Normal"]["file"]), dtype=np.float32) / 127.5 - 1.0
            ln = np.sqrt((n ** 2).sum(-1))
            if abs(float(np.median(ln)) - 1) > 0.03 or float(np.median(n[..., 2])) < 0.98:
                mprobs.append(f"{tid}: normal map not unit / not mostly flat")
        bc = Image.open(d / m["files"]["BaseColor"]["file"])
        want_alpha = m["style"] in RS.DECAL_STYLES or m["shape"] != "rect"
        if (bc.mode == "RGBA") != want_alpha:
            mprobs.append(f"{tid}: BaseColor mode {bc.mode}, alpha expected {want_alpha}")
    check("material_maps", not mprobs, {"problems": mprobs})

    # 11. legibility recorded (informational) -------------------------------------------------------------
    no_leg = [tid for tid, m in metas.items() if m["strings"]["en"] and not m["legibility"]]
    fails = sorted(tid for tid, m in metas.items() if m["legibility"] and not m["legibility"]["meets_ptz_8cm_at_10m"])
    check("legibility_recorded", not no_leg, {"missing": no_leg})
    check("legibility_ptz_8cm_at_10m", not fails, {"below": fails, "count": len(fails)}, hard=False)

    # 12. determinism -------------------------------------------------------------------------------------
    if not a.skip_determinism:
        scratch = Path(a.scratch) if a.scratch else Path(tempfile.mkdtemp(prefix="signs_det_"))
        scratch.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([sys.executable, "-I", str(HERE / "render_signs.py"), "--out", str(scratch)],
                           capture_output=True, text=True)
        diffs = []
        if r.returncode:
            diffs.append("re-render failed: " + r.stderr[-400:])
        ref = {p.relative_to(OUT): sha(p) for p in OUT.rglob("*") if p.is_file() and p.name != "check_report.json"}
        new = {p.relative_to(scratch): sha(p) for p in scratch.rglob("*") if p.is_file()}
        for k in sorted(set(ref) | set(new)):
            if ref.get(k) != new.get(k):
                diffs.append(str(k))
        check("determinism", not diffs, {"files_compared": len(ref), "differences": diffs[:20],
                                         "scratch": str(scratch)})
    report = {"checks": RES, "ok": all(v["ok"] for v in RES.values() if v["hard"])}
    (OUT / "check_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("ALL HARD CHECKS PASS" if report["ok"] else "SOME HARD CHECKS FAILED")
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
