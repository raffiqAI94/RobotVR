#!/usr/bin/env python3
"""Measure the simulator stream stage by stage on the STAGING stack (loopback 8700), through a shaping TCP proxy.

  stream_bench.py <out.json> [--seconds 40] [--quality std|vr|low|ultra] [--kbit 0] [--delay-ms 0] [--hw no-preference]

Per frame (bench.html): capture on the robot -> encoded at the gateway (siteMs, gateway average) -> arrived in the page ->
decoded -> uploaded to a WebGL texture in the next animation frame. Also render fps / work ms of the robot node, gateway
fps / bitrate, page refresh intervals. The page is desktop Chrome (headless) on this workstation: its decode and display
numbers are NOT the Quest's. Nothing here touches production (8600) or the robot.
"""
import argparse, asyncio, json, statistics, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GW = 8700


def pct(xs, p):
    xs = sorted(xs)
    if not xs: return None
    k = (len(xs) - 1) * p / 100.0; f = int(k); c = min(f + 1, len(xs) - 1)
    return round(xs[f] + (xs[c] - xs[f]) * (k - f), 2)


def summary(xs):
    return {"n": len(xs), "mean": round(statistics.fmean(xs), 2) if xs else None, "p50": pct(xs, 50), "p95": pct(xs, 95), "p99": pct(xs, 99), "max": round(max(xs), 2) if xs else None}


