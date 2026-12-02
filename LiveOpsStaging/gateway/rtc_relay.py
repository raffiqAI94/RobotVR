#!/usr/bin/env python3
"""EXPERIMENTAL WebRTC transport for the simulator stream, OFF unless started by hand. Not shipped (not in code-files.txt).

The gateway and the WebSocket path are untouched: this relay is one more client of the gateway (`/ws?view=1`), takes the
NVENC H.264 frames exactly as the gateway sends them (no second encode) and passes them to browsers over WebRTC (aiortc,
SRTP over UDP). Each frame's capture time and pose go on an unreliable data channel, keyed by the frame's RTP timestamp
(capture time in 90 kHz units), so a page can line up poses with pictures through requestVideoFrameCallback.

  rtc_relay.py [--gateway ws://127.0.0.1:8700/ws?view=1] [--port 8702] [--host 127.0.0.1]

Signalling: POST /offer {sdp, type} -> {sdp, type}. Loopback by default; the gateway's TLS port is where a real
deployment would put this endpoint (not done: prototype).
Known limits: a new viewer waits for the next keyframe (at most one GOP, 1 s): picture loss requests (PLI) cannot make
NVENC send one through ffmpeg; aiortc sends each frame as a burst (no pacer); its bandwidth estimate does not reach the
encoder (the gateway's own link fitting only sees WebSocket pages).
"""
import argparse, asyncio, fractions, json, logging, struct, time

import aiohttp
from aiohttp import web
import av
import aiortc.rtcrtpsender as rtpsender
from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack
from aiortc.codecs import CODECS
from aiortc.rtcrtpparameters import RTCRtpCodecParameters

log = logging.getLogger("rtc")
rtpsender.random32 = lambda: 0          # RTP timestamp = capture time in 90 kHz units, so the page can map frames to poses
TB = fractions.Fraction(1, 90000)

# Offer the stream's real profile (High) first, so a hardware decoder is not told it is Constrained Baseline.
for pid in ("640034", "640028", "64001f"):
    pt = 120 + len([c for c in CODECS["video"] if c.payloadType and c.payloadType >= 120])
    CODECS["video"].insert(0, RTCRtpCodecParameters(mimeType="video/H264", clockRate=90000, payloadType=pt,
                                                    parameters={"level-asymmetry-allowed": "1", "packetization-mode": "1", "profile-level-id": pid}))


class FrameTrack(MediaStreamTrack):
    kind = "video"

    def __init__(self):
        super().__init__()
        self.q = asyncio.Queue(maxsize=3); self.need_key = True; self.dropped = 0

    def push(self, unit, key, captured):
        if self.need_key and not key:
            return
        if self.q.full():
            # Behind (the sender could not keep up): drop what waits and resume at the next keyframe, never queue delay.
            while not self.q.empty(): self.q.get_nowait()
            self.need_key = True; self.dropped += 1
            if not key: return
        self.need_key = False
        p = av.Packet(unit); p.pts = p.dts = int(round(captured * 90)); p.time_base = TB
        self.q.put_nowait(p)

    async def recv(self):
        return await self.q.get()


class Relay:
    def __init__(self, a):
        self.a, self.peers, self.video = a, set(), None

    async def upstream(self):
        while True:
            try:
                async with aiohttp.ClientSession() as s, s.ws_connect(self.a.gateway, max_msg_size=0) as ws:
                    await ws.send_str(json.dumps({"t": "hello", "kind": "rtc-relay"}))
                    log.info("connected to the gateway")
                    async for m in ws:
                        if m.type == aiohttp.WSMsgType.TEXT:
                            d = json.loads(m.data)
                            if d.get("t") == "video": self.video = d; self.fan_text(m.data)
                            continue
                        if m.type != aiohttp.WSMsgType.BINARY: break
                        b = m.data; typ = b[0]
                        if typ not in (1, 2, 3): continue
                        number, captured = struct.unpack_from("<Id", b, 4)
                        await ws.send_str(json.dumps({"t": "ack", "n": number, "v": 1}))
                        head = 48 if typ == 3 else 40 if typ == 2 else 28
                        key = bool(b[1] & 1)
                        meta = {"t": "f", "r": int(round(captured * 90)) & 0xFFFFFFFF, "c": captured, "n": number,
                                "p": list(struct.unpack_from("<fff", b, 16)) + (list(struct.unpack_from("<fff", b, 28)) if typ >= 2 else []) +
                                     (list(struct.unpack_from("<ff", b, 40)) if typ == 3 else [])}
                        line = json.dumps(meta)
                        for pc, track, ch in list(self.peers):
                            track.push(b[head:], key, captured)
                            if ch is not None and ch.readyState == "open": ch.send(line)
            except Exception as e:
                log.warning("gateway link: %s", e)
            await asyncio.sleep(1)

    def fan_text(self, text):
        for _, _, ch in list(self.peers):
            if ch is not None and ch.readyState == "open": ch.send(text)

    async def offer(self, request):
        body = await request.json()
        pc = RTCPeerConnection(); track = FrameTrack(); entry = [pc, track, None]
        pc.addTrack(track)

        @pc.on("datachannel")
        def on_dc(ch):
            entry[2] = ch; refresh()
            if self.video: ch.send(json.dumps(self.video))

        def refresh():
            for e in list(self.peers):
                if e[0] is pc: self.peers.discard(e)
            self.peers.add(tuple(entry))

        @pc.on("connectionstatechange")
        async def on_state():
            log.info("peer %s", pc.connectionState)
            if pc.connectionState in ("failed", "closed"):
                for e in list(self.peers):
                    if e[0] is pc: self.peers.discard(e)
                await pc.close()

        await pc.setRemoteDescription(RTCSessionDescription(sdp=body["sdp"], type=body["type"]))
        await pc.setLocalDescription(await pc.createAnswer())
        refresh()
        return web.json_response({"sdp": pc.localDescription.sdp, "type": pc.localDescription.type},
                                 headers={"Access-Control-Allow-Origin": "*"})

    async def options(self, request):
        return web.Response(headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type", "Access-Control-Allow-Methods": "POST"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="ws://127.0.0.1:8700/ws?view=1"); ap.add_argument("--port", type=int, default=8702)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    r = Relay(a); app = web.Application()
    app.router.add_post("/offer", r.offer); app.router.add_route("OPTIONS", "/offer", r.options)

    async def boot(app):
        app["up"] = asyncio.ensure_future(r.upstream())
    app.on_startup.append(boot)
    web.run_app(app, host=a.host, port=a.port, print=None)


if __name__ == "__main__":
    main()
