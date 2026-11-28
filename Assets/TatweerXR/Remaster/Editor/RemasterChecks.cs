using System;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace TatweerXR.Remaster.EditorTools
{
    public static class RemasterChecks
    {
        // Imports the 1 m calibration FBX and reports where each marker material ends up in Unity space.
        // Expected: cube 1x1x1 from y 0 to 1; red (+X Blender) at Unity +X; green (+Y Blender front) at Unity +Z; blue at +Y.
        public static void Calibration()
        {
            string src = Environment.GetCommandLineArgs()[Array.IndexOf(Environment.GetCommandLineArgs(), "-calibrationFbx") + 1];
            string dst = RemasterImport.ArtRoot + "Models/_calibration/calibration_1m.fbx";
            Directory.CreateDirectory(Path.GetDirectoryName(dst));
            File.Copy(src, dst, true);
            AssetDatabase.ImportAsset(dst, ImportAssetOptions.ForceUpdate);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(dst);
            var report = new StringBuilder();
            foreach (var f in model.GetComponentsInChildren<MeshFilter>(true))
            {
                var m = f.sharedMesh; var t = f.transform;
                report.AppendLine("object " + f.name + " localRot " + t.localRotation.eulerAngles + " localScale " + t.localScale + " mesh bounds " + m.bounds + " readable " + m.isReadable + " uv2 " + (m.uv2 != null && m.uv2.Length > 0));
                var mats = f.GetComponent<MeshRenderer>().sharedMaterials;
                for (int s = 0; s < m.subMeshCount; s++)
                {
                    var d = m.GetSubMesh(s);
                    var b = TransformBounds(d.bounds, t.localToWorldMatrix);
                    report.AppendLine("  submesh " + s + " material " + (s < mats.Length && mats[s] ? mats[s].name : "?") + " world centre " + b.center.ToString("F3") + " size " + b.size.ToString("F3"));
                }
            }
            Debug.Log("Remaster calibration:\n" + report);
            File.WriteAllText("Staging/logs/calibration.txt", report.ToString());
        }

        static Bounds TransformBounds(Bounds b, Matrix4x4 m)
        {
            var r = new Bounds(m.MultiplyPoint3x4(b.center), Vector3.zero);
            for (int i = 0; i < 8; i++)
                r.Encapsulate(m.MultiplyPoint3x4(b.center + Vector3.Scale(b.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1))));
            return r;
        }
    }
}
