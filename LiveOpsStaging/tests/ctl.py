#!/usr/bin/env python3
"""Send operator commands to the gateway and optionally grab a decoded frame from the live stream.

  ctl.py '{"cmd":"view","s":"uav"}' ...        send commands
  ctl.py --grab out.png                          decode the next keyframe (the whole atlas) to an image
  ctl.py --grab out.png --tiles                  also save each view of the atlas: out_pano.png, out_ptz.png, out_thermal.png, out_uav.png
  ctl.py --state                                 print the current robot state
"""
import asyncio, json, struct, subprocess, sys
import aiohttp

URL = "http://127.0.0.1:8600/ws"

async def main():
    args = sys.argv[1:]
    grab = args[args.index("--grab") + 1] if "--grab" in args else None
    want_state = "--state" in args
    tiles = "--tiles" in args
    commands = [a for a in args if a.startswith("{")]
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(URL, max_msg_size=0) as ws:
            for c in commands:
                await ws.send_str(c)
            if not grab and not want_state:
                await asyncio.sleep(0.3)
                return
            units, info = [], {}
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    if data.get("t") == "video": info = data
                    if data.get("t") == "state" and want_state:
                        data.pop("cps", None); print(json.dumps(data)); 
                        if not grab: return
                        want_state = False
                elif msg.type == aiohttp.WSMsgType.BINARY and grab:
                    kind, flags, _, seq, ts, pan, tilt, fov = struct.unpack_from("<BBHIdfff", msg.data)
                    head = 40 if kind == 2 else 28   # type 2 adds body heading and position
                    if kind == 2 and not units and flags & 1:
                        heading, x, z = struct.unpack_from("<fff", msg.data, 28)
                        info["pose"] = {"frame": seq, "pan": round(pan, 2), "tilt": round(tilt, 2), "fov": round(fov, 2), "heading": round(heading, 2), "x": round(x, 2), "z": round(z, 2)}
                    if flags & 1 or units:
                        units.append(msg.data[head:])
                    if len(units) >= 3:
                        break
            if grab:
                p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "h264", "-i", "-", "-frames:v", "1", grab],
                                   input=b"".join(units))
                print("grabbed", grab, info.get("w"), info.get("h"), info.get("codec"), info.get("quality"), "ffmpeg", p.returncode, info.get("pose", ""))
                if tiles and p.returncode == 0 and info.get("layout"):
                    from PIL import Image
                    picture = Image.open(grab)
                    stem = grab.rsplit(".", 1)[0]
                    for name, r in info["layout"].items():
                        picture.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])).save("%s_%s.png" % (stem, name))
                        print("  tile", name, r, "->", "%s_%s.png" % (stem, name))

asyncio.run(main())
