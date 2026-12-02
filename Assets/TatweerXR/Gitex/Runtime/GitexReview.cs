using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TatweerXR.LiveOps;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex
{
    // Opt-in QA on the shipping robot node. Uses the same camera grade and output surfaces as the stream.
    [DefaultExecutionOrder(120)]
    public sealed class GitexReview : MonoBehaviour
    {
        [Serializable] class Landmark { public string name; public float x,y,depth; }
        [Serializable] class Review {
            public string site, unity,device,pipeline,quality, utc, poseSource,nav,run;
            public int width=1024,height; public float verticalFov,loadSeconds,visitSeconds,robotHeading;
            public Vector3 eye,rotation,robot,inspectionPoint,lateralOffset;
            public List<Landmark> projected = new List<Landmark>();
            public long memoryMB;
            public int changedTransforms, resetDifferences, observedTransforms;
            public float motionWindowStart, motionWindowEnd, normalPtzTime, changedPtzTime;
            public float[] activeFrameMs, pausedFrameMs,activeWorkMs,pausedWorkMs,activeGpuMs,pausedGpuMs,activeCpuMs,pausedCpuMs;
        }
        static readonly int[] Heights={508,510,511,520,518,491,509,510,510,510,507,511};
        public string Folder;
        static bool RequestedSector(string id)
        {
            var args=Environment.GetCommandLineArgs();
            int pos=Array.IndexOf(args,"-gitexSectors");
            return pos<0 || (pos+1<args.Length && args[pos+1].Split(',').Contains(id));
        }
        LiveOpsNode node;
        static float[] Percentiles(List<float> data)
        {
            if(data.Count==0)return Array.Empty<float>(); data.Sort();
            return new[]{.5f,.95f,.99f}.Select(q=>data[Mathf.Clamp(Mathf.CeilToInt(data.Count*q)-1,0,data.Count-1)]).ToArray();
        }
        IEnumerator Measure(Review rev,bool pause)
        {
            node.Site.SetPaused(pause);
            var ft=new List<float>();var wk=new List<float>();var gpu=new List<float>();var cpu=new List<float>();var timing=new FrameTiming[1];
            yield return null; float start=Time.realtimeSinceStartup;
            do {
                yield return null;
                ft.Add(Time.unscaledDeltaTime*1000);wk.Add(node.LastWorkMs);
                FrameTimingManager.CaptureFrameTimings();
                if(FrameTimingManager.GetLatestTimings(1,timing)>0) {
                    if(timing[0].gpuFrameTime>0)gpu.Add((float)timing[0].gpuFrameTime);
                    if(timing[0].cpuMainThreadFrameTime>0)cpu.Add((float)timing[0].cpuMainThreadFrameTime);
                }
            } while(Time.realtimeSinceStartup-start<2);
            if(pause){rev.pausedFrameMs=Percentiles(ft);rev.pausedWorkMs=Percentiles(wk);rev.pausedGpuMs=Percentiles(gpu);rev.pausedCpuMs=Percentiles(cpu);}
            else {rev.activeFrameMs=Percentiles(ft);rev.activeWorkMs=Percentiles(wk);rev.activeGpuMs=Percentiles(gpu);rev.activeCpuMs=Percentiles(cpu);}
            node.Site.SetPaused(false);
        }
        IEnumerator Start()
        {
            node=GetComponent<LiveOpsNode>(); node.QaMode=true;
            var order=new[]{3,11,1,2,4,5,6,7,8,9,10,12};
            foreach (int n in order)
            {
                var sector=GitexCatalog.Sectors[n-1]; if(!RequestedSector(sector.Id)) continue;
                float start=Time.realtimeSinceStartup;
                node.LoadSiteForQa(sector.Id);
                while(!node.Site || !node.Site.Ready || node.Site.Script.id!=sector.Id) {
                    if (Time.realtimeSinceStartup-start>25) {Debug.LogError("GITEX QA load failed "+sector.Id); Application.Quit(3); yield break;} yield return null;
                }
                var path=Path.Combine(Folder,sector.Id);Directory.CreateDirectory(path);
                var site=node.Site;
                var rev=new Review{site=sector.Id,utc=DateTime.UtcNow.ToString("o"),unity=Application.unityVersion,device=SystemInfo.graphicsDeviceName,
                    pipeline=GraphicsSettings.currentRenderPipeline?GraphicsSettings.currentRenderPipeline.GetType().Name:"Built-in",quality=node.Quality,
                    height=Heights[n-1],loadSeconds=Time.realtimeSinceStartup-start,robot=site.Position,robotHeading=site.Heading,run=GitexClock.Run};
                File.WriteAllText(Path.Combine(path,"nav.json"),site.NavFingerprint());
                yield return null;
                var camera=FindObjectsByType<Camera>(FindObjectsInactive.Include,FindObjectsSortMode.None).FirstOrDefault(c=>c.name=="QA:ReferenceCamera"||c.name=="Solar reference pose");
                if(!camera){Debug.LogError("GITEX QA missing locked pose "+sector.Id); Application.Quit(4); yield break;}
                rev.eye=camera.transform.position;rev.rotation=camera.transform.eulerAngles;rev.verticalFov=camera.fieldOfView;rev.poseSource=camera.name;
                camera.aspect=1024f/rev.height;
                foreach(var tr in FindObjectsByType<Transform>(FindObjectsSortMode.None).Where(t=>t.name.StartsWith("QA:")&&t!=camera.transform))
                {
                    Vector3 uv=camera.WorldToViewportPoint(tr.position);
                    rev.projected.Add(new Landmark{name=tr.name.Substring(3),x=uv.x*1024,y=(1-uv.y)*rev.height,depth=uv.z});
                }
                if(!node.Cams.CaptureView(rev.eye,camera.transform.rotation,rev.verticalFov,1024,rev.height,Path.Combine(path,"locked.png"),true))throw new IOException("Locked capture "+sector.Id);
                rev.lateralOffset=Vector3.ProjectOnPlane(camera.transform.right,Vector3.up).normalized*.62f;
                node.Cams.CaptureView(rev.eye+rev.lateralOffset,camera.transform.rotation,rev.verticalFov,1024,rev.height,Path.Combine(path,"lateral.png"),true);
                Transform environment=site.gameObject.scene.GetRootGameObjects().First(o=>o.name.EndsWith(" environment")).transform;
                var tracked=environment.GetComponentsInChildren<Transform>(true);
                Matrix4x4[] LocalPose() => tracked.Select(t=>Matrix4x4.TRS(t.localPosition,t.localRotation,t.localScale)).ToArray();
                site.ResetFixture("changed");site.SetPaused(true);yield return null;yield return null;
                var zero=LocalPose();rev.observedTransforms=tracked.Length;
                site.SetPaused(false);
                float activeAt=n==3?36:n==5?7:n==11?14:n==9?5:1;
                while (GitexClock.TimeSeconds<activeAt) yield return null;
                rev.motionWindowStart=GitexClock.TimeSeconds;
                yield return Measure(rev,false);
                rev.motionWindowEnd=GitexClock.TimeSeconds;
                rev.changedTransforms=LocalPose().Where((m,i)=>m!=zero[i]).Count();
                yield return Measure(rev,true);
                site.ResetFixture("changed");site.SetPaused(true);yield return null;yield return null;
                rev.resetDifferences=LocalPose().Where((m,i)=>m!=zero[i]).Count();
                site.ResetFixture("normal"); site.PlaceForCapture(sector.Asset);
                for(int i=0;i<55;i++) yield return null;
                rev.normalPtzTime=GitexClock.TimeSeconds;
                node.Cams.SavePtzTile(Path.Combine(path,"normal-ptz.png"));
                site.ResetFixture("changed");site.PlaceForCapture(sector.Asset);
                while(GitexClock.TimeSeconds < (n==11?18:6)) yield return null;
                rev.changedPtzTime=GitexClock.TimeSeconds;
                rev.inspectionPoint=site.Position;
                node.Cams.SavePtzTile(Path.Combine(path,"changed-ptz.png"));
                if(n==11) {
                    site.PlaceForCapture("C-02");
                    for(int i=0;i<95;i++)yield return null;
                    node.Cams.SavePtzTile(Path.Combine(path,"coupling-wet-ptz.png"));
                }
                rev.memoryMB=Profiler.GetTotalAllocatedMemoryLong()/1048576;
                rev.visitSeconds=Time.realtimeSinceStartup-start;
                File.WriteAllText(Path.Combine(path,"player.json"),JsonUtility.ToJson(rev,true));
                Debug.Log("GITEX review captured "+sector.Id);
            }
            Application.Quit(0);
        }
    }
}
