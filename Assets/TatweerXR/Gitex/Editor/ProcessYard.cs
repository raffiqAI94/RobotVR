using UnityEditor;
using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        internal static Material GravelSurface()
        {
            const string path="Assets/TatweerXR/Gitex/ProcessArt/Graded aggregate.mat";
            var m=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!m){m=new Material(AssetDatabase.LoadAssetAtPath<Material>("Assets/TatweerXR/Remaster/Art/Materials/gravel.mat"));AssetDatabase.CreateAsset(m,path);}
            const string root="Assets/TatweerSolarStudy/Textures/";
            m.SetTexture("_BaseMap",AssetDatabase.LoadAssetAtPath<Texture2D>(root+"Gulf_aggregate_albedo.jpg"));
            m.SetTexture("_BumpMap",AssetDatabase.LoadAssetAtPath<Texture2D>(root+"gravel_floor_nor_gl_2k.jpg"));m.EnableKeyword("_NORMALMAP");
            m.SetTextureScale("_BaseMap",new Vector2(.55f,.55f));m.SetColor("_BaseColor",Color.white);
            m.SetFloat("_BumpScale",.82f);m.SetFloat("_Smoothness",.11f);EditorUtility.SetDirty(m);return m;
        }
        static void Apron(Transform env,string id,bool oil=false)
        {
            var m=Part(env,id+"_aggregate_and_earthworks",Vector3.zero);
            m.Box("process_gravel",0,-.015f,43,174,.05f,160);
            var rnd=new System.Random(oil?713:216);
            float Frac()=>(float)rnd.NextDouble();
            // Shallow drainage ditch and aggregate scree bank between the yard and the desert scrub.
            for(int i=0;i<25;i++){
                float x=-68+i*5.9f,z=64f+3.2f*Mathf.Sin(i*.83f);
                m.Taper("desert_sand",V(x,-.47f,z),V(x+.37f,.47f+.4f*Frac(),z+1.2f),4.0f+Frac(),1.05f,7);
            }
            for(int i=0;i<(oil?530:230);i++){
                float x=-46+92*Frac(),z=-4+66*Frac();if(!oil && Mathf.Abs(x)<4.4f)continue;
                float r=.035f+.085f*Frac();m.Taper(i%4==0?Cement:"sandstone",V(x,.006f,z),V(x+.19f*r,.018f+r*.53f,z+.14f*r),r,r*.35f,5);
            }
            if(oil){
                for(int i=0;i<95;i++){
                    float x=-66+131*Frac(),z=17+71*Frac();
                    if(Mathf.Abs(x-32)<12 && z>65)continue;
                    float h=.19f+Frac()*.45f;
                    for(int j=0;j<3;j++){
                        var end=V(x+(.5f-Frac())*h,h*(.65f+.35f*Frac()),z+(.5f-Frac())*h);
                        m.Taper("sandstone",V(x,.01f,z),end,.027f,.009f,5);
                        m.Taper("plaster_render_sand",end-Vector3.up*.11f,end+Vector3.up*.04f,.13f,.055f,6);
                    }
                }
            }
            m.Finish();
        }
        static void UtilityRuns(ProcessMesh m,Vector3 at,int count,float length)
        {
            for(int j=0;j<count;j++){
                float z=at.z+j*1.2f,x=at.x;
                m.Tube(j%3==0?White:Silver,V(x,at.y,z),V(x+length,at.y,z),j%3==0?.19f:.125f,14);
                for(float xx=x+.8f;xx<x+length;xx+=4.5f){
                    m.Tube(Zinc,V(xx,at.y,z),V(xx+.054f,at.y,z),j%3==0?.21f:.14f,14);
                    if(j==0){m.Box(Zinc,xx,at.y-.22f,z+(count-1)*.6f,.24f,.2f,count*1.25f);
                        m.Box(Zinc,xx,at.y*.49f,z-.35f,.12f,at.y-.2f,.13f);
                        m.Box(Zinc,xx,at.y*.49f,z+(count-1)*1.2f+.35f,.12f,at.y-.2f,.13f);}
                }
            }
        }
    }
}
