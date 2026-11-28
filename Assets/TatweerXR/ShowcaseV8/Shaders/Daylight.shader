Shader "TatweerXR8/Daylight sky"
{
    Properties { _MainTex ("Daylight panorama", 2D) = "white" {} }
    SubShader
    {
        Tags {"Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox"}
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            struct Input {float4 vertex : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID};
            struct Output {float4 pos : SV_POSITION; float3 ray : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO};
            sampler2D _MainTex;
            Output vert(Input v)
            {
                Output o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(Output,o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos=UnityObjectToClipPos(v.vertex);o.ray=v.vertex.xyz;return o;
            }
            half4 frag(Output i) : SV_Target
            {
                float3 d=normalize(i.ray);
                float2 uv=float2(.5+atan2(d.z,d.x)/6.2831853,.5+asin(clamp(d.y,-1,1))/3.14159265);
                return tex2D(_MainTex,uv);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
