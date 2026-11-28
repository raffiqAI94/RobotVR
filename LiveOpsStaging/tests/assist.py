#!/usr/bin/env python3
"""Talk to the assistant through the gateway exactly as a control room does.
   assist.py "status" "what is the reading on the pump"      typed questions
   assist.py --say "go to the pump"                          the same, spoken: synthesised, then sent as microphone audio
   assist.py --listen 30                                     print guidance lines for 30 s
   assist.py --free "anything need attention"                hands-free: no release, the site decides when the speaker has finished"""
import asyncio, json, subprocess, sys, tempfile, time
from pathlib import Path
import aiohttp
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))

async def pcm_of(text):
    from assistant import Assistant
    a = Assistant(Path(tempfile.mkdtemp()))
    url, ms = await a.speak(text)
    path = Path(a.data_dir if hasattr(a, "data_dir") else tempfile.gettempdir())
    found = next(Path(tempfile.gettempdir()).glob("**/" + url.split("/")[-1]), None) or next(path.glob("**/" + url.split("/")[-1]))
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(found), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout

async def main():
    args = sys.argv[1:]
    listen = float(args[args.index("--listen") + 1]) if "--listen" in args else 0
    spoken = [(args[i + 1], args[i] == "--free") for i, a in enumerate(args) if a in ("--say", "--free")]
    typed = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--say", "--listen", "--free"))]
    clips = [(t, free, await pcm_of(t)) for t, free in spoken]
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect("http://127.0.0.1:8700/ws", max_msg_size=0) as ws:
            async def reply(since, want_user=False, limit=14):
                end = time.time() + limit
                while time.time() < end:
                    try: m = await asyncio.wait_for(ws.receive(), 1)
                    except asyncio.TimeoutError: continue
                    if m.type != aiohttp.WSMsgType.TEXT: continue
                    d = json.loads(m.data)
                    if d.get("t") == "mic_end": print("   site ended the turn: %s (%.1f s after the last chunk)" % (d.get("reason"), time.time() - since)); continue
                    if d.get("t") == "voice": print("   + voice part %s%s" % (repr(d.get("text"))[:60] if d.get("text") else "", " (last, expect=%s)" % d.get("expect") if d.get("last") else "")); continue
                    if d.get("t") != "assistant" or d.get("old"): continue
                    if d["role"] == "user": print("   heard/typed: %r" % d["text"]); continue
                    if d["role"] == "guide" and since is not None: print("   (guide) " + d["text"]); continue
                    print("   %s [%0.1f s, audio %s, %d ms, ui %s, expect %s, more %s]\n      %s" % (d["role"], time.time() - (since or time.time()), "yes" if d.get("audio") else "NO", d.get("ms", 0), d.get("ui"), d.get("expect"), d.get("more"), d["text"]))
                    if since is not None and not d.get("more"): return
                    if since is not None: limit_end = time.time() + 6
            await asyncio.sleep(0.5)
            for q in typed:
                print("ASK  " + q); t = time.time(); await ws.send_str(json.dumps({"t": "ask", "text": q, "src": "text"})); await reply(t)
            for text, free, pcm in clips:
                print(("FREE " if free else "SAY  ") + "%s  (%.1f s of audio)" % (text, len(pcm) / 32000)); t0 = time.time()
                await ws.send_str(json.dumps({"t": "mic", "on": True, "rate": 16000, "mode": "auto" if free else "hold"}))
                silence = b"\x00\x00" * 16000 * 2 if free else b""      # hands-free: keep the microphone open, silent, after speaking
                lead = b"\x00\x00" * 8000 if free else b""
                for i in range(0, len(lead + pcm + silence), 3840): await ws.send_bytes(b"\x03" + (lead + pcm + silence)[i:i + 3840]); await asyncio.sleep(0.12)
                t = time.time()
                if not free: await ws.send_str(json.dumps({"t": "mic", "on": False}))
                await reply(t)
            if listen: await reply(None, limit=listen)
asyncio.run(main())
