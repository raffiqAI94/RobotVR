#!/usr/bin/env python3
"""A pretend inspection camera (pictures and absolute moves) for the local tests only:  mock_ptz.py <port>"""
import io, re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image, ImageDraw
pose = [0.0, 0.0, 1.0]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def reply(self, body, kind):
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if "/picture" in self.path:
            thermal = "/201/" in self.path; im = Image.new("RGB", (1280, 720), (120, 40, 90) if thermal else (40, 110, 60)); d = ImageDraw.Draw(im)
            d.text((60, 300), "FIXTURE PTZ %s pan %.0f tilt %.0f zoom %.1f  %.1f" % ("THERMAL" if thermal else "VISIBLE", *pose, time.time() % 100), fill=(255, 255, 255)); d.rectangle([600, 320, 680, 400], outline=(255, 255, 255), width=6)
            b = io.BytesIO(); im.save(b, "JPEG", quality=70); self.reply(b.getvalue(), "image/jpeg")
        else:
            self.reply(("<PTZAbsoluteEx><elevation>%.2f</elevation><azimuth>%.2f</azimuth><absoluteZoom>%.2f</absoluteZoom></PTZAbsoluteEx>" % (pose[1], pose[0] % 360, pose[2])).encode(), "application/xml")
    def do_PUT(self):
        s = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode(); v = {t: float(re.search("<%s>([-\\d.]+)" % t, s).group(1)) for t in ("azimuth", "elevation", "absoluteZoom")}
        pose[:] = [(v["azimuth"] + 180) % 360 - 180, v["elevation"], v["absoluteZoom"]]; self.reply(b"<ResponseStatus><statusCode>1</statusCode></ResponseStatus>", "application/xml")


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
