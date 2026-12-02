using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TatweerXR.Gitex.Editor
{
    // Photoreal pass for the GITEX demo sectors (02 refinery, 05 gas turbine, 09 airport, 11 desalination, 12 wastewater).
    // Runs on top of the generated scenes (GitexBuild), so a regeneration followed by this pass gives the same result.
    //   unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Dump -gitexSectors 2,5,9,11,12
    public static partial class GitexPhotoreal
    {
        public static readonly int[] DemoSectors = { 2, 5, 9, 11, 12 };
        const string Out = "docs/gitex/photoreal/";

        static int[] Requested()
        {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, "-gitexSectors");
            return i < 0 ? DemoSectors : args[i + 1].Split(',').Select(s => int.Parse(s.Trim().Replace("gitex-", ""), CultureInfo.InvariantCulture)).ToArray();
        }

        // The whole pass, in order: finishes, Blender models, then the bake (the models must be in place to be lit).
        //   unity-batch.sh TatweerXR.Gitex.Editor.GitexPhotoreal.Run [-gitexSectors 2,5,9,11,12]
        public static void Run()
        {
            Surfaces();
            foreach (int n in Requested()) { PlaceModels(n); BakeSector(n); }
        }

        static string ScenePath(int n) => GitexCatalog.ScenesPath + GitexCatalog.Sectors[n - 1].Scene + ".unity";

        static string F(float v) => v.ToString("0.###", CultureInfo.InvariantCulture);
        static string V(Vector3 v) => "[" + F(v.x) + "," + F(v.y) + "," + F(v.z) + "]";
        static string Q(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";

        static string PathOf(Transform t)
        {
            var parts = new List<string>();
            for (; t; t = t.parent) parts.Add(t.name);
            parts.Reverse();
            return string.Join("/", parts);
        }

        static bool Moves(Transform t)
        {
            for (; t; t = t.parent)
                foreach (var c in t.GetComponents<MonoBehaviour>())
                    if (c && (c.GetType().Name == "CoastalMotion" || c.GetType().Name == "ProcessMotion")) return true;
            return false;
        }

        // Every renderer in the sector with its world bounds, so Blender replacements can be sized and placed exactly.
        public static void Dump()
        {
            Directory.CreateDirectory(Out + "scene-dump");
            foreach (int n in Requested())
            {
                var scene = EditorSceneManager.OpenScene(ScenePath(n), OpenSceneMode.Single);
                var sb = new StringBuilder();
                var sector = GitexCatalog.Sectors[n - 1];
                sb.Append("{\"sector\":" + Q(sector.Id) + ",\"scene\":" + Q(ScenePath(n)) + ",\n");
                var refCam = UnityEngine.Object.FindObjectsByType<Camera>(FindObjectsInactive.Include, FindObjectsSortMode.None).FirstOrDefault(c => c.name == "QA:ReferenceCamera" || c.name == "Solar reference pose");
                if (refCam) sb.Append("\"reference_camera\":{\"position\":" + V(refCam.transform.position) + ",\"euler\":" + V(refCam.transform.eulerAngles) + ",\"vfov\":" + F(refCam.fieldOfView) + "},\n");
                var sun = RenderSettings.sun;
                if (sun) sb.Append("\"sun_euler\":" + V(sun.transform.eulerAngles) + ",\n");
                sb.Append("\"renderers\":[\n");
                var rs = UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Include, FindObjectsSortMode.None).OrderBy(r => PathOf(r.transform)).ToList();
                for (int i = 0; i < rs.Count; i++)
                {
                    var r = rs[i]; var b = r.bounds;
                    var mf = r.GetComponent<MeshFilter>();
                    int tris = mf && mf.sharedMesh ? mf.sharedMesh.triangles.Length / 3 : 0;
                    sb.Append(" {\"path\":" + Q(PathOf(r.transform)) + ",\"layer\":" + r.gameObject.layer + ",\"enabled\":" + (r.enabled && r.gameObject.activeInHierarchy ? "true" : "false")
                        + ",\"moves\":" + (Moves(r.transform) ? "true" : "false") + ",\"collider\":" + (r.GetComponent<Collider>() ? "true" : "false")
                        + ",\"center\":" + V(b.center) + ",\"size\":" + V(b.size) + ",\"tris\":" + tris
                        + ",\"mesh\":" + Q(mf && mf.sharedMesh ? AssetDatabase.GetAssetPath(mf.sharedMesh) : "")
                        + ",\"materials\":[" + string.Join(",", r.sharedMaterials.Select(m => Q(m ? m.name : "null"))) + "]}" + (i < rs.Count - 1 ? "," : "") + "\n");
                }
                sb.Append("]}\n");
                File.WriteAllText(Out + "scene-dump/" + sector.Id + ".json", sb.ToString());
                Debug.Log("Photoreal dump " + sector.Id + " · " + rs.Count + " renderers");
            }
        }
    }
}
