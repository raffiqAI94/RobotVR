using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace TatweerXR.Gitex.Editor
{
    public static class CoastalCalibration
    {
        const string DirectoryName="Assets/TatweerXR/Gitex/Editor/Calibration/";
        const string Surfaces="Assets/TatweerXR/Gitex/CoastalAssets/";
        [Serializable] public class Quantity {public string feature,datum;public float expected,actual,deviation,tolerance;public bool pass;}
        [Serializable] public class Results {public string unity,fbx,prefab;public Quantity[] measurements;public bool pass;}
        public static void Validate()
        {
            var rows=new List<Quantity>();
            void Check(string feature,string datum,float expected,float value,float tolerance=.002f) {
                rows.Add(new Quantity {feature=feature,datum=datum,expected=expected,actual=value,deviation=value-expected,tolerance=tolerance,pass=Mathf.Abs(value-expected)<=tolerance});
            }
            string fbx=DirectoryName+"calibration_1m.fbx", prefab=DirectoryName+"MetreStandard.prefab";
            var model=AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
            if(!model)throw new InvalidOperationException("Missing Blender metre standard "+fbx);
            var root=new GameObject("Metre standard");var instance=(GameObject)PrefabUtility.InstantiatePrefab(model);
            instance.transform.SetParent(root.transform,false);
            var collider=root.AddComponent<BoxCollider>();collider.center=Vector3.up*.5f;collider.size=Vector3.one;
            PrefabUtility.SaveAsPrefabAsset(root,prefab);Object.DestroyImmediate(root);
            var loaded=AssetDatabase.LoadAssetAtPath<GameObject>(prefab);
            root=(GameObject)PrefabUtility.InstantiatePrefab(loaded);
            try {
                var f=root.GetComponentInChildren<MeshFilter>();var m=f.sharedMesh;
                Bounds Submesh(int i){
                    var indices=m.GetIndices(i);var vertices=m.vertices;
                    var box=new Bounds(f.transform.TransformPoint(vertices[indices[0]]),Vector3.zero);
                    foreach(int at in indices)box.Encapsulate(f.transform.TransformPoint(vertices[at]));
                    return box;
                }
                var materials=f.GetComponent<MeshRenderer>().sharedMaterials;
                int Named(string name){
                    int index=Array.FindIndex(materials,item=>item && item.name==name);
                    if(index<0)throw new InvalidOperationException("FBX material missing: "+name+"; imported "+string.Join(",",materials.Select(item=>item?item.name:"<null>")));
                    return index;
                }
                var cube=Submesh(Named("concrete"));
                for(int i=0;i<materials.Length;i++)if(materials[i] && materials[i].name=="concrete_formed")cube.Encapsulate(Submesh(i));
                string[] axes={"X","Y","Z"};
                for(int a=0;a<3;a++){
                    Check("Metre block along "+axes[a],"Opposing concrete faces in saved prefab",1,cube.size[a]);
                    Check("Grounded centre "+axes[a],"Prefab origin at footprint centre",a==1?.5f:0,cube.center[a]);
                }
                int[] axisOrder={0,2,1};
                var markerNames=new[]{"red +X","green +Y (front)","blue +Z (up)"};
                for(int i=0;i<3;i++){
                    var marker=Submesh(Named(new[]{"painted_steel_red","painted_steel_green","painted_steel_blue"}[i]));int axis=axisOrder[i];
                    Check("Blender "+markerNames[i]+" to Unity +"+axes[axis],"Bar centre projected on intended axis",axis==1?1.25f:.75f,marker.center[axis]);
                    Check("Witness bar "+markerNames[i],"Axial tip-to-tip length",.5f,marker.size[axis]);
                }
                Physics.SyncTransforms();
                var actualCollider=root.GetComponent<BoxCollider>().bounds;
                for(int a=0;a<3;a++) {
                    Check("Collider "+axes[a],"World AABB against measured cube faces",cube.size[a],actualCollider.size[a]);
                    Check("Collider centre "+axes[a],"Collider world centre against measured mesh centre",cube.center[a],actualCollider.center[a]);
                }
                Check("Prefab transform","Magnitude of deviation from unit world scale",0,(root.transform.lossyScale-Vector3.one).magnitude);
                Check("Prefab origin","Distance from the grounded origin",0,root.transform.position.magnitude);
            } finally {Object.DestroyImmediate(root);}
            // Generated coastal meshes are in component-local metres. Measure only selected material parts
            // of each assembly, so neighbouring service connections never inflate equipment envelopes.
            IEnumerable<Vector3> Points(string prefix){
                foreach(string path in System.IO.Directory.GetFiles(Surfaces,prefix+"*.asset")){
                    var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
                    if(mesh)foreach(var v in mesh.vertices)yield return v;
                }
            }
            Bounds Extent(IEnumerable<Vector3> source) {
                using(var iter=source.GetEnumerator()){
                    if(!iter.MoveNext())throw new InvalidOperationException("No equipment vertices matched");
                    var bounds=new Bounds(iter.Current,Vector3.zero);while(iter.MoveNext())bounds.Encapsulate(iter.Current);return bounds;
                }
            }
            var air=Extent(Points("ap_aircraft_"));
            Check("A320neo analogue length","Local tail extremity to nose extremity",37.57f,air.size.x,.03757f);
            Check("A320neo analogue span","Port tip to starboard tip",35.80f,air.size.z,.0358f);
            Check("A320neo analogue height","Tyre contact to fin top",11.76f,air.size.y,.01176f);
            for(int t=0;t<=1;t++){
                var size=Extent(Points("quay_ISO"+t+"_0_")).size;
                float len=t==0?6.058f:12.192f, ht=t==0?2.591f:2.896f;
                Check("ISO "+(t==0?"20 foot":"40 foot HC")+" length","End casting to end casting, hardware included",len,size.z,.008f);
                Check("ISO "+(t==0?"20 foot":"40 foot HC")+" width","Across outer corner castings",2.438f,size.x,.002f);
                Check("ISO "+(t==0?"20 foot":"40 foot HC")+" height","Casting top to ground datum",ht,size.y,.002f);
            }
            var closure=Points("ro_rack_0_ro_polyurethane").Where(v=>Mathf.Abs(v.x-2.94f)<.142f && Mathf.Abs(v.y-.71f)<.14f && v.z>=-.0001f && v.z<=6.6841f);
            Check("RO housing overall length","First rack, end closures, lower near vessel",6.684f,Extent(closure).size.z);
            var dial=Points("ro_coupling_brushed_steel").Where(v=>Mathf.Abs(v.z-10.30f)<.0002f && Mathf.Abs(v.y-1.36f)<.051f && Mathf.Abs(v.x-2.14f)<.051f && (v-new Vector3(2.14f,1.36f,10.30f)).magnitude>.049f);
            Check("NS100 gauge outside diameter","Opposite points on front circular case rim",.101f,Extent(dial).size.x);
            var ring=Points("cl_tank_galvanized_steel").Where(v=>Mathf.Abs(v.y-.603f)<.0001f);
            var radius=ring.Select(v=>new Vector2(v.x,v.z).magnitude).ToArray();
            Check("Clarifier nominal rim centreline diameter","Inside + outside radius of the outer running-track top edges",16.764f,radius.Min()+radius.Max(),.003f);
            var result=new Results{unity=Application.unityVersion,fbx=fbx,prefab=prefab,measurements=rows.ToArray(),pass=rows.All(r=>r.pass)};
            System.IO.Directory.CreateDirectory("Captures/gitex");
            File.WriteAllText("Captures/gitex/physical-dimensions.json",JsonUtility.ToJson(result,true)+"\n");
            if(!result.pass)throw new InvalidOperationException("Dimension check failed: "+string.Join(", ",rows.Where(r=>!r.pass).Select(r=>r.feature+"="+r.actual)));
            CoastalMotionChecks.Verify();
            Debug.Log("GITEX physical checks passed: "+rows.Count+"; coastal actor trace saved");
        }
    }
}
