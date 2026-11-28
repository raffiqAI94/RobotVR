using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TatweerXR.Showcase8
{
    // A separate monoscopic camera also supplies the magnifier. Never change the XR projection.
    public sealed class InspectionCamera : IDisposable
    {
        readonly Camera camera;
        readonly FieldOperator rig;
        Camera visitor => rig.view;
        readonly UniversalAdditionalCameraData data;
        RenderTexture lens, preview, evidence;
        Texture2D previewRead, evidenceRead, asyncRead;
        bool pending, disposed, fallback;
        AsyncGPUReadbackRequest request;
        public InspectionCamera(FieldOperator operatorRig)
        {
            rig=operatorRig;
            var go=new GameObject("Inspection camera"); camera=go.AddComponent<Camera>();
            camera.enabled=false;data=go.AddComponent<UniversalAdditionalCameraData>();
            data.allowXRRendering=false;data.renderPostProcessing=false;
            data.requiresColorOption=CameraOverrideOption.Off;data.requiresDepthOption=CameraOverrideOption.Off;
        }
        static RenderTexture Target(ref RenderTexture rt,int w,int h)
        {
            if(rt==null){rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.Default);rt.antiAliasing=1;rt.Create();}
            return rt;
        }
        void Render(RenderTexture rt, Vector3 position, Quaternion rotation, float fov, bool overlays)
        {
            camera.transform.SetPositionAndRotation(position,rotation);
            camera.nearClipPlane=.045f;camera.farClipPlane=visitor.farClipPlane;
            camera.clearFlags=visitor.clearFlags;camera.backgroundColor=visitor.backgroundColor;
            camera.fieldOfView=Mathf.Clamp(fov,5,100);camera.aspect=(float)rt.width/rt.height;
            camera.cullingMask=overlays?visitor.cullingMask:(visitor.cullingMask & ~(1<<2));
            camera.stereoTargetEye=StereoTargetEyeMask.None;camera.targetTexture=rt;
            try
            {
                if(GraphicsSettings.currentRenderPipeline==null)camera.Render();
                else
                {
                    var request=new RenderPipeline.StandardRequest{destination=rt};
                    if(!RenderPipeline.SupportsRenderRequest(camera,request))throw new InvalidOperationException("The active render pipeline does not support an inspection camera request.");
                    RenderPipeline.SubmitRenderRequest(camera,request);
                }
            }
            finally{camera.targetTexture=null;}
        }
        public Texture Lens(Vector3 target,float factor)
        {
            var rt=Target(ref lens,512,288);
            var dir=target-visitor.transform.position;if(dir.sqrMagnitude<.0001f)dir=visitor.transform.forward;
            Render(rt,visitor.transform.position,Quaternion.LookRotation(dir),60f/Mathf.Clamp(factor,1.5f,6),false);
            return rt;
        }
        public byte[] Photo(bool full)
        {
            var rt=full?Target(ref evidence,1280,720):Target(ref preview,640,360);
            Render(rt,visitor.transform.position,visitor.transform.rotation,visitor.stereoEnabled?68f:visitor.fieldOfView,false);
            var read=full?evidenceRead:previewRead;
            if(!read)
            {
                read=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
                if(full)evidenceRead=read;else previewRead=read;
            }
            var previous=RenderTexture.active;
            try{RenderTexture.active=rt;read.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0,false);read.Apply(false,false);
                return read.EncodeToJPG(full?88:69);}
            finally{RenderTexture.active=previous;}
        }
#if UNITY_EDITOR
        // The rehearsal needs the visitor's world-space tablet. Production evidence
        // intentionally uses a different culling mask and never includes the tablet.
        public void ReadCardView(Texture2D capture)
        {
            var target = RenderTexture.GetTemporary(capture.width, capture.height, 24, RenderTextureFormat.ARGB32);
            var previous = RenderTexture.active;
            try
            {
                Render(target, visitor.transform.position, visitor.transform.rotation, visitor.fieldOfView, true);
                RenderTexture.active = target;
                capture.ReadPixels(new Rect(0, 0, capture.width, capture.height), 0, 0, false);
                capture.Apply(false, false);
            }
            finally
            {
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
            }
        }
#endif
        public void Preview(Action<byte[]> publish,Action<string> failure)
        {
            if(pending||disposed)return;
            if(!SystemInfo.supportsAsyncGPUReadback||fallback){publish(Photo(false));return;}
            var rt=Target(ref preview,640,360);
            Render(rt,visitor.transform.position,visitor.transform.rotation,visitor.stereoEnabled?68f:visitor.fieldOfView,false);
            pending=true;
            try
            {
                request=AsyncGPUReadback.Request(rt,0,TextureFormat.RGBA32,result=>{
                    pending=false;if(disposed)return;
                    if(result.hasError){fallback=true;failure("Asynchronous readback unavailable; using the camera fallback.");return;}
                    try{
                        var bytes=result.GetData<byte>().ToArray();
                        if(SystemInfo.graphicsUVStartsAtTop)
                        {
                            int stride=rt.width*4;var row=new byte[stride];
                            for(int y=0;y<rt.height/2;y++){
                                int top=y*stride,bottom=(rt.height-1-y)*stride;
                                Buffer.BlockCopy(bytes,top,row,0,stride);Buffer.BlockCopy(bytes,bottom,bytes,top,stride);Buffer.BlockCopy(row,0,bytes,bottom,stride);}
                        }
                        if(!asyncRead)asyncRead=new Texture2D(rt.width,rt.height,TextureFormat.RGBA32,false);
                        asyncRead.LoadRawTextureData(bytes);asyncRead.Apply(false,false);publish(asyncRead.EncodeToJPG(69));
                    }catch(Exception ex){failure(ex.Message);}
                });
            }
            catch{pending=false;fallback=true;throw;}
        }
        public void Dispose()
        {
            disposed=true;if(pending)request.WaitForCompletion();
            if(asyncRead)UnityEngine.Object.Destroy(asyncRead);
            foreach(var rt in new[]{lens,preview,evidence})if(rt){rt.Release();UnityEngine.Object.Destroy(rt);}
            if(previewRead)UnityEngine.Object.Destroy(previewRead);
            if(evidenceRead)UnityEngine.Object.Destroy(evidenceRead);
            if(camera)UnityEngine.Object.Destroy(camera.gameObject);
        }
    }
}
