using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        // Coordinates are endpoints on the authored solid, its wheel axis or its surveyed lane edge.
        // The potroom's point is a distant point on the longitudinal aisle, approximating its direction at infinity.
        static void InstallReferenceMarkers(int sector,Transform parent)
        {
            Vector3 position,rotation; float fov;
            switch(sector){
                case 1:position=V(-.79f,.92f,-.85f);rotation=V(-11.31f,4,0);fov=37.30f;break;
                case 2:position=V(-.87f,.92f,-2.98f);rotation=V(-10.66f,1.04f,0);fov=37.27f;break;
                case 4:position=V(-4,.92f,-10);rotation=V(-10.04f,-15.98f,0);fov=42.49f;break;
                case 5:position=V(-3.221f,.92f,.075f);rotation=V(-9.081f,5.356f,0);fov=57.912f;break;
                case 6:position=V(-4.049f,.92f,-2.936f);rotation=V(-10.694f,-4.645f,0);fov=47.695f;break;
                case 7:position=V(-4.467f,.92f,-5.353f);rotation=V(-7.951f,13.631f,0);fov=51.361f;break;
                default:return;
            }
            var reference=new GameObject("QA:ReferenceCamera").AddComponent<Camera>();
            reference.enabled=false;reference.transform.SetParent(parent,false);reference.transform.localPosition=position;
            reference.transform.localEulerAngles=rotation;reference.fieldOfView=fov;
            void Mark(string name,Vector3 point) {
                var t=new GameObject("QA:"+name).transform;t.SetParent(parent,false);t.localPosition=point;
            }
            Vector3 At(Vector3 o,float yaw,Vector3 p) => o+Quaternion.Euler(0,yaw,0)*p;
            switch(sector){
                case 1:
                    Vector3 w=V(-2.25f,0,6.25f);
                    Mark("Top handwheel hub",w+V(0,2.98f,-.14f));
                    Mark("Left gauge face",w+V(-1.40f,1.98f,-.055f));
                    Mark("Rightmost red handwheel hub",w+V(.79f,1.86f,-.11f));
                    Mark("Mast crown",V(32,48.795f,85));break;
                case 2:
                    Mark("Top of left tower",V(-19.42f,19,41.32f));
                    Mark("Main foreground tower base",V(ForegroundTowerX,.36f,21.6f));
                    Mark("Top of rack column nearest right",RefineryPipeRack+V(4.1f,7.35f,10));
                    Mark("Yellow lane edge at bottom",At(RefineryRoadStart,-28,V(-3.25f,.036f,3.05f)));break;
                case 4:
                    Vector3 h=BoilerHouse;
                    Mark("Top of striped stack",V(4.32f,27.025f,40.21f));
                    Mark("Top left corner of grey enclosure",At(h,30,V(-3.15f,16.43f,-3.085f)));
                    Mark("Crown of pipe elbow beside enclosure",At(h,30,SteamElbow+V(-.60f,.42f,0)));
                    Mark("Tall lamp head on right",V(13.37f,7.42f,41.56f));break;
                case 5:
                    Vector3 inlet=GasIntake,gt=V(-7,0,22);
                    Mark("Front intake bank upper left",At(inlet,GasIntakeYaw,V(-3.715f,6.80f,-2.7f)));
                    Mark("Front intake bank lower right",At(inlet,GasIntakeYaw,V(3.715f,1.82f,-2.7f)));
                    Mark("Tall stack red crown",At(gt,45,Exhaust1+Vector3.up*17.8f));
                    Mark("Second stack red crown",At(gt,45,Exhaust2+Vector3.up*16.22f));break;
                case 6:
                    Vector3 d=EngineHouse;
                    Mark("First stack crown",At(d,DieselHouseYaw,V(-4.7f+SilencerOffsetX,11.8f,2.8f)));
                    Mark("Left end of blue radiator bank",At(d,DieselHouseYaw,RadiatorOffset+V(-5.27f,1.94f,-2.69f)));
                    Mark("Right-hand bank end",At(d,DieselHouseYaw,RadiatorOffset+V(17.57f,.26f,-2.69f)));
                    Mark("Right storage tank top",DieselTankYard+V(6.65f,7.1f,3.75f));break;
                case 7:
                    Vector3 hall=V(1.8f,0,-1);
                    Mark("Overhead crane hook block",At(hall,-22,V(PotTrolleyX,8.06f+1.29f+PotBlockY,PotBridgeZ)));
                    Mark("Bridge girder right end",At(hall,-22,V(8.475f,9.25f,PotBridgeZ-.70f)));
                    Mark("Potline aisle vanishing point",At(hall,-22,V(0,.92f,500)));
                    Mark("Near pot hood upper edge at right",At(hall,-22,V(3.02f,2.16f,1.14f)));break;
            }
        }
    }
}
