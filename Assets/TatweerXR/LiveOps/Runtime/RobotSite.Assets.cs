using System;
using System.Collections.Generic;
using System.Globalization;
using TatweerXR.Showcase8;
using UnityEngine;
using UnityEngine.AI;

namespace TatweerXR.LiveOps
{
    // Asset layer of the remote site: every instrument of the v8 catalogue is monitored live, any object the camera
    // sees can be selected, and each asset carries its own inspections, logbook and maintenance work order.
    public sealed partial class RobotSite
    {
        sealed class Asset
        {
            public Instrument profile;
            public int stop = -1;                 // index into stops for catalogue instruments, -1 for scenery
            public Renderer renderer;
            public Vector3 anchor;
            public bool serviced, flagged;
            public int order;                     // 0 none, 1 diagnosed, 2 in service, 3 awaiting verification, 4 verified
            public float orderTimer;
            public string orderId = "", note = "", inspected = "";
            public int inspections, photos;
            public readonly List<string> log = new List<string>();
            public readonly float[] trend = new float[32];
            public int trendCount;
            public bool Instrument => stop >= 0;
        }

        static readonly string[] OrderText = { "No work order", "Diagnosed · service required", "Service in progress", "Serviced · awaiting robot verification", "Verified · work order closed" };

        Asset[] assets;
        readonly Dictionary<string, Asset> scenery = new Dictionary<string, Asset>();
        EquipmentPicker picker;
        Asset selected;
        bool selectedByRobot;   // the robot opened this card itself (a finding, an alert); the operator did not pick it
        int selectionSerial, orderSerial, routeCount;
        float trendClock;
        bool errand;
        Asset errandTarget;

        void BuildAssets()
        {
            // The v8 picker tests the real mesh triangles, so anything visible can be selected, with or without a collider.
            Transform district = null;
            foreach (var root in gameObject.scene.GetRootGameObjects())
                if (root.name.EndsWith(" environment")) district = root.transform;
            try { if (district) picker = new EquipmentPicker(district, catalog.instruments); }
            catch (Exception error) { Debug.LogWarning("Live Ops: asset selection is limited to the catalogue. " + error.Message); }

            assets = new Asset[stops.Length];
            for (int i = 0; i < stops.Length; i++)
            {
                var found = GameObject.Find(stops[i].id);
                assets[i] = new Asset { profile = stops[i], stop = i, renderer = found ? found.GetComponent<Renderer>() : null, anchor = stopAim[i] };
            }
            ResetAssets();
        }

        void ResetAssets()
        {
            foreach (var asset in assets)
            {
                asset.serviced = asset.flagged = false; asset.order = 0; asset.orderTimer = 0;
                asset.orderId = asset.note = asset.inspected = ""; asset.inspections = asset.photos = 0; asset.trendCount = 0;
                asset.log.Clear();
                if (!string.IsNullOrEmpty(asset.profile.prior)) asset.log.Add("Earlier · " + asset.profile.prior);
            }
            scenery.Clear(); selected = null; selectionSerial++; orderSerial = 0; errand = false;
            degradeClock = 0; degrading = false;
        }

        static string Clock() => DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture);

        static void Log(Asset asset, string text)
        {
            asset.log.Add(Clock() + " · " + text);
            if (asset.log.Count > 40) asset.log.RemoveAt(0);
        }

        bool IncidentLive(int stop) => stop == incidentIndex && alert.active && alert.state != "RESOLVED";

        // Live simulated channel of an instrument. The asset under an active alert reports the alert's own measurement.
        float Live(int stop)
        {
            if (IsGitex && stops[stop].Measured) return Gauge();
            if (IncidentLive(stop)) return incidentValue;
            if (IsIncidentAsset(stop)) return (assets[stop].serviced ? Script.incident.resolved : Degraded()) + Noise(stop);
            if (!stops[stop].Measured) return 0;
            float value = (assets[stop].serviced ? stops[stop].serviced : stops[stop].initial) + Noise(stop);
            return stops[stop].unit == "%" ? Mathf.Clamp(value, 0, 100) : value;
        }

