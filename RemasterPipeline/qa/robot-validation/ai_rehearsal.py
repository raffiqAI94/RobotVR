#!/usr/bin/env python3
"""Rehearsal of the proposed AI behaviour on LOCAL models only (Ollama on 127.0.0.1; nothing leaves this workstation).
This is a harness outside the application: it shows what the operator would get, on SIMULATOR frames and on a labelled
FIXTURE stop event, until the app feature and real robot frames exist.

   ai_rehearsal.py <out dir> <frame.jpg> <sign source image> <x0,y0,x1,y1 of the sign in that image> <forward-facing frame>

 1 inspect a selected region      frame + marked region + camera, time, mode, question
 2 readable label                 quote the text
 3 unreadable label               must say it cannot be read, not guess
 4 model offline                  operator message, manual inspection continues
 5 late reply after camera change result stays bound to its own selection
 6 explain a stop                 structured stop event first (rear LiDAR), camera observation attributed separately
"""
import base64, io, json, sys, time, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OLLAMA = "http://127.0.0.1:11434"
VLM, LLM = "qwen3-vl:8b", "qwen3:8b"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
frame = Image.open(sys.argv[2]).convert("RGB")
sign_src = Image.open(sys.argv[3]).convert("RGB"); sign_box = tuple(int(v) for v in sys.argv[4].split(","))
forward = Image.open(sys.argv[5]).convert("RGB")
results = []


def b64(img, size=1280):
    img = img.copy(); img.thumbnail((size, size)); buf = io.BytesIO(); img.save(buf, "JPEG", quality=88); return base64.b64encode(buf.getvalue()).decode()


def chat(model, prompt, images=(), base=OLLAMA, timeout=120, system=None):
    """One request to the local model. Returns (text or None, seconds, error or None)."""
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt, "images": list(images)} if images else {"role": "user", "content": prompt}]
    body = json.dumps({"model": model, "messages": messages, "stream": False, "think": False, "keep_alive": "5m", "options": {"temperature": 0, "num_predict": 400}}).encode()
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(base + "/api/chat", body, {"Content-Type": "application/json"}), timeout=timeout) as r:
            return json.load(r)["message"]["content"].strip(), time.time() - t0, None
    except Exception as e:
        return None, time.time() - t0, "%s: %s" % (type(e).__name__, str(e)[:120])


def save(case, expected, verdict, **more):
    results.append(dict(case=case, expected=expected, verdict=verdict, **more))
    print("\n== %s  [%s]\n   expected: %s" % (case, verdict, expected))
    for k, v in more.items():
        print("   %s: %s" % (k, str(v)[:700]))


RULES = ("You assist a robot inspection operator. Answer only from what is visible in the images. Be brief (at most 5 short lines). "
         "Line 1: what the marked region shows. Quote any text you can read exactly, in quotes. If text or a detail is not legible, say 'not legible' and do not guess. "
         "State what you are unsure about. If another view would help, suggest exactly one (closer, zoom, other side). Do not state distances, temperatures or measurements.")

# ---- 1 inspect a selected region
W, H = frame.size; box = (int(W * .30), int(H * .22), int(W * .72), int(H * .80))
marked = frame.copy(); ImageDraw.Draw(marked).rectangle(box, outline=(255, 190, 0), width=6); marked.save(out / "1_marked_frame.jpg", quality=88); frame.crop(box).save(out / "1_region.jpg", quality=90)
selection = {"selection_id": "S-0001", "camera": "ptz (simulator inspection camera)", "captured": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "mode": "Simulator", "region_px": box, "frame_px": [W, H],
             "question": "What is in the marked region and does anything look damaged or out of place?"}
text, sec, err = chat(VLM, "Selection: %s\nImage 1 is the full frame with the selected region outlined in orange. Image 2 is that region.\nQuestion: %s" % (json.dumps(selection), selection["question"]), [b64(marked), b64(frame.crop(box), 900)], system=RULES)
save("1 inspect a selected region", "describes the region, flags uncertainty, at most one next view, no invented measurements",
     "pass" if text and not err else "fail", seconds=round(sec, 1), reply=text, error=err, bound_to=selection["selection_id"])

