using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

namespace TatweerXR.Showcase8.Editor
{
    public static class QuestConfiguration
    {
        static Type Find(string name)=>AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType(name,false)).FirstOrDefault(t=>t!=null);
        [MenuItem("Tatweer XR/Showcase v8/Check Quest configuration")]
        public static void Check()
        {
            if(!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Android,BuildTarget.Android))
                throw new BuildFailedException("Install Android Build Support for this Unity Editor, including its SDK, NDK and JDK.");
            if((PlayerSettings.Android.targetArchitectures & AndroidArchitecture.ARM64)==0)
                throw new BuildFailedException("Enable ARM64 in Android Player Settings for the Quest build.");
            var type=Find("UnityEditor.XR.Management.XRGeneralSettingsPerBuildTarget");
            var method=type?.GetMethod("XRGeneralSettingsForBuildTarget",BindingFlags.Static|BindingFlags.Public,null,new[]{typeof(BuildTargetGroup)},null);
            var settings=method?.Invoke(null,new object[]{BuildTargetGroup.Android});
            var manager=settings?.GetType().GetProperty("Manager")?.GetValue(settings);
            var loaders=manager?.GetType().GetProperty("activeLoaders")?.GetValue(manager) as IEnumerable;
            var names=loaders==null?Array.Empty<string>():loaders.Cast<object>().Where(o=>o!=null).Select(o=>o.GetType().Name).ToArray();
            bool open=names.Any(n=>n.Contains("OpenXR")),oculus=names.Any(n=>n.Contains("Oculus"));
            if(!open&&!oculus)throw new BuildFailedException("Enable the Android OpenXR or Oculus loader under Project Settings > XR Plug-in Management.");
            var startup=settings.GetType().GetProperty("InitManagerOnStart")?.GetValue(settings);
            if(startup is bool autoStart && !autoStart)
                throw new BuildFailedException("Enable Initialize XR on Startup for the three-scene Quest player.");
            if(open)
            {
                var t=Find("UnityEngine.XR.OpenXR.OpenXRSettings");
                var get=t?.GetMethod("GetSettingsForBuildTargetGroup",BindingFlags.Public|BindingFlags.Static,null,new[]{typeof(BuildTargetGroup)},null);
                var profile=get?.Invoke(null,new object[]{BuildTargetGroup.Android});
                var features=profile?.GetType().GetProperty("features")?.GetValue(profile) as IEnumerable;
                if(features!=null){
                    bool touch=features.Cast<object>().Where(f=>f!=null).Any(f=>f.GetType().Name.IndexOf("Touch",StringComparison.OrdinalIgnoreCase)>=0 &&
                        f.GetType().GetProperty("enabled")?.GetValue(f) is bool enabled && enabled);
                    if(!touch)throw new BuildFailedException("Enable a Quest-compatible Touch controller interaction profile under Android OpenXR settings.");
                }else Debug.LogWarning("Confirm the Android Touch controller interaction profile in OpenXR settings.");
            }
            Debug.Log("Quest configuration: Android ARM64 + "+string.Join(", ",names)+". Verify actual tracking and frame timing on the headset.");
        }
    }
}
