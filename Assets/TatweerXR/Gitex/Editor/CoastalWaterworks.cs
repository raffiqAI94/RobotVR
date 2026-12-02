using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        static float Noise(int i) => Mathf.Repeat(Mathf.Sin(i*127.1f+311.7f)*43758.545f,1);
        static Vector3 Waterfront(Transform stage,CoastalMotion anim)
        {
            var coast=new CoastalMesh(stage,"ext_shore","Public promenade and coastal horizon",Vector3.zero);
            coast.Box("pavers",P(0,.034f,4),P(112,.066f,25));
            coast.Box(Sea,P(0,.105f,135),P(420,.05f,240));
            coast.Box("gravel",P(0,.27f,119),P(190,.40f,7));
            for(int i=0;i<180;i++){
                float x=-55+i*.61f;
                Boulder(coast,P(x,.057f+Noise(i)*.045f,16.15f+Noise(i+200)*1.12f),i,P(.58f+Noise(i+17)*.22f,.22f+Noise(i+9)*.24f,.60f));
            }
            for(int i=0;i<2;i++){
                float x=i==0?-14.821f:21.398f;
                coast.Tube(Ivory,P(x,1.1f,127),P(x,13.3f,127),9.4f,64);
                for(int j=0;j<12;j++){
                    float a=j*Mathf.PI/24,b=(j+1)*Mathf.PI/24;
                    coast.Cone(Ivory,P(x,13.3f+9.4f*Mathf.Sin(a),127),P(x,13.3f+9.4f*Mathf.Sin(b),127),9.4f*Mathf.Cos(a),Mathf.Max(.001f,9.4f*Mathf.Cos(b)),64);
                }
                for(int k=0;k<19;k++){
                    float bx=x-21+Noise(i*21+k)*38, h=3.2f+Noise(k+43)*7;
                    coast.Box("plaster_render_sand",P(bx,.47f+h/2,120+Noise(k+192)*5),P(4+Noise(k+753)*6,h,4+Noise(k)*4));
                    for(int j=0;j<3;j++)coast.Box(Dark,P(bx-.55f+j*.57f,h*.74f,117.5f+Noise(k+192)*5),P(.22f,.26f,.14f));
                }
            }
            for(int i=0;i<6;i++){
                float x=1.839f+(i-2)*4.882f;
                coast.Box(Ground,P(x,.43f,14.4f),P(.35f,.71f,.33f));
                coast.Box(Dark,P(x,.70f,14.4f),P(.36f,.15f,.34f));
                coast.Box(Steel,P(x,.7885f,14.4f),P(.37f,.065f,.35f));
            }
            for(int k=0;k<3;k++){
                float bx=k==0?-3.57f:k==1?7.7f:16f;
                for(int j=0;j<80;j++){
                    float x=bx+(Noise(j+2)-.5f)*2.4f,z=12.77f+(Noise(j+46)-.5f)*1.65f;
                    var a=P(x,.26f,z);var b=a+P((Noise(j+4)-.5f)*.95f,.25f+Noise(j+71)*.76f,(Noise(j+14)-.5f)*.7f);
                    coast.Beam("palm_bark",a,b,.018f,.018f);
                    for(int n=0;n<4;n++){
                        var mid=Vector3.Lerp(a,b,.4f+n*.15f);
                        var side=P(Mathf.Sin(j*n+1)*.18f,.04f,Mathf.Cos(j*n+1)*.19f);var cross=Vector3.Cross(side,V).normalized*.04f;
                        coast.Quad(n%2==0?"veg_leaf_desert":"veg_leafdark_desert",mid,mid+side*.65f-cross,mid+side+V*.02f,mid+side*.65f+cross);
                        coast.Quad("veg_leafdark_desert",mid,mid+side*.65f+cross,mid+side+V*.02f,mid+side*.65f-cross);
                    }
                }
            }
            Tag(coast,"EXT-04",P(1.72f,.49f,11.15f),.48f,.19f);coast.Tube(Steel,P(1.72f,.065f,11.25f),P(1.72f,.50f,11.25f),.028f);
            IslandDetail(coast);coast.Freeze();
            var sound=new CoastalMesh(stage,"ext_fixed","Intact paving edge",P(1.48f,.081f,11));
            sound.Box("sandstone",Vector3.zero,P(.62f,.026f,.32f));sound.Freeze();anim.normalPart=sound.root;
            var chip=new CoastalMesh(stage,"ext_chip","Raised paving corner",P(1.48f,.083f,11));
            chip.Box("sandstone",P(-.045f,.012f,0),P(.52f,.036f,.32f),Quaternion.Euler(0,0,3));
            chip.Box("concrete_kerb",P(.244f,.012f,.060f),P(.085f,.030f,.17f),Quaternion.Euler(0,-7,-5));
            chip.Freeze();anim.changedPart=chip.root;
            var bmesh=new CoastalMesh(stage,"ext_buoy","Moored navigation buoy",P(-8,.17f,37));
            bmesh.Cone(Red,-V*.45f,V*.1f,.38f,.625f,32);bmesh.Cone(Red,V*.10f,V*.40f,.625f,.43f,32);
            bmesh.Cone(Red,V*.40f,V*.95f,.24f,.14f,20);bmesh.Tube(Dark,V*.94f,V*1.05f,.16f);
            bmesh.Tube(Red,V*1.05f,V*1.35f,.085f);bmesh.Cone(Red,V*1.35f,V*1.52f,.13f,.025f);
            bmesh.Freeze();anim.buoy=bmesh.root;
            return P(1.48f,.11f,11);
        }
        static Vector3 Clarifier(Transform stage,CoastalMotion anim)
        {
            const float r=8.382f, rim=.567f, trackY=rim+.02f, water=.06f;
            var center=P(10.035f,0,16.7f);
            var works=new CoastalMesh(stage,"cl_tank","CL-02 settling basin and fixed works",center);
            // The process water lies below the dry walkway. Replace the decorative scenery plane with land around the pit.
            var apron=stage.parent.Find("Distant ground");
            if(apron)apron.gameObject.SetActive(false);
            Vector3 At(float angle,float rad,float y)=>P(Mathf.Cos(angle)*rad,y,Mathf.Sin(angle)*rad);
            float GuardRadius(float angle){
                // The fabricated rail gradually sets in by 143 mm around the near tangent landing.
                float delta=Mathf.DeltaAngle(angle*Mathf.Rad2Deg,165.68f)/15;
                return 9.037f-.143f*Mathf.Exp(-delta*delta);
            }
            const int segments=100;
            for(int i=0;i<segments;i++){
                float a=i*2*Mathf.PI/segments,b=(i+1)*2*Mathf.PI/segments;
                works.Quad(Ground,At(b,r-.17f,rim),At(a,r-.17f,rim),At(a,r-.17f,-.58f),At(b,r-.17f,-.58f));
                works.Quad("concrete_kerb",At(a,r+.16f,rim),At(a,r-.17f,rim),At(b,r-.17f,rim),At(b,r+.16f,rim));
                works.Quad(Ground,At(a,r+.16f,rim),At(b,r+.16f,rim),At(b,r+.16f,-.10f),At(a,r+.16f,-.10f));
                works.Quad("concrete",At(a,r+.15f,-.005f),At(b,r+.15f,-.005f),At(b,r+2.4f,-.005f),At(a,r+2.4f,-.005f));
                works.Quad("gravel",At(a,r+2.4f,-.045f),At(b,r+2.4f,-.045f),At(b,120,-.045f),At(a,120,-.045f));
                works.Beam(Steel,At(a,r,trackY),At(b,r,trackY),.08f,.032f);
                works.Beam(Steel,At(a,r-.19f,.23f),At(b,r-.19f,.23f),.032f,.025f);
                if(i%4==0){
                    works.Box(Steel,At(a,GuardRadius(a),.012f),P(.14f,.025f,.13f));
                    works.Tube(Yellow,At(a,GuardRadius(a),.025f),At(a,GuardRadius(a),1.027f),.022f);
                }
                foreach(float h in new[]{.55f,1.015f})works.Tube(Yellow,At(a,GuardRadius(a),h),At(b,GuardRadius(b),h),.019f,10);
            }
            works.Tube(Basin,P(0,water-.025f,0),P(0,water,0),r-.18f,100);
            works.Tube(Ground,P(0,water-.04f,0),P(0,.20f,0),.90f,48);
            works.Tube(Stainless,P(0,.20f,0),P(0,.23f,0),.64f,36);
            works.Tube(Dark,P(0,.23f,0),P(0,.34f,0),.47f,36);
            works.Tube(Alloy,P(0,.34f,0),P(0,.389f,0),.54f,36);
            works.Tube(Frame,P(0,.389f,0),P(0,.825f,0),.22f,28);
            for(int j=0;j<12;j++){
                float a=j*Mathf.PI/6;
                var basePoint=At(a,.49f,.385f);works.Tube(Dark,basePoint,basePoint+V*.041f,.024f,6);
            }
            var back=new CoastalMesh(stage,"cl_backdrop","Aeration banks, service road and utility buildings",P(.51f,0,17.266f));
            back.root.localRotation=Quaternion.Euler(0,71.234f,0);
            for(int i=0;i<3;i++){
                float x=-25+i*16;
                back.Box(Ground,P(x,.30f,26),P(13.6f,.58f,19));
                back.Box(Basin,P(x,.604f,26),P(12.9f,.032f,18.3f));
                for(int j=0;j<60;j++){
                    var p=P(x+(Noise(i+j)-.5f)*11.5f,.625f,26+(Noise(79+j)-.5f)*16);
                    back.Beam(Salt,p,p+P(.08f+Noise(j)*.32f,0,.06f),.024f,.005f);
                }
            }
            for(int i=0;i<6;i++){
                float x=-39+i*14;
                back.Box("plaster_render_sand",P(x,2.22f,45+Noise(i)*8),P(10,4.4f,7));
                back.Box(Steel,P(x,4.49f,45+Noise(i)*8),P(10.3f,.15f,7.3f));
            }
            TreatmentDetail(back);back.Freeze();
            var utility=new CoastalMesh(stage,"cl_admin","Coastal works • auxiliary building",P(32.2464f,0,4.5864f));
            utility.root.localRotation=Quaternion.Euler(0,111.778f,0);
            utility.Box("plaster_render_sand",P(5.9f,2.65f,3.08f),P(11.65f,5.30f,6.0f));
            utility.Box(Steel,P(5.9f,5.34f,3.08f),P(11.80f,.12f,6.16f));
            for(int i=0;i<4;i++){
                float x=1.38f+i*2.41f;
                utility.Box(Frame,P(x,4.05f,.06f),P(1.48f,.67f,.09f));
                for(int j=0;j<5;j++)utility.Box(Dark,P(x,3.80f+j*.12f,.009f),P(1.39f,.028f,.025f));
            }
            utility.Box(Dark,P(3.1f,1.16f,.072f),P(1.32f,2.32f,.09f));
            utility.Box(Frame,P(8.18f,1.5f,.07f),P(2.36f,3.0f,.091f));utility.Freeze();
            var foamSite=P(8.90f,water+.012f,10.84f);
            var radial=Vector3.ProjectOnPlane(foamSite-center,V).normalized;
            var staff=radial*(r-.11f)+V*.20f;
            works.Box(Ivory,staff,P(.12f,1.09f,.05f));
            for(int i=0;i<21;i++)works.Box(i%2==0?Red:Dark,staff+P(-.035f,-.45f+i*.045f,-.027f),P(i%2==0?.065f:.037f,.009f,.005f));
            Tag(works,"CL-02   /   WEST",radial*9.01f+V*.88f,.62f,.16f);works.Freeze();
            var heading=new GameObject("Bridge track zero-bearing datum").transform;heading.SetParent(stage,false);
            heading.localPosition=center;heading.localRotation=Quaternion.Euler(0,71.234f,0);
            const float deck=.825f;
            var arm=new CoastalMesh(heading,"cl_bridge","Peripheral-drive scraper bridge",V*deck);
            arm.Box(Steel,P(r*.5f,0,0),P(r+.14f,.1f,.78f));
            for(int sign=-1;sign<=1;sign+=2){
                float z=sign*.38f;
                for(int i=0;i<11;i++) {
                    float x=i*r/10;
                    arm.Tube(Steel,P(x,.04f,z),P(x,.89f,z),.018f,8);
                    if(i<10)arm.Beam(Steel,P(x,-.39f,z),P(x+r/10,-.05f,z),.033f,.035f);
                }
                foreach(float h in new[]{-.39f,.46f,.89f})arm.Tube(Steel,P(0,h,z),P(r,h,z),.024f,10);
            }
            arm.Box(Frame,P(.16f,.44f,-.24f),P(.67f,.75f,.53f));
            arm.Box(Stainless,P(.16f,.83f,-.24f),P(.71f,.045f,.58f));
            arm.Box(Dark,P(.08f,.56f,-.515f),P(.29f,.12f,.02f));
            arm.Beam(Dark,P(3.2f,-.10f,0),P(3.9f,-1.01f,0),.065f,.05f);
            arm.Beam(Blue,P(1.6f,-1.015f,0),P(6.7f,-1.015f,.33f),.10f,.16f);
            arm.Box(Steel,P(r,-.14f,0),P(.48f,.35f,.55f));arm.Freeze();anim.bridge=arm.root;
            var wheel=new CoastalMesh(arm.root,"cl_wheel","Outer rim traction wheel",P(r,trackY+.016f+.24f-deck,0));wheel.Tube(Rubber,-X*.10f,X*.10f,.24f,24);
            wheel.Tube(Alloy,-X*.102f,X*.102f,.161f);wheel.Beam(Yellow,X*.104f,X*.104f+V*.14f,.025f,.014f);wheel.Freeze();anim.wheel=wheel.root;
            var foam=new CoastalMesh(stage,"cl_foam","Localized foam at west marker",foamSite);
            for(int i=0;i<45;i++) {
                var p=P((Noise(i+4)-.5f)*.70f,.002f*Noise(i),(Noise(i+52)-.5f)*1.5f);
                foam.Tube(i%6==0?Ivory:Salt,p,p+V*.003f,.025f+Noise(i+48)*.094f,10);
            }
            foam.Freeze();anim.foam=foam.root;anim.foamOrigin=foam.root.localPosition;
            return foamSite;
        }
    }
}
