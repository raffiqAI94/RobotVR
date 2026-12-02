using System;
using System.Collections.Generic;
using UnityEngine;

namespace TatweerXR.Gitex
{
    // Body-fixed range sampling for the fictional SIM. All sampled volumes are solid colliders on the visible moving actor.
    [DefaultExecutionOrder(-200)]
    public sealed class GitexProximity : MonoBehaviour
    {
        public const float StopMargin=.50f;
        const float ScanPeriod=.05f, StaleAfter=.25f, Range=3.4f;
        float left,right,front,rear;
        readonly Vector3[] corners=new Vector3[8];
        readonly Vector2[] slice=new Vector2[24];
        static readonly float[] Bearings={0,180,-90,90};
        static readonly string[] Names={"front","rear","left","right"};
        readonly float[] returns={-1,-1,-1,-1};
        readonly List<BoxCollider> moving=new List<BoxCollider>();
        Transform cart;
        BoxCollider cartBox;
        Vector3 crossing, sideways;
        float fixtureStart,lastScan,lastGood;
        bool sourceOnline=true,latched,configured;
        string sector="";
        Action onStop;
        Material cartMetal,tyre;

        public bool DataValid => configured && isActiveAndEnabled && sourceOnline && Time.unscaledTime-lastGood<=StaleAfter;
        public bool Holding => !DataValid || latched;
        public string Sector => !DataValid?"data":sector;
        public float Front => returns[0];
        public float Rear => returns[1];
        public float Left => returns[2];
        public float Right => returns[3];

