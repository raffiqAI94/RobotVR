using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex.Editor
{
    // Geometry is baked per station and surface. UV distances are in metres on boxes and tubes.
    internal sealed class CoastalMesh
    {
        const string MaterialRoot = "Assets/TatweerXR/Remaster/Art/Materials/";
        const string Output = "Assets/TatweerXR/Gitex/CoastalAssets/";
        sealed class Surface {
            public readonly List<Vector3> pos = new List<Vector3>(), norm = new List<Vector3>();
            public readonly List<Vector2> uv = new List<Vector2>();
            public readonly List<int> indices = new List<int>();
        }
        readonly Dictionary<string,Surface> surfaces = new Dictionary<string,Surface>();
        readonly string key;
        public readonly Transform root;
        public static Vector3 P(float x,float y,float z) => new Vector3(x,y,z);
        public CoastalMesh(Transform owner, string key, string label, Vector3 at)
        {
            this.key=key;
            root=new GameObject(label).transform;
            root.SetParent(owner,false);
            root.localPosition=at;
        }
        void Face(string mat,Vector3 a,Vector3 b,Vector3 c,Vector3 d,Vector3 na,Vector3 nb,Vector3 nc,Vector3 nd)
        {
            if (!surfaces.TryGetValue(mat,out var s)) surfaces[mat]=s=new Surface();
            int i=s.pos.Count;
            s.pos.Add(a); s.pos.Add(b); s.pos.Add(c); s.pos.Add(d);
            s.norm.Add(na); s.norm.Add(nb); s.norm.Add(nc); s.norm.Add(nd);
            float w=Vector3.Distance(a,b),h=Vector3.Distance(b,c);
            s.uv.Add(Vector2.zero);s.uv.Add(new Vector2(w,0));s.uv.Add(new Vector2(w,h));s.uv.Add(new Vector2(0,h));
            s.indices.Add(i);s.indices.Add(i+1);s.indices.Add(i+2);s.indices.Add(i);s.indices.Add(i+2);s.indices.Add(i+3);
        }
        public void Quad(string mat,Vector3 a,Vector3 b,Vector3 c,Vector3 d)
        {
            Vector3 n=Vector3.Cross(b-a,c-a).normalized;
            Face(mat,a,b,c,d,n,n,n,n);
        }
        public void Box(string mat,Vector3 p,Vector3 size, Quaternion q=default)
        {
            if(q.Equals(default(Quaternion))) q=Quaternion.identity;
            var h=size*.5f;
            Vector3 V(int x,int y,int z) => p+q*P(x*h.x,y*h.y,z*h.z);
            Quad(mat,V(-1,-1,-1),V(-1,1,-1),V(1,1,-1),V(1,-1,-1));
            Quad(mat,V(1,-1,1),V(1,1,1),V(-1,1,1),V(-1,-1,1));
            Quad(mat,V(-1,1,-1),V(-1,1,1),V(1,1,1),V(1,1,-1));
            Quad(mat,V(-1,-1,1),V(-1,-1,-1),V(1,-1,-1),V(1,-1,1));
            Quad(mat,V(-1,-1,1),V(-1,1,1),V(-1,1,-1),V(-1,-1,-1));
            Quad(mat,V(1,-1,-1),V(1,1,-1),V(1,1,1),V(1,-1,1));
        }
        public void Beam(string mat,Vector3 a,Vector3 b,float w,float h)
        {
            var v=b-a;
            var up=Mathf.Abs(v.normalized.y)>.99f ? Vector3.forward: Vector3.up;
            Box(mat,(a+b)*.5f,P(w,h,v.magnitude),Quaternion.LookRotation(v,up));
        }
        public void Tube(string mat,Vector3 a,Vector3 b,float r,int count=16) => Cone(mat,a,b,r,r,count);
        public void Cone(string mat,Vector3 a,Vector3 b,float ra,float rb,int count=16)
        {
            Vector3 axis=(b-a).normalized;
            Vector3 x=Vector3.Cross(Mathf.Abs(axis.y)>.9f?Vector3.forward:Vector3.up,axis).normalized;
            Vector3 y=Vector3.Cross(axis,x);
            for(int i=0;i<count;i++) {
                float u=i*Mathf.PI*2/count, v=(i+1)*Mathf.PI*2/count;
                var n=x*Mathf.Cos(u)+y*Mathf.Sin(u); var m=x*Mathf.Cos(v)+y*Mathf.Sin(v);
                var sn=(n+axis*(ra-rb)/(b-a).magnitude).normalized; var sm=(m+axis*(ra-rb)/(b-a).magnitude).normalized;
                Face(mat,a+n*ra,a+m*ra,b+m*rb,b+n*rb,sn,sm,sm,sn);
                if(ra>.0001f) Face(mat,a,a+m*ra,a+n*ra,a,-axis,-axis,-axis,-axis);
                if(rb>.0001f) Face(mat,b,b+n*rb,b+m*rb,b,axis,axis,axis,axis);
            }
        }
        public static void Label(Transform parent,string value,Vector3 at,float height,Quaternion rot=default)
        {
            var g=new GameObject("Plate • "+value);
            g.transform.SetParent(parent,false); g.transform.localPosition=at;
            g.transform.localRotation=rot.Equals(default(Quaternion))?Quaternion.identity:rot;
            var t=g.AddComponent<TextMesh>(); t.text=value; t.fontSize=64; t.characterSize=height*.16f;
            t.anchor=TextAnchor.MiddleCenter;t.alignment=TextAlignment.Center;t.color=new Color(.96f,.96f,.90f);
            var rr=g.GetComponent<MeshRenderer>(); rr.shadowCastingMode=ShadowCastingMode.Off;
        }
        public void Freeze()
        {
            foreach(var pair in surfaces) {
                var s=pair.Value; string id=key+"_"+pair.Key;
                var m=new Mesh{name=id,indexFormat=s.pos.Count>65535?IndexFormat.UInt32:IndexFormat.UInt16};
                m.SetVertices(s.pos);m.SetNormals(s.norm);m.SetUVs(0,s.uv);m.SetTriangles(s.indices,0);m.RecalculateTangents();m.RecalculateBounds();
                string path=Output+id+".asset";
                var prior=AssetDatabase.LoadAssetAtPath<Mesh>(path);
                if(prior) {EditorUtility.CopySerialized(m,prior);UnityEngine.Object.DestroyImmediate(m);m=prior;EditorUtility.SetDirty(m);}
                else AssetDatabase.CreateAsset(m,path);
                var g=new GameObject(pair.Key);g.transform.SetParent(root,false);
                var layer=LayerMask.NameToLayer("Scenery");
                if(layer>=0)g.layer=layer;
                g.AddComponent<MeshFilter>().sharedMesh=m;
                var mat=AssetDatabase.LoadAssetAtPath<Material>(MaterialRoot+pair.Key+".mat") ?? AssetDatabase.LoadAssetAtPath<Material>(Output+pair.Key+".mat");
                if(!mat) throw new InvalidOperationException("Unresolved coastal surface "+pair.Key);
                g.AddComponent<MeshRenderer>().sharedMaterial=mat;
            }
            surfaces.Clear();
        }
        public static void SurfaceColor(string name,string source,Color color,float metallic,float smooth)
        {
            string path=Output+name+".mat";
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!mat) {
                var original=AssetDatabase.LoadAssetAtPath<Material>(MaterialRoot+source+".mat");
                if(!original) throw new InvalidOperationException("Missing base material "+source);
                mat=new Material(original){name=name};
                AssetDatabase.CreateAsset(mat,path);
            }
            mat.SetColor("_BaseColor",color);
            if(mat.HasProperty("_Metallic"))mat.SetFloat("_Metallic",metallic);
            if(mat.HasProperty("_Smoothness"))mat.SetFloat("_Smoothness",smooth);
            EditorUtility.SetDirty(mat);
        }
    }
}
