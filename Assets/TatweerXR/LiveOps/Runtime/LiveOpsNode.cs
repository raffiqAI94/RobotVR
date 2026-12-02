using System;
using System.Globalization;
using System.IO;
using TatweerXR.Gitex;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TatweerXR.LiveOps
{
    // The "robot at the remote site": owns the link to the gateway, forwards operator commands to the active site
    // and publishes video frames, telemetry and events. Lives for the whole run and survives site changes.
    [DefaultExecutionOrder(50)]
    public sealed class LiveOpsNode : MonoBehaviour
    {
        public static readonly string[] SceneNames = GitexCatalog.Extend(new[] { "ADNOC_InspectionV8", "CivilDefence_InspectionV8", "Police_InspectionV8" }, s => s.Scene);
        public static readonly string[] SiteIds = GitexCatalog.Extend(new[] { "adnoc", "civildefence", "police" }, s => s.Id);
        public static readonly string[] SiteNames = GitexCatalog.Extend(new[] { "UAE Oil Refinery", "Civil Defence Station", "Police Traffic District" }, s => s.Name);
        const string ScenePath = "Assets/TatweerXR/ShowcaseV8/Scenes/";
        static readonly DateTime Epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        static readonly CultureInfo Culture = CultureInfo.InvariantCulture;

        string host = "127.0.0.1";
        int controlPort = 9610, fps = 60, fpsCap = 60, panoSamples = 2;
        string quality = "std", dumpFolder;
        bool tour, loop, attract, deferredReadback, firstRowIsBottom = true, halfRateTiles = true, holdRate, throttled;
        float gazeAz, gazeEl = -5f, gazeAt = -10f;
        float autoAck = 30f, panoDetail = .8f, slowFor, steadyAfter, workMs, easyFor, retryAfter, backOff = 30f;
        const float RecoverWorkMs = 14.5f;   // smoothed frame work under which a 30 fps fall-back returns to 60 (see Update)

        GatewayLink link;
        FramePump pump;
        int pumpBytes;
        RobotSite site;
        RobotCameras cameras;
        bool siteSent, videoPending, loading;
        float videoRetry, videoAsked = -10, nextState, nextDump, smoothedFps = 30;
        int videoAskedBytes, videoAskedFps;
        long frameNumber;
        int clients, evidence;
        bool clientsKnown;
        bool panoFull;                 // the surround covers the full circle (section 7 of docs/protocol.md)
        int panoFullCameras = 4;   // 4 holds about 2 fps more than 5 on the shared GPU, with seams as clean   // the gateway has told us how many control rooms are connected since we (re)connected
        // Mission messages (events, evidence, reports) made while the gateway is unreachable are kept and sent when it is
        // back, after the site description, so the event log and the mission record have no gap across a gateway restart.
        readonly System.Collections.Generic.Queue<string> held = new System.Collections.Generic.Queue<string>();
        bool requireNeutralDrive;
        float driveStick, drivePacketAt;
        string pendingCaption, pendingNote;
        bool pendingAuto;
        GUIStyle label;

        public int EvidenceCount => evidence;
        // Remaster QA (dev checkout): capture and benchmark runs drive the node without a control room.
        public bool QaMode;                       // the robot does not hold for a missing control room
        public float LastWorkMs { get; private set; }
        public RobotSite Site => site;
        public RobotCameras Cams => cameras;
        public string Quality => quality;
        public int Fps => fps;
        public bool Streaming => pump != null && pump.Open;
        public bool Throttled => throttled;
        public long FrameNumber => frameNumber;
        public void LoadSiteForQa(string id) => LoadSite(id);
        public static double UnixMs() => (DateTime.UtcNow - Epoch).TotalMilliseconds;

        void Awake()
        {
            string[] args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length; i++)
            {
                string next = i + 1 < args.Length ? args[i + 1] : "";
                switch (args[i])
                {
                    case "-liveopsHost": host = next; break;
                    case "-liveopsPort": int.TryParse(next, out controlPort); break;
                    case "-liveopsFps": int.TryParse(next, out fpsCap); break;   // upper limit; each preset has its own rate
                    case "-liveopsQuality": if (next == "ultra" || next == "std" || next == "low" || next == "vr") quality = next; break;
                    case "-liveopsFlip": firstRowIsBottom = next != "0"; break;
                    case "-liveopsPanoDetail": float.TryParse(next, NumberStyles.Float, Culture, out panoDetail); break;
                    case "-liveopsPanoSamples": int.TryParse(next, out panoSamples); break;
                    case "-liveopsFullRateTiles": halfRateTiles = false; break;
                    case "-liveopsHoldRate": holdRate = true; break;             // never fall back to 30 fps by itself
                    case "-liveopsPanoFull": int.TryParse(next, out panoFullCameras); break;   // cameras for the full circle: 4 or 5
                    case "-liveopsPano": panoFull = next == "full"; break;
                    case "-liveopsDump": dumpFolder = next; break;
                    case "-liveopsAttract": attract = loop = true; break;   // unattended: patrol, handle the incident, repeat
                    case "-liveopsTour": tour = true; break;
                    case "-liveopsDeferredReadback": deferredReadback = true; break;
                    case "-liveopsCapture": case "-liveopsBench": QaMode = true; break;
                }
            }
            fpsCap = Mathf.Clamp(fpsCap, 10, 60);
            panoDetail = Mathf.Clamp(panoDetail, .4f, 1.2f); panoSamples = panoSamples >= 4 ? 4 : panoSamples >= 2 ? 2 : 1;
            autoAck = attract ? 30f : 0f;   // with an operator present the alert waits for a human decision
            Application.runInBackground = true;
            QualitySettings.vSyncCount = 0;
            ApplyRate();
            link = new GatewayLink(host, controlPort);
            if (QaMode) gameObject.AddComponent<RemasterCapture>();
            int review = Array.IndexOf(args,"-gitexReview");
            if (review >= 0 && review+1 < args.Length) {
                QaMode=true; gameObject.AddComponent<GitexReview>().Folder=args[review+1];
            }
            if (!Application.isBatchMode)
            {
                var screen = new GameObject("LiveOps local display").AddComponent<Camera>();
                screen.transform.SetParent(transform, false);
                screen.clearFlags = CameraClearFlags.SolidColor; screen.backgroundColor = Color.black; screen.cullingMask = 0; screen.depth = -100;
            }
            if (SystemInfo.graphicsDeviceName.ToLowerInvariant().Contains("llvmpipe"))
                Debug.LogWarning("Live Ops is rendering in software. Start the robot node with -force-vulkan to use the GPU.");
            Debug.Log("Tatweer Live Ops robot node started · gateway " + host + ":" + controlPort + " · " + SystemInfo.graphicsDeviceType + " · " + SystemInfo.graphicsDeviceName);
        }

        public void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            loading = false; site = null; cameras = null; siteSent = false;
            var asset = Resources.Load<TextAsset>("LiveOps/" + scene.name);
            if (!asset) { Debug.Log("Live Ops: scene " + scene.name + " has no site script. Waiting for a site scene."); return; }
            var script = JsonUtility.FromJson<SiteScript>(asset.text);
            var holder = new GameObject("LiveOps site");
            SceneManager.MoveGameObjectToScene(holder, scene);
            site = holder.AddComponent<RobotSite>();
            site.Loop = loop; site.AutoAck = autoAck; site.OperatorStart = !attract;
            site.Init(this, script);
        }

        // Stream presets. Frame: the surround view on top, full width; below it the ptz tile with the thermal and overwatch
        // tiles beside it. Sizes keep every preset inside H.264 level 5.2, which headsets decode in hardware:
        // that is why ultra runs at 30 frames a second (this renderer does not hold 60 at that size anyway).
        // vr: for a headset session. A sharp focus window (160 x 64° at 22 px/°, about the headset's own density) follows the
        // operator's head; the surround tile is small and only fills the rest (see RobotCameras.ConfigureFocus). 30 frames a
        // second: the headset turns the view itself at its own rate, so the stream spends its budget on sharpness (measured
        // on the shared GPU: 20-24 ms of work a frame at this size, std 14-16 ms).
        struct StreamPreset { public int width, height, pano, ptz, side, rate, kbps, focusW, focusH; }

        StreamPreset Preset()
        {
            if (quality == "vr") return new StreamPreset { width = 3840, height = 2160, pano = 1834, ptz = 1280, side = 640, rate = 30, kbps = 26000, focusW = 3520, focusH = 1408 };
            if (quality == "ultra") return new StreamPreset { width = 3840, height = 2400, pano = 1440, ptz = 1664, side = 1088, rate = 30, kbps = 30000 };
            if (quality == "low") return new StreamPreset { width = 2304, height = 1440, pano = 864, ptz = 1024, side = 640, rate = 30, kbps = 8000 };
            return new StreamPreset { width = 2880, height = 1800, pano = 1080, ptz = 1280, side = 800, rate = 60, kbps = 18000 };
        }

        void ApplyRate()
        {
            int rate = Preset().rate;
            fps = Mathf.Min(rate, fpsCap);
            if (throttled) fps = Mathf.Min(fps, 30);
            Application.targetFrameRate = fps;
            slowFor = 0; steadyAfter = Time.unscaledTime + 8f;
        }

        public void ConfigureCameras(RobotCameras rig)
        {
            cameras = rig; cameras.Immediate = !deferredReadback; cameras.FirstRowIsBottom = firstRowIsBottom;
            cameras.PanoDetail = panoDetail; cameras.PanoSamples = panoSamples; cameras.HalfRateTiles = halfRateTiles;
            cameras.FullCameras = panoFullCameras == 5 ? 5 : 4; cameras.SetPano(panoFull);
            SiteLook.Profile = quality;   // remaster P5: rendering profile follows the stream preset
            var preset = Preset();
            if (quality == "vr") cameras.ConfigureFocus(preset.width, preset.height, preset.focusW, preset.focusH, preset.ptz, preset.side, preset.pano);
            else cameras.Configure(preset.width, preset.height, preset.pano, preset.ptz, preset.side);
            steadyAfter = Time.unscaledTime + 8f; slowFor = 0;
            if (pump != null && pump.Open && pumpBytes == cameras.FrameBytes) return;
            RequestVideo();
        }

        // Tells the gateway what is coming so it can start the encoder: raw NV12 frames, already upright.
        void RequestVideo(bool force = false)
        {
            // The same request again while the gateway is still starting the encoder would only restart it.
            if (!force && videoPending && pump == null && cameras && videoAskedBytes == cameras.FrameBytes && videoAskedFps == fps && Time.unscaledTime - videoAsked < 2f) return;
            pump?.Dispose(); pump = null; videoPending = false;
            if (!link.Connected || !cameras) return;
            videoAsked = Time.unscaledTime; videoAskedBytes = cameras.FrameBytes; videoAskedFps = fps;
            link.Send(VideoJson(false));
            videoPending = true; videoRetry = Time.unscaledTime + 5f;
        }

        // The video message. layoutOnly: the frame is unchanged and only the layout moved (the surround's coverage);
        // the gateway passes it on without restarting the encoder, and the stream carries on.
        string VideoJson(bool layoutOnly)
        {
            return "{\"t\":\"video\",\"w\":" + cameras.Width.ToString(Culture) + ",\"h\":" + cameras.Height.ToString(Culture) + ",\"fps\":" + fps.ToString(Culture)
                + ",\"kbps\":" + Preset().kbps.ToString(Culture) + ",\"pix\":\"nv12\",\"quality\":\"" + quality + "\""
                + (layoutOnly ? ",\"layoutOnly\":true" : "") + ",\"layout\":" + cameras.LayoutJson() + "}";
        }

        void Update()
        {
            smoothedFps = Mathf.Lerp(smoothedFps, 1f / Mathf.Max(.0001f, Time.unscaledDeltaTime), .05f);
            if (link.ConsumeConnected())
            {
                link.Send("{\"t\":\"hello\",\"app\":\"tatweer-robot-node\"}");
                siteSent = false; clientsKnown = false; pump?.Dispose(); pump = null;
                if (cameras) RequestVideo(true);
            }
            while (link.TryReceive(out string line))
            {
                try { Handle(JsonUtility.FromJson<Command>(line)); }
                catch (Exception error) { Debug.LogWarning("Live Ops command ignored: " + line + " · " + error.Message); }
            }
            // No control room: under manual control the robot holds position until an operator is back (see RobotSite.Safety).
            if (site) site.LinkLost = !QaMode && (!link.Connected || !clientsKnown || clients <= 0);
            if (!link.Connected || !site || !site.Ready) return;

            if (!siteSent)
            {
                var info = site.SiteInfo;
                info.siteIds = SiteIds; info.siteNames = SiteNames;
                link.Send(JsonUtility.ToJson(info));
                siteSent = true;
                while (held.Count > 0) link.Send(held.Dequeue());
            }
            // A lost encoder is restarted by the gateway's own watchdog, which then sends videoReady; ask only if that does not come.
            if (pump != null && pump.Failed) { pump.Dispose(); pump = null; videoPending = false; videoRetry = Time.unscaledTime + 2.5f; }
            if (pump == null && Time.unscaledTime > videoRetry) RequestVideo();

            // The GPU is shared. A rate that wanders between 40 and 60 looks worse than a steady 30: when the renderer
            // cannot hold the preset's rate for several seconds, settle on 30 and say so.
            if (!holdRate && !throttled && fps > 30 && pump != null && pump.Open && Time.unscaledTime > steadyAfter)
            {
                slowFor = smoothedFps < fps * .86f ? slowFor + Time.unscaledDeltaTime : Mathf.Max(0, slowFor - Time.unscaledDeltaTime * 2);
                if (slowFor > 6f)
                {
                    throttled = true; ApplyRate();
                    retryAfter = Time.unscaledTime + backOff; backOff = Mathf.Min(backOff * 2, 600f); easyFor = 0;
                    Event("info", "Renderer cannot hold " + Mathf.RoundToInt(smoothedFps) + "/60 fps on the shared GPU · stream set to a steady 30 fps");
                    RequestVideo();
                }
            }
            // And back: once a frame's work has fitted well inside a 60 fps frame for a while, the full rate returns.
            // Each fall-back doubles the wait before the next attempt, so the rate cannot flap.
            // Remaster: 14.5 ms (87 % of a 60 fps frame; was 13). The remastered sites hold 59-59.6 fps at the std preset
            // with 12.4-13.8 ms median work, far from the 51.6 fps fall-back; at 13 ms they never returned from a forced
            // fall-back (all-step11 recovery A/B: original back in 30-32 s, remaster not within 120 s at 13.4-13.9 ms).
            if (!holdRate && throttled && pump != null && pump.Open && Time.unscaledTime > retryAfter)
            {
                // Leaky like slowFor above: brief spikes on the shared GPU slow the count down instead of restarting it.
                easyFor = workMs < RecoverWorkMs ? easyFor + Time.unscaledDeltaTime : Mathf.Max(0, easyFor - Time.unscaledDeltaTime * 2);
                if (easyFor > 20f)
                {
                    throttled = false; ApplyRate();
                    Event("info", "GPU has headroom again (" + workMs.ToString("0.0", Culture) + " ms a frame) · stream back to " + fps + " fps");
                    RequestVideo();
                }
            }

            if (Time.unscaledTime >= nextState)
            {
                nextState = Time.unscaledTime + .1f;
                var state = site.BuildState();
                state.n = frameNumber; state.ts = UnixMs(); state.quality = quality; state.pano = panoFull ? "full" : "front"; state.rfps = Mathf.Round(smoothedFps); state.workMs = Mathf.Round(workMs * 10) / 10f;
                link.Send(JsonUtility.ToJson(state));
            }
        }

        void LateUpdate()
        {
            if (!site || !site.Ready || !cameras) return;
            double began = Time.realtimeSinceStartupAsDouble;
            if (cameras.FocusOn)
            {
                // The focus window is centred where the headset operator looks; without news for 2 s it settles straight ahead.
                bool fresh = Time.unscaledTime - gazeAt < 2f;
                cameras.FocusAz = fresh ? gazeAz : 0f; cameras.FocusEl = fresh ? gazeEl : -5f;
            }
            cameras.RenderFrame(Time.deltaTime);
            if (pump != null && pump.Open && cameras.FrameBytes == pumpBytes)
                cameras.Capture(pump, frameNumber, UnixMs(), site.Heading, site.Position.x, site.Position.z);
            frameNumber++;
            // What a frame costs: every camera, the atlas and the read-back, which waits for the GPU.
            LastWorkMs = (float)((Time.realtimeSinceStartupAsDouble - began) * 1000.0);
            workMs = Mathf.Lerp(workMs, LastWorkMs, .05f);

            if (pendingCaption != null)
            {
                string caption = pendingCaption; pendingCaption = null;
                byte[] jpg = cameras.Snapshot();
                if (jpg != null)
                {
                    evidence++;
                    site.NoteEvidence("E-" + evidence.ToString("000", Culture), pendingAuto);
                    Keep(JsonUtility.ToJson(new SnapshotMessage
                    {
                        id = "E-" + evidence.ToString("000", Culture), caption = caption, alert = site.ActiveAlertId ?? "",
                        ts = UnixMs(), jpg = Convert.ToBase64String(jpg), vision = site.Detect(), sim = site.CaptureContext(pendingNote)
                    }));
                    if (!pendingAuto) Event("evidence", "Evidence E-" + evidence.ToString("000", Culture) + " captured · " + caption);
                }
            }
            if (!string.IsNullOrEmpty(dumpFolder) && Time.unscaledTime > nextDump)
            {
                nextDump = Time.unscaledTime + 2f;
                try
                {
                    Directory.CreateDirectory(dumpFolder);
                    File.WriteAllBytes(Path.Combine(dumpFolder, "frame_ptz_" + frameNumber.ToString("000000", Culture) + ".jpg"), cameras.Snapshot(70));
                }
                catch (Exception error) { Debug.LogWarning("Live Ops dump failed: " + error.Message); dumpFolder = null; }
            }
        }

        void Handle(Command command)
        {
            if (command == null || string.IsNullOrEmpty(command.cmd)) return;
            switch (command.cmd)
            {
                case "videoReady":
                    if (!cameras) break;
                    pump?.Dispose();
                    pumpBytes = cameras.FrameBytes;
                    pump = new FramePump(link, host, (int)command.a, pumpBytes);
                    videoPending = false;
                    return;
                case "clients": clients = (int)command.a; clientsKnown = true; return;
                case "site": LoadSite(command.s); return;
                case "tour": tour = command.a > .5f; return;
            }
            if (loading || !site || !site.Ready) return;
            switch (command.cmd)
            {
                case "drive":
                    driveStick=Mathf.Abs(command.a)+Mathf.Abs(command.b);
                    if (driveStick < .05f || Time.unscaledTime-drivePacketAt>1) requireNeutralDrive=false;
                    drivePacketAt=Time.unscaledTime;
                    if (!requireNeutralDrive) site.Drive(command.a, command.b);
                    break;
                case "mode": site.SetManual(command.s == "manual"); break;
                case "ptz": site.PtzNudge(command.a, command.b, command.c); break;
                case "aim": site.Aim(command.a, command.b); break;
                case "centre": site.CentrePtz(); break;
                case "fov": site.SetFov(command.a); break;
                case "pick": site.Pick(command.a, command.b); break;
                case "pickdir": site.PickDirection(command.a, command.b); break;
                case "tune":   // look development and testing, not an operator control
                    if (command.s == "throttle")
                    {
                        // Test hook: behave as if the renderer had just fallen behind, to exercise the way back to the full rate.
                        throttled = true; ApplyRate(); retryAfter = Time.unscaledTime + 10f; easyFor = 0; RequestVideo();
                        Event("info", "Test · stream forced to a steady 30 fps");
                    }
                    else site.Tune(command.s, command.a, command.b, command.c);
                    break;
                case "look": case "reref": case "view": case "stereo": break;   // from control rooms older than the atlas stream
                case "gaze": gazeAz = command.a; gazeEl = command.b; gazeAt = Time.unscaledTime; break;   // the headset operator's head (from the gateway)
                case "select": if (string.IsNullOrEmpty(command.s)) site.Deselect(); else site.SelectById(command.s); break;
                case "inspect": site.InspectSelected(); break;
                case "flag": site.FlagSelected(); break;
                case "wo": site.WorkOrder(command.s); break;
                case "goto": site.GoToSelected(); break;
                case "pano":
                    bool full = command.s == "full";
                    if (full == panoFull || (command.s != "full" && command.s != "front")) break;
                    panoFull = full; cameras.SetPano(full);
                    if (pump != null && pump.Open) link.Send(VideoJson(true)); else RequestVideo(true);
                    Event("info", full ? "Surround view · full 360° around the robot" : "Surround view · front, as the operator sees it");
                    break;
                case "quality":
                    string wanted = command.s == "high" ? "ultra" : command.s;
                    if (wanted != "low" && wanted != "std" && wanted != "ultra" && wanted != "vr" || wanted == quality) break;
                    quality = wanted; SiteLook.Profile = quality; throttled = false; backOff = 30f; ApplyRate();
                    pump?.Dispose(); pump = null; ConfigureCameras(cameras);
                    // a = 1: switched by the gateway for a headset session; not an operator decision, so not in the site log.
                    if (command.a < .5f) Event("info", "Stream quality · " + quality + " · " + cameras.Width + "x" + cameras.Height + " @ " + fps + " fps");
                    else Debug.Log("Live Ops stream quality · " + quality + " (headset session) · " + cameras.Width + "x" + cameras.Height + " @ " + fps + " fps");
                    break;
                case "ack": site.Acknowledge(); break;
                case "dispatch": site.Dispatch(); break;
                case "review": site.CloseReviewedRun(); break;
                case "fixture": site.ResetFixture(command.s); break;
                case "playback": if (site.IsGitex) GitexClock.SetPlayback(command.a > 1); break;
                case "simSafety": if (site.IsGitex) site.GitexSafety(command.s); break;
                case "snapshot": pendingNote = command.s; pendingCaption = site.SnapshotCaption; pendingAuto = false; break;
                case "mission":
                    if (command.s == "pause") site.SetPaused(true);
                    else if (command.s == "resume") site.SetPaused(false);
                    else if (command.s == "dock") site.SendToDock();
                    else site.RestartMission();
                    break;
                case "incident":
                    if (command.s == "clear") site.ClearIncident(); else site.TriggerIncident();
                    break;
                case "loop": loop = site.Loop = command.a > .5f; break;
                case "autoack": autoAck = site.AutoAck = Mathf.Max(0, command.a); break;
            }
        }

        void LoadSite(string id)
        {
            if (loading) return;
            int current = site ? Array.IndexOf(SiteIds, site.Script.id) : -1;
            int wanted = id == "next" ? (current + 1) % SiteIds.Length : Array.IndexOf(SiteIds, id);
            if (wanted < 0) return;
            if (wanted == current) { if (site.Ready) site.RestartMission(); return; }
            requireNeutralDrive=driveStick>.05f && Time.unscaledTime-drivePacketAt<.8f;
            loading = true; pendingCaption = pendingNote = null;
            link.Send("{\"t\":\"switching\",\"id\":\"" + SiteIds[wanted] + "\",\"name\":\"" + SiteNames[wanted] + "\"}");
            string scene = SceneNames[wanted];
#if UNITY_EDITOR
            if (!Application.CanStreamedLevelBeLoaded(scene))
            {
                UnityEditor.SceneManagement.EditorSceneManager.LoadSceneAsyncInPlayMode((wanted < 3 ? ScenePath : GitexCatalog.ScenesPath) + scene + ".unity", new LoadSceneParameters(LoadSceneMode.Single));
                return;
            }
#endif
            SceneManager.LoadSceneAsync(scene);
        }

        public bool TourNext()
        {
            if (!tour) return false;
            LoadSite("next");
            return true;
        }

        public void Event(string level, string text)
        {
            Keep(JsonUtility.ToJson(new EventMessage { ts = UnixMs(), level = level, text = text }));
        }

        public void MissionStarted()
        {
            if (site && site.IsGitex && driveStick>.05f && Time.unscaledTime-drivePacketAt<.8f) requireNeutralDrive=true;
            evidence = 0; pendingCaption = pendingNote = null;
            string fixture = site.IsGitex ? ",\"simRun\":\"" + GitexClock.Run + "\"" : "";
            Keep("{\"t\":\"mission\",\"site\":\"" + site.Script.id + "\"" + fixture + ",\"ts\":" + UnixMs().ToString("F0", Culture) + "}");
        }

        public void AutoEvidence(string caption) { pendingNote = null; pendingCaption = caption; pendingAuto = true; }

        public void Report(ReportMessage report) { Keep(JsonUtility.ToJson(report)); }

        // Sends a mission message now, or keeps it until the gateway is back (the oldest go first if many pile up).
        void Keep(string json)
        {
            if (link.Connected && siteSent) { link.Send(json); return; }
            held.Enqueue(json);
            while (held.Count > 120) held.Dequeue();
        }

        void OnGUI()
        {
            if (Application.isBatchMode) return;
            if (cameras && cameras.Preview)
                GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), cameras.Preview, ScaleMode.ScaleToFit, false);
            if (label == null) label = new GUIStyle(GUI.skin.label) { fontSize = 15, fontStyle = FontStyle.Bold };
            string text = "TATWEER ROBOT NODE  ·  " + (site ? site.Script.name : "no site")
                + "  ·  gateway " + (link.Connected ? "linked" : "offline")
                + "  ·  " + (pump != null && pump.Open ? "streaming " + cameras.Width + "x" + cameras.Height + " @ " + fps + " fps" : videoPending ? "encoder starting" : "not streaming")
                + "  ·  control room clients " + clients + "  ·  render " + Mathf.RoundToInt(smoothedFps) + " fps";
            if (site && site.Failure != null) text += "\n" + site.Failure;
            GUI.color = Color.black; GUI.Label(new Rect(13, 11, Screen.width, 60), text, label);
            GUI.color = new Color(.55f, 1f, .85f); GUI.Label(new Rect(12, 10, Screen.width, 60), text, label);
            GUI.color = Color.white;
        }

        void OnDestroy()
        {
            SceneManager.sceneLoaded -= OnSceneLoaded;
            pump?.Dispose(); link?.Dispose();
        }
    }

    public static class LiveOpsBootstrap
    {
        public const string EditorFlag = "TatweerXR.LiveOps.Play";

        // Live Ops only starts when asked for. The v8 visitor experience and the Quest build are unaffected.
        public static bool Requested()
        {
            if (Application.platform == RuntimePlatform.Android) return false;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "-liveops") >= 0) return true;
            if (Environment.GetEnvironmentVariable("TATWEER_LIVEOPS") == "1") return true;
#if UNITY_EDITOR
            if (UnityEditor.SessionState.GetBool(EditorFlag, false)) return true;
#endif
            return false;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        static void Launch()
        {
            if (!Requested()) return;
            var holder = new GameObject("Tatweer Live Ops node");
            UnityEngine.Object.DontDestroyOnLoad(holder);
            var node = holder.AddComponent<LiveOpsNode>();
            SceneManager.sceneLoaded += node.OnSceneLoaded;
        }
    }
}
