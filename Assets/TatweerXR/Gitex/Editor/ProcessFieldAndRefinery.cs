using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;
using Joint=TatweerXR.Gitex.ProcessMotion.Joint;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        static Vector3 Well(Transform env)
        {
            Apron(env,"WP07",true);
            var m=Part(env,"WP07_valve_tree",V(-2.25f,0,6.25f));
            m.Box(Cement,0,.12f,0,5.3f,.24f,2.85f); m.Collider(V(0,1.15f,.10f),V(4.7f,2.3f,.72f));
            m.Box(Zinc,0,.32f,0,.72f,.16f,.73f);
            m.Rise(Dark,0,0,.30f,1.3f,.24f,24);m.Rise(Zinc,0,0,1.1f,2.6f,.18f,24);
            for(int k=0;k<4;k++)
            {
                float y=.52f+k*.55f;
                m.Taper(Silver,V(0,y,0),V(0,y+.14f,0),.27f,.18f,24);
                Flange(m,V(0,y+.21f,0),Vector3.up,.21f);
                m.Taper(Zinc,V(0,y+.27f,0),V(0,y+.42f,0),.19f,.13f,20);
            }
            for(int s=-1;s<=1;s+=2){
                m.Beam(Dark,V(s*.24f,.42f,-.22f),V(s*.24f,.93f,-.14f),.052f,.066f);
                m.Tube(Silver,V(s*.23f,.29f,.23f),V(s*.23f,.38f,.23f),.044f,6);
                m.Box(Zinc,s*.79f,1.57f,0,.39f,.32f,.34f);
                m.Tube(Zinc,V(s*.79f,1.77f,.12f),V(s*.79f,1.86f,-.15f),.056f,10);
                m.Rise(Rust,s*.79f,0,1.47f,1.60f,.18f,12);
                m.Tube(Silver,V(s*1.14f,.85f,.1f),V(s*1.14f,1.27f,.1f),.043f,10);
                m.Box(Zinc,s*1.14f,.60f,0,.15f,.56f,.15f);
                m.Box(Dark,s*1.14f,.31f,0,.39f,.08f,.34f);
                m.Beam(Dark,V(s*1.37f,1.3f,.08f),V(s*1.14f,.90f,.08f),.053f,.058f);
            }
            m.Rise(Silver,0,0,2.55f,2.96f,.07f);
            Handwheel(m,V(0,2.98f,-.14f),.27f);Handwheel(m,V(0,.76f,-.34f),.25f);
            for(int side=-1;side<=1;side+=2){
                m.Tube(Zinc,V(0,1.44f,0),V(side*1.73f,1.44f,0),.12f,24);
                foreach(float x in new[]{.39f,.77f,1.26f})Flange(m,V(side*x,1.44f,0),Vector3.right,.14f);
                m.Taper(Zinc,V(side*.79f,1.43f,0),V(side*.79f,1.82f,0),.18f,.06f);
                Handwheel(m,V(side*.79f,1.86f,-.11f),.23f);
                m.Tube(Silver,V(side*1.73f,1.44f,0),V(side*1.97f,1.26f,0),.12f);
                m.Rise(Zinc,side*1.97f,0,.44f,1.26f,.12f);
                m.Box(Cement,side*1.97f,.31f,0,.48f,.20f,.52f);
                m.Rise(Zinc,side*1.98f,0,.45f,.51f,.19f);
            }
            m.Rise(Silver,-1.4f,0,1.49f,1.88f,.03f);
            Plate(m,0,V(-1.47f,1.73f,-.145f),.43f);
            m.Finish();
            Gauge(m.root,"WP07_local_101mm",V(-1.40f,1.98f,-.04f),true);

            var rig=Part(env,"IDEAL_prime_mast",V(32,0,85));
            rig.Box(Cement,0,.18f,0,17,.36f,15);
            rig.Box(Zinc,0,5,0,11.3f,.62f,8.2f);
            for(int s=-1;s<=1;s+=2){
                for(int e=-1;e<=1;e+=2){
                    rig.Beam(Zinc,V(6*s,.3f,4*e),V(4.8f*s,4.8f,3.9f*e),.48f,.56f);
                    rig.Beam(Yellow,V(6*s,.3f,4*e),V(-4.8f*s,4.8f,3.9f*e),.24f,.25f);
                }
                Rails(rig,V(s*5.4f,5.32f,-3.95f),V(s*5.4f,5.32f,3.95f));
            }
            const float foot=5.35f, height=43.3f;
            Vector3 Corner(float t,int s,int e) => V(s*Mathf.Lerp(3.9f,1.27f,t),foot+t*height,e*Mathf.Lerp(3.18f,.97f,t));
            for(int s=-1;s<=1;s+=2)for(int e=-1;e<=1;e+=2){
                rig.Beam(Dark,Corner(0,s,e),Corner(1,s,e),.39f,.40f);
                rig.Beam(Red,Corner(.84f,s,e),Corner(1,s,e),.405f,.41f);
                for(int level=0;level<12;level++){
                    float t=level/12f,t1=(level+1)/12f;
                    string mat=level>=10?Red:Zinc;
                    rig.Beam(mat,Corner(t,s,e),Corner(t1,-s,e),.21f,.18f);
                    rig.Beam(mat,Corner(t,s,e),Corner(t1,s,-e),.21f,.18f);
                    rig.Beam(mat,Corner(t,s,e),Corner(t,-s,e),.12f,.13f);
                }
            }
            foreach(float y in new[]{20.2f,35.1f}){
                float x=y>25?2.75f:3.65f;
                rig.Box(Yellow,0,y,0,x*2+.9f,.25f,x*1.8f);
                Rails(rig,V(-x,y,-x*.9f),V(x,y,-x*.9f));Rails(rig,V(x,y,-x*.9f),V(x,y,x*.9f));
            }
            rig.Box(Red,0,48.62f,0,3.3f,.35f,2.7f);
            rig.Beam(Zinc,V(-.76f,5.5f,-.9f),V(-.76f,47.3f,-.9f),.14f,.18f);
            rig.Beam(Zinc,V(.76f,5.5f,-.9f),V(.76f,47.3f,-.9f),.14f,.18f);
            Stair(rig,V(-4,0,-11),5,7,1.45f);
            rig.Box(Dark,0,4.56f,0,11.62f,.77f,8.5f);
            rig.Box(Yellow,-2.9f,6.26f,-3.17f,3.85f,1.67f,2.14f);
            for(int i=0;i<3;i++)rig.Box(Windows,-4.14f+i*1.13f,6.53f,-4.27f,.88f,.74f,.04f);
            for(int i=0;i<3;i++)rig.Box(Blue,3.05f-i*.73f,6.24f,1.9f,.58f,1.36f,2.39f);
            foreach(float x in new[]{-16f,-8f,9.2f,15f}){
                Clad(rig,V(x,1.36f,-2.4f),V(5.96f,2.67f,3.15f));
                rig.Box(Red,x+1.94f,1.15f,-4.03f,.85f,2.19f,.06f);
                rig.Box(Windows,x-.69f,1.60f,-4.04f,1.68f,.80f,.05f);
            }
            for(int side=-1;side<=1;side+=2){
                rig.Tube(Dark,Corner(.78f,side,-1),V(side*19,.20f,-13),.063f,6);
                rig.Tube(Dark,Corner(.78f,side,1),V(side*19,.20f,14),.063f,6);
            }
            rig.Finish();
            var carriage=Part(rig.root,"Mast_top_drive",V(0,31.4f,-1.25f));
            carriage.Box(Yellow,0,0,0,1.48f,1.88f,.89f);carriage.Box(Dark,0,.08f,-.48f,1.05f,1.07f,.18f);
            carriage.Rise(Silver,0,0,-1.62f,-.93f,.34f,16);Animated(carriage,Joint.Carriage);
            var quill=Part(carriage.root,"Mast_quill",V(0,-1.54f,0));quill.Rise(Silver,0,0,-1.7f,0,.16f,12);quill.Box(Dark,0,-.35f,0,.45f,.2f,.40f);Animated(quill,Joint.Quill);
            var lines=Part(rig.root,"Mast_reeving",V(0,32.38f,-1.23f));
            for(int i=0;i<4;i++)lines.Rise(Dark,(i-1.5f)*.24f,0,0,14,.044f,8);
            Animated(lines,Joint.Cable);
            var aux=Part(env,"Rig_service_yard",V(32,0,85));
            for(int i=0;i<4;i++){Clad(aux,V(-13+i*8,1.4f,11),V(5.8f,2.8f,4.2f));aux.Box(Blue,-13+i*8,1.1f,8.85f,.99f,2.1f,.11f);}
            for(int i=0;i<3;i++)aux.Rise(Zinc,-15+i*4,3,.2f,4.6f,1.88f,32);
            aux.Rise(Zinc,-11,-9,0,7,.075f,10);aux.Finish();
            var sock=Part(aux.root,"Rig_windsock",V(-11,6.9f,-9));
            for(int i=0;i<4;i++)sock.Taper(i%2==0?Red:White,V(i*.42f,-i*.075f,0),V((i+1)*.42f,-(i+1)*.075f,0),.31f-i*.046f,.31f-(i+1)*.046f,12);
            Animated(sock,Joint.Sock);
            return m.root.TransformPoint(V(-1.40f,1.98f,-.04f));
        }
        static void Tower(ProcessMesh m,float x,float z,float h,float r)
        {
            m.Rise(Cement,x,z,0,.36f,r+1,32);m.Rise(Dark,x,z,.36f,2.4f,r*1.03f,32);
            m.Rise(Silver,x,z,2.4f,h-.7f,r,32);
            m.Taper(Zinc,V(x,h-.7f,z),V(x,h,z),r,r*.25f,32);
            for(int k=1;k<=6;k++){
                float y=h*k/6.6f;
                m.Hoop(Zinc,V(x,y,z),Vector3.up,r+.38f,.20f,32);
                m.Hoop(Yellow,V(x,y+.64f,z),Vector3.up,r+.48f,.04f,32);
                m.Hoop(Yellow,V(x,y+1.0f,z),Vector3.up,r+.48f,.048f,32);
                for(int i=0;i<12;i++){
                    float a=i*Mathf.PI/6;float tx=x+Mathf.Cos(a)*(r+.48f),tz=z+Mathf.Sin(a)*(r+.48f);
                    m.Rise(Yellow,tx,tz,y,y+1,.035f,7);
                }
                m.Hoop(Zinc,V(x,y-.62f,z),Vector3.up,r+.015f,.037f,24);
            }
            m.Rise(Zinc,x-r*.6f,z-r*.92f,2,h-1,.10f);
            m.Rise(Zinc,x+r*.64f,z-r*.93f,1.2f,h*.87f,.17f);
            foreach(float edge in new[]{-.27f,.27f})m.Rise(Dark,x+r+edge,z,1,h,.034f,8);
            for(float y=1.2f;y<h;y+=.45f)m.Tube(Dark,V(x+r-.27f,y,z),V(x+r+.27f,y,z),.024f,7);
        }
        static void Cooler(Transform parent,string id,Vector3 pos,bool aFrame)
        {
            var m=Part(parent,id,pos);
            for(int s=-1;s<=1;s+=2)for(int e=-1;e<=1;e+=2)m.Box(Zinc,s*2.6f,2.34f,e*2.1f,.20f,4.6f,.20f);
            m.Box(Zinc,0,3.48f,0,5.6f,.17f,4.55f);
            for(int i=0;i<24;i++){
                float z=-2.14f+i*.185f;
                if(aFrame){m.Beam(Silver,V(-2.68f,4.1f,z),V(0,6.3f,z),.09f,.31f);m.Beam(Silver,V(0,6.3f,z),V(2.68f,4.1f,z),.09f,.31f);}
                else m.Tube(Silver,V(-2.55f,4.17f,z),V(2.55f,4.17f,z),.071f,8);
            }
            m.Tube(Silver,V(-2.7f,4.17f,-2.25f),V(-2.7f,4.17f,2.25f),.19f);
            m.Finish();Fan(m.root,id+"_axial",V(0,2.95f,0),1.51f,Joint.CoolerFan,false);
        }
        static void Pump(ProcessMesh m,float x,float z,int plate)
        {
            m.Box(Cement,x,.13f,z,2.45f,.26f,1.48f);
            m.Box(Dark,x,.31f,z,2.24f,.12f,1.22f);
            m.Tube(Blue,V(x-.95f,.74f,z),V(x-.17f,.74f,z),.29f,24);
            for(int i=0;i<10;i++){
                float a=i*2*Mathf.PI/10;
                m.Tube(Blue,V(x-.92f,.74f+.3f*Mathf.Cos(a),z+.3f*Mathf.Sin(a)),V(x-.25f,.74f+.3f*Mathf.Cos(a),z+.3f*Mathf.Sin(a)),.03f,6);
            }
            m.Box(Blue,x-.66f,1.04f,z,.37f,.22f,.28f);
            m.Tube(Yellow,V(x-.16f,.74f,z),V(x+.18f,.74f,z),.15f,16);
            m.Tube(Zinc,V(x+.18f,.74f,z),V(x+.65f,.74f,z),.34f,32);
            m.Rise(Silver,x+.45f,z,.91f,1.37f,.13f);Flange(m,V(x+.45f,1.19f,z),Vector3.up,.13f);
            m.Tube(Silver,V(x+.58f,.74f,z),V(x+1.16f,.74f,z),.13f);
            Flange(m,V(x+.84f,.74f,z),Vector3.right,.14f);
            Plate(m,plate,V(x-.53f,.52f,z-.61f));
        }
        static Vector3 Refinery(Transform env)
        {
            Road(env,"P204",7.2f);
            var plant=Part(env,"Distillation_interconnect",Vector3.zero);
            Tower(plant,ForegroundTowerX,23.7f,24,2.10f);Tower(plant,-19.42f,41.32f,19,1.52f);Tower(plant,-17.8f,60,16,1.12f);
            var rack=Part(env,"P204_supported_pipe_rack",RefineryPipeRack);
            for(int j=0;j<10;j++){
                float z=3+j*7;
                foreach(float x in new[]{4.1f,8.4f}){
                    rack.Box(Cement,x,.37f,z,.92f,.74f,1.02f);
                    rack.Box(Zinc,x,3.85f,z,.24f,7,.36f);
                    rack.Beam(Zinc,V(x,5.41f,z),V(x,6.49f,z+1.65f),.11f,.15f);
                    if(j<9)rack.Beam(Zinc,V(x,3.1f,z),V(x,5.91f,z+7),.10f,.18f);
                }
                rack.Box(Zinc,6.25f,6.27f,z,4.8f,.35f,.33f);
                rack.Box(Zinc,6.25f,4.85f,z,4.8f,.27f,.3f);
                if(j%2==0){
                    plant.Box(Zinc,-8.7f,4.7f,z+8,7.2f,.28f,2.4f);
                    Rails(plant,V(-12,4.87f,z+6.84f),V(-5.35f,4.87f,z+6.84f));
                }
            }
            for(int lane=0;lane<10;lane++){
                float x=4.45f+(lane%5)*.83f,y=lane<5?6.77f:5.29f,r=lane%3==0?.25f:.17f;
                rack.Tube(lane%4==0?White:Silver,V(x,y,-3),V(x,y,69),r,20);
                for(float z=1.45f;z<66;z+=4.1f)rack.Tube(Zinc,V(x,y,z),V(x,y,z+.062f),r+.016f,16);
            }
            rack.Finish();
            for(float z=4;z<50;z+=6){
                plant.Box(Dark,-3.67f,.045f,z,.4f,.07f,1.2f);
                for(int i=0;i<8;i++)plant.Box(Zinc,-3.67f,.088f,z-.52f+i*.15f,.39f,.01f,.025f);
            }
            GridStructure(plant,V(-18,0,21.8f),3,6,2,3.3f,2.6f);
            GridStructure(plant,V(9.2f,0,14),2,6,2,3.2f,2.7f);
            UtilityRuns(plant,V(-22,2.9f,34),3,18);UtilityRuns(plant,V(7.8f,3.25f,38),4,21);
            for(int i=0;i<4;i++){
                float x=-18+i*7.7f,z=58+i%2*5;
                plant.Rise(Silver,x,z,.4f,6.4f,1.11f,24);
                plant.Taper(Silver,V(x,6.4f,z),V(x,6.89f,z),1.11f,.37f,20);
                Clad(plant,V(x+.5f,1.65f,z+6),V(5.5f,3.25f,4.6f));
            }
            Stair(plant,V(ForegroundTowerX+.57f,0,12.5f),4.6f,6.35f,1.23f); plant.Finish();
            var pumps=Part(env,"P204_process_pumps",V(5.05f,0,14));
            Pump(pumps,0,0,1);Pump(pumps,0,3.3f,2);
            pumps.Collider(V(0,.57f,0),V(2.43f,1.1f,1.48f));pumps.Collider(V(0,.57f,3.3f),V(2.43f,1.1f,1.48f));pumps.Finish();
            var drop=Part(pumps.root,"P204_joint_droplet",V(.59f,1.146f,-.080f));
            drop.Taper(Wet,V(0,-.028f,0),V(0,.027f,0),.013f,.0055f,10);Animated(drop,Joint.Drop);
            Patch(pumps.root,"P204_local_wetting",V(.59f,.379f,-.080f),.37f);
            Cooler(env,"P204_forced_draft_cooler",V(8.75f,0,20.5f),false);
            return pumps.root.TransformPoint(V(.58f,.78f,-.13f));
        }
    }
}
