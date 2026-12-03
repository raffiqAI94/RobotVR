using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex.Editor
{
    // Surfaces for the demo sectors. Codex left six finishes as flat colours (no texture, no normal, no roughness
    // map); they take the textures of the matching remaster library material. Water gets a ripple normal and gloss,
    // and planar UVs (the generated discs carry per-wedge UVs that would show seams).
    //   unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Surfaces
    public static partial class GitexPhotoreal
    {
        const string Coastal = "Assets/TatweerXR/Gitex/CoastalAssets/";
        const string Library = "Assets/TatweerXR/Remaster/Art/Materials/";
        const string RippleNormal = "Assets/TatweerXR/Gitex/Photoreal/Textures/water_ripple_Normal.png";

        // flat Codex finish -> library material whose maps it takes; tint (null = the library tint)
        static readonly (string target, string source, Color? tint)[] Finishes =
        {
            ("ro_satin_inox", "brushed_steel", new Color(.86f, .88f, .9f)),
            ("ro_galvanized", "galvanized_steel", new Color(.9f, .93f, .95f)),
            ("ro_cast_blue", "painted_steel_blue", new Color(.1f, .3f, .62f)),
            ("ro_polyurethane", "painted_steel_ivory", new Color(1.08f, .98f, .76f)),
            ("coastal_roof", "aluminium_cladding", new Color(.78f, .8f, .8f)),
            ("ro_polished_floor", "concrete", new Color(.86f, .86f, .84f)),
        };

        public static void Surfaces()
        {
            foreach (var (target, source, tint) in Finishes)
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>(Coastal + target + ".mat");
                var src = AssetDatabase.LoadAssetAtPath<Material>(Library + source + ".mat");
                if (!mat || !src) throw new System.IO.FileNotFoundException(target + " / " + source);
                string name = mat.name;
                mat.shader = src.shader;
                mat.CopyPropertiesFromMaterial(src);
                mat.name = name;
                if (tint.HasValue) mat.SetColor("_BaseColor", tint.Value);
                EditorUtility.SetDirty(mat);
            }

            AssetDatabase.ImportAsset(RippleNormal, ImportAssetOptions.ForceSynchronousImport);
            var imp = (TextureImporter)AssetImporter.GetAtPath(RippleNormal);
            if (imp.textureType != TextureImporterType.NormalMap) { imp.textureType = TextureImporterType.NormalMap; imp.wrapMode = TextureWrapMode.Repeat; imp.SaveAndReimport(); }
            var ripple = AssetDatabase.LoadAssetAtPath<Texture2D>(RippleNormal);
            // Settling basin: still, dark olive water that mirrors the sky. Sea: blue-green, a little rougher.
            Water("coastal_basin", new Color(.06f, .075f, .045f), .9f, .12f, .4f, ripple);
            // The sea outside the desalination hall gets its own material: coastal_sea is shared with the coastal plant
            // and seaport sectors, which are not part of this pass and keep their look.
            if (!AssetDatabase.LoadAssetAtPath<Material>(SeaPhotoreal))
                AssetDatabase.CreateAsset(new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "sea_photoreal" }, SeaPhotoreal);
            Water(SeaPhotoreal, new Color(.02f, .12f, .16f), .9f, .45f, .15f, ripple);
            AssetDatabase.SaveAssets();
            Debug.Log("Photoreal surfaces: " + Finishes.Length + " finishes textured, water x2");
        }

        const string SeaPhotoreal = "Assets/TatweerXR/Gitex/Photoreal/sea_photoreal.mat";

        static void Water(string name, Color colour, float smooth, float bump, float tiling, Texture2D normal)
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(name.EndsWith(".mat") ? name : Coastal + name + ".mat");
            mat.shader = Shader.Find("Universal Render Pipeline/Lit");
            mat.SetColor("_BaseColor", colour); mat.SetTexture("_BaseMap", null);
            mat.SetFloat("_Metallic", 0); mat.SetFloat("_Smoothness", smooth); mat.SetTexture("_MetallicGlossMap", null);
            mat.SetTexture("_BumpMap", normal); mat.SetFloat("_BumpScale", bump); mat.EnableKeyword("_NORMALMAP");
            mat.SetTextureScale("_BumpMap", new Vector2(tiling, tiling)); mat.SetTextureScale("_BaseMap", new Vector2(tiling, tiling));
            mat.SetFloat("_EnvironmentReflections", 1); mat.SetFloat("_SpecularHighlights", 1);
            mat.DisableKeyword("_METALLICSPECGLOSSMAP"); mat.DisableKeyword("_OCCLUSIONMAP");
            EditorUtility.SetDirty(mat);
        }

        // Planar (top-down, metres) UVs on every mesh drawn with a water material in the open scene.
        static int PlanarWaterUVs(Transform env)
        {
            int count = 0;
            foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true))
            {
                var mats = r.sharedMaterials;
                if (mats.Length != 1 || !mats[0] || (mats[0].name != "coastal_basin" && mats[0].name != "coastal_sea" && mats[0].name != "sea_photoreal")) continue;
                if (mats[0].name == "coastal_sea") r.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(SeaPhotoreal);
                var mesh = r.GetComponent<MeshFilter>().sharedMesh;
                if (!mesh || !AssetDatabase.GetAssetPath(mesh).EndsWith(".asset")) continue;
                var v = mesh.vertices; var uv = new Vector2[v.Length];
                for (int i = 0; i < v.Length; i++) { var w = r.transform.TransformPoint(v[i]); uv[i] = new Vector2(w.x, w.z); }
                mesh.uv = uv; mesh.RecalculateTangents(); EditorUtility.SetDirty(mesh); count++;
            }
            return count;
        }
    }
}
