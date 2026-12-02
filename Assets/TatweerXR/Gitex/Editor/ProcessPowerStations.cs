using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;
using Joint=TatweerXR.Gitex.ProcessMotion.Joint;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        static void GridStructure(ProcessMesh m,Vector3 o,int nx,int nz,int floors,float span,float level)
        {
            for(int i=0;i<=nx;i++)for(int j=0;j<=nz;j++){
                float x=o.x+i*span,z=o.z+j*span;
                m.Box(Cement,x,.27f,z,.87f,.54f,.92f);
                m.Box(Zinc,x,level*floors*.5f,z,.21f,level*floors,.28f);
                for(int f=1;f<=floors;f++){
                    float y=level*f;
                    if(i<nx){
                        m.Box(Zinc,x+span*.5f,y,z,span,.33f,.18f);
                        if(j==0 || j==nz)m.Beam(Zinc,V(x,y-level,z),V(x+span,y,z),.11f,.13f);
                    }
                    if(j<nz){
                        m.Box(Zinc,x,y,z+span*.5f,.16f,.29f,span);
                        if(i==0 || i==nx)m.Beam(Zinc,V(x,y-level,z),V(x,y,z+span),.10f,.12f);
                    }
                }
            }
        }
        static void BandedPipe(ProcessMesh m,Vector3 a,Vector3 b,float r)
        {
            m.Tube(Silver,a,b,r,28);Vector3 axis=(b-a).normalized;
            for(float s=.33f;s<(b-a).magnitude-.08f;s+=1.2f){
                Vector3 p=a+axis*s;m.Tube(Zinc,p,p+axis*.032f,r+.012f,24);
            }
        }
        static void RoundedCorner(ProcessMesh m,Vector3 start,Vector3 corner,Vector3 end,float radius)
        {
            Vector3 prev=start;
            for(int i=1;i<=6;i++){
                float t=i/6f;
                Vector3 next=(1-t)*(1-t)*start+2*(1-t)*t*corner+t*t*end;
                m.Tube(Silver,prev,next,radius,20);prev=next;
            }
        }
        static void LightPole(ProcessMesh m,float x,float z,float height)
        {
            m.Rise(Zinc,x,z,.12f,height,.087f,12);
            m.Beam(Zinc,V(x,height-.2f,z),V(x-.76f,height+.22f,z),.07f,.075f);
            m.Box(Dark,x-.86f,height+.22f,z,.60f,.11f,.22f);
            m.Box(White,x-.86f,height+.151f,z,.49f,.023f,.19f);
        }
        static Vector3 Steam(Transform env)
        {
            Road(env,"ST03",8.5f);
            var house=Part(env,"ST03_boiler_and_gallery",BoilerHouse,30);
            GridStructure(house,V(-3.5f,0,-2.8f),2,2,4,3.9f,3.4f);
            Clad(house,V(1.3f,13.48f,1.2f),V(8.9f,5.9f,8.57f));
            Clad(house,V(5.9f,4.55f,18),V(7.4f,8.85f,26));
            Clad(house,V(.62f,6.32f,2.6f),V(3.84f,8.22f,3.48f));
            for(int i=0;i<4;i++){
                float x=-2.65f+i*1.50f;house.Rise(Silver,x,1.5f,.42f,8.95f,.28f,18);
                house.Tube(Zinc,V(x,.78f,1.5f),V(x,.78f,-1.42f),.23f,14);
            }
            for(int i=0;i<3;i++){
                float y=i*3.4f;
                house.Box(Zinc,-3.26f,y+3.27f,-.18f,3.3f,.14f,6.7f);
                Rails(house,V(-4.8f,y+3.37f,-3.51f),V(-1.71f,y+3.37f,-3.51f));
                house.Box(Zinc,-4.82f,y+3.30f,-.18f,.19f,.36f,6.7f); Stair(house,V(-5.05f,y,-2.9f),3.4f,4.87f,1.43f);
                house.Box(Zinc,-4.95f,y+3.38f,2.7f,2,.16f,1.6f);
                Rails(house,V(-5.9f,y+3.47f,2.0f),V(-5.9f,y+3.47f,3.45f));
                for(int j=0;j<18;j++)house.Box(Zinc,-3.93f,y+3.37f,-3+j*.31f,.68f,.12f,.06f);
                Rails(house,V(-4.15f,y+3.50f,-3),V(-4.15f,y+3.50f,2.7f));
            }
            for(int i=0;i<3;i++){float z=SteamElbow.z+i*2.2f, x=SteamElbow.x+i*.78f, y=SteamElbow.y-i*1.35f;
                BandedPipe(house,V(4,y,z),V(x-.6f,y,z),.42f);
                RoundedCorner(house,V(x-.60f,y,z),V(x,y,z),V(x,y-.60f,z),.42f);
                BandedPipe(house,V(x,y-.60f,z),V(x,2.6f,z),.42f);
                RoundedCorner(house,V(x,2.6f,z),V(x,2.0f,z),V(x,2,z+.6f),.42f);
                BandedPipe(house,V(x,2,z+.6f),V(x,2,z+10),.42f);
            }
            for(float z=7;z<30;z+=2.85f)house.Box(Dark,9.65f,5.7f,z,.04f,1.2f,1.7f);
            UtilityRuns(house,V(-12.3f,1.62f,-3.8f),3,10); house.Finish();
            var stack=Part(env,"ST03_single_flue",V(4.32f,0,40.21f));Stack(stack,0,0,0,27,1.05f);stack.Finish();
            var pipe=Part(env,"ST03_insulation_gallery",V(-3.50f,0,12.6f),-14);
            pipe.Box(Cement,0,.13f,0,1.95f,.26f,4.7f);
            for(int s=-1;s<=1;s+=2){pipe.Box(Zinc,0,.86f,s*1.66f,.30f,1.24f,.26f);pipe.Box(Dark,0,1.47f,s*1.66f,.89f,.12f,.34f);}
            // A continuous enclosed surface stays beneath both inspection covers in every state.
            pipe.Tube(Dark,V(0,1.95f,-2.15f),V(0,1.95f,2.15f),.439f,40);
            BandedPipe(pipe,V(0,1.95f,-2.13f),V(0,1.95f,-.44f),.465f);
            BandedPipe(pipe,V(0,1.95f,.44f),V(0,1.95f,2.13f),.465f);
            Plate(pipe,3,V(.13f,1.24f,-1.74f));
            pipe.Collider(V(0,1.3f,0),V(.90f,2.14f,4.20f));pipe.Finish();
            var cover=Part(pipe.root,"ST03_jacket_sleeve",V(0,1.95f,0));
            cover.Tube(Silver,V(0,0,-.45f),V(0,0,.45f),.472f,40);Flange(cover,V(0,0,-.44f),Vector3.forward,.34f,false);
            Animated(cover,Joint.LooseCover);
            var lights=Part(env,"ST03_road_lamps",Vector3.zero);
            for(int i=0;i<4;i++)LightPole(lights,14.23f,41.56f+12*i,7.2f);lights.Finish();
            Cooler(env,"ST03_A_frame_condenser",V(-4.65f,0,24.4f),true);
            return pipe.root.TransformPoint(V(.39f,1.96f,-.46f));
        }
        static void Louvres(ProcessMesh m,Vector3 face,float w,float h,int shelves,int bays,bool deep=false)
        {
            m.Box(Dark,face.x,face.y,face.z+.25f,w,h,.38f);
            for(int b=0;b<=bays;b++)m.Box(Zinc,face.x-w*.5f+b*w/bays,face.y,face.z-.13f,.092f,h+.22f,.67f);
            for(int i=0;i<shelves;i++){
                Vector3 center=face+V(0,(i+.5f)*h/shelves-h*.5f,-.15f);
                m.Box(deep?Skin:Zinc,center,V(w,.072f,deep?.84f:.37f),Quaternion.Euler(-19,0,0));
            }
            m.Box(Silver,face.x,face.y+h*.5f+.04f,face.z-.15f,w+.24f,.14f,.75f);
            m.Box(Silver,face.x,face.y-h*.5f-.04f,face.z-.15f,w+.24f,.14f,.75f);
        }
        static Vector3 Turbine(Transform env)
        {
            Road(env,"GT02",8.4f);
            var intake=Part(env,"GT02_filter_house",GasIntake,GasIntakeYaw);
            intake.Box(Cement,0,.18f,0,8.40f,.36f,5.86f);
            Clad(intake,V(0,3.75f,.18f),V(7.9f,6.83f,4.68f));
            Louvres(intake,V(0,4.32f,-2.26f),7.43f,4.88f,10,4,true);
            intake.Box(White,-2.71f,1.04f,-2.22f,.92f,1.27f,.17f);
            intake.Box(Dark,-2.42f,1.02f,-2.32f,.07f,.06f,.07f);
            Plate(intake,4,V(2.96f,1.65f,-2.35f),.61f);
            for(int i=0;i<4;i++){
                float x=-3.5f+i*2.34f;intake.Rise(Yellow,x,-2.85f,.2f,1.04f,.072f);
                intake.Rise(Black,x,-2.85f,.62f,.83f,.073f);
            }
            intake.Collider(V(0,3.5f,0),V(7.9f,6.9f,4.58f));intake.Finish();
            var rag=Part(intake.root,"GT02_lodged_filter_debris",V(2.66f,2.79f,-2.84f));
            Vector3 a=V(-.41f,.18f,.09f),b=V(-.22f,-.22f,0),c=V(.26f,-.16f,-.06f),d=V(.39f,.29f,.07f);
            rag.Quad("fabric_cap_white",a,b,c,d);rag.Quad("fabric_cap_white",d,c,b,a);
            rag.Quad("fabric_cap_white",a,d,V(.25f,.37f,.26f),V(-.22f,.26f,.24f));Animated(rag,Joint.LodgedFabric);
            Gauge(intake.root,"GT02_differential_101mm",V(2.90f,1.42f,-2.38f),false);
            Fan(intake.root,"GT02_auxiliary_ventilation",V(-1.70f,1.05f,-2.36f),.57f,Joint.VentFan,true);
            var plant=Part(env,"GT02_HRSG_and_package",V(-7,0,22),45);
            Clad(plant,V(2.0f,2.7f,2.80f),V(9.8f,4.95f,11.75f));
            GridStructure(plant,V(5.2f,0,7.4f),2,2,3,3.45f,3.89f);
            Clad(plant,V(8.62f,6.8f,10.85f),V(6.4f,8.45f,6.22f));
            Stack(plant,Exhaust1.x,Exhaust1.z,0,17.8f,.74f);Stack(plant,Exhaust2.x,Exhaust2.z,0,16.22f,.76f);
            for(int i=0;i<4;i++){float x=5.24f+i*1.22f;BandedPipe(plant,V(x,.65f,3.2f),V(x,3.93f,3.2f),.19f); BandedPipe(plant,V(x,3.93f,3.2f),V(x,3.93f,8.6f),.19f);}
            UtilityRuns(plant,V(1.2f,1.9f,4.1f),3,13.2f);
            plant.Box(Skin,8.63f,10.62f,10.85f,6.78f,.42f,6.65f);
            for(int deck=1;deck<=3;deck++){
                float y=deck*3.75f;
                plant.Box(Zinc,8.61f,y,7.53f,7.04f,.20f,1.81f);
                Rails(plant,V(5.27f,y+.12f,6.75f),V(11.98f,y+.12f,6.75f));
            }
            Rails(plant,V(5.2f,11.8f,7.4f),V(12.1f,11.8f,7.4f)); plant.Finish();
            var scenery=Part(env,"GT02_distant_foothills",V(31,0,114));
            for(int i=0;i<17;i++){float x=-46+i*6.8f;float h=5.4f+Mathf.PerlinNoise(i*.37f,.2f)*10.3f;
                scenery.Taper("sandstone",V(x,0,(i%3)*2),V(x+1.6f,h,(i%3)*2+2),12.5f,.28f,7);}
            scenery.Finish();
            return intake.root.TransformPoint(V(2.82f,2.64f,-2.71f));
        }
        static void Radiator(ProcessMesh m,float x,float z,bool active)
        {
            m.Box(Cement,x,.13f,z,2.84f,.26f,1.2f);m.Box(Dark,x,1.10f,z,2.77f,1.69f,.83f);
            for(int i=0;i<25;i++)m.Box(Blue,x-1.27f+i*.106f,1.11f,z-.437f,.052f,1.46f,.052f);
            for(int i=0;i<3;i++)m.Box(Zinc,x, .39f+i*.74f,z-.46f,2.72f,.08f,.07f);
            foreach(float s in new[]{-1,1}){
                m.Box(Zinc,x+s*1.37f,1.10f,z-.47f,.083f,1.7f,.084f);
                BandedPipe(m,V(x+s*1.31f,.26f,z+.51f),V(x+s*1.31f,2.03f,z+.51f),.10f);
            }
            if(!active)return;
            Plate(m,5,V(x+1.02f,1.58f,z-.53f),.58f);
            m.Box(Dark,x,.30f,z-.83f,1.55f,.06f,.63f);
            for(int s=-1;s<=1;s+=2){
                m.Box(Silver,x+s*.76f,.365f,z-.83f,.034f,.125f,.63f);
                m.Box(Silver,x,.365f,z-.83f+s*.30f,1.52f,.125f,.032f);
            }
        }
        static Vector3 Diesel(Transform env)
        {
            Road(env,"DG03",7.4f);
            // The station runs away from the left corner across the photograph.
            var m=Part(env,"DG03_engine_house",EngineHouse,DieselHouseYaw);
            Clad(m,V(7,3.65f,3.50f),V(28,7.3f,8.6f));
            m.Collider(V(7,3.65f,3.50f),V(28,7.3f,8.6f));
            for(int j=0;j<7;j++){
                float x=-4.7f+j*3.65f+SilencerOffsetX;
                m.Box(Silver,x,7.47f,2.8f,1.28f,.26f,1.28f);
                Stack(m,x,2.8f,7.6f,4.2f,.27f,false);
                m.Rise(Silver,x,2.8f,8.1f,10.1f,.39f,20);
                m.Rise(Dark,x,2.8f,11.62f,11.73f,.32f,24);
                Louvres(m,V(x-SilencerOffsetX,4.35f,-.89f),3.02f,1.86f,8,1);
            }
            Rails(m,V(-6.9f,7.42f,-.7f),V(20.9f,7.42f,-.7f));
            m.Box(White,-6,1.81f,-.84f,1.5f,3.15f,.13f);
            m.Finish();
            // A single rig locates both radiator banks, their tray, fan, labels, inspection point and corresponding headers.
            var bank=Part(m.root,"DG03_cooling_bank",RadiatorOffset);
            UtilityRuns(bank,V(-5.05f,.53f,-1.65f),2,18.7f);
            for(int j=0;j<7;j++){
                float x=-5.71f+j*3.65f;
                BandedPipe(bank,V(x,.22f,-3.04f),V(x,2.12f,-3.04f),.098f);
                RoundedCorner(bank,V(x,2.12f,-3.04f),V(x,2.43f,-3.04f),V(x,2.43f,-2.73f),.098f);
                BandedPipe(bank,V(x,2.43f,-2.73f),V(x,2.43f,-.91f-RadiatorOffset.z),.098f);
                Radiator(bank,-3.9f+j*3.35f,-2.25f,j==2);
            }
            Plate(bank,6,V(6.2f,1.62f,-2.77f),.49f);bank.Finish();
            Vector3 target=V(2.80f,.38f,-3.08f);
            Fan(bank.root,"DG03_external_radiator",V(2.67f,1.10f,-2.83f),.59f,Joint.RadiatorFan,true);
            Fan(bank.root,"DG04_external_radiator",V(6.15f,1.10f,-2.83f),.59f,Joint.StandbyLamp,true);
            var lamp=Part(bank.root,"DG03_rundown_indicator",V(3.78f,1.14f,-2.80f)); Plate(lamp,10,Vector3.zero,.50f);Animated(lamp,Joint.RunLamp);
            var ready=Part(bank.root,"DG03_ready_indicator",V(3.78f,1.14f,-2.80f));Plate(ready,11,Vector3.zero,.50f);Animated(ready,Joint.StandbyLamp);
            Patch(bank.root,"DG03_tray",V(2.8f,.336f,-3.11f),.35f);
            var tanks=Part(env,"DG03_bulk_storage",DieselTankYard);
            for(int i=0;i<2;i++){
                float x=i*6.65f,z=i*3.75f;
                tanks.Rise(Cement,x,z,0,.31f,3.18f,32);tanks.Rise(White,x,z,.31f,6.6f,2.94f,40);
                tanks.Taper(Skin,V(x,6.6f,z),V(x,7.1f,z),2.95f,.26f,40);
                tanks.Hoop(Yellow,V(x,7.37f,z),Vector3.up,2.84f,.045f,40);
                for(int j=0;j<16;j++){float a=j*Mathf.PI/8;tanks.Rise(Yellow,x+Mathf.Cos(a)*2.84f,z+Mathf.Sin(a)*2.84f,6.65f,7.36f,.032f,6);}
            }
            tanks.Finish();return bank.root.TransformPoint(target);
        }
    }
}
