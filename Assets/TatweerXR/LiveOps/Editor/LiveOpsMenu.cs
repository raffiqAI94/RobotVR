using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TatweerXR.LiveOps.Editor
{
    public static class LiveOpsMenu
    {
        const string Root = "Assets/TatweerXR/ShowcaseV8/Scenes/";
        static readonly string[] Scenes = { Root + "ADNOC_InspectionV8.unity", Root + "CivilDefence_InspectionV8.unity", Root + "Police_InspectionV8.unity" };

        [InitializeOnLoadMethod]
        static void Watch()
        {
            EditorApplication.playModeStateChanged += change =>
            {
                if (change == PlayModeStateChange.EnteredEditMode) SessionState.SetBool(LiveOpsBootstrap.EditorFlag, false);
            };
        }

        [MenuItem("Tatweer XR/Live Ops/Play as remote robot site · ADNOC refinery")]
        static void PlayPlant() { Play(0); }
        [MenuItem("Tatweer XR/Live Ops/Play as remote robot site · Civil Defence station")]
        static void PlayRescue() { Play(1); }
        [MenuItem("Tatweer XR/Live Ops/Play as remote robot site · Police traffic district")]
        static void PlayTraffic() { Play(2); }

        static void Play(int index)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode || !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            EditorSceneManager.OpenScene(Scenes[index]);
            SessionState.SetBool(LiveOpsBootstrap.EditorFlag, true);
            EditorApplication.EnterPlaymode();
        }

        [MenuItem("Tatweer XR/Live Ops/Build robot node player (Linux)")]
        public static void BuildRobotNode()
        {
            string[] args = Environment.GetCommandLineArgs();
            int index = Array.IndexOf(args, "-liveopsOutput");
            string destination = index >= 0 && index + 1 < args.Length ? Path.GetFullPath(args[index + 1])
                : Path.GetFullPath(Path.Combine(Application.dataPath, "../../TatweerXR_LiveOps/player/TatweerRobotNode.x86_64"));
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = Scenes, locationPathName = destination, target = BuildTarget.StandaloneLinux64,
                targetGroup = BuildTargetGroup.Standalone, options = BuildOptions.None
            });
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException("Robot node build ended with " + report.summary.result);
            Debug.Log("Live Ops robot node built: " + report.summary.outputPath);
        }
    }
}
