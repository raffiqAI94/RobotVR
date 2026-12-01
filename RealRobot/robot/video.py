"""Camera video for thin links: each robot camera becomes an H.264 stream (ffmpeg, libx264, one thread, low priority).

A JPEG picture per frame costs 25-80 KB; an H.264 frame of the same view costs 1-3 KB. On the robot's uplink (a few
hundred kbit/s) that is the difference between about 1 and about 10 pictures a second.

Measured on the workstation (raw frames in, FLV out): every input frame comes out, in order, the first one included,
1-2 ms after it goes in; key frames every 2 s. The FLV timestamp of each frame is its input number, so every frame
is paired exactly with the capture time of the picture it was made from.
"""
import logging
import subprocess
import threading
import time

import numpy as np

log = logging.getLogger("tatweerxr_bridge.video")


def avcc_to_annexb(data):
    """Length-prefixed NAL units (FLV/AVCC, 4-byte lengths) -> Annex B, without AUD/SPS/PPS (those are added per key frame)."""
    out, i = [], 0
    while i + 4 <= len(data):
        n = int.from_bytes(data[i:i + 4], "big"); i += 4
        nal = data[i:i + n]; i += n
        if nal and (nal[0] & 0x1F) not in (7, 8, 9):
            out.append(b"\x00\x00\x00\x01" + nal)
    return b"".join(out)


def parse_avcc_config(body):
    """SPS and PPS from an AVCDecoderConfigurationRecord."""
    sets, i = [], 5
    n = body[i] & 0x1F; i += 1
    for _ in range(n):
        size = int.from_bytes(body[i:i + 2], "big"); i += 2; sets.append(body[i:i + size]); i += size
    n = body[i]; i += 1
    for _ in range(n):
        size = int.from_bytes(body[i:i + 2], "big"); i += 2; sets.append(body[i:i + size]); i += size
    return sets


_cv2 = None          # OpenCV module, or False once it is known not to work here


def _opencv():
    global _cv2
    if _cv2 is None:
        try:
            import cv2
            cv2.imdecode(np.zeros(1, np.uint8), cv2.IMREAD_COLOR)
            _cv2 = cv2
        except Exception:
            _cv2 = False
    return _cv2


def decode_scaled(jpeg, width, height):
    """JPEG -> BGR array of exactly width x height. OpenCV where it works (the robot), Pillow otherwise."""
    cv2 = _opencv()
    if cv2:
        img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_REDUCED_COLOR_2 if width <= 960 else cv2.IMREAD_COLOR)
        if img is None:
            return None
        if img.shape[1] != width or img.shape[0] != height:
            img = cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)
        return img
    else:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(jpeg)); im.draft("RGB", (width, height))
        im = im.convert("RGB").resize((width, height), Image.BILINEAR)
        return np.ascontiguousarray(np.asarray(im)[:, :, ::-1])


def allocate(ladders, kbps, see, floor=True):
    """Shares one link between the cameras: which step each camera gets. ladders: per camera the [w, h, fps, kbit/s] steps, best
    first. see: the cameras in view, the most important first (the one being driven by). A camera nobody looks at gets its
    lowest step (it stays ready, for the mirror); what the others leave over goes to the first."""
    last = [len(s) - 1 for s in ladders]; level = list(last); seen = [i for i in see if 0 <= i < len(ladders)] or [0]
    left = kbps - sum(s[-1][3] for i, s in enumerate(ladders) if i not in seen)
    share = {1: [1.0], 2: [0.72, 0.28]}.get(len(seen), [0.6] + [0.4 / (len(seen) - 1)] * (len(seen) - 1) if len(seen) > 1 else [1.0])
    best = lambda i, k: next((n for n, s in enumerate(ladders[i]) if s[3] <= k), last[i])
    for i, q in list(zip(seen, share))[1:]: level[i] = best(i, left * q)
    level[seen[0]] = best(seen[0], left - sum(ladders[i][level[i]][3] for i in seen[1:]))
    return level


class Steady:
    """Changes step only for a reason that lasts: down after two seconds, up after eight (at once when a camera has just
    come into view), never for a budget that only just crosses the line."""
    def __init__(self, level):
        self.level, self.since, self.way, self.at = level, None, 0, -1e9

    def update(self, now, low, high, quick=False):
        """low / high: the step for the budget as it is, and for a cautious 80 % of it."""
        want = low if low > self.level else high if high < self.level else self.level
        way = (want > self.level) - (want < self.level)
        if way != self.way: self.way, self.since = way, now
        if way and now - self.since >= (2.0 if way > 0 else 0.0 if quick else 8.0):
            self.level, self.way, self.since, self.at = want, 0, None, now
            return way
        return 0


