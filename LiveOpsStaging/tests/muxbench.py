#!/usr/bin/env python3
"""How long after a raw frame is written does ffmpeg hand back the encoded frame, per output container?"""
import os, subprocess, sys, threading, time
W, H, FPS, N = 1280, 720, 30, 60
frame = bytes([40, 90, 140, 255]) * (W * H)
def run(name, out_args, reader):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgba", "-video_size", f"{W}x{H}", "-framerate", str(FPS),
           "-probesize", "32", "-analyzeduration", "0", "-fflags", "nobuffer"] + os.environ.get("IN", "").split() + ["-i", "pipe:0", "-vf", "format=yuv420p",
           ] + (["-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency"] if os.environ.get("X264") else ["-c:v", "h264_nvenc", "-preset", os.environ.get("PRESET", "p4"), "-tune", "ull", "-zerolatency", "1", "-rc", "cbr"]) + ["-b:v", "4000k", "-g", str(FPS), "-bf", "0",
           "-vsync", "0", "-flush_packets", "1"] + out_args
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
    sent, got = [], []
    t = threading.Thread(target=reader, args=(p.stdout, got), daemon=True); t.start()
    for i in range(N):
        sent.append(time.time()); p.stdin.write(frame); time.sleep(1 / FPS)
    time.sleep(0.5); p.stdin.close(); t.join(3); p.kill()
    lags = [(got[i] - sent[i]) * 1000 for i in range(10, min(len(got), N))]
    print(f"{name:26s} units {len(got):3d}  delay {sum(lags)/max(1,len(lags)):6.1f} ms" if lags else f"{name}: no output")

def flv(stream, got):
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
            h = rd(11); size = int.from_bytes(h[1:4], "big"); body = rd(size); rd(4)
            if (h[0] & 31) == 9 and body[1] == 1: got.append(time.time())
    except EOFError: pass

def annexb_aud(stream, got):
    # counts access unit delimiters: a unit is only known complete when the NEXT delimiter arrives
    buf = b""
    while True:
        c = stream.read(65536)
        if not c: break
        buf += c
        while True:
            i = buf.find(b"\x00\x00\x00\x01\x09", 1)
            if i < 0: break
            got.append(time.time()); buf = buf[i:]

def annexb_idle(stream, got):
    # a unit is complete as soon as the pipe goes quiet after a write (flush_packets writes whole units)
    import select
    fd = stream.fileno(); pending = False
    while True:
        r, _, _ = select.select([fd], [], [], 0.002)
        if r:
            c = os.read(fd, 1 << 20)
            if not c: break
            pending = True
        elif pending:
            got.append(time.time()); pending = False

def nut(stream, got):
    while True:
        c = stream.read(65536)
        if not c: break
        if not got or time.time() - got[-1] > 0.01: got.append(time.time())

extra = sys.argv[1:]
run("flv pipe " + " ".join(extra), extra + ["-f", "flv", "-flvflags", "no_duration_filesize", "pipe:1"], flv)
run("h264 idle-gap " + " ".join(extra), extra + ["-aud", "1", "-f", "h264", "pipe:1"], annexb_idle)
