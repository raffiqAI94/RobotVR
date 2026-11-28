using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TatweerXR.Showcase7.Editor
{
    public static class LegacyMissionCopies
    {
        const string SectorsPath="Assets/TatweerXR/ShowcaseV7";
        static readonly string[] Sectors={"ADNOC","CivilDefence","Police"};

        [MenuItem("Tatweer XR/Showcase v7/Create separate v5 reporting scenes")]
        public static void Create()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)return;
            foreach(string id in Sectors)
                if(!AssetDatabase.LoadAssetAtPath<SceneAsset>(LegacyPath(id)))
                    throw new FileNotFoundException("Generate the three v5 Premium scenes to use the existing reporting rig.",LegacyPath(id));
            string folder=AssetDatabase.GenerateUniqueAssetPath(SectorsPath+"/ReportingScenes");
            if(string.IsNullOrEmpty(AssetDatabase.CreateFolder(SectorsPath,Path.GetFileName(folder))))
                throw new IOException("Could not create "+folder);
            foreach(string id in Sectors)CopyScene(id,folder);
            Debug.Log("Created separate v5 reporting scenes in "+folder);
        }

        static string LegacyPath(string id)=>"Assets/TatweerXR/ShowcaseV5/Scenes/"+id+"_Premium.unity";

        static void CopyScene(string id,string folder)
        {
            string copy=folder+"/"+id+"_Premium.unity";
            if(!AssetDatabase.CopyAsset(SectorsPath+"/Scenes/"+id+"_Showcase.unity",copy))
                throw new IOException("Could not create "+copy);
            var previous=SceneManager.GetActiveScene();
            var source=SceneManager.GetSceneByPath(LegacyPath(id));
            bool keepSource=source.IsValid() && source.isLoaded;
            Scene destination=default;
            try
            {
                if(!keepSource)source=EditorSceneManager.OpenScene(LegacyPath(id),OpenSceneMode.Additive);
                destination=EditorSceneManager.OpenScene(copy,OpenSceneMode.Additive);
                SceneManager.SetActiveScene(destination);
                var old=source.GetRootGameObjects().SelectMany(o=>o.GetComponentsInChildren<MonoBehaviour>(true)).Where(o=>o).ToArray();
                var original=old.Single(o=>o.GetType().Name=="QuestMissionController").transform.root;
                var all=destination.GetRootGameObjects().SelectMany(o=>o.GetComponentsInChildren<Transform>(true)).ToArray();
                var mission=all.Select(t=>t.GetComponent<InspectionMission>()).Single(m=>m);
                var adaptive=all.Select(t=>t.GetComponent<AdaptiveDetails>()).Single(m=>m);
                var entrance=JsonUtility.FromJson<ScenarioDefinition>(mission.exercise.text).nodes[0].landing;
                var rig=UnityEngine.Object.Instantiate(original.gameObject);
                rig.name=original.name;
                if(rig.scene!=destination)SceneManager.MoveGameObjectToScene(rig,destination);
                rig.transform.SetPositionAndRotation(entrance+Vector3.up*.045f,Quaternion.identity);
                var cam=rig.GetComponentInChildren<Camera>(true);
                if(!cam)throw new InvalidOperationException("The v5 controller rig has no camera.");
                adaptive.observer=cam;cam.farClipPlane=Mathf.Max(cam.farClipPlane,650f);
                var controller=rig.GetComponentsInChildren<MonoBehaviour>(true).First(m=>m && m.GetType().Name=="QuestMissionController");
                var serialized=new SerializedObject(controller);var live=serialized.FindProperty("liveRequested");
                if(live!=null){live.boolValue=false;serialized.ApplyModifiedPropertiesWithoutUndo();}
                foreach(var target in old.Where(m=>m.GetType().Name=="InspectTarget"))
                {
                    var key=new SerializedObject(target).FindProperty("assetId")?.stringValue;
                    var match=all.Single(t=>t.name==key);
                    EditorUtility.CopySerialized(target,match.gameObject.AddComponent(target.GetType()));
                }
                UnityEngine.Object.DestroyImmediate(mission.visitor.gameObject);
                EditorSceneManager.MarkSceneDirty(destination);
                if(!EditorSceneManager.SaveScene(destination))throw new IOException("Could not save "+copy);
            }
            finally
            {
                if(previous.IsValid() && previous.isLoaded)SceneManager.SetActiveScene(previous);
                if(destination.IsValid()&&destination.isLoaded)EditorSceneManager.CloseScene(destination,true);
                if(!keepSource && source.IsValid()&&source.isLoaded)EditorSceneManager.CloseScene(source,true);
            }
        }
    }
}
