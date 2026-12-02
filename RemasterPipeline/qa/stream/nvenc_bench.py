#!/usr/bin/env python3
"""NVENC settings A/B with the production command line shape (raw NV12 2880x1800 over a pipe -> h264_nvenc -> FLV).

  nvenc_bench.py <atlas.png> <out.json> [frames=600]

Input: a real decoded atlas picture, panned a few pixels per frame so every frame differs (motion like a turning robot).
Measures per frame the time from the last byte written to the FLV tag coming back, and key/delta frame sizes.
The GPU is shared: the whole-GPU load is recorded with each configuration.
"""
import json, os, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path

W, H, FPS = 2880, 1800, 60
png, out = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 600
BASE = ["-c:v", "h264_nvenc", "-tune", "ull", "-zerolatency", "1", "-delay", "0", "-rc", "cbr", "-b:v", "18000k", "-maxrate", "18000k", "-bufsize", "9000k",
        "-bf", "0", "-profile:v", "high", "-strict_gop", "1", "-forced-idr", "1"]
CONFIGS = {
    "current p4 g60": ["-preset", "p4", "-g", "60"],
    "p1 g60": ["-preset", "p1", "-g", "60"],
    "p2 g60": ["-preset", "p2", "-g", "60"],
    "p4 g120": ["-preset", "p4", "-g", "120"],
    "p4 g60 bufsize=1 frame": ["-preset", "p4", "-g", "60", "-bufsize", "300k"],
    "p4 g60 vbv 2 frames + max I": ["-preset", "p4", "-g", "60", "-bufsize", "600k"],
}


def frames():
    tmp = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))) / "src.nv12"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", png, "-vf",
                    "scale=%d:%d,crop=%d:%d:x='mod(n*6,%d)':y=0" % (W + 400, H, W, H, 400), "-frames:v", "60", "-pix_fmt", "nv12", "-f", "rawvideo", str(tmp)], check=True)
    data = tmp.read_bytes(); tmp.unlink(); size = W * H * 3 // 2
    return [data[i * size:(i + 1) * size] for i in range(60)]


def flv_reader(stream, got):
    def rd(n):
        b = b""
        while len(b) < n:
            c = stream.read(n - len(b))
            if not c: raise EOFError
            b += c
        return b
    try:
        rd(13)
        while True:
            head = rd(11); size = int.from_bytes(head[1:4], "big"); body = rd(size); rd(4)
            if (head[0] & 0x1F) == 9 and size > 5 and body[1] == 1:
                got.append((time.perf_counter(), (body[0] >> 4) == 1, size))
    except EOFError:
        pass


def gpu():
    return subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.strip()


def run(name, extra, src):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "rawvideo", "-pixel_format", "nv12", "-video_size", "%dx%d" % (W, H), "-framerate", str(FPS),
           "-probesize", "32", "-analyzeduration", "0", "-fflags", "nobuffer", "-i", "pipe:0"] + BASE + extra + [
           "-vsync", "0", "-flush_packets", "1", "-f", "flv", "-flvflags", "no_duration_filesize", "pipe:1"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
    got, sent = [], []
    t = threading.Thread(target=flv_reader, args=(p.stdout, got), daemon=True); t.start()
    g0 = gpu(); start = time.perf_counter()
    for i in range(N):
        due = start + i / FPS
        while time.perf_counter() < due: time.sleep(0.0005)
        p.stdin.write(src[i % 60]); sent.append(time.perf_counter())
    time.sleep(0.5); p.stdin.close(); t.join(3); p.kill()
    # ffmpeg drops the first frame it reads (see gateway.py): output k belongs to input k+1
    lag = [(got[k][0] - sent[k + 1]) * 1000 for k in range(30, min(len(got), N - 1))]
    keys = [s / 1000 for _, k, s in got if k]; deltas = [s / 1000 for _, k, s in got if not k]
    q = lambda xs, p: round(sorted(xs)[int((len(xs) - 1) * p)], 2) if xs else None
    r = {"config": name, "args": " ".join(extra), "frames_out": len(got), "encode_ms_p50": q(lag, .5), "encode_ms_p95": q(lag, .95), "encode_ms_p99": q(lag, .99),
         "key_kB_mean": round(statistics.fmean(keys), 1) if keys else None, "delta_kB_p50": q(deltas, .5), "delta_kB_max": round(max(deltas), 1) if deltas else None,
         "gpu_util_at_start": g0, "gpu_util_at_end": gpu()}
    print("%-28s enc p50 %5s p95 %5s p99 %5s ms | key %6s kB, delta p50 %5s max %6s kB | GPU %s%%->%s%%" % (
        name, r["encode_ms_p50"], r["encode_ms_p95"], r["encode_ms_p99"], r["key_kB_mean"], r["delta_kB_p50"], r["delta_kB_max"], g0, r["gpu_util_at_end"]), flush=True)
    return r


src = frames()
res = [run(n, e, src) for n, e in CONFIGS.items()]
res.append(run("current p4 g60 (repeat)", CONFIGS["current p4 g60"], src))
Path(out).write_text(json.dumps({"when": time.strftime("%F %T"), "size": [W, H], "fps": FPS, "frames": N, "source": png, "results": res}, indent=1))
