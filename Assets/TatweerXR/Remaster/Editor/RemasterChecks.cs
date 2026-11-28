using System;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace TatweerXR.Remaster.EditorTools
{
    public static class RemasterChecks
    {
        // Imports the 1 m calibration FBX and reports where each marker material ends up in Unity space.
        // Expected: cube 1x1x1 from y 0 to 1; red (+X Blender) at Unity +X; green (+Y Blender front) at Unity +Z; blue at +Y.
        public static void Calibration()
        {
            string src = Environment.GetCommandLineArgs()[Array.IndexOf(Environment.GetCommandLineArgs(), "-calibrationFbx") + 1];
            string dst = RemasterImport.ArtRoot + "Models/_calibration/calibration_1m.fbx";
            Directory.CreateDirectory(Path.GetDirectoryName(dst));
            File.Copy(src, dst, true);
            AssetDatabase.ImportAsset(dst, ImportAssetOptions.ForceUpdate);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(dst);
            var report = new StringBuilder();
            foreach (var f in model.GetComponentsInChildren<MeshFilter>(true))
            {
                var m = f.sharedMesh; var t = f.transform;
                report.AppendLine("object " + f.name + " localRot " + t.localRotation.eulerAngles + " localScale " + t.localScale + " mesh bounds " + m.bounds + " readable " + m.isReadable + " uv2 " + (m.uv2 != null && m.uv2.Length > 0));
                var mats = f.GetComponent<MeshRenderer>().sharedMaterials;
                for (int s = 0; s < m.subMeshCount; s++)
                {
                    var d = m.GetSubMesh(s);
                    var b = TransformBounds(d.bounds, t.localToWorldMatrix);
                    report.AppendLine("  submesh " + s + " material " + (s < mats.Length && mats[s] ? mats[s].name : "?") + " world centre " + b.center.ToString("F3") + " size " + b.size.ToString("F3"));
                }
            }
            Debug.Log("Remaster calibration:\n" + report);
            File.WriteAllText("Staging/logs/calibration.txt", report.ToString());
        }

        // A board of every library material (a 2 m tile with a 0.6 m sphere and a bevelled 0.5 m cube on it) lit by a
        // 40 degree sun, rendered by URP to Staging/logs/swatches.png. A development check of maps, tiling and packing.
        public static void MaterialSwatches()
        {
            var scene = UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene, UnityEditor.SceneManagement.NewSceneMode.Single);
            var list = new System.Collections.Generic.List<string>(AssetDatabase.FindAssets("t:Material", new[] { RemasterImport.MaterialRoot.TrimEnd('/') }));
            // controls: three V8 materials that render correctly in the stream, and a plain white URP Lit
            foreach (var g in AssetDatabase.FindAssets("t:Material", new[] { "Assets/TatweerXR/ShowcaseV8/Materials" }))
            { var p = AssetDatabase.GUIDToAssetPath(g); if (p.Contains("Concrete") || p.Contains("Asphalt") || p.Contains("Steel")) { list.Add(g); if (list.Count >= 30) break; } }
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "-swatchDebug") >= 0)
            {
                list.Clear();
                var src = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + "concrete.mat");
                string[] names = { "A_base", "B_base_normal", "C_base_metal", "D_base_occl", "E_all" };
                for (int k = 0; k < names.Length; k++)
                {
                    var m = new Material(src) { name = names[k] };
                    if (k != 1 && k != 4) { m.SetTexture("_BumpMap", null); m.DisableKeyword("_NORMALMAP"); }
                    if (k != 2 && k != 4) { m.SetTexture("_MetallicGlossMap", null); m.DisableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", .2f); }
                    if (k != 3 && k != 4) { m.SetTexture("_OcclusionMap", null); m.DisableKeyword("_OCCLUSIONMAP"); }
                    string path = "Assets/TatweerXR/Remaster/Art/_dbg_" + names[k] + ".mat";
                    AssetDatabase.CreateAsset(m, path); list.Add(AssetDatabase.AssetPathToGUID(path));
                }
            }
            var white = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "CONTROL_white" };
            AssetDatabase.CreateAsset(white, "Assets/TatweerXR/Remaster/Art/_control_white.mat");
            list.Add(AssetDatabase.AssetPathToGUID("Assets/TatweerXR/Remaster/Art/_control_white.mat"));
            var guids = list.ToArray();
            int cols = 7, i = 0;
            foreach (var g in guids)
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(g));
                float x = (i % cols) * 2.6f, z = -(i / cols) * 2.9f; i++;
                var tile = GameObject.CreatePrimitive(PrimitiveType.Plane); tile.transform.position = new Vector3(x, 0, z); tile.transform.localScale = Vector3.one * .2f;
                tile.GetComponent<Renderer>().sharedMaterial = mat;
                SetMetricUV(tile.GetComponent<MeshFilter>(), 2f);
                var ball = GameObject.CreatePrimitive(PrimitiveType.Sphere); ball.transform.position = new Vector3(x - .45f, .3f, z + .3f); ball.transform.localScale = Vector3.one * .6f;
                ball.GetComponent<Renderer>().sharedMaterial = mat;
                var cube = GameObject.CreatePrimitive(PrimitiveType.Cube); cube.transform.position = new Vector3(x + .45f, .25f, z - .2f); cube.transform.localScale = Vector3.one * .5f; cube.transform.rotation = Quaternion.Euler(0, 30, 0);
                cube.GetComponent<Renderer>().sharedMaterial = mat;
                var label = new GameObject(mat.name);
                label.transform.position = new Vector3(x, 0, z);
            }
            var sun = new GameObject("sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.intensity = 2.1f; sun.color = new Color(1f, .96f, .88f);
            sun.transform.rotation = Quaternion.Euler(40, 150, 0); sun.shadows = LightShadows.Soft;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(.40f, .54f, .78f); RenderSettings.ambientEquatorColor = new Color(.64f, .65f, .66f); RenderSettings.ambientGroundColor = new Color(.5f, .44f, .35f);
            var cam = new GameObject("cam").AddComponent<Camera>();
            int rows = (guids.Length + cols - 1) / cols;
            cam.transform.position = new Vector3((cols - 1) * 1.3f, 14f, -(rows - 1) * 1.45f - 9.5f);
            cam.transform.LookAt(new Vector3((cols - 1) * 1.3f, 0, -(rows - 1) * 1.45f));
            cam.fieldOfView = 50; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(.18f, .2f, .22f);
            var rt = new RenderTexture(2400, 1600, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 };
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None)) { r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; }
            DynamicGI.UpdateEnvironment();
            cam.targetTexture = rt;
            for (int k = 0; k < 4; k++) cam.Render();   // warm-up renders: the first frame of a fresh batch scene is not reliable
            RenderTexture.active = rt;
            var tex = new Texture2D(2400, 1600, TextureFormat.RGB24, false); tex.ReadPixels(new Rect(0, 0, 2400, 1600), 0, 0); tex.Apply();
            RenderTexture.active = null;
            File.WriteAllBytes("Staging/logs/swatches.png", tex.EncodeToPNG());
            var order = new StringBuilder();
            for (int k = 0; k < guids.Length; k++) order.AppendLine(k + " " + Path.GetFileNameWithoutExtension(AssetDatabase.GUIDToAssetPath(guids[k])));
            File.WriteAllText("Staging/logs/swatches.txt", order.ToString());
            Debug.Log("Remaster swatches: " + guids.Length + " materials on " + SystemInfo.graphicsDeviceName);
        }

        // Footprint at robot height: occupied 0.25 m cells (vertices 0.1-1.8 m above the object's base) for an object's
        // mesh and for its ".nav" proxy child (the original), printed as clusters. Used to place new columns, posts and
        // legs on the original ones.  -footprintScene <scene path> -footprintObjects A,B
        public static void Footprints()
        {
            var a = Environment.GetCommandLineArgs();
            var scene = UnityEditor.SceneManagement.EditorSceneManager.OpenScene(a[Array.IndexOf(a, "-footprintScene") + 1]);
            var sb = new StringBuilder();
            foreach (var name in a[Array.IndexOf(a, "-footprintObjects") + 1].Split(','))
                foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None))
                {
                    if (t.name != name && t.name != name + ".nav") continue;
                    var f = t.GetComponent<MeshFilter>(); if (!f || !f.sharedMesh) continue;
                    var m = t.localToWorldMatrix; var cells = new System.Collections.Generic.HashSet<Vector2Int>();
                    float baseY = float.MaxValue; foreach (var v in f.sharedMesh.vertices) baseY = Mathf.Min(baseY, m.MultiplyPoint3x4(v).y);
                    foreach (var v in f.sharedMesh.vertices) { var p = m.MultiplyPoint3x4(v); if (p.y - baseY < .3f || p.y - baseY > 1.8f) continue; cells.Add(new Vector2Int(Mathf.FloorToInt(p.x / .25f), Mathf.FloorToInt(p.z / .25f))); }
                    // cluster connected cells
                    var left = new System.Collections.Generic.HashSet<Vector2Int>(cells); var clusters = new System.Collections.Generic.List<string>();
                    while (left.Count > 0)
                    {
                        var start = System.Linq.Enumerable.First(left); var queue = new System.Collections.Generic.Queue<Vector2Int>(); queue.Enqueue(start); left.Remove(start);
                        int n = 0; Vector2 sum = Vector2.zero; Vector2 lo = new Vector2(1e9f, 1e9f), hi = -lo;
                        while (queue.Count > 0) { var c = queue.Dequeue(); n++; var w = new Vector2((c.x + .5f) * .25f, (c.y + .5f) * .25f); sum += w; lo = Vector2.Min(lo, w); hi = Vector2.Max(hi, w);
                            for (int dx = -1; dx <= 1; dx++) for (int dz = -1; dz <= 1; dz++) { var nb = new Vector2Int(c.x + dx, c.y + dz); if (left.Remove(nb)) queue.Enqueue(nb); } }
                        clusters.Add("(" + (sum.x / n).ToString("F2") + "," + (sum.y / n).ToString("F2") + ") x " + lo.x.ToString("F2") + ".." + hi.x.ToString("F2") + " z " + lo.y.ToString("F2") + ".." + hi.y.ToString("F2"));
                    }
                    sb.AppendLine(t.name + (t.GetComponent<TatweerXR.Remaster.NavProxy>() ? " [original]" : "") + ": " + clusters.Count + " clusters at 0.3-1.8 m above base " + baseY.ToString("F2"));
                    foreach (var c in clusters) sb.AppendLine("   " + c);
                }
            File.WriteAllText("Staging/logs/footprints.txt", sb.ToString());
            Debug.Log("Remaster footprints:\n" + sb);
        }

        static void SetMetricUV(MeshFilter f, float size)
        {
            var m = Object.Instantiate(f.sharedMesh); var v = m.vertices; var uv = new Vector2[v.Length];
            for (int k = 0; k < v.Length; k++) uv[k] = new Vector2(v[k].x * .2f * size / 2f + 1, v[k].z * .2f * size / 2f + 1);
            m.uv = uv; f.sharedMesh = m;
        }

        static Bounds TransformBounds(Bounds b, Matrix4x4 m)
        {
            var r = new Bounds(m.MultiplyPoint3x4(b.center), Vector3.zero);
            for (int i = 0; i < 8; i++)
                r.Encapsulate(m.MultiplyPoint3x4(b.center + Vector3.Scale(b.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1))));
            return r;
        }
    }
}
