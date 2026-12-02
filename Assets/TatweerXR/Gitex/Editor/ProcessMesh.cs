using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex.Editor
{
    // All distances are in metres. Static members share a mesh and material slots per assembly;
    // animated children get independent local origins at the actual joint.
    internal sealed class ProcessMesh
    {
        const string Art = "Assets/TatweerXR/Gitex/ProcessArt/";
        const string Library = "Assets/TatweerXR/Remaster/Art/Materials/";
        public const string Zinc = "galvanized_steel", Silver = "brushed_steel", Skin = "aluminium_cladding",
            Dark = "painted_steel_charcoal", White = "painted_steel_ivory", Blue = "painted_steel_blue",
            Red = "painted_steel_red", Yellow = "painted_steel_yellow", Rust = "rusty_steel", Cement = "concrete_formed",
            Kerb = "concrete_kerb", Black = "rubber", Windows = "glass", Wet = "concrete_wet", Plates = "process_plates";
        public readonly Transform root;
        readonly string assetName;
        readonly List<Vector3> vertices = new List<Vector3>(), normals = new List<Vector3>();
        readonly List<Vector2> uv = new List<Vector2>();
        readonly List<string> materials = new List<string>();
        readonly Dictionary<string,List<int>> faces = new Dictionary<string,List<int>>();
        public static Vector3 V(float x,float y,float z) => new Vector3(x,y,z);
        public ProcessMesh(Transform parent, string id, string name, Vector3 at, float yaw=0)
        {
            root = new GameObject(name).transform;
            root.SetParent(parent,false);
            root.localPosition=at; root.localRotation=Quaternion.Euler(0,yaw,0);
            assetName=id;
        }
        List<int> Slot(string key)
        {
            if (!faces.TryGetValue(key, out var f)) { f = new List<int>(); faces.Add(key,f); materials.Add(key); }
            return f;
        }
        void Vertex(Vector3 p, Vector3 n, Vector2 tex) { vertices.Add(p); normals.Add(n); uv.Add(tex); }
        void QuadIndices(string mat, int i)
        {
            var f=Slot(mat); f.Add(i); f.Add(i+1); f.Add(i+2); f.Add(i); f.Add(i+2); f.Add(i+3);
        }
        public void Quad(string mat,Vector3 a,Vector3 b,Vector3 c,Vector3 d)
        {
            var normal=Vector3.Cross(b-a,c-a).normalized; int i=vertices.Count;
            float w=(b-a).magnitude, h=(d-a).magnitude;
            Vertex(a,normal,Vector2.zero); Vertex(b,normal,new Vector2(w,0)); Vertex(c,normal,new Vector2(w,h)); Vertex(d,normal,new Vector2(0,h));
            QuadIndices(mat,i);
        }
        public void Box(string mat, Vector3 at, Vector3 size, Quaternion rot)
        {
            Vector3 x=rot*Vector3.right*(size.x*.5f), y=rot*Vector3.up*(size.y*.5f), z=rot*Vector3.forward*(size.z*.5f);
            Quad(mat,at-x-y-z,at-x+y-z,at+x+y-z,at+x-y-z); Quad(mat,at+x-y+z,at+x+y+z,at-x+y+z,at-x-y+z);
            Quad(mat,at-x+y-z,at-x+y+z,at+x+y+z,at+x+y-z); Quad(mat,at-x-y+z,at-x-y-z,at+x-y-z,at+x-y+z);
            Quad(mat,at+x-y-z,at+x+y-z,at+x+y+z,at+x-y+z); Quad(mat,at-x-y+z,at-x+y+z,at-x+y-z,at-x-y-z);
        }
        public void Box(string m,float x,float y,float z,float w,float h,float d) => Box(m,V(x,y,z),V(w,h,d),Quaternion.identity);
        public void Beam(string mat,Vector3 a,Vector3 b,float width,float height)
        {
            Vector3 line=b-a; if(line.sqrMagnitude<.0000001f) return;
            Vector3 normal=Mathf.Abs(line.normalized.y)>.999f ? Vector3.forward : Vector3.up;
            Box(mat,(a+b)*.5f,V(width,height,line.magnitude),Quaternion.LookRotation(line,normal));
        }
        static void Frame(Vector3 axis,out Vector3 u,out Vector3 v)
        {
            u=Vector3.Cross(axis,Mathf.Abs(axis.y)>.9f ? Vector3.forward:Vector3.up).normalized;
            v=Vector3.Cross(axis,u);
        }
        public void Tube(string mat,Vector3 a,Vector3 b,float r,int n=16) => Taper(mat,a,b,r,r,n);
        public void Taper(string mat,Vector3 a,Vector3 b,float ra,float rb,int n=16)
        {
            Vector3 line=b-a, axis=line.normalized; if(line.sqrMagnitude<.0000001f)return;
            Frame(axis,out var u,out var v);
            float length=line.magnitude, tau=2*Mathf.PI;
            var f=Slot(mat);
            for(int j=0;j<n;j++)
            {
                float t=tau*j/n,t1=tau*(j+1)/n;
                Vector3 s=Mathf.Cos(t)*u+Mathf.Sin(t)*v, e=Mathf.Cos(t1)*u+Mathf.Sin(t1)*v;
                Vector3 ns=(s*length+axis*(ra-rb)).normalized, ne=(e*length+axis*(ra-rb)).normalized;
                int i=vertices.Count;
                Vertex(a+ra*s,ns,new Vector2(t*ra,0)); Vertex(a+ra*e,ne,new Vector2(t1*ra,0));
                Vertex(b+rb*e,ne,new Vector2(t1*rb,length)); Vertex(b+rb*s,ns,new Vector2(t*rb,length)); QuadIndices(mat,i);
                i=vertices.Count; Vertex(a,-axis,Vector2.zero); Vertex(a+ra*e,-axis,new Vector2(Mathf.Cos(t1),Mathf.Sin(t1))*ra);
                Vertex(a+ra*s,-axis,new Vector2(Mathf.Cos(t),Mathf.Sin(t))*ra); f.Add(i);f.Add(i+1);f.Add(i+2);
                i=vertices.Count; Vertex(b,axis,Vector2.zero); Vertex(b+rb*s,axis,new Vector2(Mathf.Cos(t),Mathf.Sin(t))*rb);
                Vertex(b+rb*e,axis,new Vector2(Mathf.Cos(t1),Mathf.Sin(t1))*rb); f.Add(i);f.Add(i+1);f.Add(i+2);
            }
        }
        public void Rise(string mat,float x,float z,float y0,float y1,float r,int n=16) => Tube(mat,V(x,y0,z),V(x,y1,z),r,n);
        public void Hoop(string mat,Vector3 at,Vector3 axis,float radius,float rod,int steps=32)
        {
            Frame(axis.normalized,out var u,out var v);
            for(int i=0;i<steps;i++){
                float t=2*Mathf.PI*i/steps,t1=2*Mathf.PI*(i+1)/steps;
                Tube(mat,at+radius*(u*Mathf.Cos(t)+v*Mathf.Sin(t)),at+radius*(u*Mathf.Cos(t1)+v*Mathf.Sin(t1)),rod,6);
            }
        }
        public void Label(int index,Vector3 p,Vector3 right,Vector3 up)
        {
            float x=(index%4)*.25f,y=(3-index/4)*.25f, margin=.002f;
            Vector3 n=Vector3.Cross(up,right).normalized;int i=vertices.Count;
            Vertex(p-right-up,n,new Vector2(x+margin,y+margin)); Vertex(p-right+up,n,new Vector2(x+margin,y+.25f-margin));
            Vertex(p+right+up,n,new Vector2(x+.25f-margin,y+.25f-margin)); Vertex(p+right-up,n,new Vector2(x+.25f-margin,y+margin));QuadIndices(Plates,i);
        }
        public void Dial(int tile,Vector3 at,float radius)
        {
            var f=Slot(Plates);Vector2 center=new Vector2((tile%4+.5f)*.25f,(3-tile/4+.5f)*.25f);
            for(int j=0;j<48;j++){
                float a=j*2*Mathf.PI/48,b=(j+1)*2*Mathf.PI/48;
                var u=new Vector2(Mathf.Cos(a),Mathf.Sin(a));var v=new Vector2(Mathf.Cos(b),Mathf.Sin(b));
                int i=vertices.Count;
                Vertex(at,Vector3.back,center);Vertex(at+V(v.x,v.y,0)*radius,Vector3.back,center+v*.124f);
                Vertex(at+V(u.x,u.y,0)*radius,Vector3.back,center+u*.124f);
                f.Add(i);f.Add(i+1);f.Add(i+2);
            }
        }
        public void Collider(Vector3 center,Vector3 size) { var box=root.gameObject.AddComponent<BoxCollider>();box.center=center;box.size=size; }
        public void Finish()
        {
            if(vertices.Count==0)return;
            string path=Art+assetName+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if(!mesh) { mesh=new Mesh(); AssetDatabase.CreateAsset(mesh,path); } else mesh.Clear();
            mesh.name=assetName;mesh.indexFormat=vertices.Count>65535 ? IndexFormat.UInt32 : IndexFormat.UInt16;
            mesh.SetVertices(vertices);mesh.SetNormals(normals);mesh.SetUVs(0,uv);mesh.subMeshCount=materials.Count;
            var slots=new Material[materials.Count];
            for(int i=0;i<slots.Length;i++){
                mesh.SetTriangles(faces[materials[i]],i,false);
                if(materials[i]==Plates){
                    string platePath=Art+"Enamel plates.mat";
                    var m=AssetDatabase.LoadAssetAtPath<Material>(platePath);
                    if(!m){
                        m=new Material(Shader.Find("Universal Render Pipeline/Lit")); m.name="Printed enamel";
                        m.SetTexture("_BaseMap",AssetDatabase.LoadAssetAtPath<Texture2D>(Art+"ProcessPlates.png"));
                        m.SetFloat("_Smoothness",.28f);AssetDatabase.CreateAsset(m,platePath);
                    }
                    slots[i]=m;
                } else if(materials[i]=="process_gravel") slots[i]=ProcessEnvironments.GravelSurface();
                else slots[i]=AssetDatabase.LoadAssetAtPath<Material>(Library+materials[i]+".mat");
                if(!slots[i])throw new InvalidOperationException("Missing process material "+materials[i]);
            }
            mesh.RecalculateBounds();mesh.RecalculateTangents();EditorUtility.SetDirty(mesh);
            root.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;root.gameObject.AddComponent<MeshRenderer>().sharedMaterials=slots;
        }
    }
}
