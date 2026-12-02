using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace TatweerXR.Remaster.EditorTools
{
    // Ground detail decals (V-009): stains, repairs, dust and sand drifts as flat multiply-blended quads 6 mm above the
    // visible ground (GroundDecal shader). Placement is deterministic (seeded) and conservative: a decal is only kept
    // where its centre and four corners land on an allowed ground material, the surface is near-flat (< 14 degrees) and
    // all five points lie on one plane within 1.5 cm, so it never hangs over an edge or drapes over equipment.
    // "edge" sets (sand along kerbs) additionally need a neighbouring surface of another material that is not lower
    // (kerb, verge, plinth) and lie along it, so the part over the edge is hidden by the kerb itself.
    // Decals are merged per material per 32 m cell, live on the Scenery layer (not in the navigation build) and cast and
    // receive nothing. They are not RemasterGround (they do not replace ground: edge decals deliberately run under the
    // kerb or slab beside them, hidden by it, which the ground-height check would read as a 25 cm step); the
    // walkable-space intrusion test skips anything drawn with the GroundDecal shader (IsDecal).
    public static partial class RemasterScene
    {
        [Serializable] public sealed class DecalSet
        {
            public string decal;                 // texture set: oil_stain, cracked_asphalt_patch, dirt_decal, sand_drift_decal
            public string ground = "asphalt";    // reference ground → material decal.<decal>.<ground>
            public string[] on;                  // allowed ground material names (default: ground)
            public string uv = "stamp";          // stamp: whole texture on the quad; tile: metric, `tile` metres per repeat
            public float tile = 1f;
            public float[] at;                   // explicit: x, z, yaw, length, width (repeated)
            public float[] area;                 // scatter: x0, z0, x1, z1
            public int count, seed = 1;
            public float[] size;                 // scatter length range (m), default 1..2
            public float[] aspect;               // width / length range, default 0.6..1
            public float[] strength;             // per-decal strength range, default 0.7..1
            public bool edge;                    // sand against kerbs and plinths (a rise of >= 5 cm)
            public bool axisAligned;             // yaw 0/90/180/270 (repairs follow the lane)
            public string zone = "ground detail";
        }

        const float DecalLift = .006f, DecalCell = 32f;
        const int ProbeLayer = 2;     // Ignore Raycast: V8 content is all on layer 0, Scenery on 28, heat on 31

        sealed class DecalQuad { public Vector3 c, n, ax, az; public float len, wid, strength; public Vector2 uvOff; public int rot; }

        internal static void PlaceDecals(Plan plan, Transform env, Transform group, Report report, bool apply)
        {
            // Probe colliders: every enabled, visible ground-type renderer (layer 0, or Scenery marked RemasterGround).
            var probes = new Dictionary<Collider, MeshRenderer>();
            var temp = new List<GameObject>();
            foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (!r.enabled || !r.gameObject.activeInHierarchy) continue;
                bool ground = r.gameObject.layer == 0 || (r.gameObject.layer == RemasterLayers.Scenery && r.GetComponentInParent<RemasterGround>() && !r.name.StartsWith("GroundDetail"));
                var mf = r.GetComponent<MeshFilter>();
                if (!ground || !mf || !mf.sharedMesh) continue;
                var go = new GameObject("decal probe " + r.name) { hideFlags = HideFlags.HideAndDontSave, layer = ProbeLayer };
                go.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation);
                go.transform.localScale = r.transform.lossyScale;
                var mc = go.AddComponent<MeshCollider>(); mc.sharedMesh = mf.sharedMesh;
                probes[mc] = r; temp.Add(go);
            }
            Physics.SyncTransforms();
            try
            {
                var byMaterial = new Dictionary<string, List<DecalQuad>>();
                foreach (var set in plan.decals)
                {
                    string material = "decal." + set.decal + "." + set.ground;
                    var allowed = (set.on != null && set.on.Length > 0 ? set.on : new[] { set.ground }).ToArray();
                    var placedHere = new List<DecalQuad>();
                    var rand = new System.Random(set.seed * 7919 + StableHash(set.decal) % 1000);
                    float R(float[] range, float a, float b) { float lo = range != null && range.Length > 0 ? range[0] : a, hi = range != null && range.Length > 1 ? range[1] : b; return lo + (float)rand.NextDouble() * (hi - lo); }
                    int tried = 0, kept = 0;
                    if (set.at != null)
                        for (int i = 0; i + 4 < set.at.Length; i += 5)
                        {
                            tried++;
                            var q = TryDecal(set, allowed, probes, set.at[i], set.at[i + 1], set.at[i + 2], set.at[i + 3], set.at[i + 4], rand, report, true);
                            if (q != null) { q.strength = R(set.strength, .8f, 1f); placedHere.Add(q); kept++; }
                        }
                    if (set.area != null && set.area.Length == 4 && set.count > 0)
                        for (int k = 0; k < set.count * 12 && kept < set.count + (set.at != null ? set.at.Length / 5 : 0); k++)
                        {
                            tried++;
                            float x = Mathf.Lerp(set.area[0], set.area[2], (float)rand.NextDouble());
                            float z = Mathf.Lerp(set.area[1], set.area[3], (float)rand.NextDouble());
                            float len = R(set.size, 1f, 2f), wid = len * R(set.aspect, .6f, 1f);
                            float yaw0 = set.axisAligned ? 90f * rand.Next(4) : (float)rand.NextDouble() * 360f;
                            var q = TryDecal(set, allowed, probes, x, z, yaw0, len, wid, rand, report, false);
                            if (q == null) continue;
                            // keep decals of one set apart (no stacked blotches)
                            if (placedHere.Any(p => (p.c - q.c).magnitude < .6f * (p.len + q.len) * .5f)) continue;
                            q.strength = R(set.strength, .7f, 1f);
                            placedHere.Add(q); kept++;
                        }
                    report.Change("decals", material, kept + " placed of " + tried + " candidates" + (set.edge ? " (edge)" : ""));
                    if (!byMaterial.TryGetValue(material + "|" + set.uv + "|" + set.tile.ToString(System.Globalization.CultureInfo.InvariantCulture) + "|" + set.zone, out var list))
                        byMaterial[material + "|" + set.uv + "|" + set.tile.ToString(System.Globalization.CultureInfo.InvariantCulture) + "|" + set.zone] = list = new List<DecalQuad>();
                    list.AddRange(placedHere);
                }
                if (!apply) return;
                foreach (var kv in byMaterial)
                {
                    var parts = kv.Key.Split('|');
                    string material = parts[0], uvMode = parts[1], zoneName = parts[3];
                    float tile = float.Parse(parts[2], System.Globalization.CultureInfo.InvariantCulture);
                    var mat = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + material + ".mat");
                    if (!mat) { report.Error("decal material missing: " + material + " (run RemasterMaterials.BuildAll)"); continue; }
                    var zone = group.Find(zoneName);
                    if (!zone) { zone = new GameObject(zoneName).transform; zone.SetParent(group, false); zone.gameObject.layer = RemasterLayers.Scenery; }
                    foreach (var cell in kv.Value.GroupBy(q => (Mathf.FloorToInt(q.c.x / DecalCell), Mathf.FloorToInt(q.c.z / DecalCell))))
                    {
                        string name = "GroundDetail " + material.Substring(6) + " " + cell.Key.Item1 + "_" + cell.Key.Item2;
                        var mesh = DecalMesh(cell.ToList(), uvMode, tile);
                        mesh.name = name;
                        string path = "Assets/TatweerXR/Remaster/Art/Baked/" + plan.site + "/decals/" + Safe(name) + ".asset";
                        Directory.CreateDirectory(Path.GetDirectoryName(path));
                        var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                        if (existing) { EditorUtility.CopySerialized(mesh, existing); mesh = existing; } else AssetDatabase.CreateAsset(mesh, path);
                        var go = new GameObject(name) { layer = RemasterLayers.Scenery };
                        go.transform.SetParent(zone, false);
                        go.AddComponent<MeshFilter>().sharedMesh = mesh;
                        var mr = go.AddComponent<MeshRenderer>(); mr.sharedMaterial = mat;
                        mr.shadowCastingMode = ShadowCastingMode.Off; mr.receiveShadows = false;
                        mr.lightProbeUsage = LightProbeUsage.Off; mr.reflectionProbeUsage = ReflectionProbeUsage.Off;
                        mr.allowOcclusionWhenDynamic = true;
                        GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.OccludeeStatic);   // not ContributeGI: never in the bake
                    }
                }
            }
            finally
            {
                foreach (var g in temp) Object.DestroyImmediate(g);
                Physics.SyncTransforms();
            }
        }

        // Ground under (x, z): highest probe hit; material name of the hit sub-mesh.
        static bool GroundAt(Dictionary<Collider, MeshRenderer> probes, float x, float z, out RaycastHit hit, out string material)
        {
            material = null;
            if (!Physics.Raycast(new Vector3(x, 300f, z), Vector3.down, out hit, 600f, 1 << ProbeLayer, QueryTriggerInteraction.Ignore)) return false;
            if (!probes.TryGetValue(hit.collider, out var r)) return false;
            var mesh = ((MeshCollider)hit.collider).sharedMesh;
            int tri = hit.triangleIndex * 3, sub = 0;
            for (int s = 0; s < mesh.subMeshCount; s++)
            {
                var d = mesh.GetSubMesh(s);
                if (tri >= d.indexStart && tri < d.indexStart + d.indexCount) { sub = s; break; }
            }
            var mats = r.sharedMaterials;
            material = sub < mats.Length && mats[sub] ? mats[sub].name : null;
            return true;
        }

        static bool Allowed(string material, string[] allowed) => material != null && allowed.Any(a => material == a || material.StartsWith(a + " "));

        static DecalQuad TryDecal(DecalSet set, string[] allowed, Dictionary<Collider, MeshRenderer> probes, float x, float z, float yaw, float len, float wid, System.Random rand, Report report, bool explicitPoint)
        {
            if (!GroundAt(probes, x, z, out var h0, out var m0) || !Allowed(m0, allowed) || h0.normal.y < .97f)
            {
                if (explicitPoint) report.Warn("decal " + set.decal + " at " + x.ToString("0.0") + "," + z.ToString("0.0") + " skipped: ground " + (m0 ?? "none"));
                return null;
            }
            var n = h0.normal;
            if (set.edge)
            {
                // find the nearest edge (another material, not lower) within the decal's half length; lie along it
                float reach = len * .5f; Vector3 best = Vector3.zero; float bestDist = float.MaxValue;
                for (int k = 0; k < 16; k++)
                {
                    float a = k * Mathf.PI / 8f; var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    for (float d = .15f; d <= reach; d += .15f)
                    {
                        if (!GroundAt(probes, x + dir.x * d, z + dir.z * d, out var he, out var me)) break;
                        if (Allowed(me, allowed) && Mathf.Abs(he.point.y - h0.point.y) < .03f) continue;
                        // an edge is a rise of at least 5 cm (kerb, plinth, slab): flush road paint is a different material
                        // at the same level and put drifts along lane lines (V-043); lower verges would leave an overhang
                        if (he.point.y >= h0.point.y + .05f && d < bestDist) { bestDist = d; best = dir; }
                        break;
                    }
                }
                if (bestDist == float.MaxValue) return null;
                yaw = Mathf.Atan2(best.x, best.z) * Mathf.Rad2Deg + 90f;            // long axis along the edge
                float shift = Mathf.Max(0, bestDist - wid * .3f);                     // centre moved so the drift hugs the edge
                x += best.x * shift; z += best.z * shift;
                if (!GroundAt(probes, x, z, out h0, out m0) || !Allowed(m0, allowed)) return null;
            }
            var rot = Quaternion.AngleAxis(yaw, Vector3.up);
            var ax = Vector3.ProjectOnPlane(rot * Vector3.forward, n).normalized;     // long axis
            var az = Vector3.Cross(n, ax).normalized;                                 // short axis
            var c = h0.point;
            foreach (var (u, v) in new[] { (.45f, .45f), (-.45f, .45f), (.45f, -.45f), (-.45f, -.45f) })
            {
                var p = c + ax * (u * len) + az * (v * wid);
                if (!GroundAt(probes, p.x, p.z, out var hc, out var mc)) return null;
                float expected = c.y - (n.x * (p.x - c.x) + n.z * (p.z - c.z)) / n.y;
                if (set.edge)
                {
                    // the edge side may rise (kerb hides the decal) but must not drop away (no overhang)
                    if (hc.point.y < expected - .015f) return null;
                    if (Allowed(mc, allowed) && Mathf.Abs(hc.point.y - expected) > .015f) return null;
                }
                else if (!Allowed(mc, allowed) || Mathf.Abs(hc.point.y - expected) > .015f || hc.normal.y < .97f) return null;
            }
            return new DecalQuad { c = c + n * DecalLift, n = n, ax = ax, az = az, len = len, wid = wid, rot = rand.Next(4), uvOff = new Vector2((float)rand.NextDouble(), (float)rand.NextDouble()) };
        }

        internal const string DecalShader = "TatweerXR/Remaster/GroundDecal";
        static bool IsDecal(Renderer r) => r.sharedMaterial && r.sharedMaterial.shader && r.sharedMaterial.shader.name == DecalShader;

        static int StableHash(string s) { int h = 17; foreach (char ch in s ?? "") h = unchecked(h * 31 + ch); return h & 0x7fffffff; }

        static Mesh DecalMesh(List<DecalQuad> quads, string uvMode, float tile)
        {
            var v = new List<Vector3>(); var nrm = new List<Vector3>(); var uv0 = new List<Vector2>(); var uv1 = new List<Vector2>(); var col = new List<Color>(); var idx = new List<int>();
            var corners = new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) };
            foreach (var q in quads)
            {
                int b = v.Count;
                for (int k = 0; k < 4; k++)
                {
                    var qc = corners[k];
                    v.Add(q.c + q.ax * ((qc.x - .5f) * q.len) + q.az * ((qc.y - .5f) * q.wid));
                    nrm.Add(q.n);
                    uv1.Add(qc);
                    if (uvMode == "tile")
                        uv0.Add(q.uvOff + new Vector2((qc.x - .5f) * q.len, (qc.y - .5f) * q.wid) / Mathf.Max(.05f, tile));
                    else
                    {
                        var s = qc; for (int r = 0; r < q.rot; r++) s = new Vector2(1 - s.y, s.x);   // random quarter turn
                        uv0.Add(s);
                    }
                    col.Add(new Color(1, 1, 1, q.strength));
                }
                // winding: in Unity, Cross(b - a, c - a) points to the front face; the front must face up (n)
                var face = Vector3.Cross(v[b + 1] - v[b], v[b + 2] - v[b]);
                if (Vector3.Dot(face, q.n) > 0) idx.AddRange(new[] { b, b + 1, b + 2, b, b + 2, b + 3 });
                else idx.AddRange(new[] { b, b + 2, b + 1, b, b + 3, b + 2 });
            }
            var mesh = new Mesh { indexFormat = v.Count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
            mesh.SetVertices(v); mesh.SetNormals(nrm); mesh.SetUVs(0, uv0); mesh.SetUVs(1, uv1); mesh.SetColors(col);
            mesh.SetTriangles(idx, 0); mesh.RecalculateBounds();
            return mesh;
        }
    }
}
