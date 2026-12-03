using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TatweerXR.Remaster;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace TatweerXR.Gitex.Editor
{
    // Places the Blender hero models (docs/gitex/photoreal/placements/<sector>.<worker>.json) in a generated sector.
    // New visuals go on the Scenery layer without colliders. A replaced Codex renderer is switched off; when it sits on
    // the navigation layer it keeps its mesh as a NavProxy, so the robot's walkable space stays exactly as before.
    //   unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Models -gitexSectors 9
    public static partial class GitexPhotoreal
    {
        const string ModelRoot = "Assets/TatweerXR/Remaster/Art/Models/";
        const string Holder = "GITEX photoreal models";

        [Serializable] sealed class Item { public string asset, parent, note; public float[] position; public float yaw; public float scale = 1; public string[] replaces; }
        [Serializable] sealed class Placements { public string sector; public Item[] items; }

        public static void Models()
        {
            foreach (int n in Requested()) PlaceModels(n);
        }

        static Transform FindPath(Scene scene, string path)
        {
            var parts = path.Split('/');
            var root = scene.GetRootGameObjects().FirstOrDefault(g => g.name == parts[0]);
            if (!root) return null;
            var t = root.transform;
            for (int i = 1; i < parts.Length && t; i++)
            {
                Transform next = null;
                foreach (Transform c in t) if (c.name == parts[i]) { next = c; break; }
                t = next;
            }
            return t;
        }

        static void PlaceModels(int n)
        {
            var sector = GitexCatalog.Sectors[n - 1];
            var files = Directory.Exists(Out + "placements") ? Directory.GetFiles(Out + "placements", sector.Id + ".*.json").OrderBy(f => f).ToArray() : new string[0];
            var scene = EditorSceneManager.OpenScene(ScenePath(n), OpenSceneMode.Single);
            var env = scene.GetRootGameObjects().First(g => g.name.EndsWith(" environment")).transform;
            var log = new List<string>();
            var old = env.Find(Holder);
            if (old) Object.DestroyImmediate(old.gameObject);
            // children placed under moving parents by an earlier run
            foreach (var t in env.GetComponentsInChildren<Transform>(true).Where(t => t && (t.name.StartsWith("gx.") || t.name.StartsWith(VisualPrefix))).ToArray()) if (t) Object.DestroyImmediate(t.gameObject);
            // renderers an earlier run switched off come back first, so the pass is repeatable
            foreach (var mark in env.GetComponentsInChildren<PhotorealHidden>(true))
            {
                var r = mark.GetComponent<Renderer>(); if (r) r.enabled = true;
                var proxy = mark.GetComponent<NavProxy>(); if (proxy && mark.addedProxy) Object.DestroyImmediate(proxy);
                Object.DestroyImmediate(mark);
            }
            var holder = new GameObject(Holder).transform; holder.SetParent(env, false); holder.gameObject.layer = RemasterLayers.Scenery;
            var moving = Moving(env);
            int placed = 0, hidden = 0;
            foreach (var file in files)
            {
                var plan = JsonUtility.FromJson<Placements>(File.ReadAllText(file));
                foreach (var it in plan.items ?? new Item[0])
                {
                    var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelRoot + it.asset + "/" + it.asset + ".fbx");
                    if (!model) { log.Add("MISSING model " + it.asset + " (" + Path.GetFileName(file) + ")"); continue; }
                    Transform parent = holder;
                    if (!string.IsNullOrEmpty(it.parent))
                    {
                        parent = FindPath(scene, it.parent);
                        if (!parent) { log.Add("MISSING parent " + it.parent + " for " + it.asset); continue; }
                    }
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(model, scene);
                    go.name = it.asset;
                    go.transform.SetParent(parent, false);
                    var pos = new Vector3(it.position[0], it.position[1], it.position[2]);
                    if (parent == holder) go.transform.SetPositionAndRotation(pos, Quaternion.Euler(0, it.yaw, 0));
                    else { go.transform.localPosition = pos; go.transform.localRotation = Quaternion.Euler(0, it.yaw, 0); }
                    if (it.scale > 0 && Mathf.Abs(it.scale - 1) > 1e-4f) go.transform.localScale = Vector3.one * it.scale;
                    bool dynamicParent = Under(parent, moving);
                    foreach (var tr in go.GetComponentsInChildren<Transform>(true))
                    {
                        tr.gameObject.layer = RemasterLayers.Scenery;
                        GameObjectUtility.SetStaticEditorFlags(tr.gameObject, dynamicParent ? 0 : StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic);
                    }
                    foreach (var c in go.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
                    foreach (var r in go.GetComponentsInChildren<MeshRenderer>(true)) { r.receiveGI = ReceiveGI.LightProbes; r.lightProbeUsage = LightProbeUsage.BlendProbes; }
                    placed++;
                    foreach (var path in it.replaces ?? new string[0])
                    {
                        var t = FindPath(scene, path);
                        var r = t ? t.GetComponent<Renderer>() : null;
                        if (!r) { log.Add("replace target not found: " + path); continue; }
                        if (t.name.StartsWith("QA:") || t.name == "Travel surface" || t.name == sector.Asset) { log.Add("REFUSED to hide " + path); continue; }
                        if (r.GetComponent<PhotorealHidden>()) continue;
                        Hide(r); hidden++;
                        // Printed ID plates batched into a hidden Codex mesh (GT-02 on the filter house) stay visible.
                        string kept = KeepSubmeshes(r, sector.Id, "plates", m => m.name.ToLowerInvariant().Contains("plate") || m.name.ToLowerInvariant().Contains("enamel"));
                        if (kept != null) log.Add("kept " + kept + " of hidden " + path);
                    }
                }
            }
            foreach (var cut in Cuts.Where(c => c.sector == n)) log.Add(Cut(scene, sector.Id, cut.path, cut.regions, cut.spare));
            log.Insert(0, sector.Id + ": " + placed + " models placed, " + hidden + " Codex renderers hidden, from " + string.Join(", ", files.Select(Path.GetFileName)));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            Directory.CreateDirectory(Out + "reports");
            File.WriteAllLines(Out + "reports/" + sector.Id + "-models.txt", log);
            Debug.Log("Photoreal models " + string.Join("\n  ", log));
        }

        const string VisualPrefix = "photoreal visual";
        const string MeshOut = "Assets/TatweerXR/Gitex/Photoreal/Meshes/";

        static void Hide(Renderer r)
        {
            var mark = r.gameObject.AddComponent<PhotorealHidden>();
            if (r.gameObject.layer == 0 && !r.GetComponent<NavProxy>()) { r.gameObject.AddComponent<NavProxy>(); mark.addedProxy = true; }
            r.enabled = false;
        }

        static Mesh SaveMesh(Mesh mesh, string name)
        {
            Directory.CreateDirectory(MeshOut);
            string path = MeshOut + name.Replace('/', '_').Replace(' ', '_') + ".asset";
            var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if (existing) { EditorUtility.CopySerialized(mesh, existing); return existing; }
            AssetDatabase.CreateAsset(mesh, path);
            return mesh;
        }

        static GameObject VisualCopy(Renderer source, Mesh mesh, Material[] mats, string label)
        {
            var go = new GameObject(VisualPrefix + " · " + label) { layer = RemasterLayers.Scenery };
            go.transform.SetParent(source.transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>(); mr.sharedMaterials = mats;
            mr.shadowCastingMode = ((MeshRenderer)source).shadowCastingMode;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic);
            return go;
        }

        // A copy of a hidden renderer that draws only the submeshes whose material matches.
        static string KeepSubmeshes(Renderer r, string sector, string label, Func<Material, bool> keep)
        {
            var mf = r.GetComponent<MeshFilter>(); var src = mf ? mf.sharedMesh : null;
            if (!src) return null;
            var mats = r.sharedMaterials; var idx = new List<int>();
            for (int i = 0; i < Mathf.Min(mats.Length, src.subMeshCount); i++) if (mats[i] && keep(mats[i])) idx.Add(i);
            if (idx.Count == 0) return null;
            var mesh = Object.Instantiate(src); mesh.name = sector + " " + r.name + " " + label;
            var tris = idx.Select(i => src.GetTriangles(i)).ToArray();
            mesh.subMeshCount = idx.Count;
            for (int k = 0; k < idx.Count; k++) mesh.SetTriangles(tris[k], k, false);
            mesh.RecalculateBounds();
            VisualCopy(r, SaveMesh(mesh, mesh.name), idx.Select(i => mats[i]).ToArray(), label);
            return label;
        }

        // Visual-only removal of Codex parts batched into a navigation mesh: the original stays (hidden, NavProxy) so the
        // robot's walkable space is unchanged, and a copy without the triangles inside the regions is drawn instead.
        sealed class CutSpec { public int sector; public string path; public Bounds[] regions; public Vector3[] spare; }
        static readonly CutSpec[] Cuts =
        {
            // Refinery: the five unsupported decks with rails over the P204 road (ProcessFieldAndRefinery.Refinery,
            // j % 2 == 0: box x -8.7, y 4.7, z 3 + 7j + 8, 7.2 x 0.28 x 2.4, rails at y 4.87..5.91). The foreground
            // tower's rings (x -3.145, z 23.7) are spared.
            new CutSpec { sector = 2, path = "Oil refinery environment/Distillation interconnect",
                regions = new[] { 11f, 25f, 39f, 53f, 67f }.Select(c => new Bounds(new Vector3(-8.7f, 5.25f, c), new Vector3(7.6f, 1.45f, 2.6f))).ToArray(),
                spare = new[] { new Vector3(-3.145f, 0, 23.7f) } },
        };

        static string Cut(Scene scene, string sector, string path, Bounds[] regions, Vector3[] spare)
        {
            var t = FindPath(scene, path); var r = t ? t.GetComponent<MeshRenderer>() : null;
            var src = r && r.GetComponent<MeshFilter>() ? r.GetComponent<MeshFilter>().sharedMesh : null;
            if (!src) return "cut target not found: " + path;
            var v = src.vertices; int removed = 0;
            bool Inside(Vector3 p) => regions.Any(b => b.Contains(p)) && !spare.Any(s => new Vector2(p.x - s.x, p.z - s.z).magnitude < 3.2f);
            var mesh = Object.Instantiate(src); mesh.name = sector + " " + t.name + " visual";
            for (int s = 0; s < src.subMeshCount; s++)
            {
                var tri = src.GetTriangles(s); var keep = new List<int>(tri.Length);
                for (int i = 0; i < tri.Length; i += 3)
                {
                    // vertices are in the renderer's local frame; the regions are in world (= Codex builder) coordinates
                    if (Inside(t.TransformPoint(v[tri[i]])) && Inside(t.TransformPoint(v[tri[i + 1]])) && Inside(t.TransformPoint(v[tri[i + 2]]))) { removed++; continue; }
                    keep.Add(tri[i]); keep.Add(tri[i + 1]); keep.Add(tri[i + 2]);
                }
                mesh.SetTriangles(keep, s, false);
            }
            if (!r.GetComponent<PhotorealHidden>()) Hide(r);
            VisualCopy(r, SaveMesh(mesh, mesh.name), r.sharedMaterials, "without cut parts");
            return "cut " + removed + " triangles from " + path + " (visual copy; original kept for navigation)";
        }
    }
}
