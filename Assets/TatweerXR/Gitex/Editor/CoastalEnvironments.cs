using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        const string Steel="galvanized_steel", Alloy="brushed_steel", Blue="painted_steel_blue", Ivory="painted_steel_ivory", Dark="painted_steel_charcoal";
        const string Ground="concrete_formed", Yellow="painted_steel_yellow", Rubber="rubber", Red="painted_steel_red", Salt="coastal_salt";
        const string Sea="coastal_sea", Basin="coastal_basin", Glass="coastal_glazing";
        internal static readonly Vector3 MotorSkidOffset=new Vector3(-.374f,0,-.291f);
        static readonly Vector3 V=Vector3.up, X=Vector3.right, Z=Vector3.forward;
        static void MakeWater(string name, Color baseColor,float strength)
        {
            string path="Assets/TatweerXR/Gitex/CoastalAssets/"+name+".mat";
            var shader=Shader.Find("TatweerXR/Gitex/CoastalWater");
            var m=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!m) {m=new Material(shader); AssetDatabase.CreateAsset(m,path);}
            m.SetColor("_BaseColor",baseColor);m.SetFloat("_Wave",strength);EditorUtility.SetDirty(m);
        }
        public static Vector3 Populate(int sector,Transform env)
        {
            Finishes();
            SurfaceColor(Salt,"plaster_render",new Color(.90f,.87f,.76f),0,.15f);
            SurfaceColor(Glass,"painted_steel",new Color(.30f,.59f,.67f),.55f,.90f);
            SurfaceColor("airframe","car_paint_white",new Color(.94f,.95f,.96f),.15f,.76f);
            MakeWater(Sea,new Color(.024f,.27f,.40f),1);
            MakeWater(Basin,new Color(.085f,.13f,.088f),.56f);
            var stage=new GameObject("Coastal works").transform; stage.SetParent(env,false);
            var motion=stage.gameObject.AddComponent<CoastalMotion>();motion.sector=sector;
            CoastalReference.Setup(sector,stage);
            switch(sector) {
                case 11: return RO(stage,motion);
                case 8: return Waterfront(stage,motion);
                case 9: return Airfield(stage,motion);
                case 10: return Port(stage,motion);
                case 12: return Clarifier(stage,motion);
                default: throw new System.ArgumentOutOfRangeException(nameof(sector));
            }
        }
        static void Tag(CoastalMesh m,string id,Vector3 p,float w,float h)
        {
            m.Box(Dark,p,P(w,h,.028f)); Label(m.root,id,p-Z*.016f,h*.6f);
        }
        static void Flange(CoastalMesh m,Vector3 p,Vector3 axis,float radius)
        {
            m.Tube(Stainless,p-axis*.015f,p+axis*.015f,radius,22);
            var b=Vector3.Cross(axis,Mathf.Abs(axis.y)<.8f?V:X).normalized;var c=Vector3.Cross(axis,b);
            for(int j=0;j<8;j++){
                float a=j*Mathf.PI/4;var at=p+(b*Mathf.Cos(a)+c*Mathf.Sin(a))*radius*.81f;
                m.Tube(Dark,at-axis*.023f,at+axis*.023f,radius*.073f,6);
            }
        }
        static void Bend(CoastalMesh m,string material,Vector3 start,Vector3 corner,Vector3 end,float r)
        {
            // Quadratic centreline plus overlapped sections maintain the elbow's silhouette from behind.
            var prev=start;
            for(int i=1;i<=9;i++){
                float u=i/9f;
                var next=(1-u)*(1-u)*start+2*(1-u)*u*corner+u*u*end;
                m.Tube(material,prev,next+(next-prev).normalized*.002f,r);prev=next;
            }
        }
        static Vector3 RO(Transform stage,CoastalMotion anim)
        {
            var hall=new CoastalMesh(stage,"ro_structure","Membrane train gallery",Vector3.zero);
            ROInterior(stage);
            hall.Box(Floor,P(2.8f,.015f,23),P(17,.03f,58));
            for(int i=0;i<11;i++) {
                float z=-3+i*5.2f;
                foreach(float x in new[]{-5.3f,9.15f}) {
                    hall.Box(Ground,P(x,.24f,z),P(.58f,.48f,.54f));
                    hall.Box(Steel,P(x,2.96f,z),P(.13f,5.84f,.22f));
                    hall.Box(Steel,P(x-.095f,3,z),P(.08f,5.8f,.30f));
                    hall.Box(Steel,P(x+.095f,3,z),P(.08f,5.8f,.30f));
                }
                hall.Beam(Steel,P(-5.4f,5.65f,z),P(9.4f,5.65f,z),.15f,.22f);
                hall.Beam(Steel,P(-5.4f,5.97f,z),P(9.4f,5.97f,z),.14f,.12f);
                for(int j=0;j<11;j++) hall.Beam(Steel,P(-5.25f+j*1.31f,5.69f,z),P(-3.94f+j*1.31f,5.95f,z),.045f,.055f);
                hall.Tube(Dark,P(-.9f,5.77f,z),P(-.9f,5.22f,z),.013f);
                hall.Cone(Ivory,P(-.9f,5.17f,z),P(-.9f,5.32f,z),.23f,.06f);
            }
            hall.Box("coastal_roof",P(2,5.90f,23),P(15.1f,.12f,58));
            for(int k=0;k<11;k++) {
                float x=-5.0f+k*1.35f; hall.Box(Frame,P(x,5.76f,23),P(.06f,.11f,58));
            }
            for(int k=0;k<15;k++) hall.Box("aluminium_cladding",P(9.2f,2.65f+k*.16f,23),P(.21f,.055f,57),Quaternion.Euler(0,0,-18));
            hall.Tube(Red,P(-.95f,5.82f,-4),P(-.95f,5.82f,51),.045f);
            hall.Box(Dark,P(-1.12f,.039f,23),P(.51f,.015f,58));
            for(int k=0;k<520;k++) hall.Box(Steel,P(-1.12f,.054f,-5+k*.11f),P(.50f,.018f,.022f));
            hall.Box(Yellow,P(1.57f,.041f,24),P(.055f,.012f,55));
            hall.Box(Sea,P(25,.09f,24),P(31,.02f,90));
            hall.Freeze();

            // Vessel cylinder and the two closures together span exactly 6.684 m along the longitudinal axis.
            const float len=6.684f;
            for(int bay=0;bay<6;bay++){
                float z=2.65f+bay*8.1f;
                var rack=new CoastalMesh(stage,"ro_rack_"+bay,"RO-"+(bay+1).ToString("00")+" membrane bank",P(0,0,z));
                for(int k=0;k<3;k++) {
                    float saddleZ=.99f+2.337f*k;
                    for(int side=0;side<2;side++){
                        float x=2.72f+side*1.56f;
                        rack.Box(Ground,P(x,.19f,saddleZ),P(.46f,.38f,.47f));
                        rack.Box(Frame,P(x,1.30f,saddleZ),P(.11f,1.96f,.135f));
                        rack.Box(Frame,P(x,.39f,saddleZ),P(.25f,.035f,.27f));
                    }
                    for(int row=0;row<4;row++)rack.Box(Frame,P(3.5f,.52f+row*.40f,saddleZ),P(1.70f,.09f,.10f));
                }
                for(int col=0;col<2;col++)for(int row=0;row<4;row++){
                    float x=2.94f+col*1.03f,y=.71f+.40f*row;
                    rack.Tube(Shell,P(x,y,.042f),P(x,y,len-.042f),.129f,24);
                    foreach(float face in new[]{0,len}){
                        float s=face==0?1:-1;
                        rack.Tube(Shell,P(x,y,face),P(x,y,face+s*.044f),.135f,28);
                        rack.Tube(Stainless,P(x,y,face),P(x,y,face+s*.008f),.136f,28);
                        rack.Tube(Dark,P(x,y,face-s*.001f),P(x,y,face-s*.002f),.097f,24);
                        for(int j=0;j<6;j++){
                            float ang=j*Mathf.PI/3;
                            var xy=P(x+.075f*Mathf.Cos(ang),y+.075f*Mathf.Sin(ang),face);
                            rack.Tube(Stainless,xy-s*Z*.002f,xy-s*Z*.006f,.006f,6);
                        }
                        rack.Tube(Stainless,P(x,y,face),P(x,y,face-s*.085f),.042f);
                        rack.Tube(Jacket,P(x,y,face-s*.074f),P(x,y,face-s*.104f),.059f);
                    }
                    for(int k=0;k<3;k++)rack.Tube(Frame,P(x,y,.973f+2.337f*k),P(x,y,1.009f+2.337f*k),.135f,18);
                    rack.Tube(Stainless,P(x,y,-.10f),P(x+.30f,y,-.10f),.043f);
                }
                for(int col=0;col<2;col++){
                    float x=3.24f+col*1.03f;
                    rack.Tube(Stainless,P(x,.46f,-.10f),P(x,3.15f,-.10f),.082f);
                    for(int j=0;j<4;j++) rack.Tube(Jacket,P(x,.94f+j*.56f,-.1f),P(x,.98f+j*.56f,-.1f),.102f);
                }
                rack.Tube(Stainless,P(3.84f,.36f,-.30f),P(3.84f,2.00f,-.30f),.123f,24);
                Bend(rack,Stainless,P(3.84f,2.00f,-.30f),P(3.84f,2.279f,-.30f),P(3.484f,2.279f,-.30f),.122f);
                rack.Tube(Stainless,P(3.484f,2.279f,-.30f),P(2.93f,2.279f,-.30f),.122f);
                for(int i=0;i<3;i++) Flange(rack,P(3.84f,.54f+i*.57f,-.30f),V,.168f);
                var drive=new CoastalMesh(rack.root,"ro_drive_"+bay,"Motor skid and cast plinth",MotorSkidOffset);
                drive.Box(Ground,P(4.165f,.118f,-1.172f),P(1.66f,.18f,.83f));
                drive.Tube(Jacket,P(3.665f,0.460f,-1.172f),P(4.535f,0.460f,-1.172f),.23f,24);
                for(int i=0;i<16;i++) {
                    float a=i*Mathf.PI/8;
                    drive.Beam(Jacket,P(3.745f,.46f+.235f*Mathf.Cos(a),-1.172f+.235f*Mathf.Sin(a)),P(4.495f,.46f+.235f*Mathf.Cos(a),-1.172f+.235f*Mathf.Sin(a)),.025f,.025f);
                }
                drive.Cone(Jacket,P(4.535f,0.460f,-1.172f),P(4.625f,0.460f,-1.172f),.225f,.17f,22);
                drive.Tube(Stainless,P(3.485f,0.460f,-1.172f),P(3.665f,0.460f,-1.172f),.11f);
                drive.Tube(Stainless,P(3.455f,0.330f,-1.172f),P(3.455f,0.860f,-1.172f),.12f);Flange(drive,P(3.455f,0.860f,-1.172f),V,.17f);
                Tag(rack,"RO-"+(bay+1).ToString("00"),P(2.75f,1.82f,-.24f),.37f,.145f);
                Machinery(rack,drive);
                drive.Freeze();
                rack.Freeze();
            }
            var fittings=new CoastalMesh(stage,"ro_coupling","C-02 coupling and NS100 gauge",Vector3.zero);
            Vector3 at=P(2.14f,1.36f,10.30f);
            fittings.Tube(Alloy,P(3.84f,1.03f,10.45f),P(2.14f,1.03f,10.30f),.065f);
            fittings.Tube(Blue,P(2.14f,.97f,10.30f),P(2.14f,1.07f,10.30f),.082f);
            fittings.Tube(Alloy,P(2.14f,1.06f,10.30f),at-V*.047f,.012f);
            fittings.Tube(Alloy,at+Z*.025f,at,.0505f,48);
            fittings.Tube(Ivory,at-Z*.001f,at-Z*.002f,.0468f,48);
            for(int i=0;i<=40;i++){
                float a=(-130+i*6.5f)*Mathf.Deg2Rad;
                Vector3 dir=P(Mathf.Sin(a),Mathf.Cos(a),0);
                fittings.Beam(Dark,at+dir*(i%5==0?.031f:.0375f)-Z*.0026f,at+dir*.042f-Z*.0026f,.0009f,.0009f);
            }
            Tag(fittings,"C-02   /   bar",P(2.14f,1.23f,10.28f),.24f,.062f);
            for(int i=0;i<=4;i++){
                float a=(-130+65*i)*Mathf.Deg2Rad;
                var g=DialText(fittings.root,(i*20).ToString(),at+P(.025f*Mathf.Sin(a),.025f*Mathf.Cos(a),-.0032f),.0063f);
                g.color=Color.black;
            }
            DialText(fittings.root,"bar",at+P(0,-.014f,-.0033f),.0065f).color=Color.black;
            fittings.Box(Ground,P(2.13f,.049f,10.27f),P(.69f,.035f,.65f));
            for(int i=0;i<18;i++) {
                float a=i*2.4f,r=.017f+.0032f*i;
                fittings.Cone(Salt,P(2.14f+Mathf.Sin(a)*r,.067f,10.30f+Mathf.Cos(a)*r),P(2.14f+Mathf.Sin(a)*r,.072f,10.30f+Mathf.Cos(a)*r),.019f,.011f,5);
            }
            fittings.Freeze();
            var needle=new CoastalMesh(stage,"ro_pointer","RO-02 pressure needle",at-Z*.0045f);
            needle.Beam(Red,-V*.006f,V*.036f,.0018f,.0015f);needle.Tube(Dark,-Z*.002f,Z*.002f,.0035f);needle.Freeze();anim.needle=needle.root;
            var drop=new CoastalMesh(stage,"ro_droplet","Intermittent droplet",P(2.14f,.92f,10.30f));
            drop.Cone(Glass,-V*.013f,Vector3.zero,.002f,.006f,8);drop.Cone(Glass,Vector3.zero,V*.014f,.006f,0,8);drop.Freeze();anim.drop=drop.root;
            var stain=new CoastalMesh(stage,"ro_wet","Growing wet edge",P(2.15f,.071f,10.30f));
            for(int i=0;i<12;i++){
                var d=P(.065f*Mathf.Cos(i*2.4f),0,.097f*Mathf.Sin(i*2.4f));
                stain.Tube("concrete_wet",d,d+V*.0015f,.075f,14);
            }
            stain.Freeze();anim.stain=stain.root;
            var glare=new CoastalMesh(stage,"ro_glass","Dial reflection",at-Z*.0065f);
            glare.Box(Glass,P(.01f,0,0),P(.011f,.069f,.0004f),Quaternion.Euler(0,0,31));glare.Freeze();anim.glare=glare.root;
            return at;
        }
        static TextMesh DialText(Transform root,string value,Vector3 p,float height)
        {
            Label(root,value,p,height);return root.GetChild(root.childCount-1).GetComponent<TextMesh>();
        }
    }
}
