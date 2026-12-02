using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.ReferenceStudy.Editor
{
    internal static class TatweerSolarStudySetup
    {
        private const string Root = "Assets/TatweerSolarStudy";
        private const string ModelPath = Root + "/Models/Solar_PV_reference_study.fbx";
        private const string Generated = Root + "/Generated";
        private const string ScenePath = Generated + "/SolarReference.unity";

        [Serializable]
        private class Surface
        {
            public string name, albedo;
            public int[] rgb;
            public float roughness, metallic;
        }

        [Serializable]
        private class SurfaceList { public Surface[] materials; }

        [MenuItem("Tatweer XR/Reference study/Open solar reference scene")]
        public static void Open()
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            if (model == null)
                throw new FileNotFoundException("Copy the entire TatweerSolarStudy folder under Assets.", ModelPath);
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            if (File.Exists(ScenePath))
            {
                EditorSceneManager.OpenScene(ScenePath);
                return;
            }

            var importer = AssetImporter.GetAtPath(ModelPath) as ModelImporter;
            if (importer != null && (!importer.importCameras ||
                                     importer.materialImportMode == ModelImporterMaterialImportMode.None))
            {
                importer.importCameras = true;
                if (importer.materialImportMode == ModelImporterMaterialImportMode.None)
                    importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                importer.SaveAndReimport();
                model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            }
            EnsureGeneratedFolder();
            var materials = MakeMaterials();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var root = (GameObject)PrefabUtility.InstantiatePrefab(model, scene);
            foreach (var renderer in root.GetComponentsInChildren<MeshRenderer>(true))
            {
                Material[] slots = renderer.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    if (slots[i] != null && materials.TryGetValue(slots[i].name, out Material replacement))
                        slots[i] = replacement;
                }
                renderer.sharedMaterials = slots;
                PrefabUtility.RecordPrefabInstancePropertyModifications(renderer);
            }
            Camera camera = root.GetComponentInChildren<Camera>(true);
            if (camera == null) throw new InvalidDataException("The imported solar model needs its reference camera.");
            camera.tag = "MainCamera";
            camera.fieldOfView = 2f * Mathf.Atan(255.5f / 374.58f) * Mathf.Rad2Deg;
            camera.nearClipPlane = 0.045f;
            camera.farClipPlane = 350f;
            camera.clearFlags = CameraClearFlags.Skybox;
            PrefabUtility.RecordPrefabInstancePropertyModifications(camera);

            var controls = new GameObject("Solar study controls");
            controls.AddComponent<TatweerReferenceCapture>().Bind(camera);
            controls.AddComponent<TatweerSolarMotion>().Bind(FindMarker(root, "Tracker_01_hinge"),
                                                            FindMarker(root, "Tracker_Axis_Point"));
            Light sun = new GameObject("Study sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1f, .966f, .926f);
            sun.intensity = 2.2f;
            sun.shadows = LightShadows.Soft;
            sun.transform.forward = (FindMarker(root, "Sun_direction_end").position -
                                     FindMarker(root, "Sun_direction_start").position).normalized;
            RenderSettings.sun = sun;
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(.62f, .68f, .76f);
            SetSky(camera);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new IOException("The reference scene could not be saved to " + ScenePath);
            Selection.activeGameObject = camera.gameObject;
        }

        private static Transform FindMarker(GameObject root, string name)
        {
            foreach (Transform item in root.GetComponentsInChildren<Transform>(true))
                if (item.name == name) return item;
            throw new InvalidDataException("The imported model is missing " + name);
        }

        internal static void EnsureGeneratedFolder()
        {
            if (!AssetDatabase.IsValidFolder(Generated)) AssetDatabase.CreateFolder(Root, "Generated");
        }

        internal static Dictionary<string, Material> MakeMaterials()
        {
            string pipeline = GraphicsSettings.currentRenderPipeline == null
                ? "" : GraphicsSettings.currentRenderPipeline.GetType().Name;
            string shaderName = pipeline.IndexOf("HDRender", StringComparison.OrdinalIgnoreCase) >= 0
                ? "HDRP/Lit" : pipeline.IndexOf("Universal", StringComparison.OrdinalIgnoreCase) >= 0
                ? "Universal Render Pipeline/Lit" : "Standard";
            Shader shader = Shader.Find(shaderName);
            if (shader == null) throw new InvalidOperationException("The study cannot find shader " + shaderName);
            TextAsset table = AssetDatabase.LoadAssetAtPath<TextAsset>(Root + "/surface-table.json");
            if (table == null) throw new FileNotFoundException("The study surface table is missing.");
            var surfaces = JsonUtility.FromJson<SurfaceList>(table.text);
            var result = new Dictionary<string, Material>(StringComparer.Ordinal);
            foreach (Surface surface in surfaces.materials)
            {
                string path = Generated + "/" + surface.name + ".mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (mat == null)
                {
                    mat = new Material(shader) { name = surface.name };
                    Color tint = new Color32((byte)surface.rgb[0], (byte)surface.rgb[1], (byte)surface.rgb[2], 255);
                    if (!string.IsNullOrEmpty(surface.albedo))
                    {
                        SetTexture(mat, LoadMap(surface.albedo), "_BaseMap", "_BaseColorMap", "_MainTex");
                        tint = Color.white;
                    }
                    foreach (string property in new[] { "_BaseColor", "_Color" })
                        if (mat.HasProperty(property)) mat.SetColor(property, tint);
                    SetFloat(mat, surface.metallic, "_Metallic");
                    SetFloat(mat, 1f - surface.roughness, "_Smoothness", "_Glossiness");
                    if (surface.name == "Crushed aggregate") AssignGroundMaps(mat);
                    AssetDatabase.CreateAsset(mat, path);
                }
                result.Add(surface.name, mat);
            }
            AssetDatabase.SaveAssets();
            return result;
        }

        private static void AssignGroundMaps(Material mat)
        {
            const string normal = "gravel_floor_nor_gl_2k.jpg";
            var importer = (TextureImporter)AssetImporter.GetAtPath(Root + "/Textures/" + normal);
            if (importer.textureType != TextureImporterType.NormalMap)
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.SaveAndReimport();
            }
            SetTexture(mat, LoadMap(normal), "_BumpMap", "_NormalMap");
            string maskPath = Root + "/Textures/Aggregate_mask.png";
            var maskImporter = (TextureImporter)AssetImporter.GetAtPath(maskPath);
            if (maskImporter.sRGBTexture)
            {
                maskImporter.sRGBTexture = false;
                maskImporter.SaveAndReimport();
            }
            SetTexture(mat, LoadMap("Aggregate_mask.png"), "_MaskMap", "_MetallicGlossMap");
            mat.EnableKeyword("_NORMALMAP");
            mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            mat.EnableKeyword("_METALLICGLOSSMAP");
            mat.EnableKeyword("_METALLICSPECGLOSSMAP");
            mat.EnableKeyword("_MASKMAP");
        }

        private static void SetSky(Camera camera)
        {
            camera.backgroundColor = new Color(.54f, .69f, .88f);
            Shader shader = Shader.Find("Skybox/Panoramic");
            if (shader == null) return;
            const string path = Generated + "/StudySky.mat";
            var sky = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (sky == null)
            {
                sky = new Material(shader);
                sky.SetTexture("_MainTex", LoadMap("Daylight_sky.jpg"));
                AssetDatabase.CreateAsset(sky, path);
            }
            RenderSettings.skybox = sky;
        }

        private static Texture2D LoadMap(string name)
        {
            string path = Root + "/Textures/" + name;
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (texture == null) throw new FileNotFoundException("The study needs this texture.", path);
            return texture;
        }

        private static void SetTexture(Material mat, Texture texture, params string[] properties)
        {
            foreach (string property in properties)
                if (mat.HasProperty(property)) mat.SetTexture(property, texture);
        }

        private static void SetFloat(Material mat, float value, params string[] properties)
        {
            foreach (string property in properties)
                if (mat.HasProperty(property)) mat.SetFloat(property, value);
        }
    }
}
