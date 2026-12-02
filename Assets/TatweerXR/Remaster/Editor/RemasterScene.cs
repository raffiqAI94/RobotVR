using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using TatweerXR.Remaster;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace TatweerXR.Remaster.EditorTools
{
    // Scene integration for the remaster, driven by docs/uae-remaster/integration/<site>.json.
    //   RemasterScene.DryRun  -remasterPlan <plan.json> -remasterReport <out.json>   (default; changes nothing)
    //   RemasterScene.Apply   -remasterPlan <plan.json> -remasterReport <out.json>   (Undo-recorded, explicit save)
    //   RemasterScene.Validate -remasterSite <site> -remasterReport <out.json>         (contract checks only)
    // Apply is idempotent: the remaster group is rebuilt from the plan; proxies and upgrades are only made once.
    public static partial class RemasterScene
    {
        // id: catalogue id, or "Name@x,z" for repeated names (people, vehicles); swap: per-instance material swaps "from=to" (e.g. paint)
        [Serializable] public sealed class Upgrade { public string id, model, mesh; public float[] offset; public float yaw; public string[] swap; }
        [Serializable] public sealed class Placement { public string name, model, zone; public float[] pos; public float yaw; public float[] scale; public bool ground, noShadows; public string collider = "none"; }
        [Serializable] public sealed class MapEntry { public string from, to; public string[] objects; }   // objects: exact names (optional)
        [Serializable] public sealed class Reskin { public MapEntry[] map; public string[] exclude; }
        // Material swap that keeps the original textures and UVs (vegetation): <to> = copy of <from> with _BaseColor x tint.
        [Serializable] public sealed class Recolor { public string from, to; public float[] tint; }
        // Line-of-sight collider swap for an original object ("Name" or "Name@x,z"): its box colliders are replaced by a
        // mesh collider of its own render mesh. Navigation is built from render meshes, so it is unaffected.
        [Serializable] public sealed class ColliderSwap { public string name; public string mode = "mesh"; public string why; }
        [Serializable] public sealed class Plan
        {
            public string site, scene, group = "UAE Remaster";
            public Reskin reskin;
            public Recolor[] recolor;
            public ColliderSwap[] colliders;
            public string[] proxies;
            public Upgrade[] upgrades;
            public Placement[] placements;
            public DecalSet[] decals;      // ground detail (RemasterScene.Decals.cs)
            public SignSpec[] signs;       // bilingual signs (RemasterScene.Signs.cs)
            public string skyMaterial;
        }

        static readonly string[] Keywords = { "Technician", "Specialist", "Officer", "Sedan", "Fire_Engine", "GaugeReadout", "PATROL-UNIT", "RESCUE-UNIT" };
        static readonly Dictionary<string, string> Scenes = new Dictionary<string, string>
        {
            { "adnoc", RemasterBuild.SceneRoot + "ADNOC_InspectionV8.unity" },
            { "civildefence", RemasterBuild.SceneRoot + "CivilDefence_InspectionV8.unity" },
            { "police", RemasterBuild.SceneRoot + "Police_InspectionV8.unity" },
        };
        static readonly Dictionary<string, string> Missions = new Dictionary<string, string>
        {
            { "adnoc", "Assets/TatweerXR/ShowcaseV8/Missions/ADNOC.json" },
            { "civildefence", "Assets/TatweerXR/ShowcaseV8/Missions/CivilDefence.json" },
            { "police", "Assets/TatweerXR/ShowcaseV8/Missions/Police.json" },
        };

        static string Arg(string name, string fallback = null)
        {
            var a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, name);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : fallback;
        }

        public static void DryRun() => Run(false);
        public static void Apply() => Run(true);

        // Rebuild: restore the scene from its pristine baseline copy (RemasterPipeline/baseline-scenes, the Editor re-save
        // of the production scene) and apply every plan given with -remasterPlan (comma-separated, in order).
        public static void Rebuild()
        {
            var plans = Arg("-remasterPlan").Split(',');
            var first = JsonUtility.FromJson<Plan>(File.ReadAllText(plans[0]));
            string target = Scenes[first.site];
            string pristine = "RemasterPipeline/baseline-scenes/" + System.IO.Path.GetFileName(target);
            File.Copy(pristine, target, true);
            AssetDatabase.ImportAsset(target, ImportAssetOptions.ForceUpdate);
            Debug.Log("Remaster: " + target + " restored from " + pristine);
            string reportBase = Arg("-remasterReport");
            for (int i = 0; i < plans.Length; i++)
                Run(true, plans[i], reportBase.Replace(".json", "-" + (i + 1) + ".json"));
        }

        static void Run(bool apply) => Run(apply, Arg("-remasterPlan"), Arg("-remasterReport"));

        static void Run(bool apply, string planPath, string reportPath)
        {
            var plan = JsonUtility.FromJson<Plan>(File.ReadAllText(planPath));
            var report = new Report(plan.site, apply ? "apply" : "dry-run");
            var scene = EditorSceneManager.OpenScene(Scenes[plan.site], OpenSceneMode.Single);
            var env = EnvironmentRoot(scene, report);
            if (env == null) { report.Write(reportPath); throw new Exception("No environment root"); }
            var catalogue = CatalogueIds(plan.site);

            // 0. re-skin: original geometry kept exactly (navigation unchanged), metric UVs + lightmap UVs, library materials
            if (plan.reskin != null && plan.reskin.map != null) ReskinAll(plan, env, catalogue, report, apply);

            // 0b. recolour (original textures and UVs kept; every renderer under the environment root using <from>)
            foreach (var rc in plan.recolor ?? new Recolor[0])
            {
                var renderers = env.GetComponentsInChildren<Renderer>(true).Where(r => r.sharedMaterials.Any(m => m && m.name == rc.from)).ToList();
                if (renderers.Count == 0) { report.Warn("recolor: no renderer uses " + rc.from); continue; }
                var src = renderers[0].sharedMaterials.First(m => m && m.name == rc.from);
                report.Change("recolor", rc.from + " -> " + rc.to, renderers.Count + " renderers");
                if (!apply) continue;
                string path = RemasterImport.MaterialRoot + rc.to + ".mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!mat) { mat = new Material(src) { name = rc.to }; AssetDatabase.CreateAsset(mat, path); }
                else { mat.shader = src.shader; mat.CopyPropertiesFromMaterial(src); }
                var tint = rc.tint != null && rc.tint.Length >= 3 ? new Color(rc.tint[0], rc.tint[1], rc.tint[2], 1) : Color.white;
                foreach (var prop in new[] { "_BaseColor", "_Color" }) if (src.HasProperty(prop)) mat.SetColor(prop, src.GetColor(prop) * tint);
                EditorUtility.SetDirty(mat);
                foreach (var r in renderers)
                {
                    var mats = r.sharedMaterials;
                    for (int i = 0; i < mats.Length; i++) if (mats[i] && mats[i].name == rc.from) mats[i] = mat;
                    Undo.RecordObject(r, "remaster recolor"); r.sharedMaterials = mats;
                }
            }

            // 0c. line-of-sight collider swaps (box -> own mesh)
            foreach (var cs in plan.colliders ?? new ColliderSwap[0])
            {
                string name = cs.name.Split('@')[0];
                var found = FindAll(env, name);
                if (cs.name.Contains("@"))
                {
                    var xz = cs.name.Split('@')[1].Split(',');
                    var at = new Vector2(float.Parse(xz[0], System.Globalization.CultureInfo.InvariantCulture), float.Parse(xz[1], System.Globalization.CultureInfo.InvariantCulture));
                    found = found.Where(t => (new Vector2(t.position.x, t.position.z) - at).magnitude < 1.5f).OrderBy(t => (new Vector2(t.position.x, t.position.z) - at).magnitude).Take(1).ToList();
                }
                if (found.Count == 0) { report.Error("collider swap target not found: " + cs.name); continue; }
                foreach (var t in found)
                {
                    var mf = t.GetComponent<MeshFilter>();
                    if (!mf || !mf.sharedMesh) { report.Error("collider swap without a mesh: " + t.name); continue; }
                    if (catalogue.Contains(t.name) || IsRover(plan.site, t.name)) { report.Error("collider swap not allowed on catalogue/rover: " + t.name); continue; }
                    var boxes = t.GetComponents<BoxCollider>();
                    report.Change("collider", t.name, boxes.Length + " box collider(s) -> mesh collider (" + (cs.why ?? "") + ")");
                    if (!apply) continue;
                    foreach (var bc in boxes) Undo.DestroyObjectImmediate(bc);
                    if (!t.GetComponent<MeshCollider>()) { var mc = Undo.AddComponent<MeshCollider>(t.gameObject); mc.sharedMesh = mf.sharedMesh; }
                }
            }

            // 1. originals whose look is replaced: renderer off, NavProxy marker (name, mesh, collider kept)
            foreach (string spec in plan.proxies ?? new string[0])
            {
                // "Name" (every object of that name) or "Name@x,z" (the one nearest that point, within 1.5 m)
                string name = spec.Split('@')[0];
                var found = FindAll(env, name);
                if (spec.Contains("@"))
                {
                    var xz = spec.Split('@')[1].Split(',');
                    var at = new Vector2(float.Parse(xz[0], System.Globalization.CultureInfo.InvariantCulture), float.Parse(xz[1], System.Globalization.CultureInfo.InvariantCulture));
                    found = found.Where(t => (new Vector2(t.position.x, t.position.z) - at).magnitude < 1.5f).OrderBy(t => (new Vector2(t.position.x, t.position.z) - at).magnitude).Take(1).ToList();
                }
                if (found.Count == 0) { report.Error("proxy target not found: " + name); continue; }
                foreach (var t in found)
                {
                    if (catalogue.Contains(t.name)) { report.Error("catalogue object cannot be proxied (use an upgrade): " + t.name); continue; }
                    if (IsRover(plan.site, t.name)) { report.Error("the rover is never modified: " + t.name); continue; }
                    var r = t.GetComponent<MeshRenderer>();
                    if (!r) { report.Warn("no renderer on " + t.name); continue; }
                    report.Change("proxy", t.name, r.enabled ? "renderer off + NavProxy" : "already proxy");
                    if (!apply || t.GetComponent<NavProxy>()) continue;
                    Undo.RecordObject(r, "remaster proxy"); r.enabled = false;
                    Undo.AddComponent<NavProxy>(t.gameObject);
                }
            }

            // 2. catalogue equipment upgraded in place: same object, new detailed mesh, original kept as <id>.nav child
            foreach (var u in plan.upgrades ?? new Upgrade[0])
            {
                var t = u.id.Contains("@") ? FindNear(env, u.id) : env.Find(u.id);
                if (!t) { report.Error("upgrade target not found: " + u.id); continue; }
                if (IsRover(plan.site, t.name)) { report.Error("the rover is never modified: " + u.id); continue; }
                string key = Safe(u.id);                       // asset file names
                Material[] Swap(Material[] mats)
                {
                    if (u.swap == null || u.swap.Length == 0) return mats;
                    var outMats = (Material[])mats.Clone();
                    foreach (var pair in u.swap)
                    {
                        var kv = pair.Split('=');
                        if (kv.Length != 2) { report.Error(u.id + ": bad swap " + pair); continue; }
                        var to = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + kv[1] + ".mat");
                        if (!to) { report.Error(u.id + ": swap material missing " + kv[1]); continue; }
                        for (int i = 0; i < outMats.Length; i++) if (outMats[i] && outMats[i].name == kv[0]) outMats[i] = to;
                    }
                    return outMats;
                }
                var source = LoadMesh(u.model, u.mesh, out var sourceMaterials);
                if (!source) { report.Error("model mesh not found for " + u.id + ": " + u.model + " / " + u.mesh); continue; }
                var filter = t.GetComponent<MeshFilter>(); var renderer = t.GetComponent<MeshRenderer>();
                var navT = t.Find(t.name + ".nav");
                var original = navT ? navT.GetComponent<MeshFilter>().sharedMesh : filter.sharedMesh;
                var originalMaterials = navT ? navT.GetComponent<MeshRenderer>().sharedMaterials : renderer.sharedMaterials;
                // Real-world mesh placed at the object's position (+offset, yaw), expressed in the object's local frame.
                var world = Matrix4x4.TRS(t.position + V(u.offset), Quaternion.Euler(0, u.yaw, 0), Vector3.one);
                var toLocal = t.worldToLocalMatrix * world;
                var oldBounds = renderer.bounds;
                var baked = BakeMesh(source, toLocal, plan.site, key);
                var newBounds = TransformBounds(baked.bounds, t.localToWorldMatrix);
                string cls(Bounds b) { float d = b.size.magnitude; return (d < 4.5f ? "<4.5" : d < 9 ? "<9" : d < 30 ? "<30" : ">=30"); }
                if (cls(oldBounds) != cls(newBounds)) report.Error(u.id + ": bounds class changes " + cls(oldBounds) + " -> " + cls(newBounds) + " (diag " + oldBounds.size.magnitude.ToString("0.00") + " -> " + newBounds.size.magnitude.ToString("0.00") + ")");
                report.Change("upgrade", u.id, "mesh " + source.name + " · tris " + Tris(original) + " -> " + Tris(baked) + " · diag " + oldBounds.size.magnitude.ToString("0.00") + " -> " + newBounds.size.magnitude.ToString("0.00"));
                if (!apply) continue;
                string path = "Assets/TatweerXR/Remaster/Art/Baked/" + plan.site + "/" + key + ".asset";
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                if (existing) { EditorUtility.CopySerialized(baked, existing); baked = existing; } else AssetDatabase.CreateAsset(baked, path);
                if (!navT)
                {
                    var nav = new GameObject(t.name + ".nav");
                    Undo.RegisterCreatedObjectUndo(nav, "remaster nav proxy");
                    nav.transform.SetParent(t, false); nav.layer = 0;
                    nav.AddComponent<MeshFilter>().sharedMesh = original;
                    var nr = nav.AddComponent<MeshRenderer>(); nr.sharedMaterials = originalMaterials; nr.enabled = false;
                    nav.AddComponent<NavProxy>();
                }
                Undo.RecordObject(filter, "remaster upgrade"); filter.sharedMesh = baked;
                Undo.RecordObject(renderer, "remaster upgrade"); renderer.sharedMaterials = Swap(sourceMaterials);
                Undo.RecordObject(t.gameObject, "remaster upgrade"); t.gameObject.layer = RemasterLayers.Scenery;
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic);
                // Level of detail and cheap shadows: the catalogue renderer stays LOD0 (contract: its own MeshFilter);
                // LOD1/LOD2 are children; every visual LOD casts no shadow, a hidden LOD2 copy casts them instead.
                var lodRenderers = new List<Renderer> { renderer };
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                foreach (var lod in new[] { "_LOD1", "_LOD2" })
                {
                    var lm = LoadMesh(u.model, (u.mesh ?? "").Replace("_LOD0", lod), out var lodMats);
                    if (!lm) { report.Warn(u.id + ": no " + lod + " mesh"); continue; }
                    var bakedLod = BakeMesh(lm, toLocal, plan.site, key + lod);
                    string lodPath = "Assets/TatweerXR/Remaster/Art/Baked/" + plan.site + "/" + key + lod + ".asset";
                    var existingLod = AssetDatabase.LoadAssetAtPath<Mesh>(lodPath);
                    if (existingLod) { EditorUtility.CopySerialized(bakedLod, existingLod); bakedLod = existingLod; } else AssetDatabase.CreateAsset(bakedLod, lodPath);
                    string childName = lod == "_LOD1" ? "lod1" : "lod2";     // neutral: never the parent's name (runtime keyword matching)
                    var child = t.Find(childName);
                    if (!child) { child = new GameObject(childName).transform; Undo.RegisterCreatedObjectUndo(child.gameObject, "remaster lod"); child.SetParent(t, false); }
                    child.gameObject.layer = RemasterLayers.Scenery;
                    var cf = child.GetComponent<MeshFilter>(); if (!cf) cf = child.gameObject.AddComponent<MeshFilter>(); cf.sharedMesh = bakedLod;
                    var cr = child.GetComponent<MeshRenderer>(); if (!cr) cr = child.gameObject.AddComponent<MeshRenderer>(); cr.sharedMaterials = Swap(lodMats);
                    cr.shadowCastingMode = ShadowCastingMode.Off; cr.receiveGI = ReceiveGI.LightProbes;
                    lodRenderers.Add(cr);
                    if (lod == "_LOD2")
                    {
                        var sh = t.Find("shadow");
                        if (!sh) { sh = new GameObject("shadow").transform; Undo.RegisterCreatedObjectUndo(sh.gameObject, "remaster shadow"); sh.SetParent(t, false); }
                        sh.gameObject.layer = RemasterLayers.Scenery;
                        var sf = sh.GetComponent<MeshFilter>(); if (!sf) sf = sh.gameObject.AddComponent<MeshFilter>(); sf.sharedMesh = bakedLod;
                        var sr = sh.GetComponent<MeshRenderer>(); if (!sr) sr = sh.gameObject.AddComponent<MeshRenderer>(); sr.sharedMaterials = Swap(lodMats);
                        sr.shadowCastingMode = ShadowCastingMode.ShadowsOnly;
                    }
                }
                var lodGroup = t.GetComponent<LODGroup>(); if (!lodGroup) lodGroup = Undo.AddComponent<LODGroup>(t.gameObject);
                // P5: the heavy LOD0 only when the asset fills a good part of the picture (inspection close-ups);
                // LOD1 (45 % triangles) below that (was .30 / .10; Police P-001)
                var levels = new List<LOD> { new LOD(.45f, new[] { lodRenderers[0] }) };
                if (lodRenderers.Count > 1) levels.Add(new LOD(.15f, new[] { lodRenderers[1] }));
                if (lodRenderers.Count > 2) levels.Add(new LOD(.012f, new[] { lodRenderers[2] }));
                lodGroup.SetLODs(levels.ToArray()); lodGroup.RecalculateBounds();
                // Line of sight and picking follow the visual (navigation keeps the original): the original collider is
                // replaced by a mesh collider on the LOD2 visual (same silhouette, a fraction of the triangles).
                var lod2 = t.Find("lod2");
                var sightMesh = lod2 && lod2.GetComponent<MeshFilter>() ? lod2.GetComponent<MeshFilter>().sharedMesh : baked;
                foreach (var c in t.GetComponents<Collider>()) Undo.DestroyObjectImmediate(c);
                var sight = Undo.AddComponent<MeshCollider>(t.gameObject); sight.sharedMesh = sightMesh;
            }

            // 3. new Scenery: rebuilt from the plan under one group under the environment root
            var group = env.Find(plan.group);
            if (apply)
            {
                if (group) Undo.DestroyObjectImmediate(group.gameObject);
                group = new GameObject(plan.group).transform;
                Undo.RegisterCreatedObjectUndo(group.gameObject, "remaster group");
                group.SetParent(env, false); group.gameObject.layer = RemasterLayers.Scenery;
            }
            int placed = 0;
            foreach (var p in plan.placements ?? new Placement[0])
            {
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(p.model);
                if (!model) { report.Error("placement model missing: " + p.model); continue; }
                foreach (var k in Keywords) if ((p.name ?? model.name).Contains(k)) report.Error("placement name contains runtime keyword '" + k + "': " + p.name);
                placed++;
                if (!apply) continue;
                var zone = group.Find(p.zone ?? "misc");
                if (!zone) { zone = new GameObject(p.zone ?? "misc").transform; zone.SetParent(group, false); zone.gameObject.layer = RemasterLayers.Scenery; }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(model, scene);
                go.name = string.IsNullOrEmpty(p.name) ? model.name : p.name;
                go.transform.SetParent(zone, false);
                go.transform.SetPositionAndRotation(V(p.pos), Quaternion.Euler(0, p.yaw, 0));
                if (p.scale != null && p.scale.Length == 3) go.transform.localScale = V(p.scale);
                foreach (var tr in go.GetComponentsInChildren<Transform>(true)) tr.gameObject.layer = RemasterLayers.Scenery;
                var flags = StaticEditorFlags.ContributeGI | StaticEditorFlags.OccluderStatic | StaticEditorFlags.OccludeeStatic | StaticEditorFlags.ReflectionProbeStatic;
                foreach (var tr in go.GetComponentsInChildren<Transform>(true)) GameObjectUtility.SetStaticEditorFlags(tr.gameObject, flags);
                foreach (var r in go.GetComponentsInChildren<MeshRenderer>(true))
                    if (p.noShadows) r.shadowCastingMode = ShadowCastingMode.Off;
                if (p.collider == "none") foreach (var c in go.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
                if (p.ground) go.AddComponent<RemasterGround>();
            }
            report.Change("placements", plan.group, placed + " placements" + (apply ? " instantiated" : " planned"));
            if (plan.decals != null && plan.decals.Length > 0) PlaceDecals(plan, env, group, report, apply);
            if (plan.signs != null && plan.signs.Length > 0) PlaceSigns(plan, env, group, report, apply);

            // sky material the lighting is baked with (equirect HDRI through the Live Ops Sky shader)
            if (!string.IsNullOrEmpty(plan.skyMaterial))
            {
                var sky = AssetDatabase.LoadAssetAtPath<Material>(plan.skyMaterial);
                if (!sky) report.Error("sky material missing: " + plan.skyMaterial);
                else { report.Change("sky", plan.skyMaterial, "RenderSettings.skybox"); if (apply) RenderSettings.skybox = sky; }
            }

            if (apply)
            {
                EditorSceneManager.MarkSceneDirty(scene);
                if (!EditorSceneManager.SaveScene(scene)) report.Error("scene could not be saved");
                AssetDatabase.SaveAssets();
            }
            Validate(scene, plan.site, report, apply);
            report.Write(reportPath);
            if (report.Errors > 0 && apply) throw new Exception("Remaster apply finished with " + report.Errors + " errors: see " + reportPath);
        }

        public static void Validate()
        {
            string site = Arg("-remasterSite");
            var scene = EditorSceneManager.OpenScene(Scenes[site], OpenSceneMode.Single);
            var report = new Report(site, "validate");
            Validate(scene, site, report, true);
            report.Write(Arg("-remasterReport"));
        }

        static void ReskinAll(Plan plan, Transform env, HashSet<string> catalogue, Report report, bool apply)
        {
            // First matching entry wins; entries with an object list apply only to those objects.
            var entries = new List<(MapEntry e, Material m, HashSet<string> only)>();
            foreach (var e in plan.reskin.map)
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + e.to + ".mat");
                if (!m) { report.Error("re-skin target material missing: " + e.to); continue; }
                entries.Add((e, m, e.objects != null && e.objects.Length > 0 ? new HashSet<string>(e.objects) : null));
            }
            var exclude = new HashSet<string>(plan.reskin.exclude ?? new string[0]);
            var cache = new Dictionary<string, Mesh>();
            int objects = 0, meshes = 0;
            string folder = "Assets/TatweerXR/Remaster/Art/Reskin/" + plan.site + "/";
            foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (r.gameObject.layer != 0 || !r.enabled || exclude.Any(x => r.name.Contains(x)) || IsRover(plan.site, r.name) || r.GetComponent<NavProxy>()) continue;
                var f = r.GetComponent<MeshFilter>(); if (!f || !f.sharedMesh) continue;
                var mats = r.sharedMaterials; bool any = false;
                var next = (Material[])mats.Clone();
                var mapped = new bool[mats.Length];
                for (int i = 0; i < mats.Length; i++)
                {
                    string from = mats[i] ? mats[i].name.Replace(" (Instance)", "") : "";
                    foreach (var (e, to, only) in entries)
                        if (e.from == from && (only == null || only.Contains(r.name))) { next[i] = to; any = true; mapped[i] = true; break; }
                }
                if (!any) continue;
                objects++;
                var source = f.sharedMesh;
                bool already = AssetDatabase.GetAssetPath(source).StartsWith(folder);
                Vector3 scale = r.transform.lossyScale;
                string key = (already ? AssetDatabase.GetAssetPath(source) : AssetDatabase.GetAssetPath(source) + "#" + source.name) + "@" + scale.ToString("F3") + "/" + string.Concat(mapped.Select(m => m ? '1' : '0'));
                if (!cache.TryGetValue(key, out var mesh))
                {
                    if (already) mesh = source;
                    else
                    {
                        mesh = MetricCopy(source, scale, mapped);
                        meshes++;
                        if (apply)
                        {
                            Directory.CreateDirectory(folder);
                            string path = folder + Safe(source.name) + "_" + Math.Abs(key.GetHashCode()).ToString("x8") + ".asset";
                            var existing = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                            if (existing) { EditorUtility.CopySerialized(mesh, existing); mesh = existing; }   // update in place, GUID kept
                            else AssetDatabase.CreateAsset(mesh, path);
                        }
                    }
                    cache[key] = mesh;
                }
                if (!apply) continue;
                Undo.RecordObject(f, "remaster reskin"); f.sharedMesh = mesh;
                Undo.RecordObject(r, "remaster reskin"); r.sharedMaterials = next;
                GameObjectUtility.SetStaticEditorFlags(r.gameObject, GameObjectUtility.GetStaticEditorFlags(r.gameObject) | StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic);
            }
            report.Change("reskin", plan.site, objects + " objects, " + meshes + " new metric-UV meshes");
        }

        static string Safe(string s) { var b = new StringBuilder(); foreach (char c in s) b.Append(char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_'); return b.ToString(); }

        // Same positions and triangles (navigation and picking unchanged). UV0 becomes a metric box projection chosen per
        // triangle by its face normal (object space scaled to metres); a vertex shared by triangles projected along
        // different axes is duplicated (same position) so no triangle is smeared. UV2 is a fresh lightmap unwrap.
        // Only submeshes whose material is re-mapped get the metric projection; the others (sign graphics, glass, atlases)
        // keep their original UVs.
        static Mesh MetricCopy(Mesh source, Vector3 scale, bool[] mapped)
        {
            var v = source.vertices; var n = source.normals; var t = source.tangents; var c = source.colors32; var uv0 = source.uv;
            var outV = new List<Vector3>(v.Length); var outN = new List<Vector3>(v.Length); var outT = new List<Vector4>(v.Length);
            var outC = new List<Color32>(v.Length); var outUV = new List<Vector2>(v.Length);
            var remap = new Dictionary<long, int>();
            var subs = new List<int[]>();
            for (int s = 0; s < source.subMeshCount; s++)
            {
                var tri = source.GetTriangles(s);
                var res = new int[tri.Length];
                for (int i = 0; i < tri.Length; i += 3)
                {
                    Vector3 a = Vector3.Scale(v[tri[i]], scale), b = Vector3.Scale(v[tri[i + 1]], scale), cc = Vector3.Scale(v[tri[i + 2]], scale);
                    var fn = Vector3.Cross(b - a, cc - a);
                    float ax = Mathf.Abs(fn.x), ay = Mathf.Abs(fn.y), az = Mathf.Abs(fn.z);
                    bool project = s < mapped.Length && mapped[s];
                    int axis = !project ? 3 : ay >= ax && ay >= az ? 1 : ax >= az ? 0 : 2;
                    for (int k = 0; k < 3; k++)
                    {
                        int src = tri[i + k];
                        long key = (long)src * 4 + axis;
                        if (!remap.TryGetValue(key, out int idx))
                        {
                            idx = outV.Count; remap[key] = idx;
                            var p = Vector3.Scale(v[src], scale);
                            outV.Add(v[src]);
                            if (n.Length == v.Length) outN.Add(n[src]);
                            if (t.Length == v.Length) outT.Add(t[src]);
                            if (c.Length == v.Length) outC.Add(c[src]);
                            outUV.Add(axis == 3 ? (uv0.Length == v.Length ? uv0[src] : Vector2.zero) : axis == 1 ? new Vector2(p.x, p.z) : axis == 0 ? new Vector2(p.z, p.y) : new Vector2(p.x, p.y));
                        }
                        res[i + k] = idx;
                    }
                }
                subs.Add(res);
            }
            var mesh = new Mesh { name = source.name + " (metric)" };
            if (outV.Count > 65000) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(outV);
            if (outN.Count == outV.Count) mesh.SetNormals(outN); else mesh.RecalculateNormals();
            if (outC.Count == outV.Count) mesh.SetColors(outC);
            mesh.SetUVs(0, outUV);
            mesh.subMeshCount = subs.Count;
            for (int s = 0; s < subs.Count; s++) mesh.SetTriangles(subs[s], s, false);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            UnwrapParam.SetDefaults(out var settings); settings.packMargin = 8f / 1024f;
            Unwrapping.GenerateSecondaryUVSet(mesh, settings);
            mesh.UploadMeshData(false);
            return mesh;
        }

        // ------------------------------------------------------------------------------------------- contract checks

        static void Validate(Scene scene, string site, Report report, bool applied)
        {
            var env = EnvironmentRoot(scene, report);
            if (!env) return;
            var catalogue = CatalogueIds(site);
            foreach (string id in catalogue)
            {
                var all = FindAll(env, id).Where(t => t.gameObject.activeInHierarchy).ToList();
                if (all.Count != 1) { report.Error("catalogue id " + id + " present " + all.Count + " times (must be exactly 1)"); continue; }
                var f = all[0].GetComponent<MeshFilter>(); var r = all[0].GetComponent<MeshRenderer>();
                if (!f || !r || !f.sharedMesh) report.Error(id + ": needs its own MeshFilter and MeshRenderer");
                else if (!f.sharedMesh.isReadable) report.Error(id + ": mesh not readable");
            }
            int scenery = 0, missingBase = 0;
            foreach (var r in env.GetComponentsInChildren<Renderer>(true))
            {
                if (r.gameObject.layer == RemasterCameras.HeatLayerGuard) report.Error("renderer on heat layer 31: " + r.name);
                if (r.gameObject.layer != RemasterLayers.Scenery) continue;
                scenery++;
                foreach (var k in Keywords) if (r.name.Contains(k) && !catalogue.Contains(r.name) && !r.transform.Find(r.name + ".nav")) report.Warn("Scenery name contains runtime keyword '" + k + "': " + r.name);
                foreach (var m in r.sharedMaterials)
                {
                    if (!m) { report.Error("null material on " + r.name); continue; }
                    if (m.HasProperty("_BaseMap") && !m.GetTexture("_BaseMap")) missingBase++;
                    if (m.shader && m.shader.name == "Hidden/InternalErrorShader") report.Error("pink (error) shader on " + r.name);
                }
                var mf = r.GetComponent<MeshFilter>();
                if (mf && mf.sharedMesh && !mf.sharedMesh.isReadable) report.Warn("Scenery mesh not readable (picker/nav ignore it): " + r.name);
            }
            if (missingBase > 0) report.Error(missingBase + " Scenery material slots without a _BaseMap texture (V8 validator rule)");
            foreach (var go in scene.GetRootGameObjects())
                foreach (var c in go.GetComponentsInChildren<Component>(true))
                    if (c == null) { report.Error("missing script on " + go.name); break; }
            report.Note("scenery renderers", scenery.ToString());
            if (applied) CorridorAndGround(scene, site, env, report);
        }

        // Rebuild the navigation exactly like the robot node (layer-0 render meshes + NavProxy meshes), then check that no
        // Scenery solid enters the walkable space (0.1-1.8 m above it, inflated by the agent radius) and that ground
        // visuals lie within 3 cm of the original ground.
        static void CorridorAndGround(Scene scene, string site, Transform env, Report report)
        {
            // Same settings and volume as RobotSite.BuildNavigation: route area (rover + route landing/aim points) +40 m.
            var settings = NavMesh.GetSettingsByID(0);   // a copy: CreateSettings would persist a new agent type in ProjectSettings
            settings.agentRadius = .42f; settings.agentHeight = 1.8f; settings.agentClimb = .3f; settings.agentSlope = 28f;
            var bounds = RouteVolume(site, env, out var rover, out var hidden);
            // As at run time: the rover and the site script's hidden objects are inactive while navigation is built.
            var restore = new List<GameObject>();
            foreach (var g in hidden.Append(rover ? rover.gameObject : null)) if (g && g.activeSelf) { g.SetActive(false); restore.Add(g); }
            var sources = new List<NavMeshBuildSource>();
            NavMeshBuilder.CollectSources(bounds, 1, NavMeshCollectGeometry.RenderMeshes, 0, new List<NavMeshBuildMarkup>(), sources);
            foreach (var proxy in Object.FindObjectsByType<NavProxy>(FindObjectsSortMode.InstanceID))
            {
                var f = proxy.GetComponent<MeshFilter>(); var pr = proxy.GetComponent<Renderer>();
                if (!f || !f.sharedMesh || proxy.gameObject.layer != 0 || (pr && pr.enabled)) continue;
                sources.Add(new NavMeshBuildSource { shape = NavMeshBuildSourceShape.Mesh, sourceObject = f.sharedMesh, transform = f.transform.localToWorldMatrix, area = 0 });
            }
            var data = NavMeshBuilder.BuildNavMeshData(settings, sources, bounds, Vector3.zero, Quaternion.identity);
            foreach (var g in restore) g.SetActive(true);
            var instance = NavMesh.AddNavMeshData(data);
            var tri = NavMesh.CalculateTriangulation();
            report.Note("editor navmesh", tri.vertices.Length + " vertices, " + tri.indices.Length / 3 + " triangles");
            string hash = NavHash(tri);
            report.Note("editor navmesh sha256", hash);
            string baseline = Arg("-remasterNavBaseline", "Captures/baseline/unity/" + site + "/nav.json");
            if (File.Exists(baseline))
            {
                string want = File.ReadAllText(baseline);
                int i0 = want.IndexOf("\"sha256\":\"") + 10;
                want = i0 >= 10 ? want.Substring(i0, 64) : "";
                if (want == hash) report.Note("navigation", "IDENTICAL to baseline " + baseline);
                else report.Error("navigation differs from baseline (" + hash.Substring(0, 12) + " vs " + (want.Length >= 12 ? want.Substring(0, 12) : want) + ")");
            }

            // sample walkable points on a 0.5 m grid inside nav triangles near the route (where the robot actually drives).
            // Only triangles the robot can be on count: the builder also makes unreachable islands on top of vehicles,
            // roofs and tanks. The robot starts at home (rover foot) and is placed (Warp) only at catalogue stop points,
            // both snapped as RobotSite.OnNavMesh does; it drives from there (CalculatePath = the run-time query).
            var samples = new List<Vector3>();
            var seeds = new List<Vector3>();
            Vector3? Snap(Vector3 p, float reach)
            {
                var g = new Vector3(p.x, Mathf.Min(p.y, .4f), p.z);
                if (NavMesh.SamplePosition(g, out var h, 1.2f, NavMesh.AllAreas) || NavMesh.SamplePosition(g, out h, reach, NavMesh.AllAreas)) return h.position;
                return null;
            }
            if (rover)
            {
                var rr = rover.GetComponent<Renderer>();
                var foot = rr ? new Vector3(rr.bounds.center.x, rr.bounds.min.y, rr.bounds.center.z) : rover.position;
                if (Snap(foot, 4f) is Vector3 home) seeds.Add(home);
            }
            foreach (var ins in JsonUtility.FromJson<TatweerXR.Showcase8.ScenarioDefinition>(AssetDatabase.LoadAssetAtPath<TextAsset>(Missions[site]).text).instruments)
                if (Snap(ins.landing, 5f) is Vector3 stop) seeds.Add(stop);
            bool haveDock = seeds.Count > 0;
            float groundY = haveDock ? seeds[0].y : 0;
            var path = new NavMeshPath(); int islandTriangles = 0, islandSamples = 0; var groundIslands = new List<string>();
            for (int i = 0; i + 2 < tri.indices.Length; i += 3)
            {
                Vector3 a = tri.vertices[tri.indices[i]], b = tri.vertices[tri.indices[i + 1]], c = tri.vertices[tri.indices[i + 2]];
                if (haveDock)
                {
                    var centre = (a + b + c) / 3f;
                    bool reachable = false;
                    if (NavMesh.SamplePosition(centre, out var ch, .3f, NavMesh.AllAreas))
                        foreach (var seed in seeds)
                            if (NavMesh.CalculatePath(seed, ch.position, NavMesh.AllAreas, path) && path.status == NavMeshPathStatus.PathComplete) { reachable = true; break; }
                    if (!reachable && centre.y < groundY + .6f && groundIslands.Count < 12) groundIslands.Add(centre.ToString("F1"));
                    if (!reachable) { islandTriangles++; islandSamples += Mathf.Clamp(Mathf.CeilToInt(Vector3.Cross(b - a, c - a).magnitude * .5f / .25f), 1, 400); continue; }
                }
                float area = Vector3.Cross(b - a, c - a).magnitude * .5f;
                int n = Mathf.Clamp(Mathf.CeilToInt(area / .25f), 1, 400);
                var rand = new System.Random(i);
                for (int k = 0; k < n; k++)
                {
                    float u = (float)rand.NextDouble(), v = (float)rand.NextDouble();
                    if (u + v > 1) { u = 1 - u; v = 1 - v; }
                    samples.Add(a + (b - a) * u + (c - a) * v);
                }
            }
            int intrusions = 0;
            var solids = env.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.gameObject.layer == RemasterLayers.Scenery && r.enabled && !r.GetComponentInParent<RemasterGround>() && !IsDecal(r) && !IsFlushSign(r)).ToList();
            var listed = new HashSet<string>();
            var clusters = new Dictionary<MeshRenderer, HashSet<(int, int, int)>>();
            foreach (var r in solids)
            {
                var bb = r.bounds; bb.Expand(new Vector3(.84f, 0, .84f));
                foreach (var s in samples)
                {
                    if (s.x < bb.min.x || s.x > bb.max.x || s.z < bb.min.z || s.z > bb.max.z) continue;
                    if (bb.max.y < s.y + .1f || bb.min.y > s.y + 1.8f) continue;
                    // bounds overlap: confirm with the actual triangles (a vertical ray band through the sample)
                    if (!Blocks(r, s, out var hitVertex, out float depth)) continue;
                    // Upgraded catalogue equipment: compare with its original (the .nav child). The NavMesh is voxelised, so
                    // walkable samples can lie closer than 0.42 m to the original itself; only getting closer than the
                    // original did (by more than 5 cm) is an intrusion.
                    var original = OriginalOf(r);
                    if (original && 0.42f - depth >= OriginalDistance(original, s) - .05f) continue;
                    // every intruding location (clustered at 0.25 m, up to 10 per renderer), not only the first: one run shows all
                    var cell = (Mathf.RoundToInt(hitVertex.x * 4), Mathf.RoundToInt(hitVertex.y * 4), Mathf.RoundToInt(hitVertex.z * 4));
                    if (!clusters.TryGetValue(r, out var seen)) clusters[r] = seen = new HashSet<(int, int, int)>();
                    if (!seen.Add(cell) || seen.Count > 10) continue;
                    intrusions++;
                    if (listed.Count < 80) { listed.Add(r.name + cell); report.Error("Scenery intrudes into walkable space: " + HierarchyPath(r.transform) + " near " + s.ToString("F2") + " · vertex " + hitVertex.ToString("F2") + " · " + (depth * 100).ToString("0") + " cm inside the robot's clearance"); }
                }
            }
            report.Note("walkable samples", samples.Count.ToString());
            report.Note("unreachable nav islands skipped", haveDock ? islandTriangles + " triangles, " + islandSamples + " samples (reachability from home + " + (seeds.Count - 1) + " stop points)" : "none (no home or stop point on the NavMesh: all triangles sampled)");
            report.Note("unreachable islands near ground level", groundIslands.Count == 0 ? "none" : string.Join(" ", groundIslands));
            report.Note("corridor intrusions", intrusions.ToString());
            // ground height: new ground vs original ground under each sample
            var grounds = env.GetComponentsInChildren<RemasterGround>(true);
            if (grounds.Length > 0)
            {
                var temp = new List<Object>();
                var groundColliders = new List<Collider>();
                foreach (var g in grounds) foreach (var f in g.GetComponentsInChildren<MeshFilter>()) { var mc = f.gameObject.AddComponent<MeshCollider>(); mc.sharedMesh = f.sharedMesh; temp.Add(mc); groundColliders.Add(mc); }
                var originals = new List<Collider>();
                foreach (var p in Object.FindObjectsByType<NavProxy>(FindObjectsSortMode.None))
                { var f = p.GetComponent<MeshFilter>(); if (!f) continue; var mc = p.gameObject.AddComponent<MeshCollider>(); mc.sharedMesh = f.sharedMesh; temp.Add(mc); originals.Add(mc); }
                Physics.SyncTransforms();
                float worst = 0; int compared = 0, over = 0;
                foreach (var s in samples)
                {
                    var ray = new Ray(s + Vector3.up * 2f, Vector3.down);
                    float gy = float.NaN, oy = float.NaN;
                    // the surface nearest to the navigation height on each side (ignores plinths and overhead parts)
                    foreach (var c in groundColliders) if (c.Raycast(ray, out var h, 4f) && (float.IsNaN(gy) || Mathf.Abs(h.point.y - s.y) < Mathf.Abs(gy - s.y))) gy = h.point.y;
                    foreach (var c in originals) if (c.Raycast(ray, out var h, 4f) && (float.IsNaN(oy) || Mathf.Abs(h.point.y - s.y) < Mathf.Abs(oy - s.y))) oy = h.point.y;
                    if (float.IsNaN(gy) || float.IsNaN(oy)) continue;
                    compared++; float d = Mathf.Abs(gy - oy); worst = Mathf.Max(worst, d); if (d > .03f) over++;
                }
                foreach (var o in temp) Object.DestroyImmediate(o);
                report.Note("ground height compared", compared + " samples, worst " + (worst * 100).ToString("0.0") + " cm, over 3 cm: " + over);
                if (over > 0) report.Error("new ground differs from the original walkable ground by more than 3 cm at " + over + " samples (worst " + (worst * 100).ToString("0.0") + " cm)");
            }
            instance.Remove(); Object.DestroyImmediate(data);
        }

        // The original kept for an upgraded object: its own "<name>.nav" child, or (for its LOD and shadow children) the
        // parent's.
        static MeshFilter OriginalOf(MeshRenderer r)
        {
            foreach (var owner in new[] { r.transform, r.transform.parent })
            {
                if (!owner) continue;
                foreach (Transform c in owner)
                    if (c.GetComponent<NavProxy>() && c.name == owner.name + ".nav") return c.GetComponent<MeshFilter>();
            }
            return null;
        }

        // Horizontal distance from a sample to the original's footprint (AABB of its vertices 0.1-1.8 m above the sample).
        static float OriginalDistance(MeshFilter f, Vector3 s)
        {
            var m = f.transform.localToWorldMatrix; float x0 = 1e9f, x1 = -1e9f, z0 = 1e9f, z1 = -1e9f; bool any = false;
            foreach (var v in f.sharedMesh.vertices)
            {
                var p = m.MultiplyPoint3x4(v); float dy = p.y - s.y;
                if (dy < .1f || dy > 1.8f) continue;
                any = true; x0 = Mathf.Min(x0, p.x); x1 = Mathf.Max(x1, p.x); z0 = Mathf.Min(z0, p.z); z1 = Mathf.Max(z1, p.z);
            }
            if (!any) return 1e9f;
            float dx = Mathf.Max(0, Mathf.Max(x0 - s.x, s.x - x1)), dz = Mathf.Max(0, Mathf.Max(z0 - s.z, s.z - z1));
            return Mathf.Sqrt(dx * dx + dz * dz);
        }

        static Bounds RouteVolume(string site, Transform env, out Transform rover, out List<GameObject> hidden)
        {
            string scene = System.IO.Path.GetFileNameWithoutExtension(Scenes[site]);
            var script = JsonUtility.FromJson<TatweerXR.LiveOps.SiteScript>(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/TatweerXR/LiveOps/Resources/LiveOps/" + scene + ".json").text);
            var catalogue = JsonUtility.FromJson<TatweerXR.Showcase8.ScenarioDefinition>(AssetDatabase.LoadAssetAtPath<TextAsset>(Missions[site]).text);
            var byId = catalogue.instruments.ToDictionary(i => i.id);
            Vector3 near = byId.TryGetValue(script.dockId ?? "", out var dock) ? dock.aim : Vector3.zero;
            rover = null; float best = float.MaxValue;
            hidden = new List<GameObject>();
            if (script.hide != null) foreach (string name in script.hide) { var h = GameObject.Find(name); if (h) hidden.Add(h); }
            foreach (var f in Object.FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
                if (f.name == script.robotObject && (f.transform.position - near).sqrMagnitude < best) { best = (f.transform.position - near).sqrMagnitude; rover = f.transform; }
            var area = new Bounds(rover ? rover.position : Vector3.zero, Vector3.zero);
            foreach (string id in script.route) if (byId.TryGetValue(id, out var ins)) { area.Encapsulate(ins.landing); area.Encapsulate(ins.aim); }
            return new Bounds(new Vector3(area.center.x, 5f, area.center.z), new Vector3(area.size.x + 40f, 14f, area.size.z + 40f));
        }

        // Same hash as RobotSite.NavFingerprint: vertices rounded to a millimetre, then indices, SHA-256.
        static string NavHash(NavMeshTriangulation tri)
        {
            var bytes = new List<byte>(tri.vertices.Length * 12 + tri.indices.Length * 4);
            foreach (var v in tri.vertices)
            {
                bytes.AddRange(BitConverter.GetBytes(Mathf.RoundToInt(v.x * 1000)));
                bytes.AddRange(BitConverter.GetBytes(Mathf.RoundToInt(v.y * 1000)));
                bytes.AddRange(BitConverter.GetBytes(Mathf.RoundToInt(v.z * 1000)));
            }
            foreach (int i in tri.indices) bytes.AddRange(BitConverter.GetBytes(i));
            using (var sha = System.Security.Cryptography.SHA256.Create())
                return string.Concat(sha.ComputeHash(bytes.ToArray()).Select(b => b.ToString("x2")));
        }

        // A vertex inside the robot's clearance cylinder around a walkable sample (radius 0.42 m, 0.1-1.8 m above it).
        // Reports the deepest such vertex.
        static bool Blocks(MeshRenderer r, Vector3 s, out Vector3 worst, out float depth)
        {
            worst = Vector3.zero; depth = 0;
            var f = r.GetComponent<MeshFilter>();
            if (!f || !f.sharedMesh || !f.sharedMesh.isReadable) { depth = .42f; return true; }   // cannot prove otherwise: report
            var m = r.transform.localToWorldMatrix; var v = f.sharedMesh.vertices;
            bool hit = false;
            for (int i = 0; i < v.Length; i++)
            {
                var p = m.MultiplyPoint3x4(v[i]);
                float dy = p.y - s.y;
                if (dy < .1f || dy > 1.8f) continue;
                float d = new Vector2(p.x - s.x, p.z - s.z).magnitude;
                if (d < .42f && .42f - d > depth) { depth = .42f - d; worst = p; hit = true; }
            }
            return hit;
        }

        // ------------------------------------------------------------------------------------------- helpers

        static Transform EnvironmentRoot(Scene scene, Report report)
        {
            var roots = scene.GetRootGameObjects().Where(g => g.name.EndsWith(" environment")).ToList();
            if (roots.Count != 1) { report.Error("expected exactly one root ending in ' environment', found " + roots.Count); return null; }
            return roots[0].transform;
        }

        static HashSet<string> CatalogueIds(string site)
        {
            var text = AssetDatabase.LoadAssetAtPath<TextAsset>(Missions[site]).text;
            var instruments = new HashSet<string>();
            var catalogue = JsonUtility.FromJson<TatweerXR.Showcase8.ScenarioDefinition>(text);
            foreach (var i in catalogue.instruments) instruments.Add(i.id);
            return instruments;
        }

        static bool IsRover(string site, string name) => name == "InspectionRover" || name == "ROVER-R2" || name == "ROVER-P2";

        static List<Transform> FindAll(Transform env, string name) => env.GetComponentsInChildren<Transform>(true).Where(t => t.name == name).ToList();

        static Vector3 V(float[] a) => a == null || a.Length < 3 ? Vector3.zero : new Vector3(a[0], a[1], a[2]);

        static string HierarchyPath(Transform t) => t.parent ? HierarchyPath(t.parent) + "/" + t.name : t.name;

        static long Tris(Mesh m) { long n = 0; for (int i = 0; i < m.subMeshCount; i++) n += m.GetIndexCount(i) / 3; return n; }

        static Mesh LoadMesh(string modelPath, string meshName, out Material[] materials)
        {
            materials = null;
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (!model) return null;
            foreach (var f in model.GetComponentsInChildren<MeshFilter>(true))
                if (f.sharedMesh && (string.IsNullOrEmpty(meshName) || f.name == meshName || f.sharedMesh.name == meshName))
                {
                    materials = f.GetComponent<MeshRenderer>().sharedMaterials;
                    return f.sharedMesh;
                }
            return null;
        }

        // A copy of the mesh with vertices, normals and tangents transformed (lightmap UVs and submeshes kept), readable.
        static Mesh BakeMesh(Mesh source, Matrix4x4 m, string site, string id)
        {
            var mesh = Object.Instantiate(source);
            mesh.name = id + " (remaster " + site + ")";
            var nm = m.inverse.transpose;
            var v = mesh.vertices; var n = mesh.normals; var t = mesh.tangents;
            for (int i = 0; i < v.Length; i++) v[i] = m.MultiplyPoint3x4(v[i]);
            for (int i = 0; i < n.Length; i++) n[i] = nm.MultiplyVector(n[i]).normalized;
            for (int i = 0; i < t.Length; i++) { var d = m.MultiplyVector(new Vector3(t[i].x, t[i].y, t[i].z)).normalized; t[i] = new Vector4(d.x, d.y, d.z, t[i].w * Mathf.Sign(m.determinant)); }
            mesh.vertices = v; if (n.Length > 0) mesh.normals = n; if (t.Length > 0) mesh.tangents = t;
            if (m.determinant < 0)
                for (int s = 0; s < mesh.subMeshCount; s++) { var tri = mesh.GetTriangles(s); for (int i = 0; i < tri.Length; i += 3) (tri[i + 1], tri[i + 2]) = (tri[i + 2], tri[i + 1]); mesh.SetTriangles(tri, s); }
            mesh.RecalculateBounds();
            mesh.UploadMeshData(false);
            return mesh;
        }

        static Bounds TransformBounds(Bounds b, Matrix4x4 m)
        {
            var r = new Bounds(m.MultiplyPoint3x4(b.center), Vector3.zero);
            for (int i = 0; i < 8; i++)
                r.Encapsulate(m.MultiplyPoint3x4(b.center + Vector3.Scale(b.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1))));
            return r;
        }

        internal sealed class Report
        {
            readonly StringBuilder changes = new StringBuilder(), errors = new StringBuilder(), warnings = new StringBuilder(), notes = new StringBuilder();
            readonly string site, mode;
            public int Errors, Warnings, Changes;
            public Report(string site, string mode) { this.site = site; this.mode = mode; }
            static string Q(string s) => "\"" + (s ?? "").Replace("\\", "/").Replace("\"", "'") + "\"";
            public void Change(string kind, string target, string what) { changes.Append(Changes++ > 0 ? "," : "").Append("{\"kind\":" + Q(kind) + ",\"target\":" + Q(target) + ",\"what\":" + Q(what) + "}"); }
            public void Error(string s) { errors.Append(Errors++ > 0 ? "," : "").Append(Q(s)); Debug.LogError("Remaster: " + s); }
            public void Warn(string s) { warnings.Append(Warnings++ > 0 ? "," : "").Append(Q(s)); Debug.LogWarning("Remaster: " + s); }
            public void Note(string k, string v) { notes.Append(notes.Length > 0 ? "," : "").Append(Q(k) + ":" + Q(v)); }
            public void Write(string path)
            {
                string json = "{\"site\":" + Q(site) + ",\"mode\":" + Q(mode) + ",\"when\":" + Q(DateTime.UtcNow.ToString("o")) + ",\"errors\":[" + errors + "],\"warnings\":[" + warnings + "],\"notes\":{" + notes + "},\"changes\":[" + changes + "]}";
                if (!string.IsNullOrEmpty(path)) { Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)); File.WriteAllText(path, json); }
                Debug.Log("Remaster " + mode + " " + site + ": " + Changes + " changes, " + Errors + " errors, " + Warnings + " warnings");
            }
        }
    }

    static class RemasterCameras { public const int HeatLayerGuard = 31; }
}
