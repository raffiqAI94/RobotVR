using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using TatweerXR.ReferenceStudy.Editor;

namespace TatweerXR.Gitex.Editor
{
    public static class SolarReviewBuild
    {
        public static void Build()
        {
            TatweerSolarStudySetup.Open();
            var scene = SceneManager.GetActiveScene();
            var camera = Object.FindFirstObjectByType<Camera>();
            if (!camera) throw new InvalidDataException("Missing solar study camera");
            SolarEnvironment.Setup(camera.transform.root);
            SolarEnvironment.ApplyLook(camera.transform.root);
            if (!camera.TryGetComponent<SolarReviewRun>(out var review))
                camera.gameObject.AddComponent<SolarReviewRun>();
            if (!EditorSceneManager.SaveScene(scene)) throw new IOException("Could not save the solar study");
            string path = Path.GetFullPath("Staging/gitex-solar/player/SolarReview.x86_64");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            var result = BuildPipeline.BuildPlayer(new[] { scene.path }, path, BuildTarget.StandaloneLinux64, BuildOptions.None);
            if (result.summary.result != BuildResult.Succeeded) throw new IOException("Solar review build " + result.summary.result);
        }
    }
}
