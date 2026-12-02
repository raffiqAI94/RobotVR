using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using TatweerXR.LiveOps;
using TatweerXR.Showcase8;

namespace TatweerXR.Gitex.Editor
{
    public static class GitexBuild
    {
        const string Art = "Assets/TatweerXR/Remaster/Art/Materials/";
        const string Catalogs = "Assets/TatweerXR/Gitex/Catalogs/";
        const string Rover = "Assets/TatweerXR/Gitex/InspectionRover.prefab";
        const string Legacy = "Assets/TatweerXR/ShowcaseV8/Scenes/ADNOC_InspectionV8.unity";

        static void SaveText(string path, object data)
        {
            string json = JsonUtility.ToJson(data, true) + "\n";
            if (File.Exists(path) && File.ReadAllText(path) == json) return;
            File.WriteAllText(path, json);
            AssetDatabase.ImportAsset(path);
        }

        static void CopyRover()
        {
            EditorSceneManager.OpenScene(Legacy);
            var exercise = UnityEngine.Object.FindFirstObjectByType<InspectionMission>();
            var catalog = JsonUtility.FromJson<ScenarioDefinition>(exercise.exercise.text);
            Vector3 dock = catalog.instruments.First(i => i.id == "DOCK-D01").aim;
            var source = UnityEngine.Object.FindObjectsByType<MeshFilter>(FindObjectsSortMode.None)
                .Where(m => m.name == "InspectionRover").OrderBy(m => (m.transform.position - dock).sqrMagnitude).First();
            var copy = UnityEngine.Object.Instantiate(source.gameObject);
            copy.transform.SetParent(null, true);
            copy.name = "InspectionRover";
            PrefabUtility.SaveAsPrefabAsset(copy, Rover);
            UnityEngine.Object.DestroyImmediate(copy);
        }

        static void Ground(Transform env, GitexSector sector)
        {
            // The artist's visible equipment and surfacing are independent of this dry, robot-accessible apron.
            float left = -3.1f, right = 3.1f, back = -13, front = 22;
            if (sector.Number >= 4 && sector.Number <= 7) left = -5.8f;
            if (sector.Number == 3) right = 6.6f;
            if (sector.Number == 10) left = -2.65f;
            if (sector.Number == 11) right = 1.45f;
            if (sector.Number == 12) right = .98f;
            if (sector.Number == 8) front = 15.8f;
            var floor = GameObject.CreatePrimitive(PrimitiveType.Cube);
            floor.name = "Travel surface";
            floor.transform.SetParent(env, false);
            floor.transform.position = new Vector3((left+right)/2,-.048f,(back+front)/2);
            floor.transform.localScale = new Vector3(right-left,.09f,front-back);
            string surface = sector.Number == 1 || sector.Number == 3 ? "gravel" :
                sector.Number == 8 ? "pavers" : sector.Number == 7 || sector.Number == 11 || sector.Number == 12 ? "concrete" : "asphalt";
            floor.GetComponent<Renderer>().sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(Art + surface + ".mat");
            var apron = GameObject.CreatePrimitive(PrimitiveType.Plane);
            apron.name = "Distant ground";
            apron.transform.SetParent(env,false);
            apron.layer = TatweerXR.Remaster.RemasterLayers.Scenery;
            apron.transform.position = new Vector3(0,-.065f,45);
            apron.transform.localScale = new Vector3(48,1,48);
            var path = Catalogs + surface + "-ground.mat";
            var groundMat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!groundMat) {
                groundMat = new Material(floor.GetComponent<Renderer>().sharedMaterial);
                groundMat.mainTextureScale = new Vector2(120,120);
                AssetDatabase.CreateAsset(groundMat,path);
            }
            apron.GetComponent<Renderer>().sharedMaterial = groundMat;
            UnityEngine.Object.DestroyImmediate(apron.GetComponent<Collider>());
            if (sector.Number == 3) {
                floor.GetComponent<Renderer>().enabled=false;
                floor.AddComponent<TatweerXR.Remaster.NavProxy>();
                apron.SetActive(false);
            }
        }

        static Transform LightScene()
        {
            var sun = new GameObject("Exhibition daylight").AddComponent<Light>();
            sun.type = LightType.Directional; sun.shadows = LightShadows.Soft;
            sun.intensity = 1.55f; sun.color = new Color(1,.96f,.88f);
            sun.transform.rotation = Quaternion.Euler(42,-35,0);
            RenderSettings.sun = sun;
            RenderSettings.skybox = AssetDatabase.LoadAssetAtPath<Material>("Assets/TatweerXR/Remaster/Art/Sky/ADNOC_Sky.mat");
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(.56f,.65f,.80f);
            RenderSettings.ambientEquatorColor = new Color(.52f,.54f,.58f);
            RenderSettings.ambientGroundColor = new Color(.32f,.29f,.26f);
            return sun.transform;
        }

