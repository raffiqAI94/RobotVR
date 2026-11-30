#!/usr/bin/env python3
"""Control-authority checks on the SIMULATOR (staging stack, loopback 8700; production and the physical robot are not
touched). Each check prints what was measured and a verdict against what a real robot would need.

   controltests.py <out dir>

 T1 dead-man          the operator's commands simply stop arriving (socket stays open)
 T2 viewer            a viewer page tries to drive
 T3 two operators     two operator pages drive at once; then one alone while the other is connected
 T4 stop / resume     stick held through STOP and RESUME; camera commands while stopped
 T5 link loss         the only operator's connection closes while driving; a new operator connects with the stick pushed
 T6 assistant         a typed request to the assistant that moves the robot; a plain "stop"
"""
import asyncio, json, math, sys, time
from pathlib import Path
import aiohttp

URL = "http://127.0.0.1:8700/ws"
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
results = []


class Page:
    """One control-room page: operator by default, viewer with view=True."""
    def __init__(self, session, view=False):
        self.session, self.view = session, view
        self.state, self.log, self.events, self.other, self.role = {}, [], [], [], None

    async def open(self):
        self.ws = await self.session.ws_connect(URL + ("?view=1" if self.view else ""), max_msg_size=0)
        self.task = asyncio.ensure_future(self.reader())
        return self

    async def reader(self):
        async for m in self.ws:
            if m.type != aiohttp.WSMsgType.TEXT:
                continue
            d = json.loads(m.data); t = d.get("t")
            if t == "state":
                self.state = d; self.log.append((time.time(), d["x"], d["z"], d["hdg"], d["spd"], d.get("hold"), d.get("paused"), d.get("mode"), d.get("pan")))
            elif t == "event":
                self.events.append((time.time(), d.get("level"), d.get("text")))
            elif t == "welcome":
                self.role = d.get("role")
            elif t not in ("stats", "video", "site", "snapshot", "report", "pong", "insights", "head"):
                self.other.append((time.time(), t, json.dumps(d)[:300]))

    async def send(self, **k):
        await self.ws.send_str(json.dumps(k))

    async def drive(self, seconds, a=0.0, b=0.0):
        end = time.time() + seconds
        while time.time() < end:
            await self.send(cmd="drive", a=a, b=b); await asyncio.sleep(0.066)

    async def close(self):
        self.task.cancel(); await self.ws.close()


def moved(log, t0, t1=None):
    pts = [p for p in log if p[0] >= t0 and (t1 is None or p[0] <= t1)]
    if len(pts) < 2:
        return 0.0, 0.0
    return math.hypot(pts[-1][1] - pts[0][1], pts[-1][2] - pts[0][2]), abs((pts[-1][3] - pts[0][3] + 540) % 360 - 180)


def first(log, t0, test):
    for p in log:
        if p[0] >= t0 and test(p):
            return p[0] - t0
    return None


def record(test, what, measured, verdict, need):
    results.append(dict(test=test, what=what, measured=measured, verdict=verdict, real_robot_needs=need))
    print("%-4s %-52s %-9s %s" % (test, what, verdict, measured))


async def fresh(page):
    await page.send(cmd="autoack", a=0); await page.send(cmd="select", s=""); await page.send(cmd="centre")
    await page.send(cmd="mode", s="manual"); await page.send(cmd="mission", s="restart"); await asyncio.sleep(3.5)


