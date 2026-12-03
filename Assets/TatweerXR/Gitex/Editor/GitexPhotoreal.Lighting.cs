using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TatweerXR.LiveOps;
using TatweerXR.Remaster;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace TatweerXR.Gitex.Editor
{
    // Baked light for the demo sectors, the same method as the remastered ADNOC / Civil Defence / Police sites
    // (RemasterLighting): HDR sky through the Live Ops Sky shader, the runtime SiteLook sun as a Mixed light (direct
    // light and shadows stay realtime), CPU progressive lightmapper (the GPU is shared), light probes where things
    // move and box-projected reflection probes. Without it the sectors were lit by a flat three-colour ambient.
    //   unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Bake -gitexSectors 9 [-force-vulkan]
    public static partial class GitexPhotoreal
    {
        const string LightingRoot = "Assets/TatweerXR/Gitex/Lighting/";
        const string Hdri = "drakensberg_solitary_mountain_puresky";

        // Compass direction towards the sun (Unity yaw, degrees) per sector: about 110° to the left of the locked
        // camera (shadows fall forward-right into the frame, lit faces still towards the camera); the desalination
        // hall takes its daylight from the open right-hand side as in the reference.
        const float SunElevation = 40f;
        static readonly Dictionary<int, float> SunToward = new Dictionary<int, float> { { 2, -109f }, { 5, -135f }, { 9, -96f }, { 11, 128f }, { 12, -39f } };

        // Interior sectors get denser reflection probes (the desalination hall is under a roof).
        static bool Interior(int n) => n == 11;

        public static void Bake()
        {
            foreach (int n in Requested()) BakeSector(n);
        }

        // Transforms that move at run time: their whole subtree stays dynamic (lit by probes, never lightmapped).
        static HashSet<Transform> Moving(Transform env)
        {
            var set = new HashSet<Transform>();
            foreach (var cm in env.GetComponentsInChildren<CoastalMotion>(true))
            {
                foreach (var f in typeof(CoastalMotion).GetFields())
                {
                    if (f.FieldType == typeof(Transform)) { var t = (Transform)f.GetValue(cm); if (t) set.Add(t); }
                    else if (f.FieldType == typeof(Transform[])) foreach (var t in (Transform[])f.GetValue(cm) ?? new Transform[0]) if (t) set.Add(t);
                }
            }
            foreach (var pm in env.GetComponentsInChildren<ProcessMotion>(true)) set.Add(pm.transform);
            return set;
        }

        static readonly string[] SurfaceFinishes = { "concrete", "asphalt", "gravel", "pavers", "plaster", "sandstone", "aluminium_cladding", "ro_polished_floor", "epoxy", "desert", "Graded aggregate", "airframe" };
        static bool IsSurface(string material) => SurfaceFinishes.Any(s => material.StartsWith(s) || material.Contains("-ground"));

        static bool Under(Transform t, HashSet<Transform> roots) { for (; t; t = t.parent) if (roots.Contains(t)) return true; return false; }

        static float SurfaceArea(Mesh m, Vector3 scale)
        {
            var v = m.vertices; var tri = m.triangles; double a = 0;
            for (int i = 0; i < tri.Length; i += 3)
            {
                var p0 = Vector3.Scale(v[tri[i]], scale); var p1 = Vector3.Scale(v[tri[i + 1]], scale); var p2 = Vector3.Scale(v[tri[i + 2]], scale);
                a += Vector3.Cross(p1 - p0, p2 - p0).magnitude * .5;
            }
            return (float)a;
        }

        static void BakeSector(int n)
        {
            var sector = GitexCatalog.Sectors[n - 1];
            var scene = EditorSceneManager.OpenScene(ScenePath(n), OpenSceneMode.Single);
            var env = scene.GetRootGameObjects().First(g => g.name.EndsWith(" environment")).transform;
            var log = new List<string>();

            // ---- sun and look exactly as SiteLook applies them at run time
            var sun = RenderSettings.sun ? RenderSettings.sun : Object.FindObjectsByType<Light>(FindObjectsSortMode.None).Where(l => l.type == LightType.Directional).OrderByDescending(l => l.intensity).First();
            // Generated scenes all had the sun behind the locked camera (flat front light, shadows out of view). Side
            // light per sector, as in the reference photographs; SiteLook keeps the authored azimuth at run time.
            if (SunToward.TryGetValue(n, out float toward)) sun.transform.rotation = Quaternion.Euler(SunElevation, toward + 180f, 0);
            var look = SiteLook.Preview(sector.Id, sun);
            sun.transform.rotation = look.SunRotation; sun.intensity = look.SunIntensity; sun.color = look.SunColor; sun.shadowStrength = look.ShadowStrength;
            sun.lightmapBakeType = LightmapBakeType.Mixed; sun.shadows = LightShadows.Soft;
            RenderSettings.sun = sun;
            log.Add("sun elevation " + look.SunElevation.ToString("0.0") + " azimuth " + look.SunAzimuth.ToString("0.0") + " intensity " + look.SunIntensity);

            // ---- sky
            RenderSettings.skybox = Sky(n, look, log);
            RenderSettings.ambientMode = AmbientMode.Skybox; RenderSettings.ambientIntensity = Interior(n) ? 1f : .75f;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox; RenderSettings.reflectionIntensity = 1f;
            RenderSettings.fog = look.HazeDensity > 0; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = look.HazeDensity;
            RenderSettings.fogColor = look.Haze * look.SkyExposure;

            // ---- lighting settings
            Directory.CreateDirectory(LightingRoot);
            string lightingPath = LightingRoot + sector.Scene.Replace("_InspectionV8", "") + "_Lighting.lighting";
            var settings = AssetDatabase.LoadAssetAtPath<LightingSettings>(lightingPath);
            if (!settings) { settings = new LightingSettings { name = Path.GetFileNameWithoutExtension(lightingPath) }; AssetDatabase.CreateAsset(settings, lightingPath); }
            settings.bakedGI = true; settings.realtimeGI = false;
            settings.lightmapper = LightingSettings.Lightmapper.ProgressiveCPU;
            settings.mixedBakeMode = MixedLightingMode.IndirectOnly;
            settings.lightmapResolution = 3; settings.lightmapPadding = 2; settings.lightmapMaxSize = 2048;
            settings.directionalityMode = LightmapsMode.CombinedDirectional;
            settings.ao = true; settings.aoMaxDistance = 1.2f; settings.aoExponentIndirect = 1f; settings.aoExponentDirect = 0f;
            settings.directSampleCount = 32; settings.indirectSampleCount = 512; settings.environmentSampleCount = 512;
            settings.maxBounces = 2; settings.indirectScale = 1f;
            settings.filteringMode = LightingSettings.FilterMode.Auto;
            settings.lightmapCompression = LightmapCompression.NormalQuality;
            EditorUtility.SetDirty(settings);
            Lightmapping.lightingSettings = settings;

            // ---- static flags, lightmap UVs and lightmap density
            var moving = Moving(env);
            // Blender models that are dense pipework (> 40k LOD0 triangles) or stand far out (> 70 m) are lit by probes:
            // lightmapping 300k triangles of refinery pipes took the CPU baker over 20 minutes for little visible gain.
            var probeModels = new HashSet<Renderer>();
            foreach (var root in env.GetComponentsInChildren<Transform>(true).Where(t => t.name.StartsWith("gx.")))
            {
                var parts = root.GetComponentsInChildren<MeshRenderer>(true);
                var lod0 = parts.Where(r => !r.name.Contains("_LOD1") && !r.name.Contains("_LOD2")).ToArray();
                int tris = lod0.Sum(r => { var m = r.GetComponent<MeshFilter>() ? r.GetComponent<MeshFilter>().sharedMesh : null; int c = 0; if (m) for (int s = 0; s < m.subMeshCount; s++) c += (int)m.GetIndexCount(s) / 3; return c; });
                var p = root.position; bool far = new Vector2(p.x, p.z).magnitude > 70f;
                if (tris > 40000 || far) foreach (var r in parts) probeModels.Add(r);
            }
            int lightmapped = 0, probeLit = 0, dynamicCount = 0, unwrapped = 0;
            var meshesDone = new HashSet<Mesh>();
            foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true))
            {
                var mf = r.GetComponent<MeshFilter>();
                if (!mf || !mf.sharedMesh || r.gameObject.name.StartsWith("QA:")) continue;
                if (Under(r.transform, moving))
                {
                    GameObjectUtility.SetStaticEditorFlags(r.gameObject, 0);
                    r.lightProbeUsage = LightProbeUsage.BlendProbes; dynamicCount++; continue;
                }
                GameObjectUtility.SetStaticEditorFlags(r.gameObject, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic);
                var mesh = mf.sharedMesh;
                var b = r.bounds; float footprint = b.size.x * b.size.z;
                int tris = mesh.triangles.Length / 3;
                float area = SurfaceArea(mesh, r.transform.lossyScale);
                // Thin, many-part meshes (handrails, pipes, bolts, cable) get poor lightmaps: probe lighting instead.
                // So do single-finish steel/paint/rubber/glass/water batches: their long thin parts (a 55 m floor line
                // 5 cm wide) collapse to sub-texel lightmap charts that bleed. Lightmaps are for surfaces.
                var names = r.sharedMaterials.Where(m => m).Select(m => m.name).ToArray();
                bool surface = names.Length > 1 || names.Any(IsSurface);
                bool thin = (tris > 0 && area / tris < .004f) || !surface || probeModels.Contains(r);
                if (footprint > 100000 || thin)
                {
                    r.receiveGI = ReceiveGI.LightProbes; r.lightProbeUsage = footprint > 100000 ? LightProbeUsage.Off : LightProbeUsage.BlendProbes;
                    probeLit++; continue;
                }
                r.receiveGI = ReceiveGI.Lightmaps;
                float scale = footprint > 10000 ? .2f : footprint > 1500 ? .5f : 1f;
                if (area > 4000) scale = Mathf.Min(scale, .35f);
                var so = new SerializedObject(r); var p = so.FindProperty("m_ScaleInLightmap");
                if (p != null) { p.floatValue = scale; so.ApplyModifiedPropertiesWithoutUndo(); }
                if (meshesDone.Add(mesh) && (mesh.uv2 == null || mesh.uv2.Length == 0))
                {
                    string meshPath = AssetDatabase.GetAssetPath(mesh);
                    if (meshPath.EndsWith(".asset"))
                    {
                        Unwrapping.GenerateSecondaryUVSet(mesh, new UnwrapParam { angleError = .08f, areaError = .15f, hardAngle = 88f, packMargin = .004f });
                        EditorUtility.SetDirty(mesh); unwrapped++;
                    }
                    else if (string.IsNullOrEmpty(meshPath) || meshPath.StartsWith("Library/"))
                    {
                        // built-in primitive (travel surface cube): it carries lightmap UVs already
                    }
                }
                lightmapped++;
            }
            log.Add("renderers: " + lightmapped + " lightmapped, " + probeLit + " probe-lit (thin or very large), " + dynamicCount + " moving; " + unwrapped + " meshes given lightmap UVs");

            // ---- probes over the robot's area and the visible surroundings
            var area2 = new Bounds(Vector3.zero, Vector3.zero);
            foreach (var r in env.GetComponentsInChildren<Renderer>(true))
                if (r.enabled && r.bounds.size.x * r.bounds.size.z < 6000 && r.bounds.center.sqrMagnitude < 90 * 90) area2.Encapsulate(r.bounds);
            area2.Encapsulate(new Bounds(Vector3.zero, new Vector3(16, 0, 16)));
            var min = area2.min; var max = area2.max;
            min.x = Mathf.Max(min.x, -60); min.z = Mathf.Max(min.z, -40); max.x = Mathf.Min(max.x, 60); max.z = Mathf.Min(max.z, 80);
            var old = env.Find("GITEX photoreal lighting");
            if (old) Object.DestroyImmediate(old.gameObject);
            var holder = new GameObject("GITEX photoreal lighting"); holder.transform.SetParent(env, false); holder.layer = RemasterLayers.Scenery;
            var group = new GameObject("Light probes").AddComponent<LightProbeGroup>(); group.transform.SetParent(holder.transform, false);
            var positions = new List<Vector3>();
            float spacing = 3f;
            for (float x = min.x; x <= max.x; x += spacing)
                for (float z = min.z; z <= max.z; z += spacing)
                {
                    bool near = Mathf.Abs(x) < 30 && z > -15 && z < 45;
                    foreach (float y in near ? new[] { .4f, 1.4f, 3f, 6f } : new[] { .6f, 4f })
                        if (near || ((int)Mathf.Round(x / spacing) + (int)Mathf.Round(z / spacing)) % 2 == 0) positions.Add(new Vector3(x, y, z));
                }
            group.probePositions = positions.ToArray();
            int reflections = 0;
            float rs = Interior(n) ? 12f : 22f;
            for (float x = Mathf.Max(min.x, -45) + rs / 2; x < Mathf.Min(max.x, 45); x += rs)
                for (float z = Mathf.Max(min.z, -20) + rs / 2; z < Mathf.Min(max.z, 70); z += rs)
                {
                    var rp = new GameObject("Reflection probe " + reflections++).AddComponent<ReflectionProbe>();
                    rp.transform.SetParent(holder.transform, false); rp.transform.position = new Vector3(x, Interior(n) ? 1.8f : 2f, z);
                    rp.mode = ReflectionProbeMode.Baked; rp.boxProjection = true; rp.resolution = 256; rp.hdr = true;
                    rp.size = new Vector3(rs + 4, Interior(n) ? 7 : 16, rs + 4); rp.center = new Vector3(0, Interior(n) ? 1.6f : 6f, 0);
                    rp.blendDistance = 2f;
                    rp.cullingMask = ~(1 << RobotCameras.HeatLayer);
                }
            log.Add(positions.Count + " light probes, " + reflections + " reflection probes over " + new Bounds((min + max) / 2, max - min));
            log.Add(PlanarWaterUVs(env) + " water meshes given planar UVs");
            log.Add(PlaceSectorDecals(n, env));

            // Hall lighting: a baked lamp under every high-bay fixture (no run-time cost; the two realtime fill lights
            // stay as they were). Without them the membrane hall read as a dark shed.
            if (Interior(n))
            {
                int lamps = 0;
                foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true).Where(r => r.sharedMaterials.Length == 1 && r.sharedMaterials[0] && r.sharedMaterials[0].name == "coastal_light"))
                {
                    var b = r.bounds;
                    for (float z = b.min.z + .15f; z <= b.max.z; z += 2.8f)
                    {
                        var lamp = new GameObject("High-bay lamp (baked) " + lamps++).AddComponent<Light>();
                        lamp.transform.SetParent(holder.transform, false); lamp.transform.position = new Vector3(b.center.x, b.min.y - .25f, z);
                        lamp.type = LightType.Point; lamp.lightmapBakeType = LightmapBakeType.Baked; lamp.range = 16f; lamp.intensity = 16f;
                        lamp.color = new Color(1f, .96f, .9f); lamp.shadows = LightShadows.Soft; lamp.shadowRadius = .3f;
                    }
                }
                log.Add(lamps + " baked high-bay lamps");
            }

            // ---- bake (synchronous)
            var started = DateTime.Now;
            bool ok = Lightmapping.Bake();
            log.Add("bake " + (ok ? "succeeded" : "FAILED") + " in " + (DateTime.Now - started).TotalSeconds.ToString("0") + " s · lightmaps " + LightmapSettings.lightmaps.Length);
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            Directory.CreateDirectory(Out + "reports");
            File.WriteAllLines(Out + "reports/" + sector.Id + "-bake.txt", log);
            Debug.Log("Photoreal bake " + sector.Id + ":\n  " + string.Join("\n  ", log));
            if (!ok) throw new Exception("Lightmapping.Bake failed for " + sector.Id);
        }

        static Material Sky(int n, SiteLook look, List<string> log)
        {
            string texPath = "Assets/TatweerXR/Remaster/Art/Sky/" + Hdri + "_sunclamped.hdr";
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (!tex) throw new FileNotFoundException(texPath);
            string meta = File.ReadAllText("RemasterPipeline/out/materials/hdri/" + Hdri + ".json");
            float sunU = Num(meta, "\"pixel\": [") / Num(meta, "\"resolution\": [");
            // The same exposure as the remastered ADNOC site (same panorama): the GITEX sectors used that sky until now.
            const float gain = 1.91f;
            Vector3 toSun = -(look.SunRotation * Vector3.forward);
            float hdriAngle = (sunU - .5f) * 360f, sceneAngle = Mathf.Atan2(toSun.z, toSun.x) * Mathf.Rad2Deg;
            float rotation = Mathf.DeltaAngle(0, hdriAngle - sceneAngle);
            Directory.CreateDirectory(LightingRoot);
            string matPath = LightingRoot + "Gitex" + n.ToString("00") + "_Sky.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (!mat) { mat = new Material(LiveOpsFx.Shader("Sky")) { name = "Gitex" + n.ToString("00") + "_Sky" }; AssetDatabase.CreateAsset(mat, matPath); }
            mat.shader = LiveOpsFx.Shader("Sky");
            mat.mainTexture = tex;
            mat.SetFloat("_SkyRotation", rotation); mat.SetFloat("_SkyGain", gain);
            mat.SetVector("_Haze", new Vector4(look.Haze.r * look.SkyExposure, look.Haze.g * look.SkyExposure, look.Haze.b * look.SkyExposure, Mathf.Max(.02f, look.HazeBand)));
            mat.SetVector("_SunDir", toSun);
            mat.SetVector("_SunColor", (Vector4)(look.SunColor * look.SunIntensity));
            mat.SetVector("_SkyLook", new Vector4(look.SkyExposure, look.SkyDeepen, look.SunDisc, look.SunGlow));
            EditorUtility.SetDirty(mat);
            log.Add("sky " + Hdri + " rotation " + rotation.ToString("0.0") + " gain " + gain.ToString("0.00"));
            return mat;
        }

        static float Num(string json, string key)
        {
            int i = json.IndexOf(key, StringComparison.Ordinal);
            if (i < 0) return 0;
            var parts = json.Substring(i + key.Length).TrimStart().Split(new[] { ',', ']', '}' }, StringSplitOptions.RemoveEmptyEntries);
            return float.Parse(parts[0].Trim(), System.Globalization.CultureInfo.InvariantCulture);
        }
    }
}
