using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;
using Joint=TatweerXR.Gitex.ProcessMotion.Joint;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        static void HoodPanel(ProcessMesh m,float z)
        {
            Vector3 a=V(-.34f,.85f,z-.63f),b=V(.64f,2.16f,z-.63f),c=V(.64f,2.16f,z+.63f),d=V(-.34f,.85f,z+.63f);
            m.Quad(Skin,d,c,b,a);m.Quad(Dark,a,b,c,d);
            m.Beam(Silver,a,b,.048f,.045f);m.Beam(Silver,d,c,.048f,.045f);
            Vector3 p=(a+b+c+d)*.25f+V(-.06f,0,0);
            m.Beam(Dark,p+V(-.05f,.05f,-.11f),p+V(-.05f,.05f,.11f),.026f,.035f);
            for(int j=-1;j<=1;j+=2)m.Beam(Dark,p+V(.02f,0,j*.11f),p+V(-.05f,.05f,j*.11f),.024f,.03f);
        }
        static Vector3 Potline(Transform env)
        {
            var hall=Part(env,"POT07_potroom_structure",V(1.8f,0,-1),-22);
            hall.Box("epoxy_floor",0,.017f,30,19,.033f,88);
            hall.Box(Yellow,-.33f,.038f,30,.16f,.006f,85);
            hall.Box(Yellow,-5.45f,.038f,30,.1f,.006f,85);
            hall.Box(White,0,11.95f,30,19,.27f,88);
            // Continue the potroom beyond the near bays. The floor stripe, rails and roof lights share a visible, distant convergence.
            hall.Box("epoxy_floor",0,.017f,124,19,.033f,104);
            hall.Box(Yellow,-.33f,.038f,124,.16f,.006f,104);
            hall.Box(Yellow,-5.45f,.038f,124,.10f,.006f,104);
            hall.Box(White,0,11.95f,124,19,.27f,104);
            for(int side=-1;side<=1;side+=2){
                hall.Box(White,side*9.1f,5.9f,124,.20f,11.8f,104);
                hall.Box(Dark,side*8.53f,7.56f,124,.55f,.71f,104);
            }
            hall.Box(White,-6.3f,5.9f,175.8f,5.8f,11.8f,.3f);
            hall.Box(White,5.45f,5.9f,175.8f,7.5f,11.8f,.3f);
            hall.Box(Zinc,-.85f,8.75f,175.8f,5.1f,6.1f,.3f);
            hall.Box(Dark,-.85f,2.85f,176.2f,5.1f,5.7f,.21f);
            for(int bay=12;bay<=29;bay++){
                float z=bay*6;
                hall.Box(Zinc,0,10.62f,z,17.3f,.18f,.24f);
                hall.Box(Zinc,-8.51f,5.94f,z,.24f,11.72f,.44f);
                hall.Box(Zinc,8.51f,5.94f,z,.24f,11.72f,.44f);
                hall.Box("emissive_white",-2.4f,10.44f,z,1.05f,.08f,.25f);
            }
            for(int i=11;i<32;i++){
                float z=i*5.4f+3;
                hall.Box(Dark,4.1f,.57f,z,4.0f,.95f,5.06f);
                hall.Box(Skin,V(2.89f,1.49f,z),V(.10f,1.7f,4.99f),Quaternion.Euler(0,0,-37));
                hall.Box(Skin,4.3f,1.47f,z,2.4f,1.32f,5.03f);
                hall.Box(Zinc,4.29f,4.65f,z,2.18f,.31f,5.32f);
                hall.Box(Dark,3.65f,3.46f,z,.34f,2.85f,.42f);
            }
            for(int z=-9;z<69;z+=6)for(int lane=0;lane<5;lane++){
                hall.Box("emissive_white",-6.4f+3.2f*lane,11.80f,z+1.4f,1.6f,.025f,2.1f);
            }
            for(int side=-1;side<=1;side+=2){
                hall.Box(White,side*9.1f,3.55f,30,.20f,7.1f,88);
                hall.Box(Windows,side*9.1f,8.53f,30,.16f,2.9f,88);
                hall.Box(White,side*9.1f,10.83f,30,.21f,1.72f,88);
                hall.Box(Dark,side*8.53f,7.56f,30,.55f,.71f,88);
                hall.Box(Silver,side*8.53f,7.96f,30,.14f,.13f,88);
                hall.Box(Zinc,side*8.72f,9.86f,30,.27f,.20f,88);
                hall.Box(Zinc,side*8.72f,7.14f,30,.27f,.20f,88);
                hall.Box(Zinc,side*9.00f,8.54f,30,.17f,.09f,88);
            }
            for(int i=-2;i<=11;i++){
                float z=i*6;
                for(int side=-1;side<=1;side+=2){
                    hall.Box(Cement,side*8.51f,.32f,z,.87f,.64f,.88f);
                    hall.Box(Zinc,side*8.51f,5.94f,z,.24f,11.72f,.44f);
                    hall.Beam(Zinc,V(side*8.51f,9.5f,z),V(side*5.70f,11.46f,z),.13f,.26f);
                    hall.Box(Zinc,side*9.00f,8.51f,z-3.0f,.2f,2.9f,.09f);
                }
                hall.Box(Zinc,0,10.62f,z,17.3f,.18f,.24f);hall.Box(Zinc,0,11.63f,z,17.3f,.17f,.27f);
                for(int j=0;j<12;j++)hall.Beam(Zinc,V(-8.5f+j*1.42f,j%2==0?10.72f:11.52f,z),V(-8.5f+(j+1)*1.42f,j%2==0?11.52f:10.72f,z),.113f,.12f);
                hall.Box("emissive_white",-2.4f,10.44f,z,1.05f,.08f,.25f);
            }
            for(int i=0;i<8;i++)hall.Box(Silver,-7.6f+i*2.1f,11.62f,30,.10f,.12f,87);
            // Remain open to side daylight through clerestory glazing and gaps in the pot service galleries.
            hall.Finish();
            // Lamps use baked-looking emissive housings with a small set of runtime fixtures for the closed roof.
            for(int i=0;i<4;i++){
                var lamp=new GameObject("Potroom high bay "+(i+1));lamp.transform.SetParent(hall.root,false);
                lamp.transform.localPosition=V(.5f,8.7f,1+i*13);lamp.transform.localRotation=Quaternion.Euler(90,0,0);
                var l=lamp.AddComponent<Light>(); l.type=LightType.Spot;l.color=new Color(1,.93f,.82f);l.intensity=5.2f;l.range=22;l.spotAngle=112;l.shadows=LightShadows.None;
            }
            Vector3 focus=Vector3.zero;
            for(int i=-1;i<=10;i++){
                float z=i*5.4f+3f;
                var unit=Part(hall.root,"POT_cell_"+(i+5).ToString("00"),V(2.38f,0,z));
                unit.Box(Cement,1.43f,.16f,0,4.10f,.32f,5.15f);
                unit.Box(Dark,1.43f,.55f,0,3.95f,.47f,4.94f);
                unit.Box(Zinc,.03f,.81f,0,.76f,.15f,5.01f);
                unit.Box(Skin,1.97f,1.41f,0,2.46f,1.27f,5.10f);
                unit.Box(Dark,.66f,1.49f,0,.09f,1.34f,5.08f);
                for(int panel=0;panel<4;panel++){
                    float pz=-1.92f+panel*1.28f;
                    if(i==2&&panel==1){
                        var loose=Part(unit.root,"POT07_inspection_hood",V(0,0,pz));
                        HoodPanel(loose,0);Animated(loose,Joint.MisalignedHood);
                        focus=loose.root.TransformPoint(V(-.12f,1.2f,-.48f));
                    }else HoodPanel(unit,pz);
                }
                for(int t=0;t<3;t++){
                    float pz=-1.70f+t*1.69f;
                    unit.Box(Dark,1.25f,2.43f,pz,.50f,1.08f,.52f);
                    unit.Box(Silver,1.25f,3.44f,pz,.25f,1.25f,.32f);
                    unit.Box(Zinc,1.25f,4.22f,pz,.41f,.32f,.46f);
                    unit.Box(Dark,2.75f,3.10f,pz,.44f,2.74f,.42f);
                }
                unit.Box(Zinc,1.91f,4.65f,0,2.18f,.31f,5.32f);
                Rails(unit,V(.86f,4.83f,-2.58f),V(.86f,4.83f,2.59f));
                if(i>=1&&i<=3){
                    // Plate faces the robot side of the aisle and remains clear of the loose hoods.
                    var sign=Part(unit.root,"POT_"+(i+5)+"_identification",V(-.39f,.63f,-1.8f),90);
                    Plate(sign,i==2?7:i==1?8:9,Vector3.zero,.68f);sign.Finish();
                }
                unit.Collider(V(1.52f,1.1f,0),V(3.79f,2.2f,5.1f));unit.Finish();
            }
            var crane=Part(hall.root,"POT07_bridge_crane",V(0,8.06f,PotBridgeZ));
            for(int side=-1;side<=1;side+=2){
                crane.Box(Yellow,0,.64f,side*.70f,16.95f,1.11f,.37f);
                crane.Box(Dark,0,1.225f,side*.70f,16.88f,.07f,.12f);
                crane.Box(Yellow,side*8.44f,.20f,0,.51f,.46f,3.21f);
                for(int e=-1;e<=1;e+=2)crane.Tube(Dark,V(side*8.44f-.14f,.10f,e*1.08f),V(side*8.44f+.14f,.10f,e*1.08f),.23f,14);
            }
            crane.Box(Yellow,-6.6f,.06f,-1.15f,1.33f,1.49f,1.19f);
            crane.Box(Windows,-6.6f,.29f,-1.77f,1.11f,.70f,.05f);
            Animated(crane,Joint.Bridge);
            var trolley=Part(crane.root,"POT07_cross_travel_trolley",V(PotTrolleyX,1.29f,0));
            trolley.Box(Dark,0,.15f,0,1.78f,.29f,1.66f);
            trolley.Tube(Yellow,V(-.66f,.48f,0),V(.66f,.48f,0),.28f,20);
            for(int e=-1;e<=1;e+=2)trolley.Rise(Dark,e*.27f,0,PotBlockY-.01f,.24f,.036f,8);
            trolley.Box(Yellow,0,PotBlockY,0,.87f,.66f,.54f);
            trolley.Box(Dark,0,PotBlockY,0-.278f,.55f,.40f,.025f);
            for(int i=-1;i<=1;i+=2)trolley.Box(Yellow,i*.22f,PotBlockY,-.304f,.036f,.40f,.026f);
            trolley.Hoop(Dark,V(0,PotBlockY-.45f,0),Vector3.forward,.17f,.041f,16);
            Animated(trolley,Joint.Trolley);
            var hook=env.Find("QA:Overhead crane hook block");if(hook)hook.SetParent(trolley.root,true);
            var girder=env.Find("QA:Bridge girder right end");if(girder)girder.SetParent(crane.root,true);
            return focus;
        }
    }
}
