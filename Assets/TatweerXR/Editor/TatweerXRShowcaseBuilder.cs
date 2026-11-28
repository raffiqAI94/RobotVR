#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using Tatweer.XR;

/// <summary>
/// Non-destructive rescue: creates showcase copies of all 3 existing scenes.
/// Does not overwrite source environments, backend configuration or robot safety flags.
/// Converts intrusive world labels into quiet HUD information and tunes lighting.
/// High-fidelity 3D models must be imported separately; this is not a photorealism generator.
/// </summary>
public static class TatweerXRShowcaseBuilder
{
    const string Root="Assets/TatweerXR";
    const string Out="Assets/TatweerXR/Showcase";

    [MenuItem("Tatweer XR/Showcase v4/Build Clean Showcase Scenes (Non-Destructive)")]
    public static void BuildCleanScenes()
    {
        if (!EditorUtility.DisplayDialog("TATWEER XR / EXHIBITION QUALITY PASS",
            "Create separate showcase copies of ADNOC, CivilDefence and Police?\n\n" +
            "This removes oversized world labels, quiets inspection markers, updates cinematic lighting and preserves selection/reporting. " +
            "The original scenes and real robot safety settings are not changed. " +
            "Professional 3D equipment models will still be needed for photorealism.", "Build showcase copies", "Cancel")) return;
        if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
        EnsureFolder("Assets/TatweerXR", "Showcase");
        EnsureFolder(Out, "Scenes");
        string[] sectors = {"ADNOC","CivilDefence","Police"};
        foreach (string sector in sectors)
        {
            string input=Root+"/Scenes/"+sector+".unity";
            if (AssetDatabase.LoadAssetAtPath<SceneAsset>(input)==null)
            { Debug.LogError("Missing original scene: "+input); return; }
        }
        foreach (string sector in sectors)
        {
            Scene scene=EditorSceneManager.OpenScene(Root+"/Scenes/"+sector+".unity",OpenSceneMode.Single);
            int hidden=0;
            foreach (TextMesh tx in UnityEngine.Object.FindObjectsByType<TextMesh>(FindObjectsSortMode.None))
            {
                // Covers both giant billboard target labels and legacy facility text.
                MeshRenderer rend=tx.GetComponent<MeshRenderer>();
                if (rend != null) { rend.enabled=false; hidden++; }
            }
            foreach (BillboardText b in UnityEngine.Object.FindObjectsByType<BillboardText>(FindObjectsSortMode.None)) b.enabled=false;
            foreach (InspectTarget target in UnityEngine.Object.FindObjectsByType<InspectTarget>(FindObjectsSortMode.None))
            {
                // Hide conspicuous generic training beacons while keeping their colliders
                // and target metadata for E/select + I/report interactions.
                foreach (Renderer r in target.GetComponentsInChildren<Renderer>(true)) r.enabled=false;
            }
            // Safe, restrained desert daylight; remove over-saturated fog and color casts.
            RenderSettings.ambientMode=AmbientMode.Trilight;
            RenderSettings.ambientSkyColor=new Color(.62f,.70f,.79f);
            RenderSettings.ambientEquatorColor=new Color(.59f,.62f,.63f);
            RenderSettings.ambientGroundColor=new Color(.31f,.31f,.30f);
            RenderSettings.fog=true;
            RenderSettings.fogMode=FogMode.Linear;
            RenderSettings.fogColor=new Color(.67f,.72f,.76f);
            RenderSettings.fogStartDistance=100f;
            RenderSettings.fogEndDistance=290f;
            foreach (Light light in UnityEngine.Object.FindObjectsByType<Light>(FindObjectsSortMode.None))
            {
                if(light.type==LightType.Directional)
                {
                    light.color=new Color(1.0f,.955f,.87f);
                    light.intensity=1.35f;
                    light.shadows=LightShadows.Soft;
                    light.shadowStrength=.74f;
                    light.transform.rotation=Quaternion.Euler(46,-25,0);
                }
            }
            QualitySettings.shadowDistance=110f;
            QualitySettings.anisotropicFiltering=AnisotropicFiltering.ForceEnable;
            var rig=UnityEngine.Object.FindFirstObjectByType<QuestMissionController>();
            if (rig != null)
            {
                // Keep original character navigation, selection and backend reporting intact.
                rig.transform.position = new Vector3(0f,0.01f,-8.0f);
                if (rig.viewCamera != null)
                {
                    rig.viewCamera.fieldOfView=66f;
                    rig.viewCamera.nearClipPlane=.06f;
                    rig.viewCamera.farClipPlane=330f;
                    rig.viewCamera.allowHDR=true;
                    var urp=rig.viewCamera.GetComponent<UniversalAdditionalCameraData>();
                    if(urp==null) urp=rig.viewCamera.gameObject.AddComponent<UniversalAdditionalCameraData>();
                    urp.renderPostProcessing=true;
                }
                rig.targetRange=85f;
            }
            CreateCinematicVolume(sector);
            string output=Out+"/Scenes/"+sector+"_Showcase.unity";
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, output))
            { Debug.LogError("Could not save: "+output); return; }
            Debug.Log("TATWEER XR Showcase: "+sector+" saved; "+hidden+" noisy scene labels hidden.");
        }
        EditorBuildSettings.scenes=new[]{
            new EditorBuildSettingsScene(Out+"/Scenes/ADNOC_Showcase.unity",true),
            new EditorBuildSettingsScene(Out+"/Scenes/CivilDefence_Showcase.unity",true),
            new EditorBuildSettingsScene(Out+"/Scenes/Police_Showcase.unity",true)
        };
        AssetDatabase.SaveAssets();
        EditorSceneManager.OpenScene(Out+"/Scenes/ADNOC_Showcase.unity");
        EditorUtility.DisplayDialog("TATWEER XR / SHOWCASE COPIES READY",
            "Showcase scenes generated with clean views and exhibition HUD. Original scenes remain under Assets/TatweerXR/Scenes.\n\n"+
            "IMPORTANT: Imported photorealistic industrial/vehicle assets are still required for a true GITEX-quality environment. " +
            "This polish pass is not a substitute for professional artwork.","OK");
    }

    [MenuItem("Tatweer XR/Showcase v4/Attach Tatweer Inspection Rig to Imported Scene")]
    static void AttachInspectionRig()
    {
        // Workflow: first import a licensed high-quality environment, OPEN ITS SCENE,
        // save a copy under Assets/TatweerXR/Showcase/Scenes, then run this menu.
        var scene=SceneManager.GetActiveScene();
        if (!scene.IsValid() || string.IsNullOrEmpty(scene.path))
        {
            EditorUtility.DisplayDialog("Save the imported scene first","Save a copy of the imported asset scene before attaching the inspection rig.","OK");
            return;
        }
        if (UnityEngine.Object.FindFirstObjectByType<QuestMissionController>() != null)
        {
            EditorUtility.DisplayDialog("Already connected","This scene already contains a Tatweer inspection controller. No duplicate created.","OK");
            return;
        }
        if(!EditorUtility.DisplayDialog("Connect imported scene to Tatweer XR",
            "Add the desktop/Quest inspection rig and shared mission API client to the OPEN, SAVED scene? " +
            "Existing scene cameras/audio listeners will be disabled, not deleted. " +
            "Save a copy of purchased asset scenes first. Physical robot output remains disabled.","Attach mission rig","Cancel")) return;
        foreach(Camera prior in UnityEngine.Object.FindObjectsByType<Camera>(FindObjectsSortMode.None))
        {
            prior.enabled=false;
            if(prior.CompareTag("MainCamera")) prior.tag="Untagged";
        }
        foreach(AudioListener prior in UnityEngine.Object.FindObjectsByType<AudioListener>(FindObjectsSortMode.None)) prior.enabled=false;
        var root=new GameObject("TATWEER XR / Imported Scene Inspection Rig");
        root.transform.position=new Vector3(0,0,-7);
        var cc=root.AddComponent<CharacterController>();
        cc.height=1.8f;cc.radius=.33f;cc.center=new Vector3(0,.92f,0);cc.stepOffset=.18f;
        var eye=new GameObject("Main Camera");
        eye.transform.SetParent(root.transform,false);
        eye.transform.localPosition=new Vector3(0,1.65f,0);
        eye.tag="MainCamera";
        var cam=eye.AddComponent<Camera>();
        eye.AddComponent<AudioListener>();
        cam.fieldOfView=66f;cam.nearClipPlane=.06f;cam.farClipPlane=400f;cam.allowHDR=true;
        var urp=eye.AddComponent<UniversalAdditionalCameraData>();
        urp.renderPostProcessing=true;
        root.AddComponent<MissionApiClient>();
        var controller=root.AddComponent<QuestMissionController>();
        controller.viewCamera=cam;controller.simSpeed=2.5f;
        controller.verticalSpeed=2.6f;controller.targetRange=90f;
        CreateCinematicVolume(scene.name);
        EditorSceneManager.MarkSceneDirty(scene);
        Debug.Log("TATWEER XR imported inspection rig added to '"+scene.name+"'. Save scene, then mark individual meshes for inspection.");
        EditorUtility.DisplayDialog("Imported scene connected",
            "Inspection rig added. Now move the rig to a safe start location, choose three realistic asset meshes, use 'Mark Selected Equipment for Inspection', and save the scene. " +
            "Configure Build Settings scene ordering for scenario switching. Confirm API reachability before the show.","OK");
    }

    [MenuItem("Tatweer XR/Showcase v4/Mark Selected Equipment for Inspection")]
    static void MarkTarget()
    {
        GameObject obj=Selection.activeGameObject;
        if(obj==null) { EditorUtility.DisplayDialog("Select equipment","Select one GameObject in the Hierarchy first.","OK"); return; }
        var target=obj.GetComponent<InspectTarget>();
        if(target==null) target=Undo.AddComponent<InspectTarget>(obj);
        string id=System.Text.RegularExpressions.Regex.Replace(obj.name.ToUpperInvariant(),"[^A-Z0-9]","-");
        target.assetId=id.Length>28?id.Substring(0,28):id;
        string scene=SceneManager.GetActiveScene().name.ToLowerInvariant();
        target.scenarioId=scene.Contains("civil")?"civil_defense":scene.Contains("police")?"police":"adnoc";
        target.findingTitle="Operator visual review: "+obj.name;
        target.severity="info";
        target.description="Simulated training inspection; no physical sensor readings asserted.";
        EditorUtility.SetDirty(target);
        Debug.Log("Inspectable object ready: "+target.assetId+" (simulated)");
    }

    static void EnsureFolder(string parent,string name)
    {
        string dest=parent+"/"+name;
        if(!AssetDatabase.IsValidFolder(dest)) AssetDatabase.CreateFolder(parent,name);
    }

    static void CreateCinematicVolume(string sector)
    {
        string profiles=Out+"/Profiles";
        if(!AssetDatabase.IsValidFolder(profiles)) AssetDatabase.CreateFolder(Out,"Profiles");
        string path=profiles+"/Tatweer_"+sector+"_Profile.asset";
        var profile=AssetDatabase.LoadAssetAtPath<VolumeProfile>(path);
        if(profile==null)
        {
            profile=ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile,path);
        }
        Tonemapping tm;
        if(!profile.TryGet(out tm)) tm=profile.Add<Tonemapping>(true);
        tm.mode.Override(TonemappingMode.ACES);
        ColorAdjustments ca;
        if(!profile.TryGet(out ca)) ca=profile.Add<ColorAdjustments>(true);
        ca.contrast.Override(7f);
        ca.saturation.Override(-7f);
        ca.postExposure.Override(-0.15f);
        Bloom bloom;
        if(!profile.TryGet(out bloom)) bloom=profile.Add<Bloom>(true);
        bloom.intensity.Override(0.11f);
        bloom.threshold.Override(1.25f);
        Vignette vignette;
        if(!profile.TryGet(out vignette)) vignette=profile.Add<Vignette>(true);
        vignette.intensity.Override(.12f);
        vignette.smoothness.Override(.55f);
        foreach (var component in profile.components)
        {
            if(!AssetDatabase.Contains(component)) AssetDatabase.AddObjectToAsset(component, profile);
            EditorUtility.SetDirty(component);
        }
        EditorUtility.SetDirty(profile);
        var node=new GameObject("TATWEER / cinematic color grade (URP)");
        var volume=node.AddComponent<Volume>();
        volume.isGlobal=true;
        volume.priority=200;
        volume.sharedProfile=profile;
    }
}
#endif