class Shaper:
    """TCP proxy: each direction is a link with a rate (bytes/s, 0 = unlimited) and a one-way delay. Bytes queue at the
    sender like a real bottleneck, so the gateway's own frame skipping sees the backpressure through its acks."""
    def __init__(self, rate, delay):
        self.rate, self.delay = rate, delay

    async def pipe(self, r, w, shaped):
        q, ev, busy_until = [], asyncio.Event(), [0.0]
        async def drain():
            try:
                while True:
                    while not q: ev.clear(); await ev.wait()
                    at, d = q.pop(0)
                    now = time.monotonic()
                    if shaped and self.rate:
                        start = max(now, busy_until[0]); busy_until[0] = start + len(d) / self.rate
                        ready = max(busy_until[0], at + self.delay)
                    else:
                        ready = at + (self.delay if shaped else 0)
                    if ready > now: await asyncio.sleep(ready - now)
                    w.write(d); await w.drain()
            except Exception:
                pass
        t = asyncio.ensure_future(drain())
        try:
            while True:
                d = await r.read(65536)
                if not d: break
                q.append((time.monotonic(), d)); ev.set()
        except Exception:
            pass
        finally:
            await asyncio.sleep(self.delay + 0.5); t.cancel(); w.close()

    async def handle(self, r, w):
        try:
            r2, w2 = await asyncio.open_connection("127.0.0.1", GW)
        except OSError:
            w.close(); return
        await asyncio.gather(self.pipe(r, w2, self.delay > 0), self.pipe(r2, w, True))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seconds", type=float, default=40); ap.add_argument("--quality", default="")
    ap.add_argument("--kbit", type=float, default=0); ap.add_argument("--delay-ms", type=float, default=0)
    ap.add_argument("--hw", default="no-preference"); ap.add_argument("--kind", default="screen"); ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--settle", type=float, default=8)
    a = ap.parse_args()
    shaper = Shaper(a.kbit * 1000 / 8, a.delay_ms / 2000.0)      # --delay-ms is the round trip
    server = await asyncio.start_server(shaper.handle, "127.0.0.1", a.port)
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=["--enable-gpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=vulkan", "--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessChecks"])
        pg = await b.new_page(viewport={"width": 1280, "height": 720})
        html = (HERE / "bench.html").read_text()
        await pg.route("**/bench.html*", lambda route: route.fulfill(body=html, content_type="text/html"))
        q = "quality=%s&hw=%s&kind=%s" % (a.quality, a.hw, a.kind)
        await pg.goto("http://127.0.0.1:%d/bench.html?%s" % (a.port, q))
        await asyncio.sleep(a.settle)
        await pg.evaluate("() => { R.frames = []; R.states = []; R.stats = []; R.rafs = []; }")
        t0 = time.time(); await asyncio.sleep(a.seconds)
        R = await pg.evaluate("() => R")
        gpu = await pg.evaluate("() => { const g = document.createElement('canvas').getContext('webgl2'); const e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; }")
        await b.close()
    server.close()
    F = R["frames"]; secs = a.seconds
    dec = [f for f in F if f.get("dec")]; shown = [f for f in F if f.get("shown")]
    res = {
        "when": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": secs, "quality": (R.get("video") or {}).get("quality"),
        "video": {k: (R.get("video") or {}).get(k) for k in ("w", "h", "fps", "kbps", "codec", "quality")},
        "link": {"kbit": a.kbit or None, "rtt_ms_added": a.delay_ms}, "page_gpu": gpu, "page_hw_pref": a.hw,
        "robot_render_fps": summary([s["rfps"] for s in R["states"] if s.get("rfps") is not None]),
        "robot_work_ms": summary([s["workMs"] for s in R["states"] if s.get("workMs") is not None]),
        "gateway_fps": summary([s["fps"] for s in R["stats"]]), "gateway_kbps": summary([s["kbps"] for s in R["stats"]]),
        "capture_to_encoded_ms (gateway avg)": summary([s["siteMs"] for s in R["stats"] if s.get("siteMs") is not None]),
        "bitrate_cap_seen": sorted({s["cap"] for s in R["stats"] if s.get("cap")}),
        "received_fps": round(len(F) / secs, 1), "decoded_fps": round(len(dec) / secs, 1), "shown_fps": round(len(shown) / secs, 1),
        "frames_skipped_in_page": sum(1 for f in F if f.get("skipped")),
        "capture_to_arrival_ms": summary([f["arr"] - f["cap"] for f in F]),
        "arrival_to_decoded_ms": summary([f["dec"] - f["arr"] for f in dec]),
        "decoded_to_shown_ms": summary([f["shown"] - f["dec"] for f in shown]),
        "texture_upload_ms": summary([f["upload"] for f in shown]),
        "capture_to_decoded_ms": summary([f["dec"] - f["cap"] for f in dec]),
        "capture_to_shown_ms": summary([f["shown"] - f["cap"] for f in shown]),
        "page_refresh_ms": summary(R["rafs"]), "page_refresh_over_1.5x_pct": round(100 * sum(1 for r in R["rafs"] if r > 25) / max(1, len(R["rafs"])), 2),
        "ping_rtt_ms": summary(R["rtt"]), "decoder_errors": R["errors"][:5],
        "frame_bytes": summary([f["bytes"] / 1000 for f in F]),
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    short = lambda k: res[k]["p50"] if isinstance(res[k], dict) else res[k]
    print("%s q=%s link=%s rtt+%s | render %.0f fps work %s ms | gw %s fps %s kbit/s | encode-side %s ms | recv %s dec %s shown %s fps | cap->arr p50 %s p95 %s | arr->dec %s | dec->shown %s | cap->shown p50 %s p95 %s p99 %s | skipped %d | gpu %s" % (
        Path(a.out).stem, res["quality"], a.kbit or "-", a.delay_ms, res["robot_render_fps"]["p50"] or 0, short("robot_work_ms"), short("gateway_fps"), short("gateway_kbps"),
        short("capture_to_encoded_ms (gateway avg)"), res["received_fps"], res["decoded_fps"], res["shown_fps"], res["capture_to_arrival_ms"]["p50"], res["capture_to_arrival_ms"]["p95"],
        short("arrival_to_decoded_ms"), short("decoded_to_shown_ms"), res["capture_to_shown_ms"]["p50"], res["capture_to_shown_ms"]["p95"], res["capture_to_shown_ms"]["p99"],
        res["frames_skipped_in_page"], gpu[:40]))


if __name__ == "__main__":
    asyncio.run(main())
