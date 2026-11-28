using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    [Serializable]
    public sealed class Instrument
    {
        public string id, plate, label, metric, unit, check, task, prior;
        public float initial, minimum, maximum, serviced;
        public Vector3 landing, aim, plateFoot;
        public bool Measured => !string.IsNullOrEmpty(metric);
        public bool InRange(float value) => value >= minimum && value <= maximum;
        public string Format(float value) => Measured ? value.ToString("0.0", CultureInfo.InvariantCulture) + " " + unit : "Visual only";
        public string Range => Measured ? minimum.ToString("0.#", CultureInfo.InvariantCulture) + "–" + maximum.ToString("0.#", CultureInfo.InvariantCulture) + " " + unit : "Visual only";

        public float Sample(bool afterService, double seconds)
        {
            if (!Measured) return 0;
            float center = afterService ? serviced : initial;
            double oscillation = Math.Sin(seconds * .43 + id.Length) * .63 + Math.Sin(seconds * .17) * .37;
            float span = Math.Max(.025f, (maximum - minimum) * .012f);
            float result = center + (float)oscillation * span;
            return unit == "%" ? Mathf.Clamp(result, 0, 100) : result;
        }

        public void Validate()
        {
            if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(label) || !Measured ||
                minimum >= maximum || !InRange(serviced) || string.IsNullOrWhiteSpace(check) || string.IsNullOrWhiteSpace(task))
                throw new FormatException("Incomplete inspection profile " + id);
        }
    }

    [Serializable]
    public sealed class FieldEvent
    {
        public string id, observation, kind, utc, sector, asset, label, metric, unit, detail, status, image, sha256;
        public bool measured, simulated = true;
        public float reading, minimum, maximum;
        public Vector3 assetPosition, viewpoint, direction;
    }

    [Serializable]
    public sealed class InspectionRun
    {
        public int schema = 8;
        public string id, started, closed, source = "Unity simulation";
        public List<FieldEvent> events = new List<FieldEvent>();
    }

    [Serializable]
    public sealed class LiveView
    {
        public int schema = 8, revision;
        public string utc, run, sector, asset, label, metric, unit, status, detail, frameUtc, frameSector, quality, device;
        public bool measured, headset, refreshReported;
        public float p95Ms,p99Ms,latePercent;
        public float reading, minimum, maximum, frameMs, gpuMs, refreshHz;
        public Vector3 viewpoint, direction;
        public Instrument[] catalog;
        public float[] trend;
    }

    public static class FieldFiles
    {
        static FileStream writer;
        static string writerRoot;
        public static void AcquireWriter(string root)
        {
            if(writer!=null&&root==writerRoot)return;
            ReleaseWriter();Directory.CreateDirectory(root);
            writer=new FileStream(Path.Combine(root,"writer.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
            writerRoot=root;Application.quitting-=ReleaseWriter;Application.quitting+=ReleaseWriter;
        }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ReleaseWriter(){writer?.Dispose();writer=null;writerRoot=null;Application.quitting-=ReleaseWriter;}
        public static string Root
        {
            get
            {
#if UNITY_EDITOR
                string test = Environment.GetEnvironmentVariable("TATWEER_V8_TEST_ROOT");
                if (!string.IsNullOrEmpty(test)) return test;
#endif
                if (Application.platform == RuntimePlatform.LinuxEditor || Application.platform == RuntimePlatform.LinuxPlayer)
                    return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Personal), ".local", "share", "TatweerXR", "InspectionV8");
                return Path.Combine(Application.persistentDataPath, "InspectionV8");
            }
        }

#if UNITY_EDITOR_LINUX || (!UNITY_EDITOR && (UNITY_ANDROID || UNITY_STANDALONE_LINUX))
        [System.Runtime.InteropServices.DllImport("libc",EntryPoint="rename",SetLastError=true)]
        static extern int RenameFile(string source,string destination);
#endif
        static void ReplaceExisting(string source,string destination)
        {
#if UNITY_EDITOR_LINUX || (!UNITY_EDITOR && (UNITY_ANDROID || UNITY_STANDALONE_LINUX))
            if(RenameFile(source,destination)!=0)throw new IOException("Atomic journal replacement failed ("+
                System.Runtime.InteropServices.Marshal.GetLastWin32Error()+").");
#else
            File.Replace(source,destination,null);
#endif
        }
        public static void Write(string path, byte[] data)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            string temp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllBytes(temp, data);
                if (File.Exists(path)) ReplaceExisting(temp, path);
                else File.Move(temp, path);
            }
            finally { if (File.Exists(temp)) File.Delete(temp); }
        }

        public static void Text(string path, string text) => Write(path, Encoding.UTF8.GetBytes(text));
        public static string Utc() => DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture);
        public static string Digest(byte[] bytes)
        {
            using (var hash = SHA256.Create())
                return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }
    }

    public sealed class InspectionLedger
    {
        public InspectionRun Run { get; private set; }
        public string Folder => Path.Combine(root, "runs", Run.id);
        readonly string root;
        [Serializable] sealed class ReviewFile {public int schema;public string run;public List<FieldEvent> events;}
        string reviewRun; long reviewStamp; List<FieldEvent> reviewEvents=new List<FieldEvent>();
        public IEnumerable<FieldEvent> AllEvents()
        {
            var file=Path.Combine(root,"reviews",Run.id+".json");
            if(File.Exists(file))
            {
                long stamp=File.GetLastWriteTimeUtc(file).Ticks;
                if(reviewRun!=Run.id||reviewStamp!=stamp)
                {
                    var item=JsonUtility.FromJson<ReviewFile>(File.ReadAllText(file));
                    if(item!=null && item.run==Run.id && item.schema==8 && item.events!=null){
                        var ids=new HashSet<string>(Run.events.Where(e=>e.kind=="observation").Select(e=>e.id));
                        reviewEvents=item.events.FindAll(e=>e.kind=="review"&&ids.Contains(e.observation));reviewRun=Run.id;reviewStamp=stamp;}
                }
            }
            if(reviewRun==Run.id)return Run.events.Concat(reviewEvents).OrderBy(e=>e.utc,StringComparer.Ordinal);
            return Run.events;
        }
        public InspectionLedger(string directory)
        {
            root = directory;
            string runs = Path.Combine(root, "runs");
            Directory.CreateDirectory(runs);
            string active = Path.Combine(root, "active.txt");
            if (File.Exists(active))
            {
                string id = File.ReadAllText(active).Trim();
                if (!Guid.TryParseExact(id, "N", out _)) throw new InvalidDataException("Invalid active inspection ID.");
                var previous = JsonUtility.FromJson<InspectionRun>(File.ReadAllText(Path.Combine(runs, id, "journal.json")));
                if (previous == null || previous.id != id || previous.schema != 8 || previous.events == null)
                    throw new InvalidDataException("Invalid inspection journal.");
                if (string.IsNullOrEmpty(previous.closed)) Run = previous;
            }
            if (Run == null) NewRun();
        }

        void Save() => FieldFiles.Text(Path.Combine(Folder, "journal.json"), JsonUtility.ToJson(Run));
        void NewRun()
        {
            var previous = Run;
            Run = new InspectionRun { id = Guid.NewGuid().ToString("N"), started = FieldFiles.Utc() };
            try { Save(); FieldFiles.Text(Path.Combine(root, "active.txt"), Run.id); }
            catch { Run = previous; throw; }
        }

        public void Handover()
        {
            Export();
            string previous = Run.closed;
            Run.closed = FieldFiles.Utc();
            try { Save(); } catch { Run.closed = previous; throw; }
            NewRun();
        }

        public List<FieldEvent> History(string sector, string asset) =>
            AllEvents().Where(e => e.sector == sector && e.asset == asset).ToList();
        public FieldEvent Observation(string sector, string asset) =>
            Run.events.FindLast(e => e.sector == sector && e.asset == asset && e.kind == "observation");
        public bool Serviced(string sector, string asset) =>
            Run.events.Exists(e => e.sector == sector && e.asset == asset && e.kind == "service");
        public bool Has(string observation, string kind) =>
            Run.events.Exists(e => e.observation == observation && e.kind == kind);
        public FieldEvent Append(FieldEvent e)
        {
            if (!string.IsNullOrEmpty(Run.closed)) throw new InvalidOperationException("This visitor session is closed.");
            if (string.IsNullOrEmpty(e.id)) e.id = Guid.NewGuid().ToString("N");
            e.utc = FieldFiles.Utc();
            if (e.kind == "observation") e.observation = e.id;
            Run.events.Add(e);
            try { Save(); } catch { Run.events.RemoveAt(Run.events.Count - 1); throw; }
            return e;
        }

        public void Attach(FieldEvent observation, FieldEvent e, byte[] jpeg)
        {
            if (observation == null || observation.kind != "observation" || !Run.events.Contains(observation) ||
                observation.asset != e.asset || observation.sector != e.sector)
                throw new InvalidOperationException("Log this asset before taking a snapshot.");
            if (jpeg == null || jpeg.Length < 4 || jpeg[0]!=255 || jpeg[1]!=216) throw new InvalidDataException("Camera returned no JPEG.");
            e.id = Guid.NewGuid().ToString("N"); e.kind = "evidence"; e.observation = observation.id;
            e.image = "evidence/" + e.id + ".jpg"; e.sha256 = FieldFiles.Digest(jpeg);
            string path = Path.Combine(Folder, e.image);
            FieldFiles.Write(path, jpeg);
            try { Append(e); } catch { File.Delete(path); throw; }
        }

        public bool EvidenceIntact(FieldEvent observation)
        {
            var photos=Run.events.Where(e=>e.kind=="evidence" && e.observation==observation.id).ToList();
            if(photos.Count==0)return false;
            foreach(var photo in photos)
            {
                if(photo.sector!=observation.sector || photo.asset!=observation.asset ||
                   !Guid.TryParseExact(photo.id,"N",out _) || photo.image!="evidence/"+photo.id+".jpg")return false;
                string file=Path.Combine(Folder,photo.image);
                if(!File.Exists(file) || !string.Equals(FieldFiles.Digest(File.ReadAllBytes(file)),photo.sha256,StringComparison.OrdinalIgnoreCase))return false;
            }
            return true;
        }

        public string Export()
        {
            var csv = new StringBuilder("utc,scenario,asset,observation,event,reading,unit,status,details,evidence,sha256\r\n");
            var html = new StringBuilder("<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>Inspection report</title><style>body{font:16px system-ui;color:#153036;max-width:1020px;margin:4vw auto;padding:0 2em}article{border-top:1px solid #b6c8c9;padding:1em 0;break-inside:avoid}small{color:#45666a}img{max-width:min(100%,560px);display:block}h1{font-size:2.4em}p{line-height:1.45}@media print{button{display:none}}</style><h1>Tatweer XR inspection report</h1><p>Simulated field exercise · Visitor " + Run.id.Substring(0,8) + " · Started " + Run.started + "</p><button onclick='print()'>Print / save PDF</button>");
            int observed = Run.events.Count(e=>e.kind=="observation"), valid = Run.events.Count(e=>e.kind=="validation" && e.status=="Verified");
            html.Append("<p>"+observed+" observations · "+valid+" verified · "+Run.events.Count(e=>e.kind=="evidence")+" photographs</p>");
            foreach (var e in AllEvents())
            {
                string value = e.measured ? e.reading.ToString("0.00",CultureInfo.InvariantCulture) : "";
                var fields = new[]{e.utc,e.sector,e.asset,e.observation,e.kind,value,e.unit,e.status,e.detail,e.image,e.sha256};
                csv.AppendLine(string.Join(",", fields.Select(CsvCell)));
                html.Append("<article><small>"+E(e.utc)+" · "+E(e.sector)+" · "+E(e.asset)+"</small><h3>"+E(e.label)+" · "+E(e.kind)+"</h3><p>"+E(e.detail)+"</p><p>"+E(e.status)+" "+E(value)+" "+E(e.unit)+"</p>");
                if (e.measured) html.Append("<p>Reference "+E(e.minimum.ToString("0.##"))+" – "+E(e.maximum.ToString("0.##"))+" "+E(e.unit)+"</p>");
                html.Append("<small>Observation "+E(e.observation)+"</small>");
                if (!string.IsNullOrEmpty(e.image)) html.Append("<img src='"+E(e.image)+"' alt='Inspection evidence'><small>SHA-256 "+E(e.sha256)+"</small>");
                html.Append("</article>");
            }
            FieldFiles.Text(Path.Combine(Folder,"report.csv"),csv.ToString());
            string path = Path.Combine(Folder,"report.html");FieldFiles.Text(path,html.ToString());return path;
        }
        static string CsvCell(string value)
        {
            value=value??"";string trim=value.TrimStart();
            if(trim.Length>0 && "=+-@".IndexOf(trim[0])>=0)value="'"+value;
            return "\"" + value.Replace("\"","\"\"")+"\"";
        }
        static string E(string s) => WebUtility.HtmlEncode(s ?? "");
    }
}
