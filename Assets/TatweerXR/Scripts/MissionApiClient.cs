using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

namespace Tatweer.XR
{
    public class MissionApiClient : MonoBehaviour
    {
        [Serializable] private class IncidentPacket
        {
            public string scenario, asset_id, title, severity, description, source;
            public bool simulated;
            public float px, py, pz;
        }
        [Serializable] private class IncidentReply { public string id; }
        [Serializable] private class TeleopPacket
        {
            public string mode="live";
            public float linear, angular;
            public bool deadman;
            public string session_id;
        }
        public TatweerXRConfig Config { get; private set; }
        public string LastIncidentId { get; private set; }
        public string Status { get; private set; } = "Ready (simulation)";
        private float nextTeleopAt;
        private bool teleopRequestInFlight;

        private void Awake() { Config = TatweerXRConfig.Load(); }
        private string Api(string path) { return Config.baseUrl.TrimEnd('/') + path; }
        private UnityWebRequest NewJsonRequest(string route, string method, string json)
        {
            var req = new UnityWebRequest(Api(route), method);
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader("Content-Type", "application/json");
            req.SetRequestHeader("X-Tatweer-Token", Config.apiToken);
            req.timeout = 3;
            return req;
        }
        public void CreateFinding(InspectTarget item, Action<bool> done)
        {
            StartCoroutine(CreateFindingRoutine(item, done));
        }
        private IEnumerator CreateFindingRoutine(InspectTarget item, Action<bool> done)
        {
            Vector3 p = item.transform.position;
            var packet = new IncidentPacket { scenario = item.scenarioId, asset_id=item.assetId,
                title=item.findingTitle, severity=item.severity, description=item.description,
                source="unity_simulation", simulated=true, px=p.x, py=p.y, pz=p.z };
            using (var req = NewJsonRequest("/api/incidents", "POST", JsonUtility.ToJson(packet)))
            {
                yield return req.SendWebRequest();
                bool ok = req.result == UnityWebRequest.Result.Success;
                if (ok)
                {
                    var reply = JsonUtility.FromJson<IncidentReply>(req.downloadHandler.text);
                    LastIncidentId = reply == null ? "" : reply.id;
                    Status = "Finding uploaded: " + item.assetId;
                }
                else Status = "Backend offline: " + req.error;
                done?.Invoke(ok);
            }
        }
        public void UploadSimulationScreenshot(Action<bool> done)
        {
            if (string.IsNullOrEmpty(LastIncidentId)) { Status = "Inspect target before snapshot"; done?.Invoke(false); return; }
            StartCoroutine(ScreenshotRoutine(LastIncidentId, done));
        }
        private IEnumerator ScreenshotRoutine(string incidentId, Action<bool> done)
        {
            yield return new WaitForEndOfFrame();
            // Simulation view only. This does not capture a robot-mounted camera or Quest passthrough.
            Texture2D tx = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
            tx.ReadPixels(new Rect(0, 0, Screen.width, Screen.height), 0, 0);
            tx.Apply();
            byte[] png = tx.EncodeToPNG();
            Destroy(tx);
            using (var req = new UnityWebRequest(Api("/api/incidents/" + incidentId + "/evidence"), "POST"))
            {
                req.uploadHandler = new UploadHandlerRaw(png);
                req.downloadHandler = new DownloadHandlerBuffer();
                req.SetRequestHeader("Content-Type", "image/png");
                req.SetRequestHeader("X-Tatweer-Token", Config.apiToken);
                req.timeout = 8;
                yield return req.SendWebRequest();
                bool ok = req.result == UnityWebRequest.Result.Success;
                Status = ok ? "Simulated evidence captured" : "Screenshot failed: " + req.error;
                done?.Invoke(ok);
            }
        }
        public void SendLiveInput(float linear, float angular, bool deadman)
        {
            if (Time.unscaledTime < nextTeleopAt || teleopRequestInFlight) return;
            nextTeleopAt = Time.unscaledTime + 0.10f; // 10 Hz desired; robot watchdog still required
            StartCoroutine(TeleopRoutine(linear, angular, deadman));
        }
        private IEnumerator TeleopRoutine(float linear, float angular, bool deadman)
        {
            teleopRequestInFlight = true;
            var input = new TeleopPacket {linear=linear, angular=angular, deadman=deadman, session_id=Config.sessionId};
            using (var req = NewJsonRequest("/api/teleop/input", "POST", JsonUtility.ToJson(input)))
            {
                req.timeout=1;
                yield return req.SendWebRequest();
                if (req.result != UnityWebRequest.Result.Success)
                    Status = "Live command blocked/offline (expected until authorized)";
            }
            teleopRequestInFlight = false;
        }
        public void RequestStop() { if (isActiveAndEnabled && gameObject.activeInHierarchy) StartCoroutine(StopRoutine()); }
        private IEnumerator StopRoutine()
        {
            using (var req = NewJsonRequest("/api/teleop/stop", "POST", "{}"))
            {
                req.timeout=1;
                yield return req.SendWebRequest();
            }
        }
        private void OnDisable() { /* Remote watchdog stops robot on lost input. */ }
    }
}