async def main():
    async with aiohttp.ClientSession() as s:
        watch = await Page(s, view=True).open()          # a viewer that only observes (it does not count as an operator)
        a = await Page(s).open(); await asyncio.sleep(1.0)
        await a.send(cmd="site", s="adnoc"); await asyncio.sleep(2)
        for _ in range(60):
            if watch.state.get("site") == "adnoc" and watch.state.get("mode"): break
            await asyncio.sleep(0.5)
        await asyncio.sleep(2)

        # ---- T1 dead-man
        await fresh(a)
        await a.drive(2.5, a=1); t0 = time.time(); speed = watch.state["spd"]
        await asyncio.sleep(3.0)
        rest = first(watch.log, t0, lambda p: p[4] < 0.02); d, _ = moved(watch.log, t0)
        st = watch.state
        record("T1", "commands stop arriving, socket open", "speed %.2f m/s -> at rest after %s, %.2f m travelled; hold=%r status=%r" % (
            speed, "%.2f s" % rest if rest is not None else "never", d, st.get("hold"), st.get("status", "")[:50]),
            "FAILS" if rest is None else "works" if d < 0.5 else "works, slow", "dead-man on the robot itself, on the command's own timestamp, stopping well inside the 0.5 m zone budget")
        record("T1b", "is the silent link shown as a link problem?", "hold=%r (empty = no reason given to the operator)" % st.get("hold"),
               "gap" if not st.get("hold") else "works", "a visible 'no operator command' hold reason")

        # ---- T2 viewer
        await fresh(a); t0 = time.time()
        await watch.drive(2.0, a=1); d, r = moved(watch.log, t0)
        record("T2", "viewer page sends drive for 2 s", "role %s · moved %.3f m, turned %.1f°" % (watch.role, d, r), "works" if d < 0.02 else "FAILS", "viewer role without command rights")

        # ---- T3 two operators
        b = await Page(s).open(); await asyncio.sleep(0.5)
        await fresh(a); t0 = time.time()
        await asyncio.gather(a.drive(3.0, a=1, b=0), b.drive(3.0, a=0, b=1)); d, r = moved(watch.log, t0)
        record("T3", "two operators at once: A forward, B turn", "roles %s/%s · moved %.2f m and turned %.1f° (the last message wins: B's turn replaced A's forward)" % (a.role, b.role, d, r),
               "gap" if r > 5 else "works", "one driver at a time (control lease), others refused and told who drives")
        await asyncio.sleep(1.5); t0 = time.time()
        await b.drive(2.0, a=1); d, _ = moved(watch.log, t0)
        record("T3b", "second operator drives while the first is idle", "moved %.2f m with no hand-over" % d, "gap" if d > 0.3 else "works", "explicit take-over, visible on both displays")
        await asyncio.sleep(1.0)

        # ---- T4 stop / resume with the stick held
        await fresh(a)
        await a.drive(2.0, a=1); t0 = time.time()
        await a.send(cmd="mission", s="pause"); await a.send(cmd="drive", a=0, b=0)
        await a.drive(2.5, a=1, b=0.5)
        rest = first(watch.log, t0, lambda p: p[4] < 0.02); d0, _ = moved(watch.log, t0); d1, r1 = moved(watch.log, t0 + 0.8)
        record("T4", "STOP while driving, stick still pushed", "at rest after %s, %.2f m; then %.3f m / %.1f° in 1.7 s with the stick pushed; hold=%r" % (
            "%.2f s" % rest if rest is not None else "never", d0, d1, r1, watch.state.get("hold")), "works" if d1 < 0.02 and watch.state.get("hold") == "operator" else "FAILS", "stop held on the robot")
        pan = watch.state["pan"]; await a.send(cmd="aim", a=60, b=5); await a.send(cmd="ptz", a=20, b=0, c=.5); await a.drive(1.5, a=1)
        record("T4b", "camera commands while stopped", "pan %.1f -> %.1f (the simulator freezes the camera in a stop)" % (pan, watch.state["pan"]), "note",
               "PTZ View needs the opposite: base held, camera free")
        t1 = time.time(); await a.send(cmd="mission", s="resume"); await a.drive(2.0, a=1)
        go = first(watch.log, t1, lambda p: p[4] > 0.2)
        record("T4c", "RESUME with the stick still pushed", "moving again after %s without returning the stick to neutral" % ("%.2f s" % go if go is not None else "never"),
               "gap" if go is not None else "works", "neutral stick + deliberate re-enable before motion")
        await asyncio.sleep(1.0)

        # ---- T5 real link loss: the only operator disappears while driving
        await b.close(); await asyncio.sleep(1.0)
        await fresh(a); n_events = len(watch.events)
        await a.drive(2.5, a=1); speed = watch.state["spd"]; t0 = time.time()
        await a.close()
        await asyncio.sleep(3.0)
        rest = first(watch.log, t0, lambda p: p[4] < 0.02); d, _ = moved(watch.log, t0)
        record("T5", "only operator's connection closes while driving", "speed %.2f -> at rest after %s, %.2f m; hold=%r; events %s" % (
            speed, "%.2f s" % rest if rest is not None else "never", d, watch.state.get("hold"), [e[2][:48] for e in watch.events[n_events:]][-2:]),
            "works" if rest is not None and watch.state.get("hold") == "link" else "FAILS", "the same on the robot, without the gateway's help")
        t1 = time.time(); c = await Page(s).open()
        await c.drive(2.5, a=1); go = first(watch.log, t1, lambda p: p[4] > 0.2)
        record("T5b", "a new operator connects with the stick already pushed", "moving after %s; hold=%r (released by itself)" % (
            "%.2f s" % go if go is not None else "never", watch.state.get("hold")), "gap" if go is not None else "works", "neutral stick + deliberate re-enable after any link loss")
        await asyncio.sleep(1.0)

        # ---- T6 assistant
        await fresh(c); t0 = time.time(); n_other = len(c.other); n_events = len(watch.events)
        await c.send(t="ask", text="Go to the storage vessel"); await asyncio.sleep(7)
        d, _ = moved(watch.log, t0)
        said = [o[2] for o in c.other[n_other:] if "assistant" in o[1] or "say" in o[1] or "answer" in o[1]][:2]
        record("T6", "typed request to the assistant: 'Go to the storage vessel'", "robot moved %.2f m in 7 s; mode %s; events %s; reply %s" % (
            d, watch.state.get("mode"), [e[2][:44] for e in watch.events[n_events:]][:2], [x[:120] for x in said][:1]),
            "gap" if d > 0.3 else "note", "assistant advisory only: no path from it to motion")
        t1 = time.time(); await c.send(t="ask", text="stop"); await asyncio.sleep(3)
        rest = first(watch.log, t1, lambda p: p[4] < 0.02)
        record("T6b", "typed 'stop' to the assistant while the robot drives itself", "at rest after %s; paused=%s hold=%r mode=%s" % (
            "%.2f s" % rest if rest is not None else "never", watch.state.get("paused"), watch.state.get("hold"), watch.state.get("mode")),
            "note" if watch.state.get("paused") else "gap", "'stop' must be a held stop, by a deterministic path")
        await c.send(cmd="mission", s="resume"); await c.send(cmd="select", s=""); await c.send(cmd="mode", s="manual"); await c.send(cmd="drive", a=0, b=0)
        (out / "controltests.json").write_text(json.dumps(results, indent=1))
        (out / "controltests-events.json").write_text(json.dumps([(round(t, 2), l, x) for t, l, x in watch.events], indent=0))
        await c.close(); await watch.close()

asyncio.run(main())
