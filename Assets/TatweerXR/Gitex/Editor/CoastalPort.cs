using System.Collections.Generic;
using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        static CoastalMesh FreightBox(Transform p,string name,float len,float ht,string mat)
        {
            var c=new CoastalMesh(p,"quay_"+name,name+" • ISO container",Vector3.zero);
            const float w=2.438f;
            c.Box(mat,P(0,ht*.50f,0),P(w-.065f,ht-.045f,len-.062f));
            for(int sign=-1;sign<=1;sign+=2){
                float x=sign*(w/2-.02f);
                for(int i=0;i<Mathf.RoundToInt(len/.29f)-1;i++){
                    float z=-len/2+.25f+i*.29f;
                    c.Box(mat,P(x,ht*.51f,z),P(.038f,ht-.24f,.087f));
                }
                for(int e=-1;e<=1;e+=2){
                    float z=e*(len/2-.036f);
                    float postX=sign*(w/2-.0345f);
                    c.Beam(mat,P(postX,.04f,z),P(postX,ht-.04f,z),.069f,.07f);
                    foreach(float y in new[]{.05f,ht-.05f})c.Box(Steel,P(sign*(w/2-.065f),y,e*(len/2-.065f)),P(.13f,.10f,.13f));
                }
                for(int k=0;k<2;k++){
                    float xp=sign*(.32f+k*.52f);
                    c.Tube(Steel,P(xp,.12f,-len/2+.01f),P(xp,ht-.12f,-len/2+.01f),.012f,8);
                    c.Beam(Steel,P(xp,.72f,-len/2+.01f),P(xp+.18f,.72f,-len/2+.01f),.014f,.022f);
                }
                foreach(float y in new[]{.055f,ht-.055f})c.Box(mat,P(x,y,0),P(.04f,.10f,len-.08f));
            }
            c.Freeze();return c;
        }
        static Vector3 Port(Transform stage,CoastalMotion anim)
        {
            var dock=new CoastalMesh(stage,"quay_fixed","Quay Q-04 and ship",Vector3.zero);
            dock.Box(Sea,P(-53,.095f,37),P(102,.09f,151));
            dock.Box("concrete",P(19,.101f,45),P(43.5f,.20f,137));
            for(int j=0;j<85;j++){
                float z=-8+j*1.35f; dock.Box(j%2==0?Yellow:Dark,P(-2.69f,.244f,z),P(.32f,.19f,1.35f));
                if(j%5==0)dock.Box(Rubber,P(-2.90f,.19f,z),P(.21f,.50f,.97f));
            }
            for(int j=0;j<2;j++){
                float x=-1.92f+j*2.35f;dock.Box(Steel,P(x,.212f,43),P(.072f,.02f,120));
                dock.Box(Yellow,P(2.2f+j*2.45f,.216f,45),P(.10f,.016f,111));
            }
            for(int i=0;i<5;i++){
                float z=i==0?6.465f:3.9f+i*7.9f;
                float bx=i==0?-2.60f:-2.20f, cap=i==0?.11f:0;
                dock.Box(Steel,P(bx,.227f,z),P(.66f,.05f,.71f));
                for(int j=0;j<4;j++){
                    var a=P(bx+(j%2-.5f)*.51f,.25f,z+(j/2-.5f)*.55f);
                    dock.Tube(Alloy,a,a+V*.065f,.034f,6);
                }
                dock.Cone(Dark,P(bx,.249f,z),P(bx,.34f,z),.27f,.19f,28);
                dock.Cone(Dark,P(bx,.34f,z),P(bx,.60f+cap,z),.19f,.169f,28);
                dock.Cone(Dark,P(bx,.60f+cap,z),P(bx,.69f+cap,z),.169f,.27f,28);
                dock.Cone(Dark,P(bx,.69f+cap,z),P(bx,.76f+cap,z),.27f,.24f,28);
                dock.Cone(Dark,P(bx,.76f+cap,z),P(bx,.79f+cap,z),.24f,.15f,28);
            }
            Tag(dock,"Q-04",P(-2.18f,.49f,11.63f),.15f,.065f);
            for(int i=0;i<3;i++){
                float z=28.6f+i*24;
                for(int e=0;e<2;e++){
                    float zz=z-3.6f+e*7.2f;
                    for(int j=0;j<2;j++){
                        float x=-2.04f+j*9.8f;
                        dock.Beam(Blue,P(x,.6f,zz),P(x,17.3f,zz),.48f,.60f);
                        dock.Beam(Blue,P(x,5.4f,zz),P(x+(j==0?5:-5),10.2f,zz),.28f,.33f);
                        dock.Box(Dark,P(x,.45f,zz),P(.62f,.50f,2.2f));
                    }
                    dock.Beam(Blue,P(-2,10.2f,zz),P(7.9f,10.2f,zz),.40f,.65f);
                    dock.Beam(Blue,P(-22,16.93f,zz),P(13,16.93f,zz),.30f,.37f);
                    dock.Beam(Blue,P(-22,17.94f,zz),P(13,17.94f,zz),.30f,.31f);
                    for(int j=0;j<20;j++)dock.Beam(Blue,P(-22+j*1.75f,16.99f,zz),P(-20.25f+j*1.75f,17.9f,zz),.11f,.13f);
                    dock.Beam(Blue,P(-2,17.1f,zz),P(-5.987f,20.85f,zz),.4f,.42f);
                    foreach(float x in new[]{-21.8f,-15.3f,7.8f,12.8f})dock.Tube(Dark,P(-5.987f,20.85f,zz),P(x,17.98f,zz),.043f,8);
                }
                dock.Beam(Blue,P(-5.987f,20.85f,z-3.6f),P(-5.987f,20.85f,z+3.6f),.35f,.30f);
                dock.Box("aluminium_cladding",P(8.15f,18.55f,z),P(4.15f,2.10f,5.4f));
                dock.Box(Glass,P(7.3f,18.62f,z-2.72f),P(1.7f,.54f,.05f));
            }
            // A moored vessel with a rising stem, flare at the bow, and separate red waterline.
            float[] zs={16,21.0f,28,34,72,76}, widths={.045f,1.85f,4.5f,5,5,4.3f}, heights={5.157f,4.0f,3.45f,3.35f,3.35f,3.35f};
            for(int i=0;i<zs.Length-1;i++){
                for(int s=-1;s<=1;s+=2){
                    var a=P((i==0?-25.56f:-24f)+s*widths[i],heights[i],zs[i]);var b=P(-24+s*widths[i+1],heights[i+1],zs[i+1]);
                    var c=P(-24+s*widths[i+1]*.82f,.51f,zs[i+1]+.25f);var d=P((i==0?-25.56f:-24f)+s*widths[i]*.82f,.51f,zs[i]+.25f);
                    if(s==1){dock.Quad("painted_steel_navy",a,b,c,d);dock.Quad(Red,d,c,c-V*.52f,d-V*.52f);}
                    else {dock.Quad("painted_steel_navy",b,a,d,c);dock.Quad(Red,c,d,d-V*.52f,c-V*.52f);}
                    dock.Beam(Steel,a,b,.09f,.09f);
                }
                dock.Quad("painted_steel_oxide",P((i==0?-25.56f:-24f)-widths[i],heights[i],zs[i]),P(-24-widths[i+1],heights[i+1],zs[i+1]),P(-24+widths[i+1],heights[i+1],zs[i+1]),P((i==0?-25.56f:-24f)+widths[i],heights[i],zs[i]));
            }
            for(int i=0;i<4;i++){
                dock.Box(Ivory,P(-24,4.4f+i*1.5f,67+i*.45f),P(8.3f-i*.57f,1.52f,6.4f-i*.40f));
                for(int j=0;j<9;j++)dock.Box(Glass,P(-27.25f+j*.78f,4.68f+i*1.5f,63.77f+i*.65f),P(.38f,.35f,.08f));
            }
            HarbourDetail(dock);dock.Freeze();
            var wear=new CoastalMesh(stage,"quay_abrasion","Abraded Q-04 finish",P(-2.20f,.44f,11.8f));
            for(int j=0;j<16;j++){
                float a=(-70+Noise(j)*52)*Mathf.Deg2Rad;var p=P(.186f*Mathf.Cos(a),(Noise(j+1)-.5f)*.16f,.186f*Mathf.Sin(a));
                wear.Box(j%3==0?Alloy:"rusty_steel",p,P(.022f+Noise(j)*.047f,.015f+Noise(j+14)*.032f,.012f),Quaternion.Euler(0,90-a*Mathf.Rad2Deg,0));
            }
            wear.Freeze();anim.changedPart=wear.root;
            var templates=new List<CoastalMesh>();
            string[] mats={Blue,"painted_steel_oxide",Ivory};
            for(int type=0;type<2;type++)for(int c=0;c<mats.Length;c++){
                var ct=FreightBox(stage,"ISO"+type+"_"+c,type==0?6.058f:12.192f,type==0?2.591f:2.896f,mats[c]);
                ct.root.gameObject.SetActive(false);templates.Add(ct);
            }
            void Put(int idx,Vector3 pos){
                var t=Object.Instantiate(templates[idx].root,stage);t.localPosition=pos;t.gameObject.SetActive(true);
            }
            for(int row=0;row<3;row++)for(int k=0;k<9;k++)for(int h=0;h<2+(row+k)%2;h++){
                int idx=(k+row+h)%3;Put(idx,P(10.6f+row*2.52f,.21f+h*2.591f,8.8f+k*6.12f));
            }
            for(int row=0;row<3;row++)for(int k=0;k<3;k++)for(int h=0;h<2;h++)
                Put(3+(row+k+h)%3,P(-27+row*2.52f,3.37f+h*2.896f,36+k*12.25f));
            foreach(var ct in templates)Object.DestroyImmediate(ct.root.gameObject);
            var rigRoot=new GameObject("Shore crane duty cycle").transform;rigRoot.SetParent(stage,false);rigRoot.localPosition=P(0,0,28.6f);
            // Two supported positions are reserved in the work area; the active transfer is in front of other stacks.
            var supports=new CoastalMesh(rigRoot,"quay_landing","Transfer stands",Vector3.zero);
            supports.Box(Dark,P(-2,.115f,0),P(2.55f,.13f,6.16f));
            supports.Box("painted_steel_oxide",P(-22,3.64f,0),P(2.82f,.32f,6.4f));
            supports.Freeze();
            var trolley=new CoastalMesh(rigRoot,"quay_trolley","Travelling head",P(-2,17.55f,0));
            trolley.Box(Yellow,Vector3.zero,P(2.60f,.45f,6.65f));trolley.Box("aluminium_cladding",P(0,.58f,0),P(1.8f,.84f,2.8f));trolley.Freeze();anim.trolley=trolley.root;
            var spreader=new CoastalMesh(rigRoot,"quay_spreader","Twistlock spreader",P(-2,10,0));
            for(int s=-1;s<=1;s+=2){
                spreader.Box(Yellow,P(s*.93f,.13f,0),P(.17f,.26f,6.02f));
                spreader.Box(Yellow,P(0,.15f,s*2.92f),P(2.32f,.29f,.20f));
            }
            spreader.Freeze();anim.spreader=spreader.root;
            var cargo=FreightBox(rigRoot,"working_load",6.058f,2.591f,Red);cargo.root.localPosition=P(-2,.18f,0);anim.cargo=cargo.root;
            var lines=new List<Transform>();
            foreach(float z in new[]{-2.73f,-2.37f,2.37f,2.73f}){
                var part=new CoastalMesh(rigRoot,"quay_cable_"+lines.Count,"Hoist line",P(-2,14,z));part.Tube(Dark,-V*.5f,V*.5f,.019f,8);part.Freeze();lines.Add(part.root);
            }
            anim.hoistLines=lines.ToArray();return P(-2.07f,.49f,11.66f);
        }
    }
}
