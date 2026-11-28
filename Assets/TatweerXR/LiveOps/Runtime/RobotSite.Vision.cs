using System.Collections.Generic;
using UnityEngine;

namespace TatweerXR.LiveOps
{
    // The inspection camera's detector (section 8 of docs/protocol.md): what is in the ptz picture right now, with a box,
    // a label, a confidence and, for instruments, the live reading. The twin knows where everything is, so the detector is
    // simulated, but it only reports what the camera could actually see: in frame, not hidden behind something, and with a
    // confidence that falls for far, small or partly hidden things. Nothing is drawn into the video; clients draw the boxes.
    public sealed partial class RobotSite
    {
        sealed class Seen
        {
            public string id, kind, label;
            public int stop = -1;               // instrument behind it, for the reading
            public Renderer renderer;            // its own geometry, when it has a single renderer
            public Bounds fixedBounds;           // otherwise a box in the world
            public bool usesRenderer;
            public float baseConf;
        }

        readonly List<Seen> seeable = new List<Seen>();
        readonly List<VisionItem> detections = new List<VisionItem>();
        readonly Dictionary<string, Transform> selfRoots = new Dictionary<string, Transform>();
        readonly RaycastHit[] rayHits = new RaycastHit[24];
        readonly Dictionary<string, Vector2> sight = new Dictionary<string, Vector2>();   // id -> (visible share, when)
        int pickBudget, startAt;
        public bool VisionDebug;   // one detector pass logs every blocked ray (look development)
        Plane[] frustum = new Plane[6];
        float visionMs;

        const float TileLines = 720f;           // lines of the ptz tile at the standard preset: sizes are judged against it

        void BuildVision()
        {
            seeable.Clear();
            for (int i = 0; i < assets.Length; i++)
            {
                var a = assets[i];
                bool own = a.renderer && a.renderer.bounds.size.magnitude < 30f;
                seeable.Add(new Seen { id = stops[i].id, kind = "asset", label = stops[i].label, stop = i, renderer = own ? a.renderer : null, usesRenderer = own, fixedBounds = stopBounds[i], baseConf = .97f });
            }
            int people = 0, vehicles = 0;
            var assetRenderers = new HashSet<Renderer>();
            foreach (var a in assets) if (a.renderer) assetRenderers.Add(a.renderer);
            foreach (var filter in FindObjectsByType<MeshFilter>(FindObjectsSortMode.InstanceID))
            {
                var renderer = filter.GetComponent<Renderer>();
                if (!renderer || !renderer.enabled || !filter.gameObject.activeInHierarchy || assetRenderers.Contains(renderer)) continue;
                if (renderer.transform.IsChildOf(robot)) continue;
                string name = filter.name;
                if (name.Contains("Technician") || name.Contains("Specialist") || name.Contains("Officer"))
                    seeable.Add(new Seen { id = "PERSON-" + (++people), kind = "person", label = Words(name), renderer = renderer, usesRenderer = true, baseConf = .93f });
                else if (name.StartsWith("Fire_Engine") || name.Contains("Sedan"))
                    seeable.Add(new Seen { id = "VEHICLE-" + (++vehicles), kind = "vehicle", label = name.StartsWith("Fire_Engine") ? "Fire engine" : "Car", renderer = renderer, usesRenderer = true, baseConf = .95f });
                else if (name == "GaugeReadout")
                {
                    // A dial gauge: read as its own detection, tied to the instrument it belongs to.
                    int owner = -1; float nearest = 4f;
                    for (int i = 0; i < stops.Length; i++)
                    {
                        float gap = Vector3.Distance(renderer.bounds.center, stopAim[i]);
                        if (gap < nearest && MeasuredAt(i)) { nearest = gap; owner = i; }
                    }
                    if (owner >= 0)
                        seeable.Add(new Seen { id = "GAUGE-" + stops[owner].id, kind = "gauge", label = MetricOf(owner) + " gauge", stop = owner, renderer = renderer, usesRenderer = true, baseConf = .9f });
                }
            }
            selfRoots.Clear();
            Debug.Log("Live Ops vision: " + seeable.Count + " things it can recognise · " + people + " people · " + vehicles + " vehicles · "
                + FindObjectsByType<Collider>(FindObjectsSortMode.None).Length + " colliders for line of sight");
        }

