using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TatweerXR.Remaster.EditorTools
{
    // Batch entry points for the remaster dev checkout. Each is safe to run repeatedly.
    public static class RemasterBuild
    {
        public const string SceneRoot = "Assets/TatweerXR/ShowcaseV8/Scenes/";
        public static readonly string[] Scenes = { SceneRoot + "ADNOC_InspectionV8.unity", SceneRoot + "CivilDefence_InspectionV8.unity", SceneRoot + "Police_InspectionV8.unity" };

        // Staging robot node: frame timing statistics on (needed for CPU/GPU frame times in benchmarks), then the
        // normal Live Ops build. The output path must be given with -liveopsOutput (the build refuses production paths).
        public static void BuildStaging()
        {
            if (!PlayerSettings.enableFrameTimingStats)
            {
                PlayerSettings.enableFrameTimingStats = true;
                AssetDatabase.SaveAssets();
                Debug.Log("Remaster: frame timing stats enabled");
            }
            TatweerXR.LiveOps.Editor.LiveOpsMenu.BuildRobotNode();
        }

        // Opens each V8 scene in the Editor and saves it unchanged. The scenes were written outside Unity; the first
        // Editor save adds the settings blocks Unity always writes (with the defaults the player already uses).
        // Run as its own commit, then verify the navigation fingerprint is unchanged.
        public static void ResaveScenes()
        {
            foreach (string path in Scenes)
            {
                var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                EditorSceneManager.MarkSceneDirty(scene);
                if (!EditorSceneManager.SaveScene(scene)) throw new Exception("Could not save " + path);
                Debug.Log("Remaster: re-saved " + path);
            }
        }
    }
}