        string LiveText(int stop) => IncidentLive(stop) ? Value(incidentValue, Script.incident.unit) : FormatOf(stop, Live(stop));

        int StatusOf(int stop) => IncidentLive(stop) ? 2 : !MeasuredAt(stop) || InBand(stop, Live(stop)) ? 0 : 1;

        // ---------------------------------------------------------------- what each instrument measures
        // The incident's asset is watched on the incident's own metric for the whole mission (the bearing, the generator
        // enclosure, the engine bay), so its reading, band and trend stay one continuous series from first sample to alarm.

        bool IsIncidentAsset(int stop) => stop == incidentIndex && Script.incident != null;
        bool MeasuredAt(int stop) => IsIncidentAsset(stop) || stops[stop].Measured;
        string MetricOf(int stop) => IsIncidentAsset(stop) ? Script.incident.metric : stops[stop].metric;
        string UnitOf(int stop) => IsIncidentAsset(stop) ? Script.incident.unit : stops[stop].unit;
        float MinOf(int stop) => IsIncidentAsset(stop) ? IncidentBandMin : stops[stop].minimum;
        float MaxOf(int stop) => IsIncidentAsset(stop) ? Script.incident.limit : stops[stop].maximum;
        bool InBand(int stop, float value) => value >= MinOf(stop) && value <= MaxOf(stop);
        string FormatOf(int stop, float value) => MeasuredAt(stop) ? value.ToString("0.0", Culture) + " " + UnitOf(stop) : "Visual only";
        string RangeOf(int stop) => MeasuredAt(stop) ? MinOf(stop).ToString("0.#", Culture) + "–" + MaxOf(stop).ToString("0.#", Culture) + " " + UnitOf(stop) : "Visual only";
        float IncidentBandMin => Script.incident.metric == stops[incidentIndex].metric ? stops[incidentIndex].minimum : Script.incident.bandMin;

        // Sensor noise: a slow wander over tens of seconds and a little faster jitter, about 1 % of the band. No drift.
        float Noise(int stop)
        {
            float span = Mathf.Max(.025f, (MaxOf(stop) - MinOf(stop)) * .012f), t = Time.time, seed = stop * 7.31f + 3.1f;
            float slow = (Mathf.PerlinNoise(t * .05f, seed) - .5f) * 2f, fast = (Mathf.PerlinNoise(t * .9f, seed + 11f) - .5f) * 2f;
            return span * (slow * .8f + fast * .35f);
        }

        // The incident's asset degrades before its alarm (section 8 of docs/protocol.md), shaped so the gateway's trend
        // forecast can warn first: it starts well inside its band (65 % of the way across, towards the edge it will cross)
        // and rises steadily from the mission start, about a quarter of its band a minute; it stays inside the band for
        // StayInBand seconds, then crosses the edge and eases onto a plateau just above it (a fifth of the way to the alarm
        // value, at most 15 % of the band), where it holds until the robot inspects it and raises the alarm.
        // An autonomous patrol reaches the asset about 99–111 s in (after its pre-departure checks), 20–35 s after the
        // crossing; a long manual mission sits on the plateau instead of climbing for minutes.
        const float StayInBand = 78f;
        float degradeClock;
        bool degrading;

        float Degraded()
        {
            var incident = Script.incident;
            bool rising = incident.value >= incident.limit;
            float edge = rising ? incident.limit : IncidentBandMin, far = rising ? IncidentBandMin : incident.limit;
            float start = far + .65f * (edge - far);
            float rate = (edge - start) / StayInBand;
            if (degradeClock <= StayInBand) return start + rate * degradeClock;
            float plateau = Mathf.Sign(rate) * Mathf.Min(Mathf.Abs(incident.value - edge) * .2f, Mathf.Abs(edge - far) * .15f);
            float settle = Mathf.Max(5f, Mathf.Abs(plateau / rate));   // the slope carries on smoothly through the edge
            return edge + plateau * (1 - Mathf.Exp(-(degradeClock - StayInBand) / settle));
        }

