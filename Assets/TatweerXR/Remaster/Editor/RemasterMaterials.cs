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
            { "concrete", new Color32(158, 154, 145, 255) },
            { "concrete_kerb", new Color32(170, 166, 156, 255) },
            // metals reflect the HDR sky: physically bright albedos clipped to white in the stream grade
            { "aluminium_cladding", new Color32(176, 178, 181, 255) },
            { "galvanized_steel", new Color32(168, 171, 171, 255) },
            { "brushed_steel", new Color32(178, 179, 182, 255) },
            // V-040/V-042 (2026-11-28): the plaster scan is near-white and slightly cool (215,211,208) and read white/blue
            // on the Police facades; UAE civic render is warm cream. Pavers read too bright next to the kerbs.
            { "plaster_render", new Color32(216, 204, 180, 255) },
            { "pavers", new Color32(164, 152, 138, 255) },
        };
        // Tinted variants of a scanned set: variant id -> (source id, sRGB mean-albedo target).
        // smooth >= 0: constant smoothness instead of the scanned gloss map (wet surfaces).
        static readonly Dictionary<string, (string source, Color target, float smooth)> Variants = new Dictionary<string, (string, Color, float)>
        {
            { "plaster_render_sand", ("plaster_render", new Color32(200, 182, 150, 255), -1f) },   // second facade tone (sand)
            { "concrete_wet", ("concrete", new Color32(118, 116, 112, 255), .7f) },                // V-030 wash-down apron patch (all-step4: 104,101,96 read as a brown spill)
            // vertical cast faces of generated models (rlib VERTICAL_VARIANT): isotropic granular scan in the slab tone;
            // the brushed slab scan shows its broom lines as horizontal streaks on piers and plinths
            { "concrete_formed", ("concrete_kerb", new Color32(182, 177, 168, 255), -1f) },   // V-002: lifted from 160,156,148 (shaded foundation faces) instead of global bounce
            // vehicle paints (clear-coated: constant high smoothness instead of the worn scan's gloss map)
            { "car_paint_white", ("painted_steel", new Color32(226, 228, 228, 255), .86f) },
            { "car_paint_silver", ("painted_steel", new Color32(168, 172, 176, 255), .86f) },
            { "car_paint_blue", ("painted_steel", new Color32(38, 72, 132, 255), .86f) },     // VEHICLE-A01 stays blue (frozen fact)
            { "car_paint_red", ("painted_steel", new Color32(176, 24, 22, 255), .82f) },      // fire appliances
            { "car_paint_dark", ("painted_steel", new Color32(36, 40, 44, 255), .84f) },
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
                foreach (var variant in Variants)
                {
                    if (variant.Value.source != id) continue;
                    var v = Lit(variant.Key);
                    Apply(v, texDir, id, meta.tile_size_m, TintFor(variant.Value.target, MeanAlbedo(Path.Combine(dir, id + "_BaseColor.png"))));
                    ApplyDetail(v, texDir, id, meta.tile_size_m, meta.detail_tile_m);
                    if (variant.Value.smooth >= 0)
                    {
                        v.SetTexture("_MetallicGlossMap", null); v.DisableKeyword("_METALLICSPECGLOSSMAP");
                        v.SetFloat("_Metallic", 0); v.SetFloat("_Smoothness", variant.Value.smooth);
                    }
                    built.Add(variant.Key + " (tinted " + id + ")");
                }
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
            BuildDecals(source, built);
            RemasterSigns.BuildMaterials();
            AssetDatabase.SaveAssets();
            // Models map their Blender slots to library materials at import: a model synced before a new material existed
            // kept an unmapped slot (all-step6 run 1: the tower's soot slot). Re-import every model against the final library.
            int models = 0;
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { RemasterImport.ArtRoot + "Models" }))
            {
                AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(guid), ImportAssetOptions.ForceUpdate | ImportAssetOptions.ForceSynchronousImport);
                models++;
            }
            built.Add(models + " models re-imported against the library");
            Debug.Log("Remaster materials: " + built.Count + "\n  " + string.Join("\n  ", built));
        }

        // Ground decals (V-009): one GroundDecal material per decal set and ground it sits on ("decal.<set>.<ground>").
        // _Reference is the ground's in-scene mean albedo (its tint target, else its texture mean), so a fully covered pixel
        // shows the decal's own albedo. Edge settings per set: (edge fade, shape 0 ellipse / 1 rectangle, coverage exponent).
        static readonly Dictionary<string, (float fade, float shape, float contrast)> DecalSets = new Dictionary<string, (float, float, float)>
        {
            { "oil_stain", (.35f, 0, 1) },
            { "cracked_asphalt_patch", (.45f, 0, 1.2f) },    // V-044: a hard rectangle read as a sticker; worn area instead
            { "dirt_decal", (.6f, 0, .8f) },
            { "sand_drift_decal", (.75f, 0, 1.1f) },         // V-043: softer edges
        };
        static readonly string[] DecalGrounds = { "asphalt", "concrete", "concrete_kerb", "pavers" };
        // Decals inside generated models (Blender slot "decal.<set>.<surface>"): UV1 is the model's lightmap UV, so no quad
        // fade (_UseQuad 0); the texture alpha shapes them. (fade, shape, contrast) as above; surfaces they sit on.
        static readonly Dictionary<string, (float fade, float shape, float contrast, string[] on)> ModelDecals = new Dictionary<string, (float, float, float, string[])>
        {
            { "soot_decal", (.5f, 0, 1f, new[] { "plaster_render", "concrete_formed" }) },     // V-045: fire-training soot above openings
            { "streak_decal", (.5f, 0, 1f, new[] { "plaster_render", "concrete_formed" }) },   // V-045: rain/dust streaks below ledges
        };

        static void BuildDecals(string source, List<string> built)
        {
            var shader = Shader.Find(RemasterScene.DecalShader);
            if (!shader) { Debug.LogError("Remaster: GroundDecal shader not found"); return; }
            var sets = new List<(string id, float fade, float shape, float contrast, string[] grounds, float useQuad)>();
            foreach (var set in DecalSets) sets.Add((set.Key, set.Value.fade, set.Value.shape, set.Value.contrast, DecalGrounds, 1f));
            foreach (var set in ModelDecals) sets.Add((set.Key, set.Value.fade, set.Value.shape, set.Value.contrast, set.Value.on, 0f));
            foreach (var set in sets)
            {
                string png = Path.Combine(source, set.id, set.id + "_BaseColor.png");
                if (!File.Exists(png)) { Debug.LogWarning("Remaster: decal set missing: " + png); continue; }
                string texDir = TexRoot + set.id + "/";
                Directory.CreateDirectory(texDir);
                File.Copy(png, texDir + set.id + "_BaseColor.png", true);
                AssetDatabase.ImportAsset(texDir + set.id + "_BaseColor.png", ImportAssetOptions.ForceSynchronousImport);
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + set.id + "_BaseColor.png");
                foreach (var ground in set.grounds)
                {
                    string groundPng = Path.Combine(source, ground, ground + "_BaseColor.png");
                    if (!Targets.TryGetValue(ground, out var groundSrgb) && Variants.TryGetValue(ground, out var variant)) groundSrgb = variant.target;
                    else if (!Targets.ContainsKey(ground))
                    {
                        if (!File.Exists(groundPng)) continue;
                        groundSrgb = MeanAlbedo(groundPng);
                    }
                    string id = "decal." + set.id + "." + ground, path = RemasterImport.MaterialRoot + id + ".mat";
                    var m = AssetDatabase.LoadAssetAtPath<Material>(path);
                    if (!m) { m = new Material(shader) { name = id }; AssetDatabase.CreateAsset(m, path); }
                    m.shader = shader;
                    m.SetTexture("_BaseMap", tex);
                    m.SetColor("_Reference", groundSrgb);        // sRGB colour property: the shader receives it linear
                    m.SetFloat("_EdgeFade", set.fade); m.SetFloat("_Shape", set.shape); m.SetFloat("_Contrast", set.contrast); m.SetFloat("_UseQuad", set.useQuad); m.SetFloat("_Cull", set.useQuad > 0 ? 2f : 0f);
                    m.SetFloat("_Strength", 1);
                    m.enableInstancing = false;
                    EditorUtility.SetDirty(m);
                    built.Add(id + " (ground decal)");
                }
            }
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
            if (normal) { mat.SetTexture("_DetailNormalMap", normal); mat.SetFloat("_DetailNormalMapScale", 1.2f); }   // V-004: grain catches the low sun (1.5 was tuned while the detail scale bug hid it)
            // URP Lit: detailUv = (base-tiled uv) * _DetailAlbedoMap_ST (LitInput.hlsl), so the scale is relative to the base
            // tile. (Until round 7 this was 1/detailTile, i.e. the 1.5 m grain was stretched over 180 m: V-004 no grain,
            // V-047 blotches.)
            mat.SetTextureScale("_DetailAlbedoMap", Vector2.one * (tile / detailTile));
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
