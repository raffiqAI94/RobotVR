using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Profiling;

namespace TatweerXR.LiveOps
{
    // Remaster QA driver (dev checkout only; starts only with -liveopsCapture or -liveopsBench).
    //
    //   -liveopsCapture <views.json> -liveopsCaptureOut <dir>
    //       For each site in the file: load it, let it settle, write nav.json (navigation fingerprint), render every
    //       fixed view at the given size through the stream's own grade, then put the robot at each listed stop and
    //       save the atlas source frame and the ptz tile. Writes manifest.json and quits.
    //   -liveopsBench <seconds> -liveopsBenchOut <file.json> [-liveopsQaSites adnoc,civildefence,police]
    //       For each site: wait for the stream to the gateway, start the autonomous patrol, record every frame
    //       (frame time, node work, CPU/GPU frame timing where available, draw calls, triangles) and write
    //       percentiles. Quits when done. Use with -liveopsHoldRate so the node does not change its own rate mid-run.
    [DefaultExecutionOrder(100)]
    public sealed class RemasterCapture : MonoBehaviour
    {
        [Serializable] public sealed class ViewSpec { public string id, label; public float[] pos; public float yaw, pitch, fov = 60; }
        [Serializable] public sealed class RobotSpec { public string id, stop, label, select; }   // select: operator selection (as the browser test)
        [Serializable] public sealed class SiteSpec { public string site; public ViewSpec[] views; public RobotSpec[] robot; }
        [Serializable] public sealed class CaptureSpec { public int width = 1920, height = 1080, warmupFrames = 180, settleFrames = 180; public SiteSpec[] sites; }

        static readonly CultureInfo C = CultureInfo.InvariantCulture;
        LiveOpsNode node;
        CaptureSpec spec;
        string outDir, benchOut, benchFrames, commit = "unknown";
        StreamWriter frames;
        float loadStarted, loadSeconds;
        float benchSeconds;
        string[] benchSites = { "adnoc", "civildefence", "police" };
        readonly StringBuilder manifest = new StringBuilder();
        readonly List<string> benchResults = new List<string>();

        // state machine
        int siteIndex = -1, robotIndex = -1, wait;
        string stage = "start";
        float stageStarted, benchStarted;
        readonly List<float> frameMs = new List<float>(), workMs = new List<float>(), cpuMs = new List<float>(), gpuMs = new List<float>();
        readonly List<long> drawCalls = new List<long>(), setPass = new List<long>(), triangles = new List<long>(), batches = new List<long>();
        ProfilerRecorder rDraw, rSetPass, rTris, rBatches;
        readonly FrameTiming[] timing = new FrameTiming[1];