        // "ProcessTechnician" -> "Process technician"
        static string Words(string name)
        {
            var text = new System.Text.StringBuilder();
            for (int i = 0; i < name.Length; i++)
            {
                char c = name[i];
                if (c == '_' || char.IsDigit(c)) break;
                if (i > 0 && char.IsUpper(c)) { text.Append(' '); text.Append(char.ToLowerInvariant(c)); }
                else text.Append(c);
            }
            return text.ToString();
        }

        // What the detector sees in the ptz picture now.
        public VisionItem[] Detect()
        {
            var watch = System.Diagnostics.Stopwatch.StartNew();
            detections.Clear();
            var camera = Cameras.Ptz;
            if (camera && seeable.Count > 0)
            {
                GeometryUtility.CalculateFrustumPlanes(camera, frustum);
                pickBudget = 4;
                startAt = (startAt + 1) % seeable.Count;   // a different thing gets the exact checks first each time
                for (int n = 0; n < seeable.Count; n++)
                {
                    var thing = seeable[(startAt + n) % seeable.Count];
                    if (thing.usesRenderer && (!thing.renderer || !thing.renderer.enabled || !thing.renderer.gameObject.activeInHierarchy)) continue;
                    Bounds box = thing.usesRenderer ? thing.renderer.bounds : thing.fixedBounds;
                    Consider(camera, thing.id, thing.kind, thing.label, box, thing.baseConf, 1f, thing.stop >= 0 ? LiveText(thing.stop) : "",
                        thing.stop >= 0 ? stops[thing.stop].id : null, thing.stop >= 0 ? stopBounds[thing.stop] : box);
                }
                if (effects != null && incidentIndex >= 0 && !(alert.active && alert.state == "RESOLVED"))
                {
                    float level = effects.Level, strength = Mathf.Clamp01((level - .15f) / .4f);
                    string asset = stops[incidentIndex].id;
                    // The thermal channel sees the hot spot once the fault has built up.
                    Bounds body = stopBounds[incidentIndex];
                    if (assets[incidentIndex].renderer) body.Encapsulate(assets[incidentIndex].renderer.bounds);
                    if (strength > .05f)
                        Consider(camera, "HOTSPOT-" + asset, "hotspot", "Hot spot · " + stops[incidentIndex].label, new Bounds(effects.HeatPoint, Vector3.one * .9f),
                            .95f, strength, LiveText(incidentIndex), asset, body);   // the heat shows on the asset's own surface
                    if (strength > .15f && effects.PlumeBounds(out var plume))
                    {
                        // The dense column above the source: the thin far end of the plume is not what the detector boxes.
                        var column = new Bounds(effects.HeatPoint + Vector3.up * 1.4f, new Vector3(2.4f, 3.2f, 2.4f));
                        float x0 = Mathf.Max(plume.min.x, column.min.x), y0 = Mathf.Max(plume.min.y, column.min.y), z0 = Mathf.Max(plume.min.z, column.min.z);
                        float x1 = Mathf.Min(plume.max.x, column.max.x), y1 = Mathf.Min(plume.max.y, column.max.y), z1 = Mathf.Min(plume.max.z, column.max.z);
                        if (x1 > x0 && y1 > y0 && z1 > z0)
                        {
                            plume.SetMinMax(new Vector3(x0, y0, z0), new Vector3(x1, y1, z1));
                            Consider(camera, (effects.Fire ? "SMOKE-" : "VAPOUR-") + asset, effects.Fire ? "smoke" : "vapour", effects.Fire ? "Smoke plume" : "Vapour plume",
                                plume, effects.Fire ? .9f : .86f, strength, "", asset, body);
                        }
                    }
                }
                detections.Sort((a, b) => b.conf.CompareTo(a.conf));
                if (detections.Count > 12) detections.RemoveRange(12, detections.Count - 12);
            }
            visionMs = (float)watch.Elapsed.TotalMilliseconds;
            VisionDebug = false;
            return detections.ToArray();
        }

