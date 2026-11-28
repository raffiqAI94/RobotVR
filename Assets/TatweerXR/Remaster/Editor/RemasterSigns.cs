using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Remaster.EditorTools
{
    // Bilingual sign faces (RemasterPipeline/signs → out/signs/<site>/<SIGN>/<TEX>_*.png + <TEX>.json) as URP Lit
    // materials "sign.<TEX>". One texture per face (UV 0..1 over the whole face, clamp). Alpha mode from the face JSON:
    // BaseColor alpha "coverage" (paint stencils, built-up letters, vinyl) → transparent blend; "cut-out" (octagon, disc,
    // triangle) → alpha clip; none → opaque. Faces with an integration gate (real-name replacements awaiting the user's
    // decision) are not built. NOT REVIEWED: every Arabic string still needs a fluent reviewer before release.
    //   RemasterSigns.BuildMaterials [-signsSource <dir>]   (also called at the end of RemasterMaterials.BuildAll)
    public static class RemasterSigns
    {
        public const string SignRoot = RemasterImport.ArtRoot + "Signs/";

        [Serializable] sealed class FileInfo { public string file, channels; }
        [Serializable] sealed class Files { public FileInfo BaseColor, MetallicSmoothness, Normal, Emission; }
        [Serializable] sealed class Face { public string tex_id, site, style, integration_gate, review_status; public float[] size_m; public bool illuminated; public Files files; }

        public static void BuildMaterials()
        {
            var args = Environment.GetCommandLineArgs();
            int ai = Array.IndexOf(args, "-signsSource");
            // Production uses the English-only renders (render_signs.py --english-only -> out/signs_en) until the fluent
            // reviewer approves the Arabic proof sheet; delete or rename out/signs_en to build the bilingual faces.
            string english = Path.GetFullPath(Path.Combine(Application.dataPath, "../RemasterPipeline/out/signs_en"));
            string source = ai >= 0 ? args[ai + 1] : Directory.Exists(english) ? english : Path.GetFullPath(Path.Combine(Application.dataPath, "../RemasterPipeline/out/signs"));
            Debug.Log("Remaster signs: source " + source);
            if (!Directory.Exists(source)) { Debug.LogWarning("Remaster signs: no sign outputs at " + source); return; }
            var faces = new List<(Face face, string dir)>();
            foreach (var json in Directory.GetFiles(source, "*.json", SearchOption.AllDirectories))
            {
                string dir = Path.GetDirectoryName(json);
                if (Path.GetFullPath(Path.Combine(dir, "..", "..")) != Path.GetFullPath(source)) continue;   // <site>/<SIGN>/<TEX>.json only
                var f = JsonUtility.FromJson<Face>(File.ReadAllText(json));
                if (f == null || string.IsNullOrEmpty(f.tex_id) || f.files == null || f.files.BaseColor == null) continue;
                if (!string.IsNullOrEmpty(f.integration_gate)) { Debug.Log("Remaster signs: " + f.tex_id + " not built (integration gate: " + f.integration_gate + ")"); continue; }
                faces.Add((f, dir));
            }
            int copied = 0;
            foreach (var (f, dir) in faces)
            {
                string dst = SignRoot + f.site + "/";
                Directory.CreateDirectory(dst);
                foreach (var fi in new[] { f.files.BaseColor, f.files.MetallicSmoothness, f.files.Normal, f.files.Emission })
                {
                    if (fi == null || string.IsNullOrEmpty(fi.file)) continue;
                    string src = Path.Combine(dir, fi.file), to = dst + fi.file;
                    if (File.Exists(to) && new System.IO.FileInfo(to).Length == new System.IO.FileInfo(src).Length && File.ReadAllBytes(to).AsSpan().SequenceEqual(File.ReadAllBytes(src))) continue;
                    File.Copy(src, to, true); copied++;
                }
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            int built = 0;
            foreach (var (f, _) in faces)
            {
                string dst = SignRoot + f.site + "/";
                Texture2D T(FileInfo fi) => fi == null || string.IsNullOrEmpty(fi.file) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(dst + fi.file);
                string path = RemasterImport.MaterialRoot + "sign." + f.tex_id + ".mat";
                var m = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!m) { m = new Material(lit) { name = "sign." + f.tex_id }; AssetDatabase.CreateAsset(m, path); }
                m.shader = lit;
                m.SetTexture("_BaseMap", T(f.files.BaseColor)); m.SetColor("_BaseColor", Color.white);
                var ms = T(f.files.MetallicSmoothness);
                if (ms) { m.SetTexture("_MetallicGlossMap", ms); m.EnableKeyword("_METALLICSPECGLOSSMAP"); m.SetFloat("_Smoothness", 1); m.SetFloat("_SmoothnessTextureChannel", 0); }
                var n = T(f.files.Normal);
                if (n) { m.SetTexture("_BumpMap", n); m.SetFloat("_BumpScale", 1); m.EnableKeyword("_NORMALMAP"); } else m.DisableKeyword("_NORMALMAP");
                var e = T(f.files.Emission);
                if (e) { m.SetTexture("_EmissionMap", e); m.SetColor("_EmissionColor", new Color(.8f, .8f, .8f)); m.EnableKeyword("_EMISSION"); m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None; }
                else m.DisableKeyword("_EMISSION");
                string alpha = (f.files.BaseColor.channels ?? "").ToLowerInvariant();
                bool coverage = alpha.Contains("coverage"), cutout = alpha.Contains("cut-out") || alpha.Contains("cutout");
                if (coverage)
                {
                    m.SetFloat("_Surface", 1); m.SetFloat("_Blend", 0); m.SetFloat("_AlphaClip", 0); m.SetFloat("_ZWrite", 0);
                    m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha); m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                    m.SetFloat("_SrcBlendAlpha", (float)BlendMode.One); m.SetFloat("_DstBlendAlpha", (float)BlendMode.OneMinusSrcAlpha);
                    // URP keeps specular at full strength where alpha is 0 by default: the whole quad showed as a lighter
                    // rectangle on glazing (V-051). Paint and letters must vanish entirely outside their coverage.
                    m.SetFloat("_BlendModePreserveSpecular", 0); m.DisableKeyword("_ALPHAMODULATE_ON");
                    m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.DisableKeyword("_ALPHATEST_ON"); m.DisableKeyword("_ALPHAPREMULTIPLY_ON");
                    m.SetOverrideTag("RenderType", "Transparent"); m.renderQueue = (int)RenderQueue.Transparent - 40;   // paint under other transparents
                    m.SetShaderPassEnabled("ShadowCaster", false);
                }
                else
                {
                    m.SetFloat("_Surface", 0); m.SetFloat("_ZWrite", 1); m.SetFloat("_SrcBlend", (float)BlendMode.One); m.SetFloat("_DstBlend", (float)BlendMode.Zero);
                    m.DisableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.SetOverrideTag("RenderType", cutout ? "TransparentCutout" : "Opaque");
                    m.SetFloat("_AlphaClip", cutout ? 1 : 0); m.SetFloat("_Cutoff", .5f);
                    if (cutout) { m.EnableKeyword("_ALPHATEST_ON"); m.renderQueue = (int)RenderQueue.AlphaTest; } else { m.DisableKeyword("_ALPHATEST_ON"); m.renderQueue = -1; }
                    m.SetShaderPassEnabled("ShadowCaster", true);
                }
                EditorUtility.SetDirty(m); built++;
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Remaster signs: " + built + " sign materials (" + copied + " textures copied) from " + source + " · NOT REVIEWED (Arabic needs a fluent reviewer)");
        }
    }
}
