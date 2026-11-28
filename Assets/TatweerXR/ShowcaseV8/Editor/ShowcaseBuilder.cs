using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TatweerXR.Showcase8.Editor
{
    public static class ShowcaseBuilder
    {
        const string Root="Assets/TatweerXR/ShowcaseV8/Scenes/";
        static readonly string[] Scenes={Root+"ADNOC_InspectionV8.unity",Root+"CivilDefence_InspectionV8.unity",Root+"Police_InspectionV8.unity"};

        [MenuItem("Tatweer XR/Showcase v8/Open refinery")]
        static void OpenPlant(){Open(0);}
        [MenuItem("Tatweer XR/Showcase v8/Open rescue station")]
        static void OpenRescue(){Open(1);}
        [MenuItem("Tatweer XR/Showcase v8/Open traffic district")]
        static void OpenTraffic(){Open(2);}
        static void Open(int i)
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode || !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            EditorSceneManager.OpenScene(Scenes[i]);
        }

        [MenuItem("Tatweer XR/Showcase v8/Validate scenes and exercises")]
        public static void ValidateAll()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new InvalidOperationException("Exit Play Mode before validation.");
            foreach(string path in Scenes)
            {
                var loaded=SceneManager.GetSceneByPath(path);
                bool alreadyOpen=loaded.IsValid()&&loaded.isLoaded;
                Scene s=alreadyOpen?loaded:EditorSceneManager.OpenScene(path,OpenSceneMode.Additive);
                try{ValidateScene(s);}
                finally{if(!alreadyOpen)EditorSceneManager.CloseScene(s,true);}
            }
            Debug.Log("Showcase v8 validated all three scene imports and exercise paths.");
        }

        static void Need(bool condition,string detail)
        {
            if(!condition)throw new BuildFailedException(detail);
        }

        static void ValidateScene(Scene scene)
        {
            var objects=scene.GetRootGameObjects().SelectMany(g=>g.GetComponentsInChildren<Transform>(true)).ToArray();
            foreach(var t in objects)
                Need(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject)==0,"Missing script on "+t.name);
            var mission=objects.Select(t=>t.GetComponent<InspectionMission>()).Single(m=>m);
            Need(mission.exercise && mission.screenMaterial && mission.textMaterial && mission.cameraMaterial,scene.name+" has a missing mission or display material.");
            var definition=JsonUtility.FromJson<ScenarioDefinition>(mission.exercise.text);
            definition.Validate();
            mission.ValidateSceneBindings(definition);
            var adaptive=objects.Select(t=>t.GetComponent<AdaptiveDetails>()).Single(m=>m);
            Need(adaptive.environmentReflection && adaptive.levels.Length>0 && adaptive.environment && adaptive.observer,"Incomplete lighting or LOD references");
            foreach(var pair in adaptive.levels)
                Need(pair.full && pair.distant && pair.full.subMeshCount==pair.distant.subMeshCount,"Invalid LOD mesh pair");
            foreach(var t in objects)
            {
                var filter=t.GetComponent<MeshFilter>();if(!filter)continue;
                var mesh=filter.sharedMesh;var renderer=t.GetComponent<MeshRenderer>();
                Need(mesh && mesh.vertexCount>0 && renderer && renderer.sharedMaterials.Length==mesh.subMeshCount,"Invalid mesh slots: "+t.name);
                foreach(var m in renderer.sharedMaterials)
                    Need(m && m.shader && m.shader.isSupported && m.HasProperty("_BaseMap") && m.GetTexture("_BaseMap"),"Invalid surface on "+t.name);
            }
            foreach(var p in definition.instruments)
            {
                Need(objects.Count(t=>t.name==p.id)==1,"Missing physical asset "+p.id);
                if(!string.IsNullOrEmpty(p.plate))Need(objects.Count(t=>t.name==p.plate)==1,"Missing equipment plate "+p.plate);
            }
            var visit=new ScenarioSession(definition);visit.Begin();
            for(int i=0;i<definition.steps.Length;i++)
            {
                Need(objects.Count(t=>t.name==definition.steps[i].key)==1,"Missing inspection target "+definition.steps[i].key);
                Need(visit.Station==i+1 && !visit.Observe(1-visit.Current.correct) && visit.AttemptsHere==1,"Correction path failed");
                Need(visit.Observe(visit.Current.correct)&&visit.Phase==VisitPhase.Recorded,"Confirmation path failed");
                visit.Continue();
            }
            Need(visit.Phase==VisitPhase.Debrief && visit.FirstTry==0 && visit.Corrections==definition.steps.Length,"Debrief path failed");
            visit.Begin();
            foreach(var step in definition.steps){Need(visit.Observe(step.correct),"Replay failed");visit.Continue();}
            Need(visit.FirstTry==definition.steps.Length && visit.Corrections==0,"Replay score mismatch");
        }

        [MenuItem("Tatweer XR/Showcase v8/Build all three scenes for active target")]
        public static void BuildActivePlayer()
        {
            if(!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            var target=EditorUserBuildSettings.activeBuildTarget;
            string extension;
            switch(target)
            {
                case BuildTarget.Android: extension=EditorUserBuildSettings.buildAppBundle?"aab":"apk";break;
                case BuildTarget.StandaloneWindows64: extension="exe";break;
                case BuildTarget.StandaloneLinux64: extension="x86_64";break;
                default:throw new BuildFailedException("Select Android, Windows 64-bit or Linux 64-bit in Build Profiles.");
            }
            if(target==BuildTarget.Android && EditorUserBuildSettings.exportAsGoogleAndroidProject)
                throw new BuildFailedException("Disable Export Project in the Android Build Profile to produce a player.");
            string[] args=Environment.GetCommandLineArgs();
            int index=Array.IndexOf(args,"-showcaseOutput");
            string dest=index>=0 && index+1<args.Length?Path.GetFullPath(args[index+1]):null;
            if(string.IsNullOrEmpty(dest))
            {
                if(Application.isBatchMode)dest=Path.GetFullPath("Builds/ShowcaseV8/"+DateTime.UtcNow.ToString("yyyyMMdd-HHmmss")+"/TatweerXR."+extension);
                else dest=EditorUtility.SaveFilePanel("Build the three TatweerXR scenarios","","TatweerXR_Showcase_v8",extension);
            }
            if(string.IsNullOrEmpty(dest))return;
            if(target==BuildTarget.Android)QuestConfiguration.Check();
            ValidateAll();
            string directory=Path.GetDirectoryName(dest);if(!string.IsNullOrEmpty(directory))Directory.CreateDirectory(directory);
            bool previousBundle=EditorUserBuildSettings.buildAppBundle;
            try
            {
                if(target==BuildTarget.Android)EditorUserBuildSettings.buildAppBundle=Path.GetExtension(dest).Equals(".aab",StringComparison.OrdinalIgnoreCase);
                var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions{scenes=Scenes,locationPathName=dest,target=target,options=BuildOptions.None});
                if(report.summary.result!=BuildResult.Succeeded)throw new BuildFailedException("Player build ended with "+report.summary.result);
                Debug.Log("Created "+report.summary.outputPath);
            }
            finally{if(target==BuildTarget.Android)EditorUserBuildSettings.buildAppBundle=previousBundle;}
        }
    }
}
