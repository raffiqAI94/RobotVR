using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;
using Joint = TatweerXR.Gitex.ProcessMotion.Joint;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        public static Vector3 Populate(int sector,Transform env)
        {
            InstallReferenceMarkers(sector,env);
            switch(sector){
                case 1:return Well(env); case 2:return Refinery(env);case 4:return Steam(env);
                case 5:return Turbine(env);case 6:return Diesel(env);case 7:return Potline(env);
                default:throw new System.ArgumentOutOfRangeException(nameof(sector));
            }
        }
        static ProcessMesh Part(Transform parent,string key,Vector3 p, float yaw=0) => new ProcessMesh(parent,key,key.Replace('_',' '),p,yaw);
        static void Animated(ProcessMesh mesh,Joint joint) { mesh.Finish();mesh.root.gameObject.AddComponent<ProcessMotion>().joint=joint; }
        static void Road(Transform env,string id,float width=8)
        {
            Apron(env,id);
            float yaw=id=="P204"?-28:id=="ST03"?19:id=="GT02"?31:54;
            Vector3 roadOrigin=id=="P204"?RefineryRoadStart:id=="ST03"?V(3.1f,0,3.8f):id=="GT02"?V(2.8f,0,4.8f):V(1.7f,0,1);
            var m=Part(env,id+"_road",roadOrigin,yaw);
            m.Box("asphalt",0,.014f,33,width,.025f,110);
            for(int side=-1;side<=1;side+=2){
                m.Box(Yellow,side*(width*.5f-.35f),.033f,33,.1f,.005f,110);
                for(int j=-7;j<42;j++){
                    m.Box(Kerb,side*(width*.5f+.05f),.085f,j*2.1f,.22f,.16f,2.08f);
                    if(id!="P204")m.Box(j%2==0?Yellow:Dark,side*(width*.5f+.05f),.166f,j*2.1f,.22f,.008f,2.02f);
                }
            }
            for(int i=0;i<18;i++){
                float px=width*.5f-.66f,z=-6f+i*4.31f;
                m.Box(Dark,px,.033f,z,.28f,.009f,.68f);
                for(int j=0;j<6;j++)m.Box(Zinc,px,.041f,z-.265f+j*.104f,.25f,.006f,.021f);
            }
            for(int i=-3;i<26;i++)m.Box("road_paint",0,.034f,i*3.6f,.08f,.006f,1.4f);
            m.Finish();
        }
        static void Rails(ProcessMesh m,Vector3 a,Vector3 b,string mat=Yellow)
        {
            float n=Mathf.Max(1,Mathf.Ceil((b-a).magnitude/2.4f));
            for(int i=0;i<=n;i++){Vector3 p=Vector3.Lerp(a,b,i/n);m.Tube(mat,p,p+Vector3.up, .034f,7);}
            m.Tube(mat,a+Vector3.up,b+Vector3.up,.039f,8);
            m.Tube(mat,a+Vector3.up*.52f,b+Vector3.up*.52f,.023f,6);
        }
        static void Stair(ProcessMesh m,Vector3 start,float rise,float run,float width)
        {
            int n=Mathf.CeilToInt(rise/.20f);
            for(int i=1;i<=n;i++){
                Vector3 p=start+V(0,rise*i/n,run*(i-.5f)/n);
                m.Box(Zinc,p.x,p.y,p.z,width,.08f,run/n+.02f);
            }
            foreach(float side in new[]{-1f,1f}){
                Vector3 a=start+Vector3.right*side*width*.51f,b=a+V(0,rise,run);
                m.Beam(Dark,a,b,.12f,.20f);Rails(m,a,b);
            }
        }
        static void Clad(ProcessMesh m,Vector3 at,Vector3 size,bool ribs=true)
        {
            m.Box(White,at,size,Quaternion.identity);
            for(float x=-size.x/2f+.3f;x<size.x/2f;x+=1.15f){
                m.Box(Skin,at.x+x,at.y,at.z-size.z*.5f-.012f,.044f,size.y,.04f);
                m.Box(Skin,at.x+x,at.y,at.z+size.z*.5f+.012f,.044f,size.y,.04f);
            }
            if(ribs)for(float z=-size.z/2+.2f;z<size.z/2;z+=1.25f){
                m.Box(Skin,at.x+size.x*.5f+.012f,at.y,at.z+z,.04f,size.y,.045f);
                m.Box(Skin,at.x-size.x*.5f-.012f,at.y,at.z+z,.04f,size.y,.045f);
            }
            m.Box(Zinc,at.x,at.y+size.y*.5f+.06f,at.z,size.x+.22f,.15f,size.z+.22f);
        }
        static void Flange(ProcessMesh m,Vector3 p,Vector3 axis,float r,bool bolts=true)
        {
            axis.Normalize();m.Tube(Silver,p-axis*.044f,p+axis*.044f,r*1.43f,24);
            if(!bolts)return;
            Vector3 u=Vector3.Cross(axis,Vector3.Dot(Vector3.up,axis)>.9f?Vector3.right:Vector3.up).normalized;
            Vector3 v=Vector3.Cross(axis,u);
            for(int i=0;i<8;i++){float ang=i*Mathf.PI/4;Vector3 b=p+r*1.2f*(u*Mathf.Cos(ang)+v*Mathf.Sin(ang));
                m.Tube(Dark,b-axis*.055f,b+axis*.056f,r*.11f,6);}
        }
        static void Handwheel(ProcessMesh m,Vector3 p,float r)
        {
            m.Hoop(Red,p,Vector3.forward,r,r*.085f,24);
            for(int i=0;i<6;i++){float a=i*Mathf.PI/3;
                m.Tube(Red,p+Vector3.forward*.03f,p+V(r*Mathf.Cos(a),r*Mathf.Sin(a),0),r*.047f,7);}
            m.Tube(Silver,p-Vector3.forward*.05f,p+Vector3.forward*.1f,r*.18f,8);
        }
        static void Gauge(Transform parent,string id,Vector3 at,bool well)
        {
            var g=Part(parent,id+"_gauge",at);
            g.Rise(Silver,0,0,-.11f,-.046f,.013f,10);
            g.Tube(Dark,V(0,0,-.012f),V(0,0,.028f),.0505f,48);
            // Keep the artwork on the circular face within the bezel.
            g.Dial(well?12:13,V(0,0,-.013f),.0465f);
            g.Hoop(Silver,V(0,0,-.013f),Vector3.forward,.0485f,.002f,40);g.Finish();
            var needle=Part(g.root,id+"_pointer",V(0,0,-.0155f));
            needle.Beam(Dark,V(0,-.008f,0),V(0,.038f,0),.0018f,.0008f);
            needle.Tube(Red,V(0,0,-.001f),V(0,0,.001f),.0026f,12);Animated(needle,well?Joint.WellGauge:Joint.IntakeGauge);
            var glare=Part(g.root,id+"_glare",V(0,0,-.017f));
            glare.Beam(White,V(-.026f,.017f,0),V(.026f,-.006f,0),.009f,.0005f);Animated(glare,Joint.Glare);
        }
        static void Plate(ProcessMesh m,int cell,Vector3 pos,float w=.50f)
        {
            float h=.44f*w;
            m.Box(Dark,pos.x,pos.y,pos.z+.012f,w+.014f,h+.014f,.028f);
            m.Label(cell,pos-Vector3.forward*.004f,Vector3.right*(w*.5f),Vector3.up*(h*.5f));
        }
        static void Fan(Transform parent,string id,Vector3 p,float r,Joint action,bool vertical)
        {
            var guard=Part(parent,id+"_housing",p);
            var axis=vertical?Vector3.forward:Vector3.up;
            Vector3 u=Vector3.right,v=vertical?Vector3.up:Vector3.forward;
            guard.Hoop(Zinc,Vector3.zero,axis,r,.076f,40);
            for(int i=1;i<=5;i++)guard.Hoop(Dark,-axis*.14f,axis,r*i/6,.012f,32);
            for(int i=0;i<12;i++){
                float a=i*Mathf.PI/6;
                guard.Beam(Dark,-axis*.14f,-axis*.14f+r*(Mathf.Cos(a)*u+Mathf.Sin(a)*v),.018f,.019f);
            }
            guard.Finish();
            var rotor=Part(guard.root,id+"_impeller",Vector3.zero);
            rotor.Tube(Silver,-axis*.08f,axis*.1f,r*.16f,24);
            for(int i=0;i<7;i++){
                float a=i*360f/7;
                Vector3 radial=Quaternion.AngleAxis(a,axis)*u, tangential=Vector3.Cross(axis,radial);
                Vector3 b0=radial*r*.14f,b1=radial*r*.92f+tangential*r*.12f;
                rotor.Beam(Silver,b0,b1,.13f*r,.19f*r);
                Vector3 A=b0-tangential*.03f*r,B=b1-tangential*.11f*r,C=b1+tangential*.15f*r+axis*.095f*r,D=b0+tangential*.12f*r;
                rotor.Quad(Zinc,A,B,C,D);rotor.Quad(Zinc,D,C,B,A);
            }
            if(action==Joint.StandbyLamp)rotor.Finish();else Animated(rotor,action);
        }
        static void Patch(Transform parent,string id,Vector3 at,float rr)
        {
            var m=Part(parent,id+"_spreading_patch",at);Vector3 p=Vector3.zero;
            int n=25;
            for(int j=0;j<n;j++){
                Vector3 Edge(int i){float a=i*2*Mathf.PI/n,r=rr*(.87f+.12f*Mathf.Sin(3*a)+.07f*Mathf.Cos(7*a));
                    return V(Mathf.Cos(a)*r,.001f,Mathf.Sin(a)*r*.62f);}
                m.Quad(Wet,p,Edge(j+1),Edge(j),p);
            }
            Animated(m,Joint.Patch);
        }
        static void Stack(ProcessMesh m,float x,float z,float baseY,float height,float r,bool red=true)
        {
            m.Taper(Silver,V(x,baseY,z),V(x,baseY+height,z),r*1.12f,r,24);
            for(int j=1;j<=8;j++){float y=baseY+j*height/9;m.Rise(Zinc,x,z,y,y+.075f,r*1.12f,24);}
            if(red)for(int j=0;j<2;j++){float y=baseY+height-(j*2+1)*height*.055f;m.Rise(Red,x,z,y,y+height*.055f,r*1.04f,32);}
            m.Rise(Dark,x,z,baseY+height,baseY+height+.025f,r*.88f,32);
        }
    }
}
