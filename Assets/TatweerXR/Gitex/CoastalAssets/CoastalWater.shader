Shader "TatweerXR/Gitex/CoastalWater" {
 Properties { _BaseColor ("Water",Color)=(.035,.29,.42,1) _Wave ("Ripple strength",Float)=1 }
 SubShader {
 Tags {"RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" "Queue"="Geometry"}
 Pass {
 HLSLPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
 #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
 CBUFFER_START(UnityPerMaterial)
 half4 _BaseColor; float _Wave;
 CBUFFER_END
 float _GitexWaterTime;
 struct IN { float4 pos:POSITION; }; struct OUT { float4 pos:SV_POSITION; float3 world:TEXCOORD0; };
 OUT vert(IN v){OUT o;o.world=TransformObjectToWorld(v.pos.xyz);o.pos=TransformWorldToHClip(o.world);return o;}
 half4 frag(OUT i):SV_Target {
 float2 p=i.world.xz;float t=_GitexWaterTime;
 float a=dot(p,float2(.16,.38))+1.35*t;
 float phase=.62*sin(p.x*.47+p.y*.13+t*.29)+.47*sin(p.x*.19-p.y*.84);
 float2 dp=float2(.016,.024)*cos(a);
 dp+=float2(.072,.106)*cos(dot(p,float2(1.34,3.17))+2.8*phase+t*1.9);
 dp+=float2(.049,-.082)*cos(dot(p,float2(2.85,-5.21))+2.3*phase+t*2.3);
 dp+=float2(.035,.058)*cos(dot(p,float2(7.5,12.7))+3.4*phase+t*3.1);
 float3 n=normalize(float3(dp.x*_Wave,1,dp.y*_Wave));
 float3 v=GetWorldSpaceNormalizeViewDir(i.world);
 Light l=GetMainLight();float3 h=normalize(l.direction+v);
 float f=pow(1-saturate(dot(v,n)),3);
 float bands=sin(dot(p,float2(4.3,6.7))+4.6*phase+t*2.47);
 float3 rgb=_BaseColor.rgb*(.69+.56*dp.y+.13*bands);
 rgb+=float3(.10,.20,.24)*f*(.40+.60*saturate(1.7*dp.y+.43));
 rgb+=float3(.18,.30,.32)*smoothstep(.14,.23,dp.y)*(.63+.37*bands);
 rgb+=l.color*pow(saturate(dot(n,h)),170)*1.25;
 return float4(rgb,1);
 }
 ENDHLSL
 }
 }}