        // The clock starts with an autonomous patrol, or when the operator first drives (a robot waiting at the dock for an
        // operator watches nothing degrade).
        void UpdateDegradation(float dt)
        {
            if (incidentIndex < 0) return;
            if (!degrading && (distance > .3f || !manual) && phase != Phase.Standby && phase != Phase.Complete) degrading = true;
            if (degrading) degradeClock += dt;
            // The fault shows before the alarm: the vapour or smoke and the heat build with the reading.
            if (!alert.active) effectLevel = Mathf.Lerp(.1f, .5f, Mathf.Clamp01(degradeClock / StayInBand));
        }

        float RobotDistance(Asset asset) => Vector3.Distance(robot.position, asset.Instrument ? stopPoint[asset.stop] : asset.anchor);

        // ---------------------------------------------------------------- inspection results

        void RecordInspection(int stop, float value)
        {
            var asset = assets[stop];
            bool normal = InBand(stop, value);
            reading = FormatOf(stop, value);
            asset.inspections++; asset.inspected = Clock() + " · " + reading;
            string place = stop < routeCount ? "Checkpoint " + (stop + 1) + "/" + routeCount : "Asset check";
            if (normal)
            {
                verdict = "Within band " + RangeOf(stop);
                checkpoints[stop].s = asset.order == 4 ? 5 : 3; checkpoints[stop].v = reading;
                Log(asset, "Robot inspection · " + reading + " · within band");
                Node.Event("ok", place + " · " + stops[stop].label + " · " + MetricOf(stop) + " " + reading + " · normal");
            }
            else
            {
                verdict = "OUT OF BAND " + RangeOf(stop) + " · maintenance recommended";
                checkpoints[stop].s = 6; checkpoints[stop].v = reading;
                Log(asset, "Robot inspection · " + reading + " · outside " + RangeOf(stop));
                Node.Event("warn", place + " · " + stops[stop].label + " · " + MetricOf(stop) + " " + reading + " · out of band · work order recommended");
                if (selected == null) Select(asset, true);
            }
        }

        void AssetAlertRaised(int stop)
        {
            Log(assets[stop], "CRITICAL · " + Script.incident.title + " · " + alert.value);
            Select(assets[stop], true);
        }

        void AssetResolved(int stop)
        {
            var asset = assets[stop];
            asset.serviced = true; asset.order = 4;
            if (asset.orderId == "") asset.orderId = "WO-" + (++orderSerial).ToString("000", Culture);
            Log(asset, "Incident closed · verified at " + alert.value + " · " + Script.incident.resolvedNote);
        }

        // ---------------------------------------------------------------- operator commands

        void Select(Asset asset, bool byRobot = false)
        {
            if (selected == asset) { if (!byRobot) selectedByRobot = false; return; }
            selected = asset; selectedByRobot = byRobot; selectionSerial++;
            if (asset != null) asset.note = "";
        }

        public void Deselect() { Select(null); }

        // The operator pointed at the ptz picture: u and v run 0..1 from the top-left corner of that tile.
        public void Pick(float u, float v)
        {
            if (!Ready) return;
            PickRay(Cameras.Ptz.ViewportPointToRay(new Vector3(Mathf.Clamp01(u), 1 - Mathf.Clamp01(v), 0)));
        }

        // The operator pointed into the surround view: a nose-relative direction from the surround-view head.
        public void PickDirection(float azimuth, float elevation)
        {
            if (!Ready) return;
            float a = azimuth * Mathf.Deg2Rad, e = Mathf.Clamp(elevation, -89, 89) * Mathf.Deg2Rad;
            var direction = new Vector3(Mathf.Cos(e) * Mathf.Sin(a), Mathf.Sin(e), Mathf.Cos(e) * Mathf.Cos(a));
            PickRay(new Ray(Cameras.EyePosition, robot.TransformDirection(direction)));
        }

