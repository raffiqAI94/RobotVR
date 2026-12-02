using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        const string Airframe="airframe";
        static void Foil(CoastalMesh m,Vector3 a,Vector3 b,Vector3 c,Vector3 d,float depth)
        {
            Vector3 dy=V*depth;
            m.Quad(Airframe,a,b,c,d);m.Quad(Airframe,d-dy,c-dy,b-dy,a-dy);
            m.Quad(Airframe,a-dy,b-dy,b,a);m.Quad(Airframe,b-dy,c-dy,c,b);
            m.Quad(Airframe,c-dy,d-dy,d,c);m.Quad(Airframe,d-dy,a-dy,a,d);
        }
        static void Aircraft(Transform stage)
        {
            var body=new CoastalMesh(stage,"ap_aircraft","Parked narrow-body • 37.57 m",P(4.874f,.044f,68.244f));
            float[] along={-18.785f,-17.8f,-15.2f,-12,-9,9.2f,12.1f,14.6f,16.4f,17.7f,18.47f,18.785f};
            float[] rad={.12f,.53f,1.1f,1.72f,1.97f,1.97f,1.94f,1.79f,1.48f,.99f,.41f,.02f};
            float[] level={4.55f,4.54f,4.40f,4.08f,3.84f,3.84f,3.83f,3.69f,3.54f,3.37f,3.26f,3.22f};
            // Each ring is a round fuselage section. Smooth normals are baked by the conical loft.
            for(int i=0;i<along.Length-1;i++)body.Cone(Airframe,P(along[i],level[i],0),P(along[i+1],level[i+1],0),rad[i],rad[i+1],52);
            // Port and starboard planforms have gentle dihedral and upturned tips.
            for(int sign=-1;sign<=1;sign+=2){
                int s=sign;
                var a=P(2.65f,3.23f,s*1.15f);var b=P(-7.0f,3.20f,s*1.16f);var c=P(-8.42f,4.04f,s*16.97f);var d=P(-7.24f,4.09f,s*17.07f);
                if(s==1)Foil(body,a,b,c,d,.22f);else Foil(body,d,c,b,a,.22f);
                var tip=P(-7.93f,5.05f,s*17.9f);
                Foil(body,c,d,tip,tip-X*.45f,.08f);
                var ta=P(-11.3f,4.68f,s*.58f);var tb=P(-16.1f,4.68f,s*.65f);var tc=P(-17.3f,5.65f,s*5.94f);var td=P(-16.1f,5.69f,s*6.03f);
                if(s==1)Foil(body,ta,tb,tc,td,.16f);else Foil(body,td,tc,tb,ta,.16f);
                for(int k=0;k<32;k++){
                    float x=-12.0f+k*.80f;float r=x<-9?Mathf.Lerp(1.72f,1.97f,(x+12)/3):1.97f;
                    body.Box(Glass,P(x,4.45f,s*(r-.07f)),P(.31f,.37f,.045f),Quaternion.Euler(s*-13,0,0));
                }
                var center=P(1.55f,1.78f,s*5.64f);
                body.Beam(Airframe,center+V*.84f,P(-.07f,3.24f,s*5.64f),.43f,.48f);
                body.Cone(Airframe,center-X*1.74f,center-X*.73f,.62f,.97f,36);
                body.Cone(Airframe,center-X*.73f,center+X*.97f,.97f,1.02f,36);
                body.Tube(Alloy,center+X*.97f,center+X*1.11f,1.015f,36);
                body.Tube(Dark,center+X*1.111f,center+X*1.116f,.905f,36);
                for(int j=0;j<20;j++){
                    float a0=j*Mathf.PI/10;var v=P(0,Mathf.Cos(a0),Mathf.Sin(a0));var w=P(0,-v.z,v.y);
                    body.Beam(Alloy,center+X*1.126f+v*.17f,center+X*1.118f+v*.82f+w*.19f,.06f,.045f);
                }
                body.Cone(Airframe,center+X*1.12f,center+X*1.37f,.18f,0,24);
                body.Tube(Steel,P(-1.6f,.45f,s*3.44f),P(-1.3f,3.05f,s*3.13f),.123f);
                body.Beam(Alloy,P(-2.6f,2.74f,s*2.76f),P(-1.6f,.84f,s*3.44f),.085f,.09f);
                for(int j=0;j<2;j++){
                    float z=s*(3.31f+.36f*j);body.Tube(Rubber,P(-1.6f,.49f,z-.127f),P(-1.6f,.49f,z+.127f),.49f,28);
                    body.Tube(Alloy,P(-1.6f,.49f,z-.13f),P(-1.6f,.49f,z+.13f),.243f,20);
                }
                body.Tube(Rubber,P(12.15f,.33f,s*.17f-.082f),P(12.15f,.33f,s*.17f+.082f),.33f,24);
                body.Beam(Glass,P(13.99f,4.60f,s*1.50f),P(15.55f,4.32f,s*1.06f),.43f,.41f);
            }
            body.Tube(Alloy,P(12.15f,.34f,0),P(11.93f,2.71f,0),.095f);
            var aa=P(-10.0f,5.22f,.105f);var bb=P(-15.6f,11.76f,.046f);var cc=P(-17.35f,11.73f,.047f);var dd=P(-16.65f,5.02f,.11f);
            body.Quad(Airframe,dd,cc,bb,aa);body.Quad(Airframe,aa-Z*.20f,bb-Z*.09f,cc-Z*.09f,dd-Z*.20f);
            body.Quad(Airframe,aa,bb,bb-Z*.09f,aa-Z*.20f);body.Quad(Airframe,bb,cc,cc-Z*.09f,bb-Z*.09f);
            body.Freeze();
        }
        static Vector3 Airfield(Transform stage,CoastalMotion anim)
        {
            Aircraft(stage);
            var gate=new CoastalMesh(stage,"ap_gate","AP-B04 apron and terminal",Vector3.zero);
            gate.Box("concrete",P(0,.022f,19),P(135,.044f,116));
            for(int x=-8;x<13;x++)gate.Box(Dark,P(x*5,.048f,16),P(.014f,.005f,92));
            for(int z=-5;z<15;z++)gate.Box(Dark,P(0,.048f,z*5),P(104,.005f,.014f));
            gate.Box(Yellow,P(-3.40f,.052f,17),P(.12f,.009f,73));gate.Box(Ivory,P(3.28f,.052f,17),P(.11f,.009f,73));
            for(int i=0;i<20;i++)gate.Beam(Red,P(6+i*1.3f,.055f,7),P(9+i*1.3f,.055f,12),.22f,.008f);
            for(int j=0;j<4;j++){
                float x=-45+j*15;
                gate.Tube(Steel,P(x,0,52),P(x,14.6f,52),.095f,10);
                gate.Box(Dark,P(x,14.65f,52),P(1.8f,.12f,.43f));
            }
            gate.Freeze();
            gate=new CoastalMesh(stage,"ap_terminal","Passenger terminal and docked bridge",P(13.874f,0,25.244f));
            // Terminal facade recedes from the right of the frame. Two ranks of mullions reveal real depth at the bridge.
            for(int j=0;j<15;j++){
                float z=18+j*4.3f,x=22-j*.67f;
                gate.Box("aluminium_cladding",P(x+4.2f,7.65f,z),P(9.1f,.38f,4.52f));
                gate.Box(Glass,P(x,4.24f,z),P(.16f,6.35f,4.32f));
                gate.Box(Steel,P(x-.11f,3.75f,z-2.1f),P(.27f,7.5f,.11f));
                for(int h=0;h<4;h++)gate.Box(Steel,P(x-.12f,1.56f+h*1.42f,z),P(.17f,.062f,4.33f));
                gate.Box(Ground,P(x+1.54f,.97f,z),P(3.2f,1.9f,4.35f));
            }
            for(int j=0;j<2;j++){
                float z=42.32f+j*17;
                gate.Box(Glass,P(13.15f,4.34f,z),P(14.8f,1.94f,2.46f));
                foreach(int s in new[]{-1,1}){
                    float zz=z+s*1.25f;
                    foreach(float h in new[]{3.39f,5.31f})gate.Beam(Steel,P(5.83f,h,zz),P(20.65f,h,zz),.13f,.13f);
                    for(int i=0;i<9;i++){
                        float x=5.85f+i*1.64f;
                        gate.Beam(Steel,P(x,3.40f,zz),P(x+1.64f,5.31f,zz),.078f,.085f);
                        gate.Beam(Steel,P(x,5.31f,zz),P(x+1.64f,3.40f,zz),.078f,.085f);
                    }
                }
                gate.Box("aluminium_cladding",P(4.78f,4.54f,z-.31f),P(3.32f,2.50f,2.51f));
                for(int i=0;i<12;i++)gate.Box(Dark,P(3.12f+.11f*i,4.24f,z-.76f),P(.038f,2.13f,2.06f));
                for(int k=0;k<2;k++)gate.Tube(Steel,P(10,.50f,z-.62f+k*1.24f),P(10,3.49f,z-.62f+k*1.24f),.17f);
                gate.Tube(Rubber,P(10,.40f,z-.90f),P(10,.40f,z-.53f),.40f,24);gate.Tube(Rubber,P(10,.40f,z+.53f),P(10,.40f,z+.90f),.40f,24);
            }
            TerminalDetail(gate);gate.Freeze(); gate=new CoastalMesh(stage,"ap_markings","Released bay",Vector3.zero);
            Tag(gate,"AP-B04",P(2.05f,.50f,10.6f),.54f,.20f);gate.Tube(Steel,P(2.05f,.045f,10.64f),P(2.05f,.50f,10.64f),.024f);
            gate.Box(Yellow,P(2.25f,.059f,11),P(.45f,.012f,.044f));gate.Box(Yellow,P(2.25f,.059f,11.28f),P(.45f,.012f,.044f));
            gate.Freeze();
            Transform Chock(string name,Vector3 at){
                var m=new CoastalMesh(stage,"ap_"+name,name+" • wheel chock",at);
                var a=P(-.14f,0,-.09f);var b=P(-.14f,0,.09f);var c=P(-.14f,.13f,-.030f);
                m.Quad(Yellow,a,c,b,a);m.Quad(Yellow,a+X*.28f,b+X*.28f,c+X*.28f,a+X*.28f);
                m.Quad(Yellow,a,a+X*.28f,c+X*.28f,c);m.Quad(Yellow,c,c+X*.28f,b+X*.28f,b);
                m.Tube(Dark,b+P(.037f,.028f,-.001f),b+P(.22f,.028f,-.001f),.014f,10);m.Freeze();return m.root;
            }
            anim.changedPart=Chock("loose",P(1.32f,.053f,9.73f));anim.normalPart=Chock("stored",P(2.25f,.053f,11.14f));
            AddTrain(stage,anim);return P(1.32f,.14f,9.73f);
        }
        static void AddTrain(Transform stage,CoastalMotion anim)
        {
            var tractor=new GameObject("Baggage tractor • path authority").transform;tractor.SetParent(stage,false);anim.tractor=tractor;
            var model=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/TatweerXR/Gitex/CoastalAssets/ServiceTractor.fbx");
            if(!model)throw new InvalidOperationException("Missing electric tractor model");
            var prop=UnityEngine.Object.Instantiate(model,tractor).transform;
            foreach(var behaviour in prop.GetComponentsInChildren<Animator>())UnityEngine.Object.DestroyImmediate(behaviour);
            foreach(var camera in prop.GetComponentsInChildren<Camera>())UnityEngine.Object.DestroyImmediate(camera);
            foreach(var lamp in prop.GetComponentsInChildren<Light>())UnityEngine.Object.DestroyImmediate(lamp);
            var nodes=prop.GetComponentsInChildren<Transform>();Transform head=null,tail=null;
            foreach(var node in nodes) {
                if(node.name.StartsWith("Forward lamp",StringComparison.OrdinalIgnoreCase)) head=node;
                if(node.name.StartsWith("Tow hitch",StringComparison.OrdinalIgnoreCase))tail=node;
            }
            if(head && tail){
                var dir=head.position-tail.position;dir.y=0;
                // Average the lateral offset of the two headlamps by using the mechanical axle as the fore/aft datum.
                Transform front=Array.Find(nodes,n=>n.name.StartsWith("Axle_front_left",StringComparison.OrdinalIgnoreCase));
                Transform rear=Array.Find(nodes,n=>n.name.StartsWith("Axle_rear_left",StringComparison.OrdinalIgnoreCase));
                if(front && rear)dir=front.position-rear.position;
                prop.rotation=Quaternion.FromToRotation(dir.normalized,Vector3.forward)*prop.rotation;
            }
            var layer=LayerMask.NameToLayer("Scenery");
            foreach(var render in prop.GetComponentsInChildren<MeshRenderer>()){
                if(layer>=0)render.gameObject.layer=layer;
                var mats=render.sharedMaterials;
                for(int i=0;i<mats.Length;i++){
                    string id=(mats[i]?mats[i].name:"").ToLowerInvariant()+" "+render.name.ToLowerInvariant();
                    string name=id.Contains("tyre")||id.Contains("rubber")?Rubber:id.Contains("glass")||id.Contains("glaz")?Glass:id.Contains("beacon")?Yellow:id.Contains("paint")||id.Contains("cab panel")?Ivory:Steel;
                    string path=name==Glass?"Assets/TatweerXR/Gitex/CoastalAssets/":"Assets/TatweerXR/Remaster/Art/Materials/";
                    mats[i]=AssetDatabase.LoadAssetAtPath<Material>(path+name+".mat");
                }
                render.sharedMaterials=mats;
            }
            var wheels=new List<Transform>();
            foreach(var node in nodes){
                if(!node.name.StartsWith("Axle_",StringComparison.OrdinalIgnoreCase)) continue;
                var pivot=new GameObject("Rolling tyre axle").transform;pivot.SetParent(tractor,false);pivot.position=node.position;
                node.SetParent(pivot,true);wheels.Add(pivot);
            }
            if(wheels.Count!=4)throw new InvalidOperationException("Electric service tractor expected four separate axle pivots, found "+wheels.Count);
            var parked=UnityEngine.Object.Instantiate(tractor,stage);parked.name="Parked apron service tractor";parked.localPosition=P(9.28f,.045f,13.9f);parked.localRotation=Quaternion.Euler(0,-63,0);
            var dol=new List<Transform>();
            for(int i=0;i<2;i++){
                var m=new CoastalMesh(stage,"ap_dolly"+i,"Articulated baggage dolly",Vector3.zero);
                m.Box(Steel,P(0,.48f,0),P(1.26f,.15f,2.17f));m.Beam(Steel,P(-.32f,.39f,.90f),P(0,.36f,2.45f),.064f,.063f);m.Beam(Steel,P(.32f,.39f,.90f),P(0,.36f,2.45f),.064f,.063f);
                for(int j=0;j<4;j++){
                    var p=P(((j%2)-.5f)*.56f,.79f,((j/2)-.5f)*.87f);
                    m.Box(j%2==0?Blue:Dark,p,P(.47f,.43f,.70f),Quaternion.Euler(0,j*2,0));
                    m.Box(Rubber,p+V*.224f,P(.16f,.035f,.040f));
                }
                foreach(int s in new[]{-1,1}){
                    m.Tube(Steel,P(s*.59f,.54f,-1.02f),P(s*.59f,1.07f,-1.02f),.025f);m.Tube(Steel,P(s*.59f,.54f,.98f),P(s*.59f,1.07f,.98f),.025f);
                    m.Tube(Steel,P(s*.59f,1.07f,-1.02f),P(s*.59f,1.07f,.98f),.025f);
                }
                m.Freeze();dol.Add(m.root);
                foreach(int s in new[]{-1,1})foreach(int axle in new[]{-1,1}){
                    var wheel=new CoastalMesh(m.root,"ap_dollywheel"+i+"_"+s+"_"+axle,"Dolly wheel pivot",P(s*.58f,.23f,axle*.70f));
                    wheel.Tube(Rubber,-X*.068f,X*.068f,.23f,20);wheel.Tube(Alloy,-X*.071f,X*.071f,.12f,16);
                    wheel.Freeze();wheels.Add(wheel.root);
                }
            }
            anim.dollies=dol.ToArray();anim.rollingWheels=wheels.ToArray();anim.initialWheelRotations=new Quaternion[wheels.Count];
            for(int i=0;i<wheels.Count;i++)anim.initialWheelRotations[i]=wheels[i].localRotation;
        }
    }
}
