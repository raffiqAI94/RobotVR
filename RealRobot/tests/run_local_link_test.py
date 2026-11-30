#!/usr/bin/env python3
"""What the link carries and how it comes back after a break, with the MOCK robot and a proxy that counts bytes and can
freeze (like a Wi-Fi chip restarting: connections stay open, nothing passes).   run_local_link_test.py <out dir>"""
import asyncio, json, os, signal, subprocess, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]; out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, ROS_DOMAIN_ID="77", ROS_LOCALHOST_ONLY="1", PYTHONUNBUFFERED="1"); ros = "source /opt/ros/humble/setup.bash && "
token = out / "test_token"; token.write_text("local-test-token-0123456789abcdef"); token.chmod(0o600)
cfg = yaml.safe_load((ROOT / "robot/bridge.yaml").read_text()); cfg["allow"] = ["127.0.0.1"]; cfg["token_file"] = str(token); cfg["drive"]["enabled"] = True; cfg["commands"]["enabled"] = True
(out / "bridge_link_test.yaml").write_text(yaml.safe_dump(cfg)); procs, checks = [], []
def start(name, cmd): procs.append(subprocess.Popen(["bash", "-c", cmd], env=env, stdout=open(out / (name + ".log"), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid))
def check(name, ok, detail=""): checks.append(bool(ok)); print("%-4s %-76s %s" % ("ok" if ok else "FAIL", name, detail))
P = {"bytes": 0, "gate": None}


async def pipe(r, w, count):
    try:
        while True:
            d = await r.read(65536)
            if not d: break
            await P["gate"].wait()
            if count: P["bytes"] += len(d)
            w.write(d); await w.drain()
    except Exception: pass
    finally: w.close()


async def proxy(r, w):
    await P["gate"].wait()
    r2, w2 = await asyncio.open_connection("127.0.0.1", 8795); await asyncio.gather(pipe(r, w2, False), pipe(r2, w, True))


async def main():
    from playwright.async_api import async_playwright
    P["gate"] = asyncio.Event(); P["gate"].set(); await asyncio.start_server(proxy, "127.0.0.1", 8796)
    start("mock", ros + "python3 %s/tests/mock_robot.py" % ROOT); await asyncio.sleep(2)
    start("bridge", ros + "python3 %s/robot/tatweerxr_bridge.py --config %s --listen 127.0.0.1 --port 8795" % (ROOT, out / "bridge_link_test.yaml")); await asyncio.sleep(4)
    start("station", "python3 %s/station/realrobot_station.py --bridge ws://127.0.0.1:8796 --token-file %s --port 8727 --save %s" % (ROOT, token, out / "events")); await asyncio.sleep(4)
    async def rate(s=6.0): a = P["bytes"]; await asyncio.sleep(s); return (P["bytes"] - a) / s / 1000
    idle = await rate(); check("nobody watching: only status on the link", idle < 25, "%.1f kB/s" % idle)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True); pg = await b.new_page(viewport={"width": 1500, "height": 950}); await pg.goto("http://127.0.0.1:8727/real.html"); await asyncio.sleep(5)
        T = pg.inner_text; view = await rate(); check("one screen watching: video only, no pictures", view < 110, "%.1f kB/s (%s | %s)" % (view, await T("#info0"), await T("#info1")))
        await pg.click("#take"); await asyncio.sleep(0.6); await pg.click("#enable"); await asyncio.sleep(0.5)
        P["gate"].clear(); t0 = time.time(); await asyncio.sleep(12.0); P["gate"].set(); t1 = time.time()
        back = None
        while time.time() - t1 < 30:
            if "live" in await T("#link") and float((await T("#age0")).split()[0]) < 0.8 and float((await T("#age1")).split()[0]) < 0.8: back = time.time() - t1; break
            await asyncio.sleep(0.1)
        check("link frozen 12 s, then free: live status and both pictures again", back is not None and back < 8, "after %s s" % (None if back is None else round(back, 1)))
        check("after the break nothing is armed and nobody holds the robot", "ENABLED" not in await T("#drive"), await T("#drive"))
        await asyncio.sleep(1.0); await pg.click("#take"); await asyncio.sleep(1.0); check("control can be taken again at once (no stale lease)", "Release" in await T("#take"), await T("#say"))
        again = await rate(); check("after the break the link is not flooded", again < 110, "%.1f kB/s" % again)
        await b.close()
    await asyncio.sleep(2); idle2 = await rate(); check("screen closed: back to status only", idle2 < 25, "%.1f kB/s" % idle2)
try: asyncio.run(main())
finally:
    for p in procs:
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
print("\n%d of %d checks passed" % (sum(checks), len(checks))); sys.exit(0 if all(checks) else 1)
