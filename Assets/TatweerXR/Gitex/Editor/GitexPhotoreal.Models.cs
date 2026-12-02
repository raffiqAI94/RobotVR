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
            foreach (var t in env.GetComponentsInChildren<Transform>(true).Where(t => t && t.name.StartsWith("gx.")).ToArray()) if (t) Object.DestroyImmediate(t.gameObject);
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
                        var mark = r.gameObject.AddComponent<PhotorealHidden>();
                        if (r.gameObject.layer == 0 && !r.GetComponent<NavProxy>()) { r.gameObject.AddComponent<NavProxy>(); mark.addedProxy = true; }
                        r.enabled = false; hidden++;
                    }
                }
            }
            log.Insert(0, sector.Id + ": " + placed + " models placed, " + hidden + " Codex renderers hidden, from " + string.Join(", ", files.Select(Path.GetFileName)));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            Directory.CreateDirectory(Out + "reports");
            File.WriteAllLines(Out + "reports/" + sector.Id + "-models.txt", log);
            Debug.Log("Photoreal models " + string.Join("\n  ", log));
        }
    }
}
