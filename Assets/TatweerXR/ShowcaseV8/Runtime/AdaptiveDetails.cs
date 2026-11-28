using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.XR;

namespace TatweerXR.Showcase8
{
    [Serializable]
    public struct MeshPair
    {
        public Mesh full, distant;
    }

    // Change decorative geometry and secondary shadows only. Keep interaction and collision geometry fixed.
    public sealed class AdaptiveDetails : MonoBehaviour
    {
        public Camera observer;
        public Transform environment;
        public MeshPair[] levels;
        public Cubemap environmentReflection;
        public float targetRefreshRate=72;
        struct Entry
        {
            public MeshFilter filter;
            public MeshRenderer renderer;
            public Mesh full, distant;
            public ShadowCastingMode shadows;
            public float radius;
            public bool reduced;
        }
        Entry[] entries;
        readonly List<XRDisplaySubsystem> displays=new List<XRDisplaySubsystem>();
        XRDisplaySubsystem display;
        int tier;
        float next, pressure, reserve, elapsed, peak;
        int samples;
        Texture savedReflection;
        DefaultReflectionMode savedMode;

        public float FrameMs {get;private set;}
        public float GpuMs {get;private set;}
        public float RefreshHz {get;private set;}=72;
        public bool RefreshReported {get;private set;}
        public string QualityName=>tier==0?"Full":tier==1?"Balanced":"Reduced distant detail";
        void Start()
        {
            savedMode=RenderSettings.defaultReflectionMode;savedReflection=RenderSettings.customReflectionTexture;
            if(environmentReflection)
            {
                RenderSettings.defaultReflectionMode=DefaultReflectionMode.Custom;
                RenderSettings.customReflectionTexture=environmentReflection;
            }
            var map=new Dictionary<Mesh,Mesh>();
            foreach(var p in levels)if(p.full && p.distant)map[p.full]=p.distant;
            var list=new List<Entry>();
            foreach(var filter in environment.GetComponentsInChildren<MeshFilter>(true))
            {
                if(!filter.sharedMesh || !map.TryGetValue(filter.sharedMesh,out var low))continue;
                if(filter.GetComponent<TatweerXR.Remaster.NavProxy>())continue;   // remaster proxy: stays invisible
                var r=filter.GetComponent<MeshRenderer>();
                if(!r)continue;
                list.Add(new Entry{filter=filter,renderer=r,full=filter.sharedMesh,distant=low,
                    shadows=r.shadowCastingMode,radius=r.bounds.extents.magnitude});
            }
            entries=list.ToArray();tier=Application.platform==RuntimePlatform.Android ? 1 : 0;
            Refresh();
        }

        void Update()
        {
            elapsed+=Time.unscaledDeltaTime;samples++;
            if(display!=null && display.running && display.TryGetAppGPUTimeLastFrame(out float gpu))
                peak=Mathf.Max(peak,gpu);
            if(Time.unscaledTime<next)return;
            next=Time.unscaledTime+.5f;
            if(display==null || !display.running)
            {
                SubsystemManager.GetSubsystems(displays);display=displays.Find(d=>d.running);
            }
            float hz=targetRefreshRate;
            float actual=0;RefreshReported=display!=null && display.TryGetDisplayRefreshRate(out actual) && actual>0;
            if(RefreshReported)hz=actual;
            float budget=1f/Mathf.Clamp(hz,45,144);
            float frame=samples>0?elapsed/samples:budget;
            FrameMs=frame*1000;GpuMs=peak*1000;RefreshHz=hz;
            bool over=frame>budget*1.13f || peak>budget*.98f;
            bool under=frame<budget*1.045f && (peak==0 || peak<budget*.77f);
            pressure=over?pressure+elapsed:0;
            reserve=under?reserve+elapsed:0;
            if(pressure>2.5f && tier<2){tier++;pressure=reserve=0;}
            else if(reserve>9f && tier>0){tier--;pressure=reserve=0;}
            Refresh();samples=0;elapsed=peak=0;
        }

        void Refresh()
        {
            if(entries==null||!observer)return;
            float baseRange=tier==0?88:tier==1?55:34;
            Vector3 eye=observer.transform.position;
            for(int i=0;i<entries.Length;i++)
            {
                var e=entries[i];
                if(!e.renderer)continue;
                // Bounds-based distance retains close detail on long galleries and tall towers.
                float distance=Mathf.Sqrt(e.renderer.bounds.SqrDistance(eye));
                float limit=baseRange+Mathf.Min(e.radius,28f)*.62f;
                bool low=distance>(e.reduced?limit*.86f:limit);
                if(low!=e.reduced)
                {
                    e.filter.sharedMesh=low?e.distant:e.full;e.reduced=low;entries[i]=e;
                }
                var cast=low && tier==2 && distance>90?ShadowCastingMode.Off:e.shadows;
                if(e.renderer.shadowCastingMode!=cast)e.renderer.shadowCastingMode=cast;
            }
        }

        void OnDestroy()
        {
            if(environmentReflection && RenderSettings.customReflectionTexture==environmentReflection)
            { RenderSettings.customReflectionTexture=savedReflection;RenderSettings.defaultReflectionMode=savedMode; }
        }
    }
}