        void PickRay(Ray ray)
        {
            if (picker == null) return;
            var hit = picker.Pick(ray, 160f);
            if (hit == null) return;
            for (int i = 0; i < stops.Length; i++)
                if (stops[i].id == hit.profile.id) { Select(assets[i]); return; }
            if (!scenery.TryGetValue(hit.profile.id, out var asset))
            {
                asset = new Asset { profile = hit.profile, renderer = hit.equipment, anchor = hit.point };
                if (!string.IsNullOrEmpty(hit.profile.prior)) asset.log.Add("Earlier · " + hit.profile.prior);
                scenery[hit.profile.id] = asset;
            }
            asset.anchor = hit.equipment ? hit.equipment.bounds.center : hit.point;
            Select(asset);
        }

        public void SelectById(string id)
        {
            if (!Ready) return;
            for (int i = 0; i < stops.Length; i++)
                if (stops[i].id == id) { Select(assets[i]); return; }
        }

        public void InspectSelected()
        {
            if (!Ready || selected == null) return;
            var asset = selected;
            if (!asset.Instrument)
            {
                asset.inspections++; asset.inspected = Clock() + " · visual check";
                Log(asset, "Visual check by the operator · no defects noted");
                Node.Event("ok", "Visual check · " + asset.profile.label + " · no defects noted");
                Node.AutoEvidence("Visual check · " + asset.profile.label);
                asset.photos++;
                return;
            }
            if (phase == Phase.Alert && !(alert.state == "RESOLVED")) { asset.note = "Handle the active alert first."; return; }
            float gap = RobotDistance(asset);
            if (gap > 14f) { asset.note = "Robot is " + Mathf.RoundToInt(gap) + " m away. Press GO TO or drive closer."; return; }
            if (phase == Phase.Standby || phase == Phase.Complete) StartMissionKeepingSelection(asset);
            if (phase == Phase.Inspect && index == asset.stop && scan < 1) return;
            if (index != asset.stop && index < checkpoints.Length && checkpoints[index].s == 1) checkpoints[index].s = 0;
            CancelErrand();
            index = asset.stop;
            BeginInspect();
        }

        void StartMissionKeepingSelection(Asset asset)
        {
            StartMission();
            Select(asset);
        }

        public void FlagSelected()
        {
            if (!Ready || selected == null) return;
            selected.flagged = !selected.flagged;
            Log(selected, selected.flagged ? "Flagged for follow-up by the operator" : "Follow-up flag cleared");
            Node.Event(selected.flagged ? "warn" : "info", (selected.flagged ? "Flagged for follow-up · " : "Flag cleared · ") + selected.profile.label);
        }

        // Maintenance work order on the selected instrument: diagnose, service, verify.
        public void WorkOrder(string step)
        {
            if (!Ready || selected == null || !selected.Instrument) return;
            var asset = selected; var profile = asset.profile; asset.note = "";
            if (IncidentLive(asset.stop))
            {
                if (step == "diagnose") Acknowledge(); else if (step == "service") Dispatch();
                else asset.note = "The response crew is handling this incident.";
                return;
            }
            switch (step)
            {
                case "diagnose":
                    if (asset.order != 0 && asset.order != 4) break;
                    asset.order = 1; asset.orderId = "WO-" + (++orderSerial).ToString("000", Culture);
                    Log(asset, asset.orderId + " opened · diagnosis: " + profile.check);
                    Node.Event("ack", asset.orderId + " opened · " + profile.label + " · " + profile.check);
                    break;
                case "service":
                    if (asset.order == 0 || asset.order == 4) { WorkOrder("diagnose"); }
                    if (asset.order != 1) break;
                    asset.order = 2; asset.orderTimer = 9f;
                    Log(asset, "Service started · " + profile.task);
                    Node.Event("dispatch", asset.orderId + " · service started · " + profile.label + " · " + profile.task);
                    break;
                case "validate":
                    if (asset.order != 3) { asset.note = asset.order == 2 ? "Service is still in progress." : "Nothing to verify yet: diagnose and service first."; break; }
                    float gap = RobotDistance(asset);
                    if (gap > 12f) { asset.note = "The robot must be within 12 m to verify (" + Mathf.RoundToInt(gap) + " m now). Press GO TO."; break; }
                    float value = Live(asset.stop);
                    if (!InBand(asset.stop, value)) { asset.note = "Reading is still out of band. Service again."; asset.order = 1; break; }
                    string verified = FormatOf(asset.stop, value);
                    asset.order = 4; asset.inspections++; asset.inspected = Clock() + " · " + verified;
                    Log(asset, "Verified by robot at " + verified + " · " + asset.orderId + " closed");
                    Node.Event("ok", asset.orderId + " closed · " + profile.label + " verified at " + verified);
                    Node.AutoEvidence("Verification · " + profile.label + " · " + verified);
                    asset.photos++;
                    if (checkpoints[asset.stop].s == 6) { checkpoints[asset.stop].s = 5; checkpoints[asset.stop].v = verified; }
                    break;
            }
        }