        void Awake()
        {
            node = GetComponent<LiveOpsNode>();
            string[] args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length; i++)
            {
                string next = i + 1 < args.Length ? args[i + 1] : "";
                switch (args[i])
                {
                    case "-liveopsCapture": spec = JsonUtility.FromJson<CaptureSpec>(File.ReadAllText(next)); break;
                    case "-liveopsCaptureOut": outDir = next; break;
                    case "-liveopsBench": float.TryParse(next, NumberStyles.Float, C, out benchSeconds); break;
                    case "-liveopsBenchOut": benchOut = next; break;
                    case "-liveopsQaSites": benchSites = next.Split(','); break;
                    case "-liveopsBenchFrames": benchFrames = next; break;
                    case "-liveopsQaCommit": commit = next; break;
                }
            }
            if (spec != null && string.IsNullOrEmpty(outDir)) outDir = Path.Combine(Application.persistentDataPath, "remaster-capture");
            if (spec == null && benchSeconds <= 0) { Debug.LogError("Remaster QA: nothing to do"); enabled = false; return; }
            Debug.Log("Remaster QA: " + (spec != null ? "capture → " + outDir : "benchmark " + benchSeconds + " s per site → " + benchOut) + " · build " + commit);
            // Captures run on a fixed simulation clock (1/60 s per frame) so animated effects are repeatable.
            if (spec != null) Time.captureDeltaTime = 1f / 60f;
            if (!string.IsNullOrEmpty(benchFrames))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(benchFrames)));
                frames = new StreamWriter(benchFrames, false);
                frames.WriteLine("site,frame,frame_ms,work_ms,cpu_main_ms,cpu_render_ms,gpu_ms,draw_calls,setpass,triangles,batches");
            }
            manifest.Append("{\"unity\":\"").Append(Application.unityVersion).Append("\",\"gpu\":\"").Append(SystemInfo.graphicsDeviceName)
                .Append("\",\"api\":\"").Append(SystemInfo.graphicsDeviceType).Append("\",\"commit\":\"").Append(commit).Append("\",\"quality\":\"").Append(node.Quality).Append("\",\"fixedDeltaPerFrame\":").Append(spec != null ? "\"1/60\"" : "null").Append(",\"started\":\"").Append(DateTime.UtcNow.ToString("o", C)).Append("\",\"files\":[");
        }

        int SiteCount => spec != null ? spec.sites.Length : benchSites.Length;
        string SiteId(int i) => spec != null ? spec.sites[i].site : benchSites[i];
        void Go(string next) { stage = next; stageStarted = Time.realtimeSinceStartup; wait = 0; }
        float InStage => Time.realtimeSinceStartup - stageStarted;
        bool firstFile = true;

        void Note(string kind, string site, string id, string file, bool ok, string extra = "")
        {
            manifest.Append(firstFile ? "" : ",").Append("{\"kind\":\"").Append(kind).Append("\",\"site\":\"").Append(site).Append("\",\"id\":\"").Append(id)
                .Append("\",\"file\":\"").Append(file.Replace("\\", "/")).Append("\",\"ok\":").Append(ok ? "true" : "false").Append(extra).Append('}');
            firstFile = false;
        }

        void LateUpdate()
        {
            var site = node.Site;
            switch (stage)
            {
                case "start":
                    siteIndex = 0; loadStarted = Time.realtimeSinceStartup; Go("load"); break;

                case "load":
                    string want = SiteId(siteIndex);
                    if (site && site.Ready && site.Script.id == want && node.Cams) { loadSeconds = Time.realtimeSinceStartup - loadStarted; SeedEffects(); Go("warmup"); break; }
                    if (InStage > 120f) { Debug.LogError("Remaster QA: site " + want + " did not become ready"); Go("nextSite"); break; }
                    if ((!site || site.Script.id != want) && wait++ % 120 == 0) node.LoadSiteForQa(want);
                    break;

                case "warmup":
                    if (spec != null)
                    {
                        if (++wait < spec.warmupFrames) break;
                        CaptureSite(site); robotIndex = -1; Go("robot");
                    }
                    else
                    {
                        // Benchmark: wait for the stream to the encoder (up to 30 s), then start the patrol and record.
                        if (!node.Streaming && InStage < 30f) break;
                        site.SetManual(false);
                        Go("benchWarm");
                    }
                    break;

                case "robot":
                    var robots = spec.sites[siteIndex].robot;
                    if (robots == null || ++robotIndex >= robots.Length) { Go("nextSite"); break; }
                    var r = robots[robotIndex];
                    site.Deselect();      // each robot view starts without an operator selection
                    bool placed = r.stop == "dock" ? Dock(site) : site.PlaceForCapture(r.stop);
                    if (!placed) { Debug.LogWarning("Remaster QA: unknown stop " + r.stop); Go("robot"); break; }
                    if (!string.IsNullOrEmpty(r.select)) site.SelectById(r.select);
                    Go("robotSettle");
                    break;

                case "robotSettle":
                    // As the live node does: the AI vision runs about ten times a second, so its sight cache and its
                    // per-call exact-check budget behave as in operation when the capture's own Detect() runs.
                    if (wait % 6 == 0) site.Detect();
                    if (++wait < spec.settleFrames) break;
                    var rs = spec.sites[siteIndex].robot[robotIndex];
                    string dir = Path.Combine(outDir, site.Script.id);
                    string atlas = Path.Combine(dir, rs.id + "_atlas.png"), ptz = Path.Combine(dir, rs.id + "_ptz.png");
                    Note("robot-atlas", site.Script.id, rs.id, atlas, node.Cams.SaveAtlas(atlas), Pose(site) + ",\"exposure\":" + node.Cams.Exposure.ToString("0.###", C) + ",\"ptzGain\":" + node.Cams.PtzGain.ToString("0.###", C));
                    Note("robot-ptz", site.Script.id, rs.id, ptz, node.Cams.SavePtzTile(ptz), Pose(site));
                    // What the AI vision reports in this robot view (regression check: the remaster must not hide or add
                    // detections). The debug pass logs every blocked ray to the player log.
                    site.VisionDebug = true;
                    var seen = site.Detect();
                    var list = new StringBuilder();
                    foreach (var d in seen) list.Append(list.Length > 0 ? "," : "").Append("\"").Append(d.id).Append(':').Append(d.conf.ToString("0.00", C)).Append('"');
                    Note("robot-vision", site.Script.id, rs.id, "", true, ",\"detections\":[" + list + "]");
                    Go("robot");
                    break;

                case "benchWarm":
                    if (InStage < 8f) break;
                    StartRecorders(); benchStarted = Time.realtimeSinceStartup; Go("bench");
                    break;

                case "bench":
                    Sample();
                    if (Time.realtimeSinceStartup - benchStarted >= benchSeconds) { benchResults.Add(Summary(site)); StopRecorders(); Go("nextSite"); }
                    break;

                case "nextSite":
                    if (++siteIndex >= SiteCount) { Finish(); Go("done"); break; }
                    loadStarted = Time.realtimeSinceStartup; Go("load");
                    break;
            }
        }

        bool Dock(RobotSite site) { site.PlaceAtDock(); return true; }

        // Repeatable particle effects in captures: fixed seeds, restarted when the site is ready.
        void SeedEffects()
        {
            if (spec == null) return;
            foreach (var ps in FindObjectsByType<ParticleSystem>(FindObjectsSortMode.InstanceID))
            {
                ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
                ps.useAutoRandomSeed = false;
                ps.randomSeed = (uint)(ps.name.GetHashCode() & 0x7fffffff);
                ps.Play(true);
            }
        }

        static string Pose(RobotSite site)
        {
            var p = site.Position;
            return ",\"robot\":[" + p.x.ToString("0.00", C) + "," + p.y.ToString("0.00", C) + "," + p.z.ToString("0.00", C) + "],\"heading\":" + site.Heading.ToString("0.0", C);
        }

        void CaptureSite(RobotSite site)
        {
            string id = site.Script.id, dir = Path.Combine(outDir, id);
            Directory.CreateDirectory(dir);
            string nav = Path.Combine(dir, "nav.json");
            File.WriteAllText(nav, site.NavFingerprint());
            Note("nav", id, "nav", nav, true);
            var views = spec.sites[siteIndex].views;
            if (views == null) return;
            foreach (var v in views)
            {
                if (v.pos == null || v.pos.Length < 3) continue;
                string file = Path.Combine(dir, v.id + ".png");
                bool ok = node.Cams.CaptureView(new Vector3(v.pos[0], v.pos[1], v.pos[2]), Quaternion.Euler(v.pitch, v.yaw, 0), v.fov, spec.width, spec.height, file);
                Note("view", id, v.id, file, ok, ",\"fov\":" + v.fov.ToString("0.#", C) + ",\"w\":" + spec.width + ",\"h\":" + spec.height);
            }
        }

        // ---------------------------------------------------------------- benchmark

        void StartRecorders()
        {
            frameMs.Clear(); workMs.Clear(); cpuMs.Clear(); gpuMs.Clear(); drawCalls.Clear(); setPass.Clear(); triangles.Clear(); batches.Clear();
            rDraw = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Draw Calls Count");
            rSetPass = ProfilerRecorder.StartNew(ProfilerCategory.Render, "SetPass Calls Count");
            rTris = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Triangles Count");
            rBatches = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Batches Count");
        }

        void StopRecorders() { rDraw.Dispose(); rSetPass.Dispose(); rTris.Dispose(); rBatches.Dispose(); }

        void Sample()
        {
            float fm = Time.unscaledDeltaTime * 1000f, wm = node.LastWorkMs, cm = -1, cr = -1, gm = -1;
            frameMs.Add(fm);
            workMs.Add(wm);
            FrameTimingManager.CaptureFrameTimings();
            if (FrameTimingManager.GetLatestTimings(1, timing) == 1)
            {
                // main-thread time (the frame's own CPU work, without the wait for the next frame)
                if (timing[0].cpuMainThreadFrameTime > 0) { cm = (float)timing[0].cpuMainThreadFrameTime; cpuMs.Add(cm); }
                if (timing[0].cpuRenderThreadFrameTime > 0) cr = (float)timing[0].cpuRenderThreadFrameTime;
                if (timing[0].gpuFrameTime > 0) { gm = (float)timing[0].gpuFrameTime; gpuMs.Add(gm); }
            }
            if (rDraw.Valid) drawCalls.Add(rDraw.LastValue);
            if (rSetPass.Valid) setPass.Add(rSetPass.LastValue);
            if (rTris.Valid) triangles.Add(rTris.LastValue);
            if (rBatches.Valid) batches.Add(rBatches.LastValue);
            frames?.WriteLine(node.Site.Script.id + "," + node.FrameNumber + "," + fm.ToString("0.###", C) + "," + wm.ToString("0.###", C) + "," + cm.ToString("0.###", C) + "," + cr.ToString("0.###", C) + "," + gm.ToString("0.###", C)
                + "," + (rDraw.Valid ? rDraw.LastValue : -1) + "," + (rSetPass.Valid ? rSetPass.LastValue : -1) + "," + (rTris.Valid ? rTris.LastValue : -1) + "," + (rBatches.Valid ? rBatches.LastValue : -1));
        }

        static string Stats(List<float> values)
        {
            if (values.Count == 0) return "null";
            var sorted = new List<float>(values); sorted.Sort();
            float P(float q) => sorted[Mathf.Clamp(Mathf.CeilToInt(q * sorted.Count) - 1, 0, sorted.Count - 1)];
            double sum = 0; foreach (float v in values) sum += v;
            return "{\"n\":" + values.Count + ",\"mean\":" + (sum / values.Count).ToString("0.00", C) + ",\"p50\":" + P(.5f).ToString("0.00", C)
                + ",\"p95\":" + P(.95f).ToString("0.00", C) + ",\"p99\":" + P(.99f).ToString("0.00", C) + ",\"max\":" + sorted[sorted.Count - 1].ToString("0.00", C) + "}";
        }

        static string Stats(List<long> values)
        {
            var f = new List<float>(values.Count);
            foreach (long v in values) f.Add(v);
            return Stats(f);
        }

        string Summary(RobotSite site)
        {
            float duration = Time.realtimeSinceStartup - benchStarted;
            int over = 0; foreach (float v in frameMs) if (v > 1000f / 60f * 1.5f) over++;
            return "{\"site\":\"" + site.Script.id + "\",\"seconds\":" + duration.ToString("0.0", C) + ",\"frames\":" + frameMs.Count
                + ",\"fps\":" + (frameMs.Count / Mathf.Max(.001f, duration)).ToString("0.00", C) + ",\"targetFps\":" + node.Fps + ",\"quality\":\"" + node.Quality + "\""
                + ",\"streaming\":" + (node.Streaming ? "true" : "false") + ",\"throttled\":" + (node.Throttled ? "true" : "false")
                + ",\"framesOver25ms\":" + over + ",\"siteLoadSeconds\":" + loadSeconds.ToString("0.00", C)
                + ",\"allocatedMB\":" + (Profiler.GetTotalAllocatedMemoryLong() / 1048576).ToString(C) + ",\"reservedMB\":" + (Profiler.GetTotalReservedMemoryLong() / 1048576).ToString(C)
                + ",\"gfxDriverMB\":" + (Profiler.GetAllocatedMemoryForGraphicsDriver() / 1048576).ToString(C)
                + ",\"frameMs\":" + Stats(frameMs) + ",\"workMs\":" + Stats(workMs) + ",\"cpuMainThreadMs\":" + Stats(cpuMs) + ",\"gpuFrameMs\":" + Stats(gpuMs)
                + ",\"drawCalls\":" + Stats(drawCalls) + ",\"setPassCalls\":" + Stats(setPass) + ",\"triangles\":" + Stats(triangles) + ",\"batches\":" + Stats(batches)
                + ",\"startedUtc\":\"" + DateTime.UtcNow.AddSeconds(-duration).ToString("o", C) + "\",\"endedUtc\":\"" + DateTime.UtcNow.ToString("o", C) + "\"}";
        }

        void Finish()
        {
            if (spec != null)
            {
                manifest.Append("],\"finished\":\"").Append(DateTime.UtcNow.ToString("o", C)).Append("\"}");
                File.WriteAllText(Path.Combine(outDir, "manifest.json"), manifest.ToString());
                Debug.Log("Remaster QA: capture finished → " + outDir);
            }
            if (benchSeconds > 0 && !string.IsNullOrEmpty(benchOut))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(benchOut)));
                frames?.Flush(); frames?.Dispose(); frames = null;
                File.WriteAllText(benchOut, "{\"commit\":\"" + commit + "\",\"unity\":\"" + Application.unityVersion + "\",\"gpu\":\"" + SystemInfo.graphicsDeviceName + "\",\"api\":\"" + SystemInfo.graphicsDeviceType
                    + "\",\"frameTimingStats\":" + (FrameTimingManager.IsFeatureEnabled() ? "true" : "false") + ",\"sites\":[" + string.Join(",", benchResults) + "]}");
                Debug.Log("Remaster QA: benchmark finished → " + benchOut);
            }
            Application.Quit(0);
        }
    }
}
