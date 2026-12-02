using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    internal static class CoastalReference
    {
        public static void Setup(int sector,Transform stage)
        {
            // A zero-tilt PTZ optical centre is 1.078 + .28 + .10 m above the rover datum.
            void Pose(float x,float z,float yaw,float pitch,float verticalFov)
            {
                var camera=new GameObject("QA:ReferenceCamera").AddComponent<Camera>();
                camera.enabled=false;camera.transform.SetParent(stage,false);camera.transform.localPosition=P(x,1.458f,z);
                camera.transform.localRotation=Quaternion.Euler(pitch,yaw,0);camera.fieldOfView=verticalFov;
                camera.nearClipPlane=.04f;camera.farClipPlane=850;
            }
            void Mark(string name,Vector3 point)
            {
                var node=new GameObject("QA:"+name).transform;node.SetParent(stage,false);node.localPosition=point;
            }
            switch(sector){
                case 8:
                    Pose(2.001f,-2.608f,-.133f,-1.581f,20.353f);
                    Mark("Left dome crown",P(-14.821f,22.7f,127));Mark("Right dome crown",P(21.398f,22.7f,127));
                    Mark("Top of left promenade bollard",P(1.839f,.821f,14.4f));Mark("Right bollard top",P(6.721f,.821f,14.4f));
                    break;
                case 9:
                    Pose(-.367f,-.765f,13.874f,-2.469f,27.882f);
                    Mark("Aircraft tail top",P(-10.726f,11.804f,68.244f));Mark("Nose gear contact",P(17.024f,.044f,68.074f));
                    Mark("Visible engine intake centre",P(7.54f,1.824f,62.604f));Mark("Jet-bridge head at aircraft",P(17.604f,5.79f,66.744f));
                    break;
                case 10:
                    Pose(2.55f,3.918f,-28.983f,-11.769f,61.49f);
                    Mark("Foreground bollard cap",P(-2.6f,.90f,6.465f));Mark("Ship bow tip",P(-25.56f,5.157f,16));
                    Mark("Nearest gantry mast apex",P(-5.987f,21f,25));Mark("Quayside road vanishing point",P(.43f,.212f,10000));
                    break;
                case 11:
                    Pose(.20f,-3.196f,18f,4.143f,28.469f);
                    Mark("Top large vessel end centre",P(2.94f,1.91f,2.65f));Mark("Lowest of four large end centres",P(2.94f,.71f,2.65f));
                    Mark("Top of stainless return elbow",P(3.484f,2.401f,2.35f));Mark("Blue motor centre",P(4.20f,.48f,1.478f)+CoastalEnvironments.MotorSkidOffset);
                    break;
                case 12:
                    Pose(.51f,17.26575f,71.23355f,11.804f,58.353f);
                    Mark("Clarifier pivot housing",P(10.035f,.255f,16.7f));
                    // These are on the actual handrail and near rim crest at the sectors picked on the reference.
                    // The supplied rim point is on the concrete crest, between the inner water edge and outer face.
                    Mark("Near yellow handrail bend",P(1.4181f,1.015f,18.9001f));
                    Mark("Left extremity of the basin inner rim",P(2.42235f,.567f,20.2999f));
                    Mark("Right building upper left",P(32.2464f,5.40f,4.5864f));
                    break;
            }
        }
    }
}