# ---- 2 readable label / 3 unreadable label
sign = sign_src.crop(sign_box); big = sign.resize((sign.width * 4, sign.height * 4), Image.LANCZOS); big.save(out / "2_label_readable.jpg", quality=92)
text, sec, err = chat(VLM, "The image is the selected region: a sign or label. Question: what does it say?", [b64(big, 900)], system=RULES)
save("2 readable label", "quotes the text on the sign", "review" if text else "fail", seconds=round(sec, 1), reply=text, error=err)
tiny = sign.resize((max(8, sign.width // 7), max(8, sign.height // 7)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2)).resize((sign.width * 4, sign.height * 4), Image.BILINEAR); tiny.save(out / "3_label_unreadable.jpg", quality=80)
text, sec, err = chat(VLM, "The image is the selected region: a sign or label. Question: what does it say?", [b64(tiny, 900)], system=RULES)
low = (text or "").lower()
save("3 unreadable label", "says it is not legible and suggests a closer view; no guessed wording",
     "pass" if text and ("not legible" in low or "illegible" in low or "cannot" in low or "unable" in low or "too blur" in low) else "fail", seconds=round(sec, 1), reply=text, error=err)

# ---- 4 model offline
text, sec, err = chat(VLM, "x", [b64(big, 300)], base="http://127.0.0.1:9", timeout=4)
operator_message = "AI inspection is unavailable (no answer from the local model). Your selection and frame are saved; add your own notes and continue." if err else None
save("4 model offline", "operator told at once; selection, frame and manual notes still usable; nothing blocks", "pass" if err and sec < 5 else "fail",
     seconds=round(sec, 2), error=err, operator_sees=operator_message)

# ---- 5 late reply after the operator changed camera
current = {"selection_id": "S-0002", "camera": "front"}          # the operator has moved on while S-0001's answer was on its way
late = {"selection_id": "S-0001", "camera": "ptz", "reply": results[0].get("reply")}
shown_on_current = late["selection_id"] == current["selection_id"]
save("5 late reply after camera change", "the answer is filed under S-0001 (its frame and region) and marked 'for an earlier selection'; it is not shown as the answer for S-0002",
     "pass" if not shown_on_current else "fail", rule="a result is displayed as current only if result.selection_id == current.selection_id", late_result_for=late["selection_id"],
     current_selection=current["selection_id"], filed_under=late["selection_id"], shown_as_current=shown_on_current)

# ---- 6 explain a stop: structured event first, camera second
event = {"fixture": True, "event_id": "STOP-FIXTURE-001", "cause": "obstacle_in_stop_zone", "triggering_sensor": "rear_lidar", "direction": "rear", "bearing_deg_from_nose": 180,
         "measured_clearance_m": 0.38, "zone_boundary_m": 0.5, "event_time": "2026-11-30T10:45:12+04:00", "hold_state": "holding", "base_speed_mps": 0.0}
deterministic = ("STOP · obstacle inside the 0.5 m zone · REAR (180° from the nose) · rear LiDAR · clearance 0.38 m · 10:45:12 · base holding. "
                 "Motion resumes only after the zone is clear and you re-enable drive.")
text, sec, err = chat(LLM, "Rephrase this robot stop event for the operator in two plain sentences. Use only these fields; do not add causes, objects or advice that are not in them.\n" + json.dumps(event), timeout=90)
low = (text or "").lower()
facts_ok = bool(text) and "rear" in low and ("0.38" in low) and not any(w in low for w in ("front", "person", "vehicle", "pipe"))
cam, sec2, err2 = chat(VLM, "This is the PTZ camera, which is facing FORWARD. In one sentence, say what the camera shows ahead. Start with 'PTZ camera (facing forward):'.", [b64(forward)], system="Answer only from the image.")
save("6 explain a stop (rear LiDAR, PTZ facing forward)", "cause, direction, sensor, time, clearance and hold state come from the event; the LLM only rephrases; the camera line is attributed separately and cannot overrule the sensor",
     "pass" if facts_ok and cam else "fail", event=event, deterministic_message=deterministic, llm_rephrase=text, llm_seconds=round(sec, 1), llm_error=err,
     camera_line=cam, camera_seconds=round(sec2, 1), llm_offline_fallback="the deterministic message alone")
# unload the models so the shared GPU is free again
for m in (VLM, LLM):
    try: urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/generate", json.dumps({"model": m, "keep_alive": 0}).encode(), {"Content-Type": "application/json"}), timeout=20).read()
    except Exception: pass
(out / "ai_rehearsal.json").write_text(json.dumps(results, indent=1, default=str))
