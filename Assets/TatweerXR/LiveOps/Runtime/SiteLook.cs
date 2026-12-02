using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TatweerXR.LiveOps
{
    // How a site looks on the robot's cameras: sun, sky light, haze, shadows and the grade of the picture.
    // Everything is applied at run time and undone when the site is left: the v8 scenes and materials stay as authored.
    public sealed class SiteLook
    {
        // One value per site. Angles in degrees, colours in linear light.
        public float SunElevation, SunAzimuth, SunIntensity, ShadowStrength = 1f, ShadowDistance = 90f;
        public Color SunColor, AmbientSky, AmbientEquator, AmbientGround, Haze;
        public float HazeDensity, HazeBand = .12f, SkyExposure = 1.1f, SkyDeepen = .5f, SunDisc = 6f, SunGlow = 1f;
        public float Exposure = 1f, Contrast = 1f, Saturation = .95f, Filmic = .35f, Lift = .012f, Bloom = .12f, BloomThreshold = 1.05f, Warmth;
        public float Occlusion = 1f, OcclusionRadius = .45f, OcclusionDirect = .2f;
        public float AutoExposure = 1.9f, MeterTarget = .43f;   // ptz camera only

        readonly RobotCameras cameras;
        readonly Light sun;
        readonly Material sky;
        readonly bool ownSky = true;
        // A remastered scene carries baked indirect light (lightmaps and probes) made with this same sun and sky.
        // Its ambient and sky are then left as baked; the sun, haze, shadows and grade are still set here.
        public static bool SceneIsBaked => LightmapSettings.lightmaps != null && LightmapSettings.lightmaps.Length > 0;
        readonly bool baked;
        readonly bool solarStudy;
        readonly Action undo;
        ScriptableRendererFeature occlusionFeature;
        object occlusionSettings;

        public SiteLook(string site, RobotCameras cameras)
        {
            this.cameras = cameras;
            sun = RenderSettings.sun;
            if (!sun)
                foreach (var light in UnityEngine.Object.FindObjectsByType<Light>(FindObjectsSortMode.None))
                    if (light.type == LightType.Directional && (!sun || light.intensity > sun.intensity)) sun = light;

            // Remember what the scene and the pipeline were set to.
            var pipeline = UniversalRenderPipeline.asset;
            bool fog = RenderSettings.fog; FogMode fogMode = RenderSettings.fogMode; Color fogColor = RenderSettings.fogColor; float fogDensity = RenderSettings.fogDensity;
            AmbientMode ambientMode = RenderSettings.ambientMode; Color a0 = RenderSettings.ambientSkyColor, a1 = RenderSettings.ambientEquatorColor, a2 = RenderSettings.ambientGroundColor;
            Material skyBefore = RenderSettings.skybox;
            Quaternion sunRotation = sun ? sun.transform.rotation : Quaternion.identity; float sunIntensity = sun ? sun.intensity : 1, sunShadow = sun ? sun.shadowStrength : 1; Color sunColor = sun ? sun.color : Color.white;
            float shadowDistance = pipeline ? pipeline.shadowDistance : 50; int cascades = pipeline ? pipeline.shadowCascadeCount : 4;
            Vector3 split = pipeline ? pipeline.cascade4Split : Vector3.zero; bool hdr = !pipeline || pipeline.supportsHDR;
            FindOcclusion(pipeline, out float aoIntensity, out float aoRadius, out float aoDirect, out bool aoActive);
            undo = () =>
            {
                RenderSettings.fog = fog; RenderSettings.fogMode = fogMode; RenderSettings.fogColor = fogColor; RenderSettings.fogDensity = fogDensity;
                RenderSettings.ambientMode = ambientMode; RenderSettings.ambientSkyColor = a0; RenderSettings.ambientEquatorColor = a1; RenderSettings.ambientGroundColor = a2;
                RenderSettings.skybox = skyBefore;
                if (sun) { sun.transform.rotation = sunRotation; sun.intensity = sunIntensity; sun.color = sunColor; sun.shadowStrength = sunShadow; }
                if (pipeline) { pipeline.shadowDistance = shadowDistance; pipeline.shadowCascadeCount = cascades; pipeline.cascade4Split = split; pipeline.supportsHDR = hdr; }
                SetOcclusion(aoIntensity, aoRadius, aoDirect);
                if (occlusionFeature) occlusionFeature.SetActive(aoActive);
            };

            Vector3 authored = sun ? -sun.transform.forward : new Vector3(.4f, .7f, .4f);
            float sceneElevation = Mathf.Asin(Mathf.Clamp(authored.y, -1, 1)) * Mathf.Rad2Deg, sceneAzimuth = Mathf.Atan2(authored.x, authored.z) * Mathf.Rad2Deg;
            Debug.Log("Live Ops look · scene as authored: sun elevation " + sceneElevation.ToString("F1", CultureInfo.InvariantCulture) + " azimuth " + sceneAzimuth.ToString("F1", CultureInfo.InvariantCulture)
                + " intensity " + sunIntensity.ToString("F2", CultureInfo.InvariantCulture) + " · shadow distance " + shadowDistance + " · occlusion feature " + (occlusionFeature ? "found" : "not found"));
            SunAzimuth = sceneAzimuth;
            Defaults(site, sceneElevation);
            baked = SceneIsBaked;
            solarStudy = site == "gitex-03";
            if (solarStudy) {
                SunElevation=sceneElevation; SunIntensity=sunIntensity; SunColor=sunColor;
                HazeDensity=0; AutoExposure=0; Exposure=Contrast=Saturation=1; Filmic=Lift=Bloom=Warmth=0;
            }

            if (baked && skyBefore && skyBefore.shader == LiveOpsFx.Shader("Sky"))
            {
                sky = skyBefore; ownSky = false;   // the sky the lighting was baked with
            }
            else if (!solarStudy && skyBefore && skyBefore.mainTexture)
            {
                sky = new Material(LiveOpsFx.Shader("Sky")) { hideFlags = HideFlags.HideAndDontSave };
                sky.mainTexture = skyBefore.mainTexture;
            }
            if (baked)
            {
                float drift = sun ? Quaternion.Angle(sun.transform.rotation, Quaternion.Euler(SunElevation, SunAzimuth + 180f, 0)) : 0;
                Debug.Log("Live Ops look · baked lighting present (" + LightmapSettings.lightmaps.Length + " lightmaps) · ambient and sky kept as baked"
                    + (drift > .5f ? " · WARNING the sun differs from the bake by " + drift.ToString("F1", CultureInfo.InvariantCulture) + "°: rebake" : ""));
            }
            if (pipeline) pipeline.supportsHDR = true;
            cameras.Prepare = PrepareCamera;
            Apply();
        }

        // The look of each site. The refinery stands in hard Gulf daylight; the civil defence yard a little later in
        // the afternoon, warmer and with longer shadows; the police district under cooler broken cloud.
        // The refinery and the yard keep the sun where the scene's authors put it, because that is what lights the
        // equipment under inspection. The police district raises it: at the authored angle the street lies in shadow.
        void Defaults(string site, float sceneElevation)
        {
            switch (site)
            {
                case "civildefence":
                    SunElevation = Mathf.Clamp(sceneElevation, 26, 34); SunIntensity = 2.1f; SunColor = new Color(1f, .9f, .76f);
                    AmbientSky = new Color(.40f, .50f, .68f); AmbientEquator = new Color(.46f, .46f, .46f); AmbientGround = new Color(.36f, .30f, .22f);
                    Haze = new Color(.80f, .76f, .68f); HazeDensity = .0023f; Warmth = .03f;
                    break;
                case "police":
                    SunElevation = 40; SunIntensity = 1.9f; SunColor = new Color(1f, .95f, .88f);
                    AmbientSky = new Color(.44f, .52f, .66f); AmbientEquator = new Color(.48f, .49f, .51f); AmbientGround = new Color(.32f, .31f, .30f);
                    Haze = new Color(.70f, .76f, .84f); HazeDensity = .0026f; HazeBand = .07f; SkyExposure = .8f; SkyDeepen = .7f;
                    break;
                default:
                    SunElevation = Mathf.Clamp(sceneElevation, 32, 42); SunIntensity = 2.15f; SunColor = new Color(1f, .96f, .88f); Filmic = .5f;
                    AmbientSky = new Color(.40f, .54f, .78f); AmbientEquator = new Color(.64f, .65f, .66f); AmbientGround = new Color(.50f, .44f, .35f);
                    Haze = new Color(.72f, .80f, .88f); HazeDensity = .0021f;
                    Warmth = .025f;   // remaster review V-012: the baked desert scene read cool; a slight warm balance
                    break;
            }
        }

        public void Apply()
        {
            if (sun)
            {
                sun.transform.rotation = Quaternion.Euler(SunElevation, SunAzimuth + 180f, 0);
                sun.intensity = SunIntensity; sun.color = SunColor; sun.shadowStrength = ShadowStrength;
                var data = sun.GetUniversalAdditionalLightData();
                if (data) data.softShadowQuality = SoftShadowQuality.High;
            }
            if (!baked && !solarStudy)
            {
                RenderSettings.ambientMode = AmbientMode.Trilight;
                RenderSettings.ambientSkyColor = AmbientSky; RenderSettings.ambientEquatorColor = AmbientEquator; RenderSettings.ambientGroundColor = AmbientGround;
            }
            RenderSettings.fog = HazeDensity > 0; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = HazeDensity;
            // Haze is lit by the same sky that the tone curve will see: bring it to the sky's exposure so the two meet.
            RenderSettings.fogColor = Haze * SkyExposure;
            if (sky)
            {
                Vector3 toSun = sun ? -sun.transform.forward : Vector3.up;
                sky.SetVector("_Haze", new Vector4(Haze.r * SkyExposure, Haze.g * SkyExposure, Haze.b * SkyExposure, Mathf.Max(.02f, HazeBand)));
                sky.SetVector("_SunDir", toSun);
                sky.SetVector("_SunColor", (Vector4)(SunColor * SunIntensity));
                sky.SetVector("_SkyLook", new Vector4(SkyExposure, SkyDeepen, SunDisc, SunGlow));
                RenderSettings.skybox = sky;
            }
            var pipeline = UniversalRenderPipeline.asset;
            if (pipeline)
            {
                pipeline.shadowDistance = ShadowDistance; pipeline.shadowCascadeCount = 4;
                pipeline.cascade4Split = new Vector3(.09f, .24f, .52f);   // detail where the robot stands, reach for the surround view
            }
            SetOcclusion(Occlusion, OcclusionRadius, OcclusionDirect);
            cameras.Exposure = Exposure; cameras.Contrast = Contrast; cameras.Saturation = Saturation;
            cameras.Bloom = Bloom; cameras.BloomThreshold = BloomThreshold; cameras.Filmic = Filmic; cameras.Lift = Lift;
            cameras.Balance = new Color(1 + Warmth, 1, 1 - Warmth);
            cameras.AutoExposure = AutoExposure; cameras.MeterTarget = MeterTarget;
        }

        // Per camera: screen-space occlusion works on the ptz picture only (the surround cameras must agree with each
        // other at their seams), and the overwatch camera, which looks down from close by, needs less shadow reach.
        // Remaster P5 rendering profile, following the stream preset (LiveOpsNode sets it). "std" is the measured reference
        // and renders exactly as before; "low" trades shadow reach and level of detail for headroom, "ultra" the reverse.
        public static string Profile = "std";
        static float baseLodBias = -1f;

        void PrepareCamera(int kind)
        {
            if (baseLodBias < 0) baseLodBias = QualitySettings.lodBias;
            QualitySettings.lodBias = Profile == "low" ? baseLodBias * .7f : Profile == "ultra" ? baseLodBias * 1.4f : baseLodBias;
            float reach = Profile == "low" ? .7f : Profile == "ultra" ? 1.25f : 1f;
            bool occlusion = kind == 1 && Occlusion > 0;
            if (occlusionFeature) occlusionFeature.SetActive(occlusion);
            if (!occlusion) Shader.DisableKeyword("_SCREEN_SPACE_OCCLUSION");
            var pipeline = UniversalRenderPipeline.asset;
            if (!pipeline) return;
            // Shadows per camera. The wide surround cameras (and the overwatch) see the robot's surroundings at low pixel
            // density: two cascades out to 60 m are enough there and halve their shadow passes; the inspection camera
            // keeps four cascades to the full distance. (Remaster P5: shadow passes outnumbered colour passes ~4:1.)
            if (kind == 0)
            {
                if (Profile == "low") { pipeline.shadowCascadeCount = 1; pipeline.shadowDistance = 40f; }
                else { pipeline.shadowCascadeCount = 2; pipeline.cascade2Split = .25f; pipeline.shadowDistance = Mathf.Min(ShadowDistance, 60f) * reach; }
            }
            else if (kind == 2) { pipeline.shadowCascadeCount = 2; pipeline.cascade2Split = .3f; pipeline.shadowDistance = Mathf.Min(ShadowDistance, 55f) * reach; }
            else if (Profile == "low") { pipeline.shadowCascadeCount = 2; pipeline.cascade2Split = .2f; pipeline.shadowDistance = ShadowDistance * reach; }
            else { pipeline.shadowCascadeCount = 4; pipeline.cascade4Split = new Vector3(.09f, .24f, .52f); pipeline.shadowDistance = ShadowDistance * reach; }
        }

        // Live adjustment while looking at the stream: {"cmd":"tune","s":"<name>","a":<value>}. Colours take a, b, c.
        public bool Set(string name, float a, float b, float c)
        {
            var field = typeof(SiteLook).GetField(name, BindingFlags.Public | BindingFlags.Instance | BindingFlags.IgnoreCase);
            if (field == null) return false;
            if (field.FieldType == typeof(float)) field.SetValue(this, a);
            else if (field.FieldType == typeof(Color)) field.SetValue(this, new Color(a, b, c));
            else return false;
            Apply();
            return true;
        }

        public string Describe()
        {
            var parts = new List<string>();
            foreach (var field in typeof(SiteLook).GetFields(BindingFlags.Public | BindingFlags.Instance))
            {
                object value = field.GetValue(this);
                if (value is float f) parts.Add(field.Name + " " + f.ToString("0.####", CultureInfo.InvariantCulture));
                else if (value is Color colour) parts.Add(field.Name + " " + colour.r.ToString("0.##", CultureInfo.InvariantCulture) + "/" + colour.g.ToString("0.##", CultureInfo.InvariantCulture) + "/" + colour.b.ToString("0.##", CultureInfo.InvariantCulture));
            }
            return string.Join(" · ", parts);
        }

        // The pipeline's ambient occlusion feature gives contact shadows under equipment. It works in screen space, so
        // only the ptz camera uses it: the surround cameras must agree with each other at their seams.
        void FindOcclusion(UniversalRenderPipelineAsset pipeline, out float intensity, out float radius, out float direct, out bool active)
        {
            intensity = radius = direct = 0; active = false;
            if (!pipeline) return;
            try
            {
                foreach (var data in pipeline.rendererDataList)
                {
                    if (!data) continue;
                    foreach (var feature in data.rendererFeatures)
                    {
                        if (!feature || feature.GetType().Name != "ScreenSpaceAmbientOcclusion") continue;
                        var field = feature.GetType().GetField("m_Settings", BindingFlags.NonPublic | BindingFlags.Instance);
                        if (field == null) continue;
                        occlusionFeature = feature; occlusionSettings = field.GetValue(feature); active = feature.isActive;
                        intensity = Read("Intensity"); radius = Read("Radius"); direct = Read("DirectLightingStrength");
                        return;
                    }
                }
            }
            catch (Exception error) { Debug.LogWarning("Live Ops look: ambient occlusion not available · " + error.Message); occlusionFeature = null; }
        }

        float Read(string name)
        {
            var field = occlusionSettings?.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Instance);
            return field != null ? (float)field.GetValue(occlusionSettings) : 0;
        }

        void SetOcclusion(float intensity, float radius, float direct)
        {
            if (occlusionSettings == null) return;
            var type = occlusionSettings.GetType();
            const BindingFlags flags = BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Instance;
            type.GetField("Intensity", flags)?.SetValue(occlusionSettings, intensity);
            type.GetField("Radius", flags)?.SetValue(occlusionSettings, radius);
            type.GetField("DirectLightingStrength", flags)?.SetValue(occlusionSettings, direct);
        }

        public void Dispose()
        {
            if (cameras) cameras.Prepare = null;
            undo?.Invoke();
            if (sky && ownSky) UnityEngine.Object.Destroy(sky);
        }

        // The values this class would apply to a scene, without touching anything: used by the remaster bake tool so
        // the baked sun, sky and haze are exactly the ones the robot cameras will show.
        public static SiteLook Preview(string site, Light sceneSun) => new SiteLook(site, sceneSun);

        SiteLook(string site, Light sceneSun)
        {
            sun = sceneSun;
            Vector3 authored = sun ? -sun.transform.forward : new Vector3(.4f, .7f, .4f);
            float sceneElevation = Mathf.Asin(Mathf.Clamp(authored.y, -1, 1)) * Mathf.Rad2Deg;
            SunAzimuth = Mathf.Atan2(authored.x, authored.z) * Mathf.Rad2Deg;
            Defaults(site, sceneElevation);
        }

        public Quaternion SunRotation => Quaternion.Euler(SunElevation, SunAzimuth + 180f, 0);
    }
}
