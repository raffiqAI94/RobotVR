using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace TatweerXR.Gitex.Editor
{
    // Apply the stage offsets at import time so static meshes, fixed pile bases and collision geometry agree.
    public sealed class SolarModelLayout : AssetPostprocessor
    {
        public override uint GetVersion() => 2;
        static readonly float[] RowStations = { -.87f,-.06f,.75f,1.56f,2.37f,3.18f,3.99f,4.58f,5.17f,5.68f,6.29f,7.06f,7.53f };
        static readonly Vector2[] Offsets = {
            new(1.01f,.717f), new(1.01f,.717f), new(1.01f,.717f), new(1.01f,.717f), new(1.01f,.717f), new(1.01f,.717f),
            new(.73f,.66f), new(.463f,.285f), new(.40f,.16f), new(-.10f,-.73f), new(-.28f,-1.18f), new(-.36f,-1.40f), new(-.36f,-1.6f)
        };

        void OnPostprocessModel(GameObject root)
        {
            if (assetPath != "Assets/TatweerSolarStudy/Models/Solar_PV_reference_study.fbx") return;
            foreach (var part in root.GetComponentsInChildren<MeshFilter>())
            {
                bool panels = part.name == "Field modules and rotating steel";
                if (!panels && part.name != "Galvanised fixed piles and cast footings") continue;
                Mesh mesh = part.sharedMesh;
                var vertices = mesh.vertices;
                Matrix4x4 toMetres = root.transform.worldToLocalMatrix * part.transform.localToWorldMatrix;
                Matrix4x4 fromMetres = toMetres.inverse;
                for (int i=0; i<vertices.Length; i++)
                {
                    Vector3 p = toMetres.MultiplyPoint3x4(vertices[i]);
                    if (p.x >= 0) continue;
                    float station = -p.z + .194f*p.x;
                    if (panels) station -= Mathf.Clamp((p.y-1.08f)*.69f, -.30f, .34f);
                    else station += .23f;
                    int nearest = 0;
                    for (int j=1; j<RowStations.Length; j++)
                        if (Mathf.Abs(station-RowStations[j]) < Mathf.Abs(station-RowStations[nearest])) nearest = j;
                    p += new Vector3(Offsets[nearest].x, 0, Offsets[nearest].y);
                    vertices[i] = fromMetres.MultiplyPoint3x4(p);
                }
                // Row PV-R17 is a copy of the fully articulated foreground row. Remove its static double.
                if (panels)
                    for (int sub=0; sub<mesh.subMeshCount; sub++)
                    {
                        int[] indices = mesh.GetTriangles(sub);
                        var keep = new List<int>(indices.Length);
                        for (int i=0; i<indices.Length; i+=3)
                        {
                            Vector3 p = toMetres.MultiplyPoint3x4((vertices[indices[i]] + vertices[indices[i+1]] + vertices[indices[i+2]])/3f);
                            float station = -p.z + .194f*p.x;
                            if (p.x > 0 && station > 17.75f && station < 19.75f) continue;
                            keep.Add(indices[i]); keep.Add(indices[i+1]); keep.Add(indices[i+2]);
                        }
                        mesh.SetTriangles(keep, sub, false);
                    }
                if (panels)
                {
                    // The right bank has landscape tables with a different reflection angle.
                    // Give only their laminated glass a dedicated coating; retain shared steel/back materials.
                    var renderer = part.GetComponent<MeshRenderer>();
                    var slots = renderer.sharedMaterials;
                    int sourceSlot = System.Array.FindIndex(slots, m => m && m.name == "PV laminated cells");
                    if (sourceSlot < 0) throw new System.InvalidOperationException("Missing PV glass slot in the field FBX");
                    var source = mesh.GetTriangles(sourceSlot);
                    var left = new List<int>();
                    var right = new List<int>();
                    for (int i=0; i<source.Length; i+=3)
                    {
                        var bank = toMetres.MultiplyPoint3x4(vertices[source[i]]).x < 0 ? right : left;
                        bank.Add(source[i]); bank.Add(source[i+1]); bank.Add(source[i+2]);
                    }
                    int rightSlot = mesh.subMeshCount;
                    mesh.subMeshCount = rightSlot + 1;
                    mesh.SetTriangles(left,sourceSlot,false);
                    mesh.SetTriangles(right,rightSlot,false);
                    System.Array.Resize(ref slots,rightSlot+1);
                    slots[rightSlot]=slots[sourceSlot];
                    renderer.sharedMaterials=slots;
                }
                mesh.vertices=vertices;
                mesh.RecalculateBounds();
            }
        }
    }
}