class Ladder:
    """Which quality step a camera is on. Down quickly while the link drops frames (two steps when it is far behind), up one
    step after a quiet spell. A step that failed soon after it was tried is left alone for a while, longer each time, so a
    link that cannot carry it does not stutter every half minute."""
    def __init__(self, steps, level, up_after=12.0, down_after=2.5, trial=25.0):
        self.steps, self.level, self.up_after, self.down_after, self.trial = int(steps), min(int(level), int(steps) - 1), up_after, down_after, trial
        self.at, self.went_up, self.held, self.penalty = None, None, {}, {}

    def update(self, now, dropped, trip):
        """dropped: frames were dropped in the last few seconds; trip: seconds a frame takes to arrive (None = unknown).
        Returns the change of level (positive = lower quality)."""
        if self.at is None:
            self.at = now; return 0
        since, old = now - self.at, self.level
        if dropped and self.level < self.steps - 1 and since >= self.down_after:
            if self.went_up is not None and now - self.went_up < self.trial:
                self.penalty[self.level] = min(600.0, self.penalty.get(self.level, 30.0) * 2); self.held[self.level] = now + self.penalty[self.level]
            self.level = min(self.steps - 1, self.level + (2 if trip is not None and trip > 1.0 else 1)); self.at, self.went_up = now, None
        elif not dropped and self.level > 0 and since >= self.up_after and (trip is None or trip < 0.35) and now >= self.held.get(self.level - 1, 0.0):
            self.level -= 1; self.at = self.went_up = now
        return self.level - old


class CamEncoder:
    """One camera's encoder. feed() takes the robot's JPEG; on_unit(index, key, annexb, stamp, rx, number) is called from the
    reader thread for every encoded frame."""

    def __init__(self, index, width, height, fps, kbps, on_unit, nice=10):
        self.index, self.width, self.height, self.fps, self.kbps = index, int(width), int(height), int(fps), int(kbps)
        self.on_unit, self.nice = on_unit, nice
        self.proc, self.thread, self.headers, self.codec = None, None, b"", None
        self.fed = {}                    # input number -> (stamp, rx)
        self.count = 0
        self.lock, self.writing = threading.Lock(), threading.Lock()
        self.started = 0.0

    def describe(self):
        return "%dx%d %d fps %d kbit/s" % (self.width, self.height, self.fps, self.kbps)

    def start(self):
        R = self.fps
        cmd = ["nice", "-n", str(self.nice), "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-probesize", "32", "-analyzeduration", "0",
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (self.width, self.height), "-framerate", str(R), "-i", "-",
               "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-profile:v", "baseline", "-pix_fmt", "yuv420p", "-threads", "1",
               "-x264-params", "keyint=%d:min-keyint=%d:scenecut=0:repeat-headers=1" % (2 * R, 2 * R),
               "-b:v", "%dk" % self.kbps, "-maxrate", "%dk" % self.kbps, "-bufsize", "%dk" % max(8, self.kbps // 2),
               "-flush_packets", "1", "-f", "flv", "-flvflags", "no_duration_filesize", "-"]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.fed, self.count, self.headers, self.codec, self.started = {}, 0, b"", None, time.time()
        self.thread = threading.Thread(target=self._read, args=(self.proc,), daemon=True, name="video%d" % self.index); self.thread.start()
        log.info("camera %d video: %s", self.index, self.describe())

    def stop(self):
        proc, self.proc = self.proc, None
        if proc:
            try:
                proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate(); proc.wait(timeout=2)
            except Exception:
                try: proc.kill()
                except Exception: pass

    def feed(self, jpeg, stamp, rx):
        """Decode, scale and hand one picture to the encoder (call it from a worker thread: it blocks for a few ms)."""
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return False
        if not self.writing.acquire(blocking=False):      # the previous picture is still going in: two large ones must never mix
            return False
        try:
            return self._feed(proc, jpeg, stamp, rx)
        finally:
            self.writing.release()

    def _feed(self, proc, jpeg, stamp, rx):
        img = decode_scaled(jpeg, self.width, self.height)
        if img is None:
            return False
        with self.lock:
            number = self.count; self.count += 1; self.fed[number] = (stamp, rx)
            if len(self.fed) > 200:
                for k in sorted(self.fed)[:-100]:
                    del self.fed[k]
        try:
            proc.stdin.write(img.tobytes()); return True
        except (BrokenPipeError, ValueError, OSError):
            return False

    def _read(self, proc):
        out = proc.stdout

        def exact(n):
            b = b""
            while len(b) < n:
                c = out.read(n - len(b))
                if not c:
                    raise EOFError
                b += c
            return b
        try:
            exact(13)
            while True:
                head = exact(11); size = int.from_bytes(head[1:4], "big"); body = exact(size); exact(4)
                if head[0] & 0x1F != 9 or size < 6 or body[0] & 0x0F != 7:
                    continue
                if body[1] == 0:                          # sequence header: SPS + PPS
                    sets = parse_avcc_config(body[5:])
                    self.headers = b"".join(b"\x00\x00\x00\x01" + s for s in sets)
                    sps = sets[0]; self.codec = "avc1.%02x%02x%02x" % (sps[1], sps[2], sps[3])
                    continue
                key = (body[0] >> 4) == 1
                stamp_ms = (int.from_bytes(head[4:7], "big") | (head[7] << 24)) + int.from_bytes(body[2:5], "big", signed=True)
                number = int(round(stamp_ms * self.fps / 1000.0))
                with self.lock:
                    stamp, rx = self.fed.pop(number, (time.time(), time.time()))
                data = avcc_to_annexb(body[5:])
                if data:
                    self.on_unit(self.index, key, (self.headers if key else b"") + data, stamp, rx, number, self.codec)
        except (EOFError, ValueError, IndexError, OSError):
            pass