        public void Configure(Action halt,Renderer rover)
        {
            onStop=halt;
            if(!rover)throw new InvalidOperationException("Missing rover mesh for SIM footprint");
            Bounds local=rover.localBounds;
            left=rear=float.PositiveInfinity;right=front=float.NegativeInfinity;
            for(int i=0;i<8;i++){
                var v=local.center+Vector3.Scale(local.extents,new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1));
                var body=transform.InverseTransformPoint(rover.transform.TransformPoint(v));
                left=Mathf.Min(left,body.x);right=Mathf.Max(right,body.x);
                rear=Mathf.Min(rear,body.z);front=Mathf.Max(front,body.z);
            }
            Debug.Log($"SIM sensor envelope from rendered rover bounds (m): left={left:F3} right={right:F3} rear={rear:F3} front={front:F3} stop margin={StopMargin:F2}");
            var actor=UnityEngine.Object.FindFirstObjectByType<CoastalMotion>();
            if(actor && actor.sector==9){
                if(!actor.tractor || actor.dollies==null || actor.dollies.Length==0)
                    throw new InvalidOperationException("Airport moving equipment has no train.");
                Register(actor.tractor,new Vector3(0,.925f,0),new Vector3(1.33f,1.75f,2.70f));
                foreach(var dolly in actor.dollies){
                    Register(dolly,new Vector3(0,.54f,0),new Vector3(1.26f,1.06f,2.17f));
                    foreach(float side in new[]{-1f,1f}){
                        var a=new Vector3(side*.32f,.39f,.90f);var b=new Vector3(0,.36f,2.45f);
                        var bar=new GameObject("SIM dolly drawbar collision").transform;bar.SetParent(dolly,false);
                        bar.localPosition=(a+b)*.5f;bar.localRotation=Quaternion.LookRotation(b-a);
                        Register(bar,Vector3.zero,new Vector3(.065f,.07f,(b-a).magnitude));
                    }
                }
            }
            configured=true; Scan();
        }
        BoxCollider Register(Transform body,Vector3 center,Vector3 size)
        {
            var box=body.gameObject.AddComponent<BoxCollider>();box.center=center;box.size=size;
            moving.Add(box);return box;
        }
        public bool Command(string action)
        {
            int side=Array.IndexOf(Names,action);
            if(side>=0){MakeFixture(side);Scan();return true;}
            switch(action){
                case "off": RemoveFixture();Scan();return true;
                case "lost": sourceOnline=false;Latch("data");return true;
                case "restore": sourceOnline=true;Scan();return true;
                case "release":
                    Scan();
                    if(!DataValid || Occupied()>=0)return false;
                    latched=false;sector="";return true;
                default:return false;
            }
        }
        void Update()
        {
            if(!configured)return;
            if(cart){
                float t=Mathf.Max(0,GitexClock.TimeSeconds-fixtureStart);
                // Enter across the protected sector, dwell, then leave on the opposite side.
                float p=Mathf.Lerp(-3.2f,0,Mathf.Clamp01(t/2.4f))+Mathf.Lerp(0,3.2f,Mathf.Clamp01((t-5)/2.4f));
                cart.position=crossing+sideways*p;
            }
            float now=Time.unscaledTime;
            if(now-lastGood>StaleAfter)Latch("data");
            if(now-lastScan>=ScanPeriod)Scan();
        }
        void Latch(string reason)
        {
            if(!latched){latched=true;onStop?.Invoke();}
            sector=reason;
        }
        int Occupied()
        {
            int nearest=-1;
            for(int i=0;i<4;i++)
                if(returns[i]>=0 && returns[i]<=StopMargin && (nearest<0 || returns[i]<returns[nearest]))nearest=i;
            return nearest;
        }
        void Scan()
        {
            lastScan=Time.unscaledTime;
            for(int i=0;i<4;i++)returns[i]=-1;
            if(!sourceOnline){Latch("data");return;}
            for(int j=0;j<moving.Count;j++)
                if(!moving[j] || !moving[j].enabled || !moving[j].gameObject.activeInHierarchy){sourceOnline=false;Latch("data");return;}
            foreach(var box in moving){
                var xf=box.transform;
                for(int i=0;i<8;i++){
                    Vector3 sg=new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1);
                    corners[i]=transform.InverseTransformPoint(xf.TransformPoint(box.center+Vector3.Scale(box.size*.5f,sg)));
                }
                foreach(float height in ScanHeights){
                    int n=CrossSection(height);
                    if(n<3)continue;
                    for(int j=0;j<n;j++){
                        var v=slice[j];
                        if(v.x<left || v.x>right || v.y<rear || v.y>front)continue;
                        float gap=front-v.y;int face=0;
                        if(v.y-rear<gap){gap=v.y-rear;face=1;}
                        if(v.x-left<gap){gap=v.x-left;face=2;}
                        if(right-v.x<gap)face=3;
                        returns[face]=0;
                    }
                    MeasureFace(n,0,new Vector2(left,front),new Vector2(right,front),Vector2.up);
                    MeasureFace(n,1,new Vector2(right,rear),new Vector2(left,rear),Vector2.down);
                    MeasureFace(n,2,new Vector2(left,rear),new Vector2(left,front),Vector2.left);
                    MeasureFace(n,3,new Vector2(right,front),new Vector2(right,rear),Vector2.right);
                }
            }
            lastGood=Time.unscaledTime;
            int occupied=Occupied(); if(occupied>=0)Latch(Names[occupied]);
        }
        static readonly float[] ScanHeights={.36f,.60f};
        int CrossSection(float height)
        {
            int n=0;
            Vector2 centre=Vector2.zero;
            // Slice the same solid proxy used for collision, including the pitch of each drawbar.
            for(int i=0;i<8;i++)for(int bit=1;bit<=4;bit*=2){
                if((i&bit)!=0)continue;
                Vector3 a=corners[i],b=corners[i|bit];
                if((a.y>height)==(b.y>height) || Mathf.Abs(a.y-b.y)<.000001f)continue;
                Vector3 p=Vector3.Lerp(a,b,(height-a.y)/(b.y-a.y));
                slice[n]=new Vector2(p.x,p.z);centre+=slice[n++];
            }
            if(n<3)return n;
            centre/=n;
            for(int i=1;i<n;i++){
                Vector2 p=slice[i];float angle=Mathf.Atan2(p.y-centre.y,p.x-centre.x);int j=i-1;
                while(j>=0 && Mathf.Atan2(slice[j].y-centre.y,slice[j].x-centre.x)>angle){slice[j+1]=slice[j];j--;}
                slice[j+1]=p;
            }
            return n;
        }
        static float PointSegment(Vector2 p,Vector2 a,Vector2 b)
        {
            Vector2 line=b-a;
            float t=Mathf.Clamp01(Vector2.Dot(p-a,line)/Mathf.Max(.0000001f,line.sqrMagnitude));
            return (p-a-t*line).magnitude;
        }
        // Shortest range from a body edge segment to the outward part of a collider edge.
        public static float EdgeDistance(Vector2 a,Vector2 b,Vector2 normal,Vector2 p,Vector2 q)
        {
            float sp=Vector2.Dot(p-a,normal),sq=Vector2.Dot(q-a,normal);
            if(sp<0 && sq<0)return -1;
            if(sp<0)p=Vector2.Lerp(p,q,sp/(sp-sq));
            else if(sq<0)q=Vector2.Lerp(p,q,sp/(sp-sq));
            return Mathf.Min(Mathf.Min(PointSegment(p,a,b),PointSegment(q,a,b)),
                Mathf.Min(PointSegment(a,p,q),PointSegment(b,p,q)));
        }
        void MeasureFace(int n,int id,Vector2 a,Vector2 b,Vector2 normal)
        {
            float best=returns[id]>=0?returns[id]:Range+.01f;
            for(int j=0;j<n;j++){
                float distance=EdgeDistance(a,b,normal,slice[j],slice[(j+1)%n]);
                if(distance>=0)best=Mathf.Min(best,distance);
            }
            // A body-edge midpoint entirely inside the cart is already in contact.
            Vector2 mid=(a+b)*.5f;bool inside=true;
            for(int k=0;k<n;k++){
                Vector2 side=slice[(k+1)%n]-slice[k], to=mid-slice[k];
                if(side.x*to.y-side.y*to.x < -.00001f){inside=false;break;}
            }
            if(inside)best=0;
            if(best<=Range)returns[id]=best;
        }
        void MakeFixture(int side)
        {
            RemoveFixture();
            Quaternion facing=transform.rotation*Quaternion.Euler(0,Bearings[side],0);
            Vector3 direction=facing*Vector3.forward; sideways=facing*Vector3.right;
            float edge=side==0?front:side==1?-rear:side==2?-left:right;
            crossing=transform.position+direction*(edge+.32f+.28f);
            fixtureStart=GitexClock.TimeSeconds;
            cart=new GameObject("SIM ONLY • moving maintenance cart").transform;
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(cart.gameObject,gameObject.scene);
            cart.position=crossing-3.2f*sideways;cart.rotation=Quaternion.LookRotation(sideways);
            if(!cartMetal){cartMetal=NewMaterial(new Color(.79f,.47f,.10f));tyre=NewMaterial(new Color(.075f,.077f,.073f));}
            Shape(PrimitiveType.Cube,new Vector3(0,.40f,0),new Vector3(.60f,.20f,1.08f),Quaternion.identity,cartMetal);
            Shape(PrimitiveType.Cube,new Vector3(0,.65f,-.04f),new Vector3(.52f,.30f,.60f),Quaternion.identity,cartMetal);
            for(int s=-1;s<=1;s+=2)for(int e=-1;e<=1;e+=2)
                Shape(PrimitiveType.Cylinder,new Vector3(s*.272f,.19f,e*.36f),new Vector3(.35f,.045f,.35f),Quaternion.Euler(0,0,90),tyre);
            cartBox=Register(cart,new Vector3(0,.409f,0),new Vector3(.64f,.798f,1.08f));
        }
        static Material NewMaterial(Color tint)
        {
            var shader=Shader.Find("Universal Render Pipeline/Lit");if(!shader)shader=Shader.Find("Standard");
            var m=new Material(shader);m.color=tint;return m;
        }
        void Shape(PrimitiveType type,Vector3 p,Vector3 size,Quaternion rot,Material material)
        {
            var go=GameObject.CreatePrimitive(type);var c=go.GetComponent<Collider>();c.enabled=false;Destroy(c);
            go.transform.SetParent(cart,false);go.transform.localPosition=p;go.transform.localRotation=rot;go.transform.localScale=size;
            go.GetComponent<MeshRenderer>().sharedMaterial=material;
        }
        void RemoveFixture()
        {
            if(cartBox)moving.Remove(cartBox);
            if(cart){cart.gameObject.SetActive(false);Destroy(cart.gameObject);}
            cart=null;cartBox=null;
        }
        void OnDestroy()
        {
            RemoveFixture();if(cartMetal)Destroy(cartMetal);if(tyre)Destroy(tyre);
        }
    }
}
