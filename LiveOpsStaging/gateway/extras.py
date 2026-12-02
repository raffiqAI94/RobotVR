"""What the gateway does beyond relaying: the AI assistant, mission records and reports, and the operator's line of sight.

The gateway calls a handful of hooks (robot message in, control-room message in, routes, a background task); everything
here is optional at run time — if the assistant or the report module cannot be loaded, the control room simply runs
without it and the reason is logged.
"""
import asyncio
import collections
import json
import logging
import time
from pathlib import Path

from aiohttp import web

log = logging.getLogger("liveops.extras")
ROBOT_KINDS = ("site", "state", "event", "snapshot", "report", "mission")
MAX_UTTERANCE = 16000 * 2 * 25        # 25 s of 16 kHz PCM16: more than that is not a question


class Extras:
    def __init__(self, hub, data_dir: Path, web_dir: Path, llm_url=None, llm_model=None):
        self.hub, self.data, self.web = hub, Path(data_dir), Path(web_dir)
        self.voice_dir = self.data / "voice"; self.voice_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir = self.data / "reports"; self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir = self.data / "snapshots"
        self.chat = collections.deque(maxlen=12)      # recent assistant lines, for control rooms that join late
        self.context_generation = 0
        self.context_site = None
        self.chat_id = 0
        self.state = "idle"
        # Operator-led by default: the assistant answers when spoken to and stays quiet otherwise (alerts still sound
        # their alarm tone). Guidance (briefing, checkpoint read-outs, offers) is on when the robot runs the unattended
        # booth loop (its state carries autoAck > 0), with --guide, or when the operator switches it on (menu or voice);
        # once the operator has chosen, that choice stands.
        self.guide_on = bool(getattr(hub.args, "guide", False))
        self.guide_chosen = self.guide_on
        self.busy = False
        self.report_ready = None
        self.assistant = self.recorder = self.report = None
        # One analytics engine, fed here, shared with the assistant (which then does not feed it a second time).
        self.insights = None
        try:
            import insights as insights_module
            self.insights = insights_module.Insights(self.data)
            log.info("AI insights ready")
        except Exception:
            log.exception("AI insights unavailable")
        try:
            import assistant as assistant_module
            try:
                self.assistant = assistant_module.Assistant(self.data, llm_url=llm_url, llm_model=llm_model, insights=self.insights)
            except TypeError:
                self.assistant = assistant_module.Assistant(self.data, llm_url=llm_url, llm_model=llm_model)
            if hasattr(self.assistant, "set_guide"):
                self.assistant.set_guide(self.guide_on)
            if hasattr(self.assistant, "load"):
                self.assistant.load()        # a few seconds once, so the first question does not stall the stream
            log.info("AI assistant ready%s", " (free-form answers through %s)" % llm_model if llm_url else "")
        except Exception:
            log.exception("AI assistant unavailable")
        self.last_insights = None
        try:
            import report as report_module
            self.report = report_module
            self.recorder = report_module.MissionRecorder(self.data)
            log.info("mission recorder ready")
        except Exception:
            log.exception("mission reports unavailable")

    # ---------- hooks called by the gateway ----------
    def on_robot(self, kind, data):
        """Every JSON message from the robot node (snapshots arrive here as the stored note, not the raw image)."""
        if kind not in ROBOT_KINDS:
            return
        if kind == "mission" or (kind == "site" and data.get("id") != self.context_site):
            self.context_generation += 1
            if kind == "site":
                self.context_site = data.get("id")
        if self.insights:
            try:
                self.insights.observe(data)
            except Exception:
                log.exception("insights.observe failed")
        if kind == "state" and not self.guide_chosen and bool(data.get("autoAck")) != self.guide_on:
            self.apply_guide(bool(data.get("autoAck")))
        if self.assistant:
            try:
                self.assistant.observe(data)
            except Exception:
                log.exception("assistant.observe failed")
        if self.recorder:
            try:
                done = self.recorder.observe(data)
            except Exception:
                log.exception("recorder.observe failed"); done = None
            if kind in ("mission", "site"):
                self.report_ready = None
            if done:
                mission_id = done.get("id")
                self.report_ready = done if done.get("t") == "report_ready" else {"t": "report_ready", "id": mission_id, "url": "/report/%s" % mission_id, "pdf": "/report/%s.pdf" % mission_id, "summary": done}
                self.hub.broadcast(json.dumps(self.report_ready))
                log.info("mission %s recorded · report at /report/%s", mission_id, mission_id)

    def apply_guide(self, on):
        self.guide_on = bool(on)
        if self.assistant and hasattr(self.assistant, "set_guide"):
            self.assistant.set_guide(self.guide_on)
        self.set_state(self.state)

    def greet(self, client):
        """A control room has just connected: bring it up to date."""
        client.offer(json.dumps({"t": "assistant_state", "state": self.state, "guide": self.guide_on, "ready": self.assistant is not None}))
        for line in self.chat:
            client.offer(line[:-1] + ', "old": true}')      # shown in the transcript, not spoken again
        if self.report_ready:
            client.offer(json.dumps(self.report_ready))
        if self.last_insights:
            client.offer(self.last_insights)

    def on_kind(self, client, before):
        """A device switched between the flat page and the headset view."""
        if client.kind == "headset" and before != "headset" and self.assistant and hasattr(self.assistant, "brief"):
            try:
                self.assistant.brief()       # a visitor has just stepped in: say what the mission is and how to begin
            except Exception:
                log.exception("assistant.brief failed")
        if before == "headset" and client.kind != "headset":
            self.relay_head(client, {"t": "head", "on": False})

    def on_client(self, client, data):
        """A JSON message from a control room that is not a robot command. Returns True when it was ours."""
        kind = data.get("t")
        if kind == "head":
            self.relay_head(client, {"t": "head", "a": data.get("a", 0), "b": data.get("b", 0)} if data.get("on", True) else {"t": "head", "on": False})
            if data.get("on", True):
                try:
                    self.hub.gaze(client, data.get("a", 0), data.get("b", 0))
                except (TypeError, ValueError):
                    pass
            return True
        if kind not in ("ask", "mic", "guide"):
            return False
        if client.role != "operator":
            return True
        if kind == "guide":
            self.guide_chosen = True
            self.apply_guide(bool(data.get("on")))
        elif kind == "ask":
            text = str(data.get("text", "")).strip()[:300]
            if text:
                asyncio.ensure_future(self.answer(client, text, "text"))
        elif kind == "mic":
            if data.get("on"):
                client.audio, client.mic_rate = bytearray(), int(data.get("rate") or 16000)
                client.endpoint, client.mic_mode = None, data.get("mode") or "hold"
                # "tap": the operator tapped and speaks; "auto": the microphone opened by itself after a question.
                # Both end when the speaker has finished; only "auto" ignores words not meant for the assistant.
                if data.get("mode") in ("auto", "tap") and self.assistant and hasattr(self.assistant, "endpointer"):
                    try:
                        client.endpoint = self.assistant.endpointer(client.mic_rate)   # decides when the speaker has finished
                    except Exception:
                        log.exception("endpointer unavailable")
                client.mic_until = time.time() + (14 if data.get("mode") in ("auto", "tap") else 30)
                self.listening(True)
                self.set_state("listening")
            elif getattr(client, "audio", None) is not None:
                self.close_mic(client, True)
        return True

    def on_binary(self, client, data):
        audio = getattr(client, "audio", None)
        if audio is None or not data or data[0] != 3:
            return
        if len(audio) < MAX_UTTERANCE:
            audio.extend(data[1:])
        verdict, endpoint = None, getattr(client, "endpoint", None)
        if endpoint is not None:
            try:
                verdict = endpoint.feed(bytes(data[1:]))
            except Exception:
                log.exception("endpointer failed"); client.endpoint = None
        if verdict in ("end", "timeout") or time.time() > getattr(client, "mic_until", 1e18):
            client.offer(json.dumps({"t": "mic_end", "reason": verdict or "limit"}))
            self.close_mic(client, verdict != "timeout")

    def close_mic(self, client, process):
        """The turn is over: transcribe what was said, or drop it when nobody spoke."""
        endpoint = getattr(client, "endpoint", None)
        pcm = bytes(getattr(client, "audio", None) or b"")
        if endpoint is not None and getattr(endpoint, "started_at", None) is not None:
            try:
                pcm = endpoint.utterance() or pcm        # from just before the first word: less hall noise to transcribe
                client.mic_rate = 16000
            except Exception:
                pass
        client.audio, client.endpoint = None, None
        self.listening(False)
        if process:
            asyncio.ensure_future(self.heard(client, pcm, getattr(client, "mic_rate", 16000)))
        else:
            self.set_state("idle")

    def routes(self, app):
        app.router.add_get("/api/missions", self.missions)
        app.router.add_get("/report/{name}", self.report_page)
        app.router.add_static("/voice/", self.voice_dir)

    async def publish_insights(self):
        """Every 2 s: the analytics snapshot to the screens, to the mission record and to the assistant."""
        while True:
            await asyncio.sleep(2.0)
            if not self.insights or not self.hub.state:
                continue
            try:
                snapshot = dict(self.insights.snapshot() or {})
            except Exception:
                log.exception("insights.snapshot failed"); continue
            snapshot.update(t="insights", ts=time.time() * 1000)
            if self.recorder is not None:          # the mission record keeps the analytics (AI section of the report)
                try:
                    self.recorder.observe(snapshot)
                except Exception:
                    log.exception("recorder could not take the insights")
            self.last_insights = json.dumps(snapshot)
            self.hub.broadcast(self.last_insights)

    async def run(self):
        """Spoken guidance: the assistant decides when something is worth saying."""
        asyncio.ensure_future(self.publish_insights())
        if self.assistant and hasattr(self.assistant, "prewarm"):
            try:
                result = self.assistant.prewarm()
                if asyncio.iscoroutine(result):
                    asyncio.ensure_future(result)
            except Exception:
                log.exception("assistant.prewarm failed")
        while True:
            await asyncio.sleep(0.5)
            if not self.assistant or self.busy or not self.hub.clients:
                continue
            try:
                generation = self.context_generation
                reply = self.assistant.guide()
                if asyncio.iscoroutine(reply):
                    reply = await reply
                if reply and generation == self.context_generation:
                    for command in self.field(reply, "commands", []) or []:
                        if generation != self.context_generation: break
                        self.hub.tell_unity(command)
                        await asyncio.sleep(0.12)
                    if generation == self.context_generation: await self.say(reply, "guide")
            except Exception:
                log.exception("assistant.guide failed")

    # ---------- the assistant ----------
    def listening(self, on):
        if self.assistant and hasattr(self.assistant, "set_listening"):
            try:
                self.assistant.set_listening(on)
            except Exception:
                pass

    def set_state(self, state):
        self.state = state
        self.hub.broadcast(json.dumps({"t": "assistant_state", "state": state, "guide": self.guide_on, "ready": self.assistant is not None}))

    def line(self, role, text, audio=None, ms=0, ui=None, source=None, **more):
        self.chat_id += 1
        message = json.dumps({"t": "assistant", "id": self.chat_id, "role": role, "text": text, "audio": audio, "ms": ms, "ui": ui or [], "from": source, **more})
        self.chat.append(message)
        self.hub.broadcast(message)

    @staticmethod
    def field(reply, name, default=None):
        return reply.get(name, default) if isinstance(reply, dict) else getattr(reply, name, default)

    async def say(self, reply, role):
        text = self.field(reply, "text", "")
        ui = list(self.field(reply, "ui", []) or [])
        for action in ui:
            if isinstance(action, dict) and action.get("ui") == "guide":
                self.guide_on, self.guide_chosen = bool(action.get("on")), True     # the operator asked by voice
        expect = bool(self.field(reply, "expect", False))
        if not text:
            if ui:
                self.line(role, "", None, 0, ui)        # an action for the screens with nothing to say ("stop talking")
            if role != "guide":
                self.set_state("idle")
            return
        log.info("assistant (%s): %s", role, text)
        audio, ms, total = self.field(reply, "audio"), self.field(reply, "ms", 0) or 0, 0
        if audio or not hasattr(self.assistant, "speak_parts"):
            if not audio:
                try:
                    audio, ms = await self.assistant.speak(text)
                except Exception:
                    log.exception("speech synthesis failed"); audio, ms = None, 0
            self.line(role, text, audio, ms, ui, expect=expect)
            total = ms
        else:
            # Sentence by sentence: the first one is heard while the rest is still being synthesised.
            sent, line_id = False, None
            try:
                async for url, part_ms, part in self.assistant.speak_parts(text):
                    total += part_ms or 0
                    if not sent:
                        self.line(role, text, url, part_ms, ui, more=True, part=part); sent, line_id = True, self.chat_id
                    else:
                        self.hub.broadcast(json.dumps({"t": "voice", "of": line_id, "role": role, "audio": url, "ms": part_ms, "text": part}))
            except Exception:
                log.exception("speech synthesis failed")
            if not sent:
                self.line(role, text, None, 0, ui, expect=expect)
            else:
                self.hub.broadcast(json.dumps({"t": "voice", "of": line_id, "role": role, "last": True, "expect": expect}))
        if role != "guide" or expect:
            self.set_state("speaking")
            asyncio.get_running_loop().call_later(max(0.6, total / 1000), lambda: self.state == "speaking" and self.set_state("idle"))

    async def answer(self, client, text, source):
        generation = self.context_generation
        overheard = source == "handsfree"
        if not overheard:
            self.line("user", text, source=client.device)
        if not self.assistant:
            self.line("assistant", "The assistant is not available on this site workstation.")
            return
        self.busy = True
        self.set_state("thinking")
        try:
            # the answer's words first; its voice is then streamed sentence by sentence (say())
            streaming = hasattr(self.assistant, "speak_parts")
            reply = await self.assistant.ask(text, source, speak=False) if streaming else await self.assistant.ask(text, source)
            if generation != self.context_generation:
                self.set_state("idle")
                return
            if self.field(reply, "intent") == "ignored":
                log.info("hands-free: not for the assistant, ignored: %r", text)
                self.set_state("idle")
                return
            if overheard:
                self.line("user", text, source=client.device)
            for command in self.field(reply, "commands", []) or []:
                if generation != self.context_generation: return
                self.hub.tell_unity(command)
                await asyncio.sleep(0.12)
            if generation == self.context_generation: await self.say(reply, "assistant")
        except Exception:
            log.exception("assistant.ask failed")
            self.line("assistant", "I could not process that. Please try again.")
            self.set_state("idle")
        finally:
            self.busy = False

    async def heard(self, client, pcm, rate):
        handsfree = getattr(client, "mic_mode", "hold") == "auto"
        if not self.assistant or len(pcm) < rate * 2 * 0.35:      # under a third of a second: a slip of the finger
            self.set_state("idle")
            return
        self.set_state("thinking")
        try:
            started = time.time()
            text = (await self.assistant.transcribe(pcm, rate) or "").strip()
            log.info("heard from %s in %.2f s (%.1f s of audio%s): %r", client.device, time.time() - started, len(pcm) / 2 / rate, ", hands-free" if handsfree else "", text)
        except Exception:
            log.exception("transcription failed"); text = ""
        if not text:
            if not handsfree:      # an open microphone that heard nothing simply closes
                self.line("assistant", "I did not catch that. Tap the grip and speak again.")
            self.set_state("idle")
            return
        await self.answer(client, text, "handsfree" if handsfree else "voice")

    # ---------- the operator's line of sight, for the wall display ----------
    def relay_head(self, sender, message):
        text = json.dumps(message)
        for c in self.hub.clients:
            if c is not sender and c.kind != "headset":
                c.offer(text)

    # ---------- reports ----------
    def mission(self, mission_id):
        if not self.recorder:
            return None
        if mission_id in ("current", "latest"):
            mission = self.recorder.current()
            if mission:
                return mission
            listed = self.recorder.list_missions()
            return self.recorder.get(listed[0]["id"]) if listed else None
        return self.recorder.get(mission_id)

    async def missions(self, request):
        return web.json_response(self.recorder.list_missions() if self.recorder else [])

    async def report_page(self, request):
        name = request.match_info["name"]
        pdf = name.endswith(".pdf")
        mission = self.mission(name[:-4] if pdf else name)
        if not mission:
            return web.Response(status=404, text="No mission has been recorded yet. Start a patrol, then open the report again.")
        assets = self.web / "assets"
        try:
            if not pdf:
                return web.Response(text=self.report.render_html(mission, self.snapshots_dir, assets), content_type="text/html")
            out = self.reports_dir / ("%s.pdf" % mission.get("id", "mission"))
            await self.report.render_pdf(mission, out, self.snapshots_dir, assets)
            return web.FileResponse(out, headers={"Content-Disposition": 'inline; filename="%s"' % out.name})
        except Exception as error:
            log.exception("report rendering failed")
            return web.Response(status=500, text="The report could not be produced: %s" % error)