        // selfId: an instrument whose own surfaces count as the thing (not as something in front of it); selfBounds: its body.
        void Consider(Camera camera, string id, string kind, string label, Bounds bounds, float baseConf, float strength, string value, string selfId, Bounds selfBounds)
        {
            Transform self = null;
            if (selfId != null && !selfRoots.TryGetValue(selfId, out self)) { var found = GameObject.Find(selfId); self = found ? found.transform : null; selfRoots[selfId] = self; }
            if (!GeometryUtility.TestPlanesAABB(frustum, bounds)) return;
            // The box: the bounds' corners as the camera sees them, kept to the picture.
            Vector3 c = bounds.center, e = bounds.extents;
            int n = 0;
            float x0 = float.MaxValue, y0 = float.MaxValue, x1 = float.MinValue, y1 = float.MinValue;
            for (int k = 0; k < 8; k++)
            {
                var p = camera.WorldToViewportPoint(c + new Vector3((k & 1) == 0 ? -e.x : e.x, (k & 2) == 0 ? -e.y : e.y, (k & 4) == 0 ? -e.z : e.z));
                if (p.z < .2f) continue;
                n++; x0 = Mathf.Min(x0, p.x); x1 = Mathf.Max(x1, p.x); y0 = Mathf.Min(y0, p.y); y1 = Mathf.Max(y1, p.y);
            }
            if (n < 2) return;
            float area = Mathf.Max(1e-6f, (x1 - x0) * (y1 - y0));
            float cx0 = Mathf.Clamp01(x0), cx1 = Mathf.Clamp01(x1), cy0 = Mathf.Clamp01(y0), cy1 = Mathf.Clamp01(y1);
            float inside = (cx1 - cx0) * (cy1 - cy0);
            if (inside <= 0) return;
            float inFrame = Mathf.Clamp01(inside / area);
            float tall = (cy1 - cy0) * TileLines, wide = (cx1 - cx0) * TileLines * camera.aspect;
            if (tall < 8 || wide < 8) return;

            // Hidden? Rays through a few points of the box: a ray counts if what it meets first is the thing itself.
            // Physics first (microseconds a ray). Box colliders are coarse (a sign on posts is a solid block), so a ray only
            // a box collider stops is checked again against the real meshes, a few rays a picture, the oldest results first;
            // what that leaves undecided is taken from the last full answer for the thing (kept 1.5 s).
            int tried = 0, clear = 0, unsure = 0;
            bool stale = !sight.TryGetValue(id, out var known) || Time.time - known.y > 1.5f;
            Vector3 expand = bounds.extents * 1.1f + Vector3.one * .1f;
            var near = new Bounds(bounds.center, expand * 2);
            near.Encapsulate(selfBounds);
            for (int k = 0; k < 5; k++)
            {
                float u = k == 0 ? .5f : (k == 1 || k == 3) ? .28f : .72f, v = k == 0 ? .5f : k < 3 ? .3f : .7f;
                var ray = camera.ViewportPointToRay(new Vector3(Mathf.Lerp(cx0, cx1, u), Mathf.Lerp(cy0, cy1, v), 0));
                if (!bounds.IntersectRay(ray, out float entry)) continue;
                tried++;
                // Physics against the scene's colliders: microseconds a ray, cheap enough for ten pictures a second.
                // (Exact mesh tests cost about half a millisecond a ray here, too much for the render loop.)
                // Floors, roads and slabs do not hide anything: their colliders sit a little above the visible surface and
                // would otherwise "hide" the foot of every piece of equipment. Only upright surfaces in front of the thing count.
                int hits = Physics.RaycastNonAlloc(ray, rayHits, Mathf.Max(0f, entry - .15f), ~(1 << RobotCameras.HeatLayer), QueryTriggerInteraction.Ignore);
                Collider blocker = null;
                for (int h = 0; h < hits; h++)
                {
                    var hit = rayHits[h];
                    if (hit.normal.y >= .7f || near.Contains(hit.point) || self && hit.transform.IsChildOf(self)) continue;
                    // A box that encloses the thing itself (a canopy with the pump under it) says nothing about what is in front.
                    if (hit.collider is BoxCollider && hit.collider.bounds.Contains(ray.GetPoint(entry))) continue;
                    if (blocker == null || !(hit.collider is BoxCollider)) blocker = hit.collider;   // a mesh collider is decisive
                    if (!(hit.collider is BoxCollider)) break;
                }
                if (blocker != null && VisionDebug) Debug.Log("Live Ops vision debug · " + id + " ray " + k + " blocked by " + blocker.name + " (" + blocker.GetType().Name + "), target at " + entry.ToString("0.00") + " m");
                if (blocker == null) clear++;
                else if (blocker is BoxCollider)
                {
                    if (stale && pickBudget > 0 && picker != null)
                    {
                        pickBudget--;
                        var mesh = picker.Pick(ray, entry + .05f);
                        bool hidden = mesh != null && !near.Contains(mesh.point) && Vector3.Distance(ray.origin, mesh.point) < entry - .15f
                            && !(selfId != null && mesh.profile != null && mesh.profile.id == selfId);
                        if (VisionDebug) Debug.Log("Live Ops vision debug · " + id + " ray " + k + " exact check: " + (mesh == null ? "no mesh before the target" : (mesh.profile != null ? mesh.profile.id : "?") + " at " + Vector3.Distance(ray.origin, mesh.point).ToString("0.00") + " m") + " → " + (hidden ? "hidden" : "clear"));
                        if (!hidden) clear++;
                    }
                    else { unsure++; if (VisionDebug) Debug.Log("Live Ops vision debug · " + id + " ray " + k + " unsure (exact-check budget used " + (stale ? "" : "or result still fresh") + ")"); }
                }
            }
            if (tried == 0) return;
            float visible;
            if (unsure > 0 && sight.ContainsKey(id)) visible = sight[id].x;
            else
            {
                visible = (float)clear / tried;
                if (unsure == 0) sight[id] = new Vector2(visible, Time.time);
            }
            if (VisionDebug) Debug.Log("Live Ops vision debug · " + id + " visible " + visible.ToString("0.00") + " (clear " + clear + ", tried " + tried + ", unsure " + unsure + ")");
            if (visible < .25f) return;

            float distance = Vector3.Distance(camera.transform.position, bounds.center);
            float size = Mathf.Clamp01((tall - 12f) / 70f);
            float conf = baseConf * (.55f + .45f * size) * (.45f + .55f * visible * Mathf.Sqrt(inFrame)) * (1f - .35f * Mathf.Clamp01((distance - 20f) / 60f));
            conf *= Mathf.Lerp(.6f, 1f, strength);
            conf += (Mathf.PerlinNoise(Time.time * .7f, (id.GetHashCode() & 1023) * .37f) - .5f) * .03f;
            conf = Mathf.Clamp(conf, .3f, .99f);
            if (conf < .45f) return;
            detections.Add(new VisionItem
            {
                id = id, kind = kind, label = label, value = value ?? "", conf = Mathf.Round(conf * 100) / 100f,
                box = new[] { Round(cx0), Round(1 - cy1), Round(cx1), Round(1 - cy0) }
            });
        }

        static float Round(float value) => Mathf.Round(value * 1000) / 1000f;
    }
}