        // Send the robot to the selected asset on its own, then hand control back.
        public void GoToSelected()
        {
            if (!Ready || selected == null || !agent.isOnNavMesh) return;
            if (phase == Phase.Alert && alert.state != "RESOLVED") { selected.note = "The robot is holding on the active alert."; return; }
            if (!manual) SetManual(true);
            Vector3 goal = selected.Instrument ? stopPoint[selected.stop] : OnNavMesh(selected.anchor, 8f);
            if (Vector3.Distance(robot.position, goal) < 1.2f) { selected.note = "The robot is already at this asset."; return; }
            if (phase == Phase.Standby || phase == Phase.Complete) StartMissionKeepingSelection(selected);
            errand = true; errandTarget = selected;
            agent.updateRotation = false; agent.isStopped = true; PlanRoute(goal);   // SteerAgent drives it
            speedCommand = turnCommand = 0;
            status = "Driving to " + selected.profile.label + " · touch the stick to take over";
            Node.Event("info", "Robot sent to " + selected.profile.label);
        }

        void CancelErrand()
        {
            if (!errand) return;
            errand = false;
            ClearRoute();
        }

        // Runs inside the manual drive update. Returns true while the errand owns the wheels.
        bool UpdateErrand()
        {
            if (!errand) return false;
            if (!manual || OperatorDriving()) { CancelErrand(); if (phase == Phase.Transit) status = ManualHint(); return false; }
            if (RouteRemaining > StopShort + .2f || speed > .25f) return true;
            var target = errandTarget;
            CancelErrand();
            if (target != null && target.Instrument && (phase == Phase.Transit || phase == Phase.Return) && checkpoints[target.stop].s < 3)
            {
                if (index != target.stop && checkpoints[index].s == 1) checkpoints[index].s = 0;
                index = target.stop; BeginInspect();
            }
            else if (phase == Phase.Transit) status = ManualHint();
            return false;
        }

        void AssetPhotographed(string evidenceId)
        {
            if (selected == null) return;
            selected.photos++;
            Log(selected, "Photo " + evidenceId + " attached");
        }

        // ---------------------------------------------------------------- per-frame upkeep and telemetry

        void UpdateAssets(float dt)
        {
            UpdateDegradation(dt);
            foreach (var asset in assets)
            {
                if (asset.order != 2) continue;
                asset.orderTimer -= dt;
                if (asset.orderTimer > 0) continue;
                asset.serviced = true; asset.order = 3;
                Log(asset, "Service complete · awaiting robot verification");
                Node.Event("dispatch", asset.orderId + " · service complete · " + asset.profile.label + " · send the robot to verify");
            }
            trendClock += dt;
            if (trendClock < 1f) return;
            trendClock = 0;
            for (int i = 0; i < assets.Length; i++)
            {
                var asset = assets[i];
                if (asset.trendCount == asset.trend.Length) { Array.Copy(asset.trend, 1, asset.trend, 0, asset.trend.Length - 1); asset.trendCount--; }
                asset.trend[asset.trendCount++] = Live(i);
            }
        }

