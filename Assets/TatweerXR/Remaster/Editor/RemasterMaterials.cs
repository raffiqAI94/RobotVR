using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Remaster.EditorTools
{
    // Builds the remaster material library (URP Lit) from RemasterPipeline/out/materials/<id>/ texture sets.
    //   RemasterMaterials.BuildAll [-materialsSource <dir>]
    // Textures are copied into Assets/TatweerXR/Remaster/Art/Textures/<id>/ (import rules in RemasterImport), materials
    // are written to Assets/TatweerXR/Remaster/Art/Materials/<id>.mat. UV0 of every generated model is metric, so the
    // material tiling is 1 / tile_size_m. Idempotent: existing materials are updated in place (GUIDs kept).
    public static class RemasterMaterials
    {
        const string TexRoot = RemasterImport.ArtRoot + "Textures/";

        [Serializable] sealed class Meta { public string id; public float tile_size_m = 2f; public float detail_tile_m; }

        // Look corrections after in-scene review: target sRGB mean albedo; the tint is computed in linear light from the
        // texture's measured mean (Unity converts the colour to linear). Concrete read mauve, then brown-pink.
        static readonly Dictionary<string, Color> Targets = new Dictionary<string, Color>
        {
            { "concrete", new Color32(166, 162, 152, 255) },
            { "concrete_kerb", new Color32(170, 166, 156, 255) },
            // metals reflect the HDR sky: physically bright albedos clipped to white in the stream grade
            { "aluminium_cladding", new Color32(176, 178, 181, 255) },
            { "galvanized_steel", new Color32(168, 171, 171, 255) },
            { "brushed_steel", new Color32(178, 179, 182, 255) },
        };
        // smoothness multipliers (rougher, broader highlights)
        static readonly Dictionary<string, float> Smooth = new Dictionary<string, float>
        { { "aluminium_cladding", .62f }, { "galvanized_steel", .75f }, { "brushed_steel", .82f } };

        // Painted variants share the painted_steel texture set; colours are sRGB targets for the mean albedo.
        static readonly Dictionary<string, Color> Paints = new Dictionary<string, Color>
        {
            { "painted_steel_yellow", new Color32(214, 168, 36, 255) },
            { "painted_steel_green", new Color32(96, 132, 114, 255) },
            { "painted_steel_grey", new Color32(104, 110, 114, 255) },
            { "painted_steel_blue", new Color32(50, 72, 96, 255) },
            { "painted_steel_red", new Color32(160, 34, 28, 255) },
            { "painted_steel_oxide", new Color32(112, 54, 40, 255) },      // red-oxide primer (pipe supports, steelwork)
            { "painted_steel_ivory", new Color32(214, 207, 186, 255) },    // off-white vessel / tank coating
            { "painted_steel_navy", new Color32(36, 48, 60, 255) },        // dark navy cabinets and equipment
            { "painted_steel_charcoal", new Color32(52, 58, 64, 255) },    // dark grey machinery
        };

        public static void BuildAll()
        {
            var args = Environment.GetCommandLineArgs();
            int ai = Array.IndexOf(args, "-materialsSource");
            string source = ai >= 0 ? args[ai + 1] : Path.GetFullPath(Path.Combine(Application.dataPath, "../RemasterPipeline/out/materials"));
            Directory.CreateDirectory(RemasterImport.MaterialRoot);
            var built = new List<string>();
            foreach (var dir in Directory.GetDirectories(source))
            {
                string id = Path.GetFileName(dir);
                if (!File.Exists(Path.Combine(dir, id + "_BaseColor.png"))) continue;
                if (id.EndsWith("_decal") || id.EndsWith("_patch") || id == "oil_stain") continue;   // decals: built by the decal step (alpha blended)
                var meta = File.Exists(Path.Combine(dir, id + ".json")) ? JsonUtility.FromJson<Meta>(File.ReadAllText(Path.Combine(dir, id + ".json"))) : new Meta();
                if (meta.tile_size_m <= 0) meta.tile_size_m = 2f;
                string texDir = TexRoot + id + "/";
                Directory.CreateDirectory(texDir);
                foreach (var file in Directory.GetFiles(dir, id + "_*.png"))
                    File.Copy(file, texDir + Path.GetFileName(file), true);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                var mat = Lit(id);
                Apply(mat, texDir, id, meta.tile_size_m, Targets.TryGetValue(id, out var target0) ? TintFor(target0, MeanAlbedo(Path.Combine(dir, id + "_BaseColor.png"))) : Color.white);
                ApplyDetail(mat, texDir, id, meta.tile_size_m, meta.detail_tile_m);
                if (Smooth.TryGetValue(id, out var smoothScale)) { mat.SetFloat("_Smoothness", smoothScale); EditorUtility.SetDirty(mat); }
                built.Add(id + " tile " + meta.tile_size_m + " m");
                if (id == "painted_steel")
                {
                    Color mean = MeanAlbedo(Path.Combine(dir, id + "_BaseColor.png"));
                    foreach (var paint in Paints)
                    {
                        var v = Lit(paint.Key);
                        Apply(v, texDir, id, meta.tile_size_m, TintFor(paint.Value, mean));
                        built.Add(paint.Key + " (tinted painted_steel)");
                    }
                }
            }
            // Untextured specials (every material still gets a _BaseMap: the V8 validator requires one).
            var white = WhiteTexture();
            var glass = Lit("glass");
            glass.SetTexture("_BaseMap", white); glass.SetColor("_BaseColor", new Color(.10f, .13f, .15f, .42f));
            glass.SetFloat("_Metallic", 0); glass.SetFloat("_Smoothness", .94f);
            glass.SetFloat("_Surface", 1); glass.SetFloat("_Blend", 0); glass.SetFloat("_ZWrite", 0);
            glass.SetFloat("_SrcBlend", (float)BlendMode.One); glass.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
            glass.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); glass.EnableKeyword("_ALPHAPREMULTIPLY_ON");
            glass.renderQueue = (int)RenderQueue.Transparent; glass.SetOverrideTag("RenderType", "Transparent");
            built.Add("glass");
            var emissive = Lit("emissive_white");
            emissive.SetTexture("_BaseMap", white); emissive.SetColor("_BaseColor", new Color(.92f, .92f, .9f));
            emissive.SetColor("_EmissionColor", new Color(1.4f, 1.4f, 1.35f)); emissive.EnableKeyword("_EMISSION");
            emissive.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive;
            built.Add("emissive_white");
            foreach (var plain in new[] { ("black_plastic", new Color(.035f, .035f, .037f), 0f, .45f), ("copper", new Color(.72f, .44f, .3f), 1f, .62f) })
            {
                if (AssetDatabase.LoadAssetAtPath<Material>(RemasterImport.MaterialRoot + plain.Item1 + ".mat") && Directory.Exists(TexRoot + plain.Item1)) continue;
                var m = Lit(plain.Item1);
                m.SetTexture("_BaseMap", white); m.SetColor("_BaseColor", plain.Item2); m.SetFloat("_Metallic", plain.Item3); m.SetFloat("_Smoothness", plain.Item4);
                built.Add(plain.Item1 + " (plain)");
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Remaster materials: " + built.Count + "\n  " + string.Join("\n  ", built));
        }

        static Material Lit(string id)
        {
            string path = RemasterImport.MaterialRoot + id + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!mat)
            {
                mat = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = id };
                AssetDatabase.CreateAsset(mat, path);
            }
            mat.shader = Shader.Find("Universal Render Pipeline/Lit");
            EditorUtility.SetDirty(mat);
            return mat;
        }

        static void Apply(Material mat, string texDir, string id, float tile, Color tint)
        {
            Texture2D T(string suffix) => AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + id + "_" + suffix + ".png");
            var baseMap = T("BaseColor"); var normal = T("Normal"); var ms = T("MetallicSmoothness"); var ao = T("Occlusion");
            mat.SetTexture("_BaseMap", baseMap); mat.SetColor("_BaseColor", tint);
            mat.SetTextureScale("_BaseMap", Vector2.one / tile);
            if (normal) { mat.SetTexture("_BumpMap", normal); mat.SetFloat("_BumpScale", 1); mat.EnableKeyword("_NORMALMAP"); }
            if (ms)
            {
                mat.SetTexture("_MetallicGlossMap", ms); mat.EnableKeyword("_METALLICSPECGLOSSMAP");
                mat.SetFloat("_Smoothness", 1); mat.SetFloat("_SmoothnessTextureChannel", 0);
            }
            if (ao) { mat.SetTexture("_OcclusionMap", ao); mat.SetFloat("_OcclusionStrength", .6f); mat.EnableKeyword("_OCCLUSIONMAP"); }
            bool cutout = baseMap && AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(baseMap)) is TextureImporter ti && ti.DoesSourceTextureHaveAlpha() && (id.Contains("grating") || id.Contains("vegetation") || id.Contains("frond") || id.Contains("leaf"));
            mat.SetFloat("_AlphaClip", cutout ? 1 : 0); mat.SetFloat("_Cutoff", .5f);
            if (cutout) { mat.EnableKeyword("_ALPHATEST_ON"); mat.renderQueue = (int)RenderQueue.AlphaTest; mat.SetFloat("_Cull", 0); }
            else { mat.DisableKeyword("_ALPHATEST_ON"); mat.renderQueue = -1; }
            EditorUtility.SetDirty(mat);
        }

        // sRGB tint that moves the texture's mean albedo to the target (computed in linear light).
        static Color TintFor(Color targetSrgb, Color meanSrgb)
        {
            Color t = targetSrgb.linear, m = meanSrgb.linear;
            return new Color(Mathf.Clamp(t.r / Mathf.Max(.02f, m.r), 0, 4), Mathf.Clamp(t.g / Mathf.Max(.02f, m.g), 0, 4), Mathf.Clamp(t.b / Mathf.Max(.02f, m.b), 0, 4), 1).gamma;
        }

        // URP Lit detail maps (x2 albedo + normal) on the same metric UV0 at a finer tile: large ground keeps fine grain
        // without repeating its macro texture.
        static void ApplyDetail(Material mat, string texDir, string id, float tile, float detailTile)
        {
            var albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + id + "_DetailAlbedo.png");
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + id + "_DetailNormal.png");
            if (!albedo || detailTile <= 0) { mat.DisableKeyword("_DETAIL_MULX2"); return; }
            mat.SetTexture("_DetailAlbedoMap", albedo); mat.SetFloat("_DetailAlbedoMapScale", 1f);
            if (normal) { mat.SetTexture("_DetailNormalMap", normal); mat.SetFloat("_DetailNormalMapScale", 1.6f); }
            // _DetailAlbedoMap_ST applies to UV0 directly (not on top of the base tiling)
            mat.SetTextureScale("_DetailAlbedoMap", Vector2.one / detailTile);
            mat.EnableKeyword("_DETAIL_MULX2");
            EditorUtility.SetDirty(mat);
        }

        static Color MeanAlbedo(string pngPath)
        {
            var t = new Texture2D(2, 2);
            t.LoadImage(File.ReadAllBytes(pngPath));
            var px = t.GetPixels32();
            double r = 0, g = 0, b = 0; int step = Mathf.Max(1, px.Length / 65536);
            int n = 0;
            for (int i = 0; i < px.Length; i += step) { r += px[i].r; g += px[i].g; b += px[i].b; n++; }
            UnityEngine.Object.DestroyImmediate(t);
            return new Color((float)(r / n / 255), (float)(g / n / 255), (float)(b / n / 255), 1);
        }

        static Texture2D WhiteTexture()
        {
            string path = TexRoot + "white_BaseColor.png";
            if (!File.Exists(path))
            {
                Directory.CreateDirectory(TexRoot);
                var t = new Texture2D(4, 4, TextureFormat.RGBA32, false);
                var px = new Color32[16]; for (int i = 0; i < 16; i++) px[i] = new Color32(255, 255, 255, 255);
                t.SetPixels32(px); t.Apply();
                File.WriteAllBytes(path, t.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(t);
                AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
