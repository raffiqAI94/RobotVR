using UnityEngine;
using static TatweerXR.Gitex.Editor.CoastalMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class CoastalEnvironments
    {
        static void Boulder(CoastalMesh m,Vector3 p,int seed,Vector3 radii)
        {
            const int faces=7;
            var low=new Vector3[faces];var upper=new Vector3[faces];
            for(int i=0;i<faces;i++){
                float a=i*Mathf.PI*2/faces+seed*.49f;
                float extent=.76f+.32f*Noise(seed*7+i);
                low[i]=p+P(radii.x*extent*Mathf.Cos(a),radii.y*(-.51f+.26f*Noise(seed*11+i)),radii.z*extent*Mathf.Sin(a));
                upper[i]=p+P(radii.x*extent*.72f*Mathf.Cos(a+.16f),radii.y*(.39f+.51f*Noise(seed*17+i)),radii.z*extent*.73f*Mathf.Sin(a+.16f));
            }
            Vector3 top=p+P(radii.x*.06f,radii.y*.86f,-radii.z*.11f);
            for(int i=0;i<faces;i++){int j=(i+1)%faces;m.Quad("sandstone",low[i],upper[i],upper[j],low[j]);m.Quad("concrete_kerb",top,upper[j],upper[i],top);}
        }
        static void IslandDetail(CoastalMesh m)
        {
            for(int i=0;i<2;i++){
                float x=i==0?-14.821f:21.398f;
                for(int j=0;j<12;j++){
                    float t=j*Mathf.PI/6;
                    Vector3 Ring(float a)=>P(x+9.418f*Mathf.Cos(a)*Mathf.Cos(t),13.30f+9.418f*Mathf.Sin(a),127+9.418f*Mathf.Cos(a)*Mathf.Sin(t));
                    for(int k=0;k<10;k++)m.Tube("concrete_kerb",Ring(k*Mathf.PI/20),Ring((k+1)*Mathf.PI/20),.044f,6);
                }
                for(int level=0;level<7;level++){
                    float phi=(level+1)*Mathf.PI/18, r=9.415f*Mathf.Cos(phi), y=13.30f+9.415f*Mathf.Sin(phi);
                    for(int k=0;k<48;k++){
                        float a=k*Mathf.PI/24,b=(k+1)*Mathf.PI/24;
                        m.Tube("concrete_kerb",P(x+r*Mathf.Cos(a),y,127+r*Mathf.Sin(a)),P(x+r*Mathf.Cos(b),y,127+r*Mathf.Sin(b)),.025f,6);
                    }
                }
                for(int k=0;k<7;k++){
                    float bx=x-15+4.9f*k,z=115.45f+Noise(k+7)*2.9f,h=2.9f+Noise(k+19)*7;
                    m.Box("plaster_render_sand",P(bx,h/2+.48f,z),P(5.16f,h,3.7f));
                    m.Box("concrete_kerb",P(bx,h+.47f,z),P(5.26f,.11f,3.80f));
                    m.Box(Frame,P(bx,.98f,z-1.86f),P(1.16f,1.01f,.06f));
                    for(int q=0;q<3;q++){
                        m.Box(Dark,P(bx-1.72f+q*1.44f,h*.70f,z-1.87f),P(.25f,.33f,.057f));
                        m.Box("concrete_kerb",P(bx-2.45f+q*1.68f,h/2+.48f,z-1.86f),P(.038f,h,.036f));
                    }
                }
            }
        }
        static void TerminalDetail(CoastalMesh gate)
        {
            for(int i=0;i<15;i++){
                float z=18+i*4.3f,x=22-i*.67f,h=13.4f-i*.24f;
                gate.Box(Glass,P(x-.09f,(h+6.9f)/2,z),P(.18f,h-6.9f,4.30f));
                gate.Box("coastal_roof",P(x+.65f,h+.23f,z),P(6.45f,.31f,4.49f),Quaternion.Euler(0,0,4));
                gate.Box(Stainless,P(x-.25f,h*.49f,z-2.12f),P(.21f,h,.18f));
                for(int k=0;k<4;k++){
                    float zz=z-1.62f+k*1.05f;
                    gate.Box(Frame,P(x-.195f,(h+1.9f)/2,zz),P(.06f,h-1.9f,.058f));
                }
                for(float yy=7.7f;yy<h-.2f;yy+=1.45f)gate.Box(Frame,P(x-.28f,yy,z),P(.07f,.043f,4.31f));
                gate.Box(Dark,P(x-.18f,1.17f,z),P(.13f,2.20f,1.23f));
                gate.Box(Glass,P(x-.27f,1.31f,z),P(.028f,1.37f,.97f));
            }
        }
        static void HarbourDetail(CoastalMesh dock)
        {
            // Taut mooring leads and fenders full of shadow are visible from the quay and the low bow view.
            dock.Tube("palm_bark",P(-25.50f,4.43f,17),P(-2.26f,.59f,34.7f),.039f,10);
            dock.Tube("palm_bark",P(-24.6f,4.12f,18.4f),P(-2.23f,.62f,42.9f),.032f,10);
            dock.Tube(Ivory,P(-24,3.92f,22.0f),P(-24,7.09f,22.0f),.085f,12);
            dock.Beam(Stainless,P(-25.17f,6.85f,22.0f),P(-22.84f,6.85f,22.0f),.057f,.06f);
            dock.Tube(Ivory,P(-24,7.09f,22.0f),P(-24,7.96f,22.0f),.036f,10);
            dock.Box(Ivory,P(-24,10.40f,68.4f),P(7.88f,1.40f,3.33f));
            dock.Box(Stainless,P(-24,11.16f,68.4f),P(8.37f,.18f,3.78f));
            for(int j=0;j<8;j++)dock.Box(Glass,P(-27.11f+j*.89f,10.55f,66.716f),P(.72f,.52f,.067f));
            dock.Tube(Ivory,P(-25.4f,11.24f,68.4f),P(-25.4f,13.8f,68.4f),.078f,12);
            for(int i=0;i<3;i++){
                float z=28.6f+i*24;
                for(int level=0;level<33;level++)dock.Beam(Stainless,P(7.36f,.5f+level*.34f,z-3.94f),P(7.87f,.5f+level*.34f,z-3.94f),.036f,.034f);
                for(int s=0;s<2;s++)dock.Beam(Stainless,P(7.36f+s*.51f,.3f,z-3.94f),P(7.36f+s*.51f,11.51f,z-3.94f),.040f,.04f);
                for(int j=0;j<14;j++){
                    float tx=-20.5f+2.1f*j;
                    dock.Tube(Frame,P(tx,18.12f,z-3.79f),P(tx,18.78f,z-3.79f),.019f,8);
                }
                dock.Tube(Frame,P(-20.50f,18.78f,z-3.79f),P(6.80f,18.78f,z-3.79f),.021f,8);
                dock.Box(Stainless,P(-2.03f,15.78f,z-3.93f),P(1.3f,1.25f,1.31f));dock.Box(Glass,P(-2.03f,15.90f,z-4.60f),P(1.12f,.72f,.04f));
            }
        }
        static void TreatmentDetail(CoastalMesh works)
        {
            for(int row=0;row<3;row++){
                float x=-25+16*row;
                for(int side=-1;side<=1;side+=2){
                    float sx=x+side*6.78f;
                    for(int k=0;k<11;k++)works.Tube(Yellow,P(sx,.6f,16.74f+k*1.87f),P(sx,1.47f,16.74f+k*1.87f),.019f,8);
                    foreach(float h in new[]{1.02f,1.47f})works.Tube(Yellow,P(sx,h,16.74f),P(sx,h,35.44f),.018f,8);
                }
                works.Tube(Frame,P(x-5.95f,.80f,24.23f),P(x+5.95f,.80f,24.23f),.12f,16);
                for(int j=0;j<7;j++){
                    float bx=x-4.9f+j*1.62f;
                    works.Tube(Frame,P(bx,.65f,24.22f),P(bx,.65f,26.16f),.038f,10);
                    works.Tube(Frame,P(bx,.60f,26.16f),P(bx,.74f,26.16f),.05f,8);
                }
            }
            for(int k=0;k<5;k++){
                float x=-32+k*16,z=37.9f;
                works.Tube(Frame,P(x,.1f,z),P(x,6.9f,z),.061f,10);
                works.Beam(Frame,P(x,6.77f,z),P(x+.71f,7.01f,z),.069f,.06f);
                works.Box("coastal_light",P(x+.73f,7.01f,z),P(.58f,.083f,.27f));
            }

        }
    }
}
