// Optional Editor-only seed. Copy into a new Editor folder after approval.
// Read-only inventory of loaded scenes; never modifies scene state or starts play mode.
using System;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace TatweerXR.UaeRemasterKit
{
    public static class UaeRemasterAudit
    {
        [MenuItem("Tools/UAE Remaster/Export Open Scene Inventory")]
        public static void Export()
        {
            var output = EditorUtility.SaveFilePanel("Save scene inventory", "", "uae-scene-inventory", "txt");
            if (string.IsNullOrEmpty(output)) return;
            if (File.Exists(output)) { Debug.LogError("Choose a new output file; no overwrite allowed."); return; }
            var text = new StringBuilder();
            text.AppendLine("Unity: " + Application.unityVersion);
            text.AppendLine("Pipeline: " + (GraphicsSettings.currentRenderPipeline == null ? "Built-in" : GraphicsSettings.currentRenderPipeline.GetType().FullName));
            text.AppendLine("GPU: " + SystemInfo.graphicsDeviceName);
            text.AppendLine("Quality: " + QualitySettings.names[QualitySettings.GetQualityLevel()]);
            for (int i = 0; i < SceneManager.sceneCount; i++)
            {
                var scene = SceneManager.GetSceneAt(i);
                if (!scene.isLoaded) continue;
                int renderers=0, colliders=0, cameras=0, lights=0, missingMaterials=0;
                long triangles=0;
                foreach (var root in scene.GetRootGameObjects())
                {
                    colliders += root.GetComponentsInChildren<Collider>(true).Length;
                    cameras += root.GetComponentsInChildren<Camera>(true).Length;
                    lights += root.GetComponentsInChildren<Light>(true).Length;
                    foreach (var renderer in root.GetComponentsInChildren<Renderer>(true))
                    {
                        renderers++;
                        foreach (var material in renderer.sharedMaterials) if (material == null) missingMaterials++;
                    }
                    foreach (var mf in root.GetComponentsInChildren<MeshFilter>(true))
                    {
                        var mesh=mf.sharedMesh;
                        if (mesh==null) continue;
                        for(int s=0;s<mesh.subMeshCount;s++) if(mesh.GetTopology(s)==MeshTopology.Triangles) triangles+=(long)mesh.GetIndexCount(s)/3;
                    }
                }
                text.AppendLine($"Scene: {scene.name} | roots={scene.rootCount} | renderers={renderers} | colliders={colliders} | cameras={cameras} | lights={lights} | null material slots={missingMaterials} | static mesh instance triangles={triangles}");
            }
            text.AppendLine("Counts include inactive objects and duplicate mesh instances; not rendered-frame GPU metrics. Skinned meshes are excluded from triangle count. No full project audit or performance claim.");
            using(var stream=new FileStream(output,FileMode.CreateNew,FileAccess.Write))
            using(var writer=new StreamWriter(stream,Encoding.UTF8)) writer.Write(text.ToString());
            Debug.Log("UAE Remaster inventory written. Review locally before sharing.");
        }
    }
}