        static void Generate(GitexSector sector)
        {
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var env = new GameObject(sector.Name + " environment").transform;
            LightScene();
            Ground(env,sector);
            Vector3 focus;
            if (sector.Number == 3) focus = SolarEnvironment.Populate(env);
            else if (sector.Number == 1 || sector.Number == 2 || (sector.Number >= 4 && sector.Number <= 7))
                focus = ProcessEnvironments.Populate(sector.Number,env);
            else focus = CoastalEnvironments.Populate(sector.Number,env);

            var rover = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Rover));
            var reference = env.GetComponentsInChildren<Camera>(true).Single(c=>c.name=="Solar reference pose" || c.name=="QA:ReferenceCamera");
            float yaw = reference.transform.eulerAngles.y;
            rover.transform.rotation = Quaternion.Euler(0,yaw-90,0);
            var bounds=rover.GetComponent<Renderer>().bounds;
            var planar = Vector3.ProjectOnPlane(reference.transform.position,Vector3.up);
            rover.transform.position += planar - new Vector3(bounds.center.x,bounds.min.y,bounds.center.z);

            // Physical catalogue tag, with an independent pick surface even on assemblies batched by material.
            var tag = GameObject.CreatePrimitive(PrimitiveType.Cube);
            tag.name = sector.Asset; tag.layer = TatweerXR.Remaster.RemasterLayers.Scenery;
            tag.transform.SetParent(env,false);
            tag.transform.position = focus;
            tag.transform.localScale = new Vector3(.40f,.28f,.18f);
            tag.GetComponent<Renderer>().enabled=false;
            tag.AddComponent<TatweerXR.Remaster.NavProxy>();
            // The physical sector signage and equipment carry the visible label. This close-range
            // pick mesh maps the labelled assembly back to the existing catalogue picker.
            var site = new SiteScript { id=sector.Id,name=sector.Name,tagline="Simulator Mode · GITEX",
                mission="SIM · "+sector.Brief,robotName="TATWEER ROVER R-01",robotObject="InspectionRover",
                robotYaw=-90,dockId="",route=new[]{sector.Asset},departure=1,hide=Array.Empty<string>(),sensors=Array.Empty<SensorScript>() };
            SaveText("Assets/TatweerXR/LiveOps/Resources/LiveOps/"+sector.Scene+".json",site);
            var landing = new Vector3(Mathf.Clamp(focus.x,-1f,.4f),0,Mathf.Max(.5f,focus.z-2));
            if (sector.Number==3) landing=new Vector3(4.10f,0,16.34f);
            bool gauge = sector.Number == 1 || sector.Number == 5 || sector.Number == 11;
            var target = new Instrument {id=sector.Asset,label=sector.Label,plate="",aim=focus,landing=landing,plateFoot=tag.transform.position,
                metric=gauge ? (sector.Number==5?"Differential pressure":"Local pressure") : "",unit=gauge ? (sector.Number==5?"kPa":"bar"):"",
                minimum=0,maximum=sector.Number==5?8:100,initial=48,serviced=48,check=sector.Question,task=sector.Brief};
            var exercise=new ScenarioDefinition {sector=sector.Name,sectorId=sector.Id,title="SIM · "+sector.Name,brief=sector.Brief,nextScene=sector.Scene,
                instruments=new[]{target},nodes=new[]{new FieldStop{name="Start",landing=Vector3.zero},new FieldStop{name=sector.Asset,landing=landing}},
                steps=new[]{new Observation{key=sector.Asset,label=sector.Label,question=sector.Question,hint=sector.Brief,record="Operator observation",options=new[]{"Review evidence","Request another view"}}}};
            if (sector.Number==11) {
                var coupling = UnityEngine.Object.Instantiate(tag,env);
                coupling.name="C-02"; coupling.transform.position=new Vector3(2.14f,.38f,10.30f);
                var floor=new Instrument {id="C-02",label="Coupling C-02 and drip area",aim=coupling.transform.position,landing=new Vector3(.55f,0,9.25f),
                    plateFoot=coupling.transform.position,metric="",unit="",check="Observe the coupling underside and the floor twice.",task="Record whether the visible patch changes over time."};
                exercise.instruments=new[]{target,floor};
            }
            string file = Catalogs+sector.Id+".json"; SaveText(file,exercise);
            var authority = new GameObject("Simulator mission");
            var mission=authority.AddComponent<InspectionMission>();
            mission.exercise=AssetDatabase.LoadAssetAtPath<TextAsset>(file); mission.enabled=false;
            var visitor = new GameObject("Robot camera template").AddComponent<FieldOperator>();
            visitor.enabled=false;
            var cam=new GameObject("Optics").AddComponent<Camera>(); cam.transform.SetParent(visitor.transform,false);
            cam.enabled=false; cam.nearClipPlane=.045f; cam.farClipPlane=850; cam.fieldOfView=60; cam.clearFlags=CameraClearFlags.Skybox;
            cam.allowHDR=true;
            if(!EditorSceneManager.SaveScene(scene,GitexCatalog.ScenesPath+sector.Scene+".unity"))
                throw new IOException("Could not save "+sector.Scene);
            Debug.Log("GITEX generated "+sector.Id+" focus "+focus.ToString("F3"));
        }

        [MenuItem("Tatweer XR/GITEX/Generate and build simulator")]
        public static void Build()
        {
            Directory.CreateDirectory(GitexCatalog.ScenesPath);
            Directory.CreateDirectory(Catalogs);
            AssetDatabase.Refresh();
            string[] args=Environment.GetCommandLineArgs();
            int single=Array.IndexOf(args,"-gitexRegenerateSector");
            if (single >= 0) {
                if (single+1>=args.Length || !int.TryParse(args[single+1],out int number) || number<1 || number>12)
                    throw new ArgumentException("Expected a sector number between 1 and 12");
                Generate(GitexCatalog.Sectors[number-1]);
            } else {
                CopyRover();
                foreach (int number in new[]{3,11,1,2,4,5,6,7,8,9,10,12}) Generate(GitexCatalog.Sectors[number-1]);
            }
            AssetDatabase.SaveAssets();
            TatweerXR.Remaster.EditorTools.RemasterBuild.BuildStaging();
        }
    }
}