        void Bearing(Vector3 point, out float azimuth, out float elevation, out float range)
        {
            // Nose-relative, seen from the surround-view head: the same frame the pano tile is drawn in.
            Vector3 local = robot.InverseTransformPoint(point) - Cameras.EyeLocal;
            azimuth = Mathf.DeltaAngle(0, Mathf.Atan2(local.x, local.z) * Mathf.Rad2Deg);
            elevation = Mathf.Atan2(local.y, new Vector2(local.x, local.z).magnitude) * Mathf.Rad2Deg;
            range = local.magnitude;
        }

        void FillAssets(StateMessage state)
        {
            state.route = routeCount;
            state.assets = new AssetBrief[assets.Length];
            for (int i = 0; i < assets.Length; i++)
            {
                var asset = assets[i];
                Bearing(asset.anchor, out float az, out float el, out float range);
                state.assets[i] = new AssetBrief
                {
                    id = stops[i].id, label = stops[i].label, value = LiveText(i), s = StatusOf(i), o = asset.order,
                    min = MeasuredAt(i) ? MinOf(i) : 0, max = MeasuredAt(i) ? MaxOf(i) : 0,
                    az = az, el = el, d = range, sel = selected == asset, flag = asset.flagged, x = asset.anchor.x, z = asset.anchor.z
                };
            }
            var card = new AssetCard();
            state.card = card;
            if (selected == null) return;
            var a = selected; var profile = a.profile;
            Bearing(a.anchor, out card.az, out card.el, out float distance);
            card.open = true; card.id = profile.id; card.label = profile.label; card.instrument = a.Instrument;
            card.check = profile.check ?? ""; card.task = profile.task ?? ""; card.note = a.note; card.inspected = a.inspected;
            card.inspections = a.inspections; card.photos = a.photos; card.flagged = a.flagged; card.dist = RobotDistance(a);
            int from = Mathf.Max(0, a.log.Count - 6);
            card.log = a.log.GetRange(from, a.log.Count - from).ToArray();
            card.logCount = a.log.Count;
            if (!a.Instrument)
            {
                card.metric = "Visual inspection"; card.value = a.inspections > 0 ? "Checked" : "Not checked"; card.band = "No instrument on this item";
                card.status = a.flagged ? 1 : 0; card.statusText = a.flagged ? "FLAGGED" : a.inspections > 0 ? "CHECKED" : "VISUAL ONLY";
                card.orderText = ""; return;
            }
            int stop = a.stop; bool critical = IncidentLive(stop);
            card.onRoute = stop < routeCount;
            card.metric = MetricOf(stop);
            card.unit = UnitOf(stop);
            card.v = Live(stop); card.value = LiveText(stop);
            card.min = MinOf(stop); card.max = MaxOf(stop);
            card.band = critical ? "limit " + Value(Script.incident.limit, Script.incident.unit) : RangeOf(stop);
            card.status = StatusOf(stop);
            card.statusText = critical ? "CRITICAL" : card.status == 1 ? "OUT OF BAND" : "NORMAL";
            card.order = critical ? (alert.state == "ACTIVE" ? 0 : alert.state == "ACKNOWLEDGED" ? 1 : 2) : a.order;
            card.orderId = a.orderId;
            card.orderText = critical ? "Incident response · " + alert.state : OrderText[a.order];
            card.eta = critical ? alert.eta : a.order == 2 ? Mathf.Ceil(a.orderTimer) : 0;
            card.scan = phase == Phase.Inspect && index == stop ? scan : 0;
            card.trend = new float[a.trendCount];
            Array.Copy(a.trend, card.trend, a.trendCount);
        }
    }
}
