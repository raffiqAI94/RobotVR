using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TatweerXR.LiveOps;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace TatweerXR.Remaster.EditorTools
{
    // Baked indirect lighting for a remastered scene, matched to what the robot cameras show at run time.
    //   RemasterLighting.Bake -remasterBake docs/uae-remaster/integration/<site>-bake.json
    // * Sky: the HDR panorama (sun-clamped) through the Live Ops Sky shader, rotated so its sun lies where the scene sun
    //   is, gained to the original panorama's brightness, with SiteLook's own haze/sun/look values.
    // * Sun: exactly SiteLook's runtime rotation, intensity and colour, Mixed (Baked Indirect: direct light and shadows
    //   stay realtime for the moving robot).
    // * CPU progressive lightmapper (the GPU is shared), light probes over the robot's area, box-projected reflection probes.
    public static class RemasterLighting
    {
        [Serializable] public sealed class BakePlan
        {
            public string site, hdri;
            public float texelsPerUnit = 2, probeSpacing = 3, reflectionSpacing = 25;
            public int bounces = 2, directSamples = 32, indirectSamples = 256, environmentSamples = 256, maxLightmapSize = 2048;
            // review V-002: shaded faces were near-black next to the baseline's flat ambient. Sky and bounce strength,
            // and extra lightmap density on remastered equipment (small plinths had less than a texel per face).
            public float ambientIntensity = 1f, indirectScale = 1f, heroLightmapScale = 1f;
        }

        static readonly Dictionary<string, string> Sites = new Dictionary<string, string>
        { { "adnoc", "ADNOC" }, { "civildefence", "CivilDefence" }, { "police", "Police" } };

        public static void Bake()
        {
            var args = Environment.GetCommandLineArgs();
            var plan = JsonUtility.FromJson<BakePlan>(File.ReadAllText(args[Array.IndexOf(args, "-remasterBake") + 1]));
            string prefix = Sites[plan.site];
            string scenePath = RemasterBuild.SceneRoot + prefix + "_InspectionV8.unity";
            var scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            var log = new List<string>();

            // ---- sun and look exactly as SiteLook applies them at run time
            var sun = RenderSettings.sun ? RenderSettings.sun : Object.FindObjectsByType<Light>(FindObjectsSortMode.None).Where(l => l.type == LightType.Directional).OrderByDescending(l => l.intensity).First();
            var look = SiteLook.Preview(plan.site, sun);
            sun.transform.rotation = look.SunRotation; sun.intensity = look.SunIntensity; sun.color = look.SunColor; sun.shadowStrength = look.ShadowStrength;
            sun.lightmapBakeType = LightmapBakeType.Mixed; sun.shadows = LightShadows.Soft;
            RenderSettings.sun = sun;
            log.Add("sun elevation " + look.SunElevation.ToString("0.0") + " azimuth " + look.SunAzimuth.ToString("0.0") + " intensity " + look.SunIntensity);

            // ---- sky material
            var sky = SkyMaterial(plan, prefix, look, sun, log);
            RenderSettings.skybox = sky;
            RenderSettings.ambientMode = AmbientMode.Skybox; RenderSettings.ambientIntensity = plan.ambientIntensity;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox; RenderSettings.reflectionIntensity = 1f;
            RenderSettings.fog = look.HazeDensity > 0; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = look.HazeDensity;
            RenderSettings.fogColor = look.Haze * look.SkyExposure;

            // ---- lighting settings
            string lightingPath = RemasterImport.ArtRoot + "Lighting/" + prefix + "_Lighting.lighting";
            Directory.CreateDirectory(Path.GetDirectoryName(lightingPath));
            var settings = AssetDatabase.LoadAssetAtPath<LightingSettings>(lightingPath);
            if (!settings) { settings = new LightingSettings { name = prefix + "_Lighting" }; AssetDatabase.CreateAsset(settings, lightingPath); }
            settings.bakedGI = true; settings.realtimeGI = false;
            settings.lightmapper = LightingSettings.Lightmapper.ProgressiveCPU;
            settings.mixedBakeMode = MixedLightingMode.IndirectOnly;
            settings.lightmapResolution = plan.texelsPerUnit; settings.lightmapPadding = 2; settings.lightmapMaxSize = plan.maxLightmapSize;
            settings.directionalityMode = LightmapsMode.CombinedDirectional;
            settings.ao = true; settings.aoMaxDistance = 1.2f; settings.aoExponentIndirect = 1f; settings.aoExponentDirect = 0f;
            settings.directSampleCount = plan.directSamples; settings.indirectSampleCount = plan.indirectSamples; settings.environmentSampleCount = plan.environmentSamples;
            settings.maxBounces = plan.bounces; settings.indirectScale = plan.indirectScale;
            settings.filteringMode = LightingSettings.FilterMode.Auto;
            settings.lightmapCompression = LightmapCompression.NormalQuality;
            EditorUtility.SetDirty(settings);
            Lightmapping.lightingSettings = settings;

            // ---- lightmap scale for very large surfaces (the 1200 m landscape, big slabs)
            int scaled = 0;
            foreach (var r in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
            {
                if (!GameObjectUtility.GetStaticEditorFlags(r.gameObject).HasFlag(StaticEditorFlags.ContributeGI)) continue;
                var b = r.bounds; float area = b.size.x * b.size.z;
                float scale = area > 100000 ? .1f : area > 10000 ? .2f : area > 1500 ? .5f : 1f;
                if (r.gameObject.layer == RemasterLayers.Scenery && area <= 1500) scale *= plan.heroLightmapScale;
                var so = new SerializedObject(r); var p = so.FindProperty("m_ScaleInLightmap");
                if (p != null && Mathf.Abs(p.floatValue - scale) > 1e-4f) { p.floatValue = scale; so.ApplyModifiedPropertiesWithoutUndo(); scaled++; }
                // Kilometre-scale ground (the landscape) cannot get a usable lightmap density: its noisy indirect light read
                // as dark blotches. It still bounces light onto the site, but is itself lit by the sky's ambient probe.
                if (area > 100000)
                {
                    r.receiveGI = ReceiveGI.LightProbes; r.lightProbeUsage = LightProbeUsage.Off;
                    log.Add("ambient-probe lighting (no lightmap) for " + r.name);
                }
            }
            log.Add("lightmap scale adjusted on " + scaled + " large renderers");

            // ---- probes over the robot's area
            var env = scene.GetRootGameObjects().First(g => g.name.EndsWith(" environment")).transform;
            var volume = RouteArea(plan.site, prefix);
            var old = env.Find("UAE Remaster Lighting");
            if (old) Object.DestroyImmediate(old.gameObject);
            var holder = new GameObject("UAE Remaster Lighting"); holder.transform.SetParent(env, false);
            holder.layer = RemasterLayers.Scenery;
            var group = new GameObject("Light probes").AddComponent<LightProbeGroup>(); group.transform.SetParent(holder.transform, false);
            var positions = new List<Vector3>();
            for (float x = volume.min.x; x <= volume.max.x; x += plan.probeSpacing)
                for (float z = volume.min.z; z <= volume.max.z; z += plan.probeSpacing)
                    foreach (float y in new[] { .5f, 1.5f, 3.2f }) positions.Add(new Vector3(x, y, z));
            group.probePositions = positions.ToArray();
            int reflections = 0;
            for (float x = volume.min.x + plan.reflectionSpacing / 2; x < volume.max.x; x += plan.reflectionSpacing)
                for (float z = volume.min.z + plan.reflectionSpacing / 2; z < volume.max.z; z += plan.reflectionSpacing)
                {
                    var rp = new GameObject("Reflection probe " + reflections++).AddComponent<ReflectionProbe>();
                    rp.transform.SetParent(holder.transform, false); rp.transform.position = new Vector3(x, 2f, z);
                    rp.mode = ReflectionProbeMode.Baked; rp.boxProjection = true; rp.resolution = 128; rp.hdr = true;
                    rp.size = new Vector3(plan.reflectionSpacing + 4, 14, plan.reflectionSpacing + 4); rp.center = new Vector3(0, 5, 0);
                    rp.cullingMask = ~(1 << RobotCameras.HeatLayer);
                }
            log.Add(positions.Count + " light probes, " + reflections + " reflection probes over " + volume);

            // ---- bake (synchronous)
            var started = DateTime.Now;
            bool ok = Lightmapping.Bake();
            log.Add("bake " + (ok ? "succeeded" : "FAILED") + " in " + (DateTime.Now - started).TotalSeconds.ToString("0") + " s · lightmaps " + LightmapSettings.lightmaps.Length);
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            Directory.CreateDirectory("docs/uae-remaster/integration/reports");
            File.WriteAllLines("docs/uae-remaster/integration/reports/" + plan.site + "-bake.txt", log);
            Debug.Log("Remaster bake " + plan.site + ":\n  " + string.Join("\n  ", log));
            if (!ok) throw new Exception("Lightmapping.Bake failed");
        }

        static Material SkyMaterial(BakePlan plan, string prefix, SiteLook look, Light sun, List<string> log)
        {
            string src = Path.GetFullPath("RemasterPipeline/out/materials/hdri/" + plan.hdri + "_sunclamped.hdr");
            string meta = Path.GetFullPath("RemasterPipeline/out/materials/hdri/" + plan.hdri + ".json");
            string texPath = RemasterImport.ArtRoot + "Sky/" + plan.hdri + "_sunclamped.hdr";
            Directory.CreateDirectory(Path.GetDirectoryName(texPath));
            if (!File.Exists(texPath)) { File.Copy(src, texPath); AssetDatabase.ImportAsset(texPath, ImportAssetOptions.ForceSynchronousImport); }
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            // sun position in the panorama and its brightness, from the material specialist's measurements
            string json = File.ReadAllText(meta);
            float sunU = Num(json, "\"pixel\": [", 0) / Num(json, "\"resolution\": [", 0);
            float hdrMedian = Num(json, "\"upper_hemisphere_median_luminance\":", 0);
            // original LDR panorama brightness (upper hemisphere median, linear)
            var original = AssetDatabase.LoadAssetAtPath<Material>("Assets/TatweerXR/ShowcaseV8/Materials/" + prefix + "Sky.mat");
            float ldrMedian = original && original.mainTexture ? UpperMedian(AssetDatabase.GetAssetPath(original.mainTexture)) : .3f;
            float gain = hdrMedian > 0 ? ldrMedian / hdrMedian : 1f;
            // rotation: panorama sun azimuth (atan2(z, x) in the shader's frame) onto the scene sun
            Vector3 toSun = -(look.SunRotation * Vector3.forward);
            float hdriAngle = (sunU - .5f) * 360f, sceneAngle = Mathf.Atan2(toSun.z, toSun.x) * Mathf.Rad2Deg;
            float rotation = Mathf.DeltaAngle(0, hdriAngle - sceneAngle);
            string matPath = RemasterImport.ArtRoot + "Sky/" + prefix + "_Sky.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (!mat) { mat = new Material(LiveOpsFx.Shader("Sky")) { name = prefix + "_Sky" }; AssetDatabase.CreateAsset(mat, matPath); }
            mat.shader = LiveOpsFx.Shader("Sky");
            mat.mainTexture = tex;
            mat.SetFloat("_SkyRotation", rotation); mat.SetFloat("_SkyGain", gain);
            mat.SetVector("_Haze", new Vector4(look.Haze.r * look.SkyExposure, look.Haze.g * look.SkyExposure, look.Haze.b * look.SkyExposure, Mathf.Max(.02f, look.HazeBand)));
            mat.SetVector("_SunDir", toSun);
            mat.SetVector("_SunColor", (Vector4)(look.SunColor * look.SunIntensity));
            mat.SetVector("_SkyLook", new Vector4(look.SkyExposure, look.SkyDeepen, look.SunDisc, look.SunGlow));
            EditorUtility.SetDirty(mat);
            log.Add("sky " + plan.hdri + " rotation " + rotation.ToString("0.0") + " gain " + gain.ToString("0.00") + " (ldr median " + ldrMedian.ToString("0.000") + ", hdr median " + hdrMedian.ToString("0.000") + ")");
            return mat;
        }

        static float Num(string json, string key, int index)
        {
            int i = json.IndexOf(key, StringComparison.Ordinal);
            if (i < 0) return 0;
            string rest = json.Substring(i + key.Length).TrimStart();
            var parts = rest.Split(new[] { ',', ']', '}' }, StringSplitOptions.RemoveEmptyEntries);
            return float.Parse(parts[index].Trim(), System.Globalization.CultureInfo.InvariantCulture);
        }

        static float UpperMedian(string assetPath)
        {
            var t = new Texture2D(2, 2);
            t.LoadImage(File.ReadAllBytes(assetPath));
            var px = t.GetPixels(); int w = t.width, h = t.height;
            var l = new List<float>();
            for (int y = h / 2; y < h; y += 2) for (int x = 0; x < w; x += 2) { var c = px[y * w + x].linear; l.Add(c.r * .2126f + c.g * .7152f + c.b * .0722f); }
            Object.DestroyImmediate(t);
            l.Sort();
            return l[l.Count / 2];
        }

        static Bounds RouteArea(string site, string prefix)
        {
            var script = JsonUtility.FromJson<SiteScript>(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/TatweerXR/LiveOps/Resources/LiveOps/" + prefix + "_InspectionV8.json").text);
            var catalogue = JsonUtility.FromJson<TatweerXR.Showcase8.ScenarioDefinition>(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/TatweerXR/ShowcaseV8/Missions/" + prefix + ".json").text);
            var byId = catalogue.instruments.ToDictionary(i => i.id);
            var area = new Bounds(byId.TryGetValue(script.dockId ?? "", out var dock) ? dock.aim : Vector3.zero, Vector3.zero);
            foreach (string id in script.route) if (byId.TryGetValue(id, out var ins)) { area.Encapsulate(ins.landing); area.Encapsulate(ins.aim); }
            area.Expand(new Vector3(30f, 0, 30f));
            return area;
        }
    }
}
