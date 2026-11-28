using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Remaster.EditorTools
{
    // Bilingual signs from plan "signs" entries (docs/uae-remaster/integration/<site>-step5-signs.json), built as procedural
    // meshes with the face texture "sign.<tex>" on a 0..1 UV face (RemasterSigns.BuildMaterials):
    //   face  – a quad 5 mm proud of an existing surface (pos = centre on that surface)
    //   panel – a 20 mm plate with galvanised back and edges (pos = centre of the front face)
    //   post  – a panel on one (w <= 1.2 m) or two galvanised posts from the ground (bottom = lower edge above ground)
    //   floor – a paint stencil on the ground, 4 mm up (pos on the ground; yaw = direction the reader faces)
    // yaw: the direction the face looks toward (0 = +Z, 90 = +X). u runs left to right as read, v bottom to top (floor:
    // v = 1 at the far edge). Scenery layer, no colliders (signs never hide detections), probe lit (not in the bake).
    // `replaces` hides an original graphic object as a navigation proxy (renderer off, collider and mesh kept).
    public static partial class RemasterScene
    {
        [Serializable] public sealed class SignSpec { public string tex, kind = "panel", host, replaces, note; public float[] pos; public float yaw; public float[] size; public float bottom = -1f; }

        const float SignPlate = .02f, PostRadius = .038f;

        static bool IsFlushSign(Renderer r) => r.name.StartsWith("SignFace ") || r.name.StartsWith("SignFloor ");

        static void PlaceSigns(Plan plan, Transform env, Transform group, Report report, bool apply)
        {
            var galv = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + "galvanized_steel.mat");
            var catalogue = CatalogueIds(plan.site);
            int placed = 0, index = 0;
            foreach (var s in plan.signs)
            {
                index++;
                var mat = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + "sign." + s.tex + ".mat");
                if (!mat) { report.Error("sign material missing: sign." + s.tex + " (RemasterSigns.BuildMaterials; gated faces are never built)"); continue; }
                if (s.pos == null || s.pos.Length < 3 || s.size == null || s.size.Length < 2) { report.Error("sign " + s.tex + ": pos/size missing"); continue; }
                string kind = (s.kind ?? "panel").ToLowerInvariant();
                if (kind != "face" && kind != "panel" && kind != "post" && kind != "floor") { report.Error("sign " + s.tex + ": unknown kind " + kind); continue; }
                if (!string.IsNullOrEmpty(s.replaces))
                {
                    var t = FindNear(env, s.replaces);
                    if (!t) report.Error("sign " + s.tex + ": replaced object not found: " + s.replaces);
                    else if (catalogue.Contains(t.name) || IsRover(plan.site, t.name)) report.Error("sign " + s.tex + ": cannot replace catalogue/rover " + t.name);
                    else if (apply && !t.GetComponent<NavProxy>())
                    {
                        var r0 = t.GetComponent<MeshRenderer>();
                        if (r0) { Undo.RecordObject(r0, "remaster sign"); r0.enabled = false; }
                        Undo.AddComponent<NavProxy>(t.gameObject);
                    }
                }
                report.Change("sign", s.tex, kind + " " + s.size[0].ToString("0.##") + " x " + s.size[1].ToString("0.##") + " m at " + V(s.pos).ToString("F2") + " yaw " + s.yaw.ToString("0") + (string.IsNullOrEmpty(s.replaces) ? "" : " · replaces " + s.replaces));
                placed++;
                if (!apply) continue;
                var mesh = SignMesh(kind, V(s.pos), s.yaw, s.size[0], s.size[1], s.bottom);
                string name = (kind == "face" ? "SignFace " : kind == "floor" ? "SignFloor " : "Sign ") + s.tex;
                mesh.name = name;
                string path = "Assets/TatweerXR/Remaster/Art/Baked/" + plan.site + "/signs/" + Safe(s.tex) + "-" + index + ".asset";
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                if (existing) { EditorUtility.CopySerialized(mesh, existing); mesh = existing; } else AssetDatabase.CreateAsset(mesh, path);
                var zone = group.Find("signs");
                if (!zone) { zone = new GameObject("signs").transform; zone.SetParent(group, false); zone.gameObject.layer = RemasterLayers.Scenery; }
                var go = new GameObject(name) { layer = RemasterLayers.Scenery };
                go.transform.SetParent(zone, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterials = mesh.subMeshCount > 1 ? new[] { mat, galv } : new[] { mat };
                mr.shadowCastingMode = kind == "panel" || kind == "post" ? ShadowCastingMode.On : ShadowCastingMode.Off;
                mr.receiveGI = ReceiveGI.LightProbes; mr.lightProbeUsage = LightProbeUsage.BlendProbes;
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.OccludeeStatic | StaticEditorFlags.ReflectionProbeStatic);
            }
            report.Change("signs", plan.group, placed + " signs" + (apply ? " built" : " planned") + " · NOT REVIEWED (Arabic needs a fluent reviewer)");
        }

        static Transform FindNear(Transform env, string spec)
        {
            string name = spec.Split('@')[0];
            var found = FindAll(env, name);
            if (!spec.Contains("@")) return found.FirstOrDefault();
            var xz = spec.Split('@')[1].Split(',');
            var at = new Vector2(float.Parse(xz[0], System.Globalization.CultureInfo.InvariantCulture), float.Parse(xz[1], System.Globalization.CultureInfo.InvariantCulture));
            return found.Where(t => (new Vector2(t.position.x, t.position.z) - at).magnitude < 1.5f).OrderBy(t => (new Vector2(t.position.x, t.position.z) - at).magnitude).FirstOrDefault();
        }

        // Sub-mesh 0: the sign face (UV 0..1). Sub-mesh 1 (panel, post): galvanised back, edges and posts (metric UV).
        static Mesh SignMesh(string kind, Vector3 pos, float yaw, float w, float h, float bottom)
        {
            float a = yaw * Mathf.Deg2Rad;
            var f = new Vector3(Mathf.Sin(a), 0, Mathf.Cos(a));                 // the face looks toward f
            var v = new List<Vector3>(); var n = new List<Vector3>(); var uv = new List<Vector2>();
            var face = new List<int>(); var metal = new List<int>();
            void Quad(Vector3 c, Vector3 r, Vector3 u, float qw, float qh, Vector3 normal, List<int> into, bool signUv)
            {
                int b = v.Count;
                var p = new[] { c - r * qw / 2 - u * qh / 2, c + r * qw / 2 - u * qh / 2, c + r * qw / 2 + u * qh / 2, c - r * qw / 2 + u * qh / 2 };
                var t = signUv ? new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) }
                               : new[] { new Vector2(0, 0), new Vector2(qw, 0), new Vector2(qw, qh), new Vector2(0, qh) };
                for (int k = 0; k < 4; k++) { v.Add(p[k]); n.Add(normal); uv.Add(t[k]); }
                // Unity: Cross(b - a, c - a) points to the front face
                if (Vector3.Dot(Vector3.Cross(p[1] - p[0], p[2] - p[0]), normal) > 0) into.AddRange(new[] { b, b + 1, b + 2, b, b + 2, b + 3 });
                else into.AddRange(new[] { b, b + 2, b + 1, b, b + 3, b + 2 });
            }
            if (kind == "floor")
            {
                var right = Vector3.Cross(Vector3.up, f).normalized;              // reader faces f; text upright away from them
                Quad(pos + Vector3.up * .004f, right, f, w, h, Vector3.up, face, true);
            }
            else
            {
                var right = Vector3.Cross(Vector3.up, -f).normalized;             // the reader looks along -f
                var up = Vector3.up;
                if (kind == "face") Quad(pos + f * .005f, right, up, w, h, f, face, true);
                else
                {
                    Quad(pos, right, up, w, h, f, face, true);                                       // front (sign)
                    var back = pos - f * SignPlate;
                    Quad(back, -right, up, w, h, -f, metal, false);                                    // back
                    Quad(pos - f * SignPlate / 2 + up * h / 2, right, f, w, SignPlate, up, metal, false);   // top edge
                    Quad(pos - f * SignPlate / 2 - up * h / 2, right, -f, w, SignPlate, -up, metal, false); // bottom edge
                    Quad(pos - f * SignPlate / 2 + right * w / 2, -f, up, SignPlate, h, right, metal, false);
                    Quad(pos - f * SignPlate / 2 - right * w / 2, f, up, SignPlate, h, -right, metal, false);
                    if (kind == "post")
                    {
                        float lift = bottom >= 0 ? bottom : 1.0f;                                    // lower edge above ground
                        float ground = pos.y - h / 2 - lift, top = pos.y + h / 2 - .03f;
                        var offsets = w > 1.2f ? new[] { -w / 2 + .15f, w / 2 - .15f } : new[] { 0f };
                        foreach (float dx in offsets)
                        {
                            var c = pos - f * (SignPlate + PostRadius + .005f) + right * dx;
                            const int seg = 8;
                            for (int k = 0; k < seg; k++)
                            {
                                float a0 = k * Mathf.PI * 2 / seg, a1 = (k + 1) * Mathf.PI * 2 / seg, am = (a0 + a1) / 2;
                                var d0 = new Vector3(Mathf.Cos(a0), 0, Mathf.Sin(a0)) * PostRadius; var d1 = new Vector3(Mathf.Cos(a1), 0, Mathf.Sin(a1)) * PostRadius;
                                var mid = new Vector3(c.x, (ground + top) / 2, c.z) + (d0 + d1) / 2;
                                var outward = new Vector3(Mathf.Cos(am), 0, Mathf.Sin(am));
                                Quad(mid, (d1 - d0).normalized, Vector3.up, (d1 - d0).magnitude, top - ground, outward, metal, false);
                            }
                            Quad(new Vector3(c.x, top, c.z), Vector3.right, Vector3.forward, PostRadius * 1.8f, PostRadius * 1.8f, Vector3.up, metal, false);   // cap
                        }
                    }
                }
            }
            var mesh = new Mesh();
            mesh.SetVertices(v); mesh.SetNormals(n); mesh.SetUVs(0, uv);
            mesh.subMeshCount = metal.Count > 0 ? 2 : 1;
            mesh.SetTriangles(face, 0);
            if (metal.Count > 0) mesh.SetTriangles(metal, 1);
            mesh.RecalculateBounds(); mesh.RecalculateTangents();
            return mesh;
        }
    }
}
