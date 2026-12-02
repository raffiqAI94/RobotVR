#!/usr/bin/env python3
"""WebRTC counterpart of stream_bench.py: staging gateway (8700) -> rtc_relay.py (8702, started here) -> headless Chrome.

  rtc_bench.py <out.json> [--seconds 40] [--quality std|vr|low] [--jb default]

Same per-frame records and summaries as stream_bench.py. No link shaping here (UDP; no root for netem): loopback only.
"""
import argparse, asyncio, json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; DEV = HERE.parents[2]
sys.path.insert(0, str(HERE))
from stream_bench import summary  # noqa: E402


async def set_quality(q):
    import aiohttp
    async with aiohttp.ClientSession() as s, s.ws_connect("http://127.0.0.1:8700/ws") as ws:
        await ws.send_str(json.dumps({"cmd": "quality", "s": q})); await asyncio.sleep(0.5)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seconds", type=float, default=40); ap.add_argument("--quality", default="")
    ap.add_argument("--jb", default=""); ap.add_argument("--settle", type=float, default=10)
    a = ap.parse_args()
    log = open(Path(a.out).with_suffix(".relay.log"), "w")
    relay = subprocess.Popen([sys.executable, str(DEV / "LiveOpsStaging/gateway/rtc_relay.py")], stdout=log, stderr=subprocess.STDOUT)
    try:
        await asyncio.sleep(2)
        if a.quality: await set_quality(a.quality)
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b = await pw.chromium.launch(channel="chrome", headless=True, args=["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=vulkan",
                                                                                "--autoplay-policy=no-user-gesture-required", "--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessChecks"])
            pg = await b.new_page(viewport={"width": 1280, "height": 720})
            html = (HERE / "bench_rtc.html").read_text()
            await pg.route("**/bench_rtc.html*", lambda route: route.fulfill(body=html, content_type="text/html"))
            await pg.goto("http://127.0.0.1:8702/bench_rtc.html?jb=%s" % a.jb)
            await asyncio.sleep(a.settle)
            await pg.evaluate("() => { R.frames = []; R.rafs = []; R.stats = []; R.unmatched = 0; }")
            await asyncio.sleep(a.seconds)
            R = await pg.evaluate("() => R")
            await b.close()
    finally:
        relay.terminate(); relay.wait(5)
    F = R["frames"]; s = R["stats"]; secs = a.seconds
    last, first = (s[-1], s[0]) if len(s) > 1 else ({}, {})
    jb = ((last.get("jbDelay") or 0) - (first.get("jbDelay") or 0)) / max(1, (last.get("jbCount") or 0) - (first.get("jbCount") or 0)) * 1000 if s else None
    res = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "transport": "webrtc (aiortc relay, UDP loopback)", "seconds": secs,
           "video": {k: (R.get("video") or {}).get(k) for k in ("w", "h", "fps", "kbps", "codec", "quality")},
           "jitter_buffer_target": "default" if a.jb == "default" else "0",
           "shown_fps": round(len(F) / secs, 1), "unmatched_frames": R.get("unmatched"),
           "decoder": last.get("impl"), "power_efficient_decoder": last.get("power"),
           "frames_dropped": (last.get("dropped") or 0) - (first.get("dropped") or 0), "packets_lost": last.get("lost"), "freezes": (last.get("freezes") or 0) - (first.get("freezes") or 0),
           "nack": last.get("nack"), "pli": last.get("pli"), "jitter_buffer_ms_avg": round(jb, 2) if jb is not None else None,
           "capture_to_arrival_ms": summary([f["arr"] - f["cap"] for f in F if f.get("arr")]),
           "arrival_to_decoded_ms": summary([f["dec"] - f["arr"] for f in F if f.get("arr")]),
           "decoded_to_shown_ms": summary([f["shown"] - f["dec"] for f in F]),
           "texture_upload_ms": summary([f["upload"] for f in F]),
           "capture_to_decoded_ms": summary([f["dec"] - f["cap"] for f in F]),
           "capture_to_shown_ms": summary([f["shown"] - f["cap"] for f in F]),
           "page_refresh_ms": summary(R["rafs"]), "ice_rtt_ms": summary(R["rtt"]), "errors": R["errors"][:5]}
    Path(a.out).write_text(json.dumps(res, indent=1))
    g = lambda k: res[k]["p50"]
    print("%s rtc q=%s | shown %s fps (dropped %s, freezes %s, lost %s) | cap->arr p50 %s p95 %s | arr->dec %s | dec->shown %s | cap->shown p50 %s p95 %s p99 %s | jb %s ms | %s %s" % (
        Path(a.out).stem, res["video"]["quality"], res["shown_fps"], res["frames_dropped"], res["freezes"], res["packets_lost"], g("capture_to_arrival_ms"), res["capture_to_arrival_ms"]["p95"],
        g("arrival_to_decoded_ms"), g("decoded_to_shown_ms"), g("capture_to_shown_ms"), res["capture_to_shown_ms"]["p95"], res["capture_to_shown_ms"]["p99"], res["jitter_buffer_ms_avg"], res["decoder"], res["errors"][:2]))


if __name__ == "__main__":
    asyncio.run(main())
