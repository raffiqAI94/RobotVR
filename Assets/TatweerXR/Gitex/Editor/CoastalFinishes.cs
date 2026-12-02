using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        const string Stainless="ro_satin_inox", Shell="ro_polyurethane", Jacket="ro_cast_blue", Frame="ro_galvanized", Floor="ro_polished_floor";
        static void Finishes()
        {
            Finish(Stainless,new Color(.73f,.76f,.78f),.48f,.74f);
            Finish(Shell,new Color(.96f,.89f,.74f),.04f,.63f);
            Finish(Jacket,new Color(.12f,.33f,.51f),.23f,.51f);
            Finish(Frame,new Color(.48f,.53f,.55f),.32f,.45f);
            Finish("coastal_roof",new Color(.67f,.69f,.67f),.1f,.26f);
            Finish("coastal_light",new Color(.98f,.91f,.76f),.03f,.4f);
            SurfaceColor(Floor,"concrete",new Color(.90f,.85f,.78f),.10f,.74f);
        }
        static void Finish(string name,Color tint,float metal,float smooth)
        {
            string path="Assets/TatweerXR/Gitex/CoastalAssets/"+name+".mat";
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!mat){mat=new Material(Shader.Find("Universal Render Pipeline/Lit"));AssetDatabase.CreateAsset(mat,path);}
            mat.SetColor("_BaseColor",tint);mat.SetFloat("_Metallic",metal);mat.SetFloat("_Smoothness",smooth);
            if(name=="coastal_light"){mat.EnableKeyword("_EMISSION");mat.SetColor("_EmissionColor",tint*1.65f);}
            EditorUtility.SetDirty(mat);
        }
        static void ROInterior(Transform stage)
        {
            var shell=new CoastalMesh(stage,"ro_architecture","Roof sheeting, cable ladder and exit",Vector3.zero);
            for(int j=0;j<95;j++){
                float x=-5.4f+j*.155f;
                shell.Box("coastal_roof",P(x,5.79f,22),P(.058f,.059f,56.5f));
            }
            for(int j=0;j<19;j++){
                float z=-3+j*2.8f;
                shell.Beam(Frame,P(-4.9f,5.64f,z),P(9.35f,5.64f,z),.082f,.15f);
                shell.Tube("coastal_light",P(-.8f,5.10f,z),P(-.8f,5.14f,z),.15f,18);
            }
            for(int side=0;side<2;side++){
                float x=1.05f+side*.37f;
                shell.Box(Frame,P(x,4.78f,22),P(.038f,.11f,56));
            }
            for(int j=0;j<115;j++)shell.Box(Frame,P(1.235f,4.735f,-5+j*.49f),P(.42f,.03f,.035f));
            // A framed exit, visible sea through its opening and daylight around the perimeter.
            shell.Box("aluminium_cladding",P(-4.66f,2.79f,49.7f),P(1.3f,5.59f,.10f));
            shell.Box("aluminium_cladding",P(6.31f,2.79f,49.7f),P(6.58f,5.59f,.10f));
            shell.Box("aluminium_cladding",P(-.49f,4.89f,49.7f),P(7.18f,1.39f,.10f));
            foreach(float x in new[]{-3.81f,2.9f})shell.Box(Yellow,P(x,2.10f,49.55f),P(.21f,4.21f,.26f));
            shell.Box(Yellow,P(-.45f,4.12f,49.55f),P(6.9f,.25f,.26f));
            for(int j=0;j<16;j++)shell.Box(Dark,P(2,.038f,-5+j*3.7f),P(15,.003f,.012f));
            for(int j=0;j<3;j++)shell.Box(Dark,P(-3.4f+j*4.8f,.038f,22),P(.014f,.003f,56));
            shell.Freeze();
            for(int i=0;i<2;i++){
                var lamp=new GameObject("High bay diffuse skylight").AddComponent<Light>();
                lamp.transform.SetParent(stage,false);lamp.transform.localPosition=P(1.4f,3.65f,2.3f+i*8.1f);
                lamp.type=LightType.Point;lamp.range=8;lamp.intensity=2.3f;lamp.color=new Color(.95f,.97f,1);lamp.shadows=LightShadows.None;
            }
        }
        static void Machinery(CoastalMesh rack,CoastalMesh drive)
        {
            // Two lower headers with distinct wet/dry fittings, curved floor return, supporting shoes, and cast motor feet.
            for(int i=0;i<2;i++){
                float x=2.90f+i*1.05f;
                rack.Tube(Stainless,P(x,.41f,-.13f),P(x,.41f,6.86f),.071f,20);
                rack.Tube(Stainless,P(x,.41f,-.13f),P(3.84f,.41f,-.13f),.071f,20);
                for(int j=0;j<3;j++)rack.Tube(Jacket,P(x,.41f,1.02f+j*2.21f),P(x,.41f,1.085f+j*2.21f),.085f,20);
            }
            rack.Box(Ground,P(3.84f,.165f,-.30f),P(.63f,.29f,.58f));
            rack.Box(Frame,P(3.84f,.323f,-.30f),P(.37f,.035f,.36f));
            for(int s=-1;s<=1;s+=2)rack.Beam(Frame,P(3.84f+s*.11f,.34f,-.30f),P(3.84f+s*.08f,.45f,-.30f),.038f,.16f);
            rack.Tube(Stainless,P(2.93f,2.279f,-.30f),P(2.86f,2.279f,-.30f),.105f);
            Bend(rack,Stainless,P(2.86f,2.279f,-.30f),P(2.69f,2.279f,-.30f),P(2.69f,2.279f,-.115f),.105f);
            rack.Tube(Stainless,P(2.69f,2.279f,-.115f),P(2.69f,2.279f,6.56f),.105f,20);
            for(int j=0;j<3;j++)Flange(rack,P(2.69f,2.279f,1+j*2.33f),Z,.137f);
            drive.Box(Jacket,P(4.18f,.725f,-1.172f),P(.37f,.155f,.27f));
            drive.Box(Stainless,P(4.18f,.81f,-1.172f),P(.385f,.018f,.28f));
            for(int s=-1;s<=1;s+=2){
                drive.Box(Jacket,P(4.1f,.256f,-1.172f+s*.15f),P(.66f,.085f,.09f));
                drive.Cone(Jacket,P(4.55f,.46f,-1.172f),P(4.67f,.46f,-1.172f),.232f,.196f,28);
            }
            // Flanged spool from the motor-mounted pump to the vertical branch.
            var start=P(3.52f,.46f,-1.172f)+MotorSkidOffset;
            var turn=P(start.x,start.y,-.61f);
            rack.Tube(Stainless,start,turn,.079f,20);
            Bend(rack,Stainless,turn,P(start.x,start.y,-.30f),P(start.x+.31f,start.y,-.30f),.079f);
            rack.Tube(Stainless,P(start.x+.31f,start.y,-.30f),P(3.84f,.46f,-.30f),.079f,20);
            Flange(rack,Vector3.Lerp(start,turn,.5f),Z,.115f);
        }
    }
}
