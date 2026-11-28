Shader "TatweerXR8/Field surface"
{
    Properties
    {
        _Color ("Display colour",Color)=(0.25,0.78,0.72,1)
        [HideInInspector] _VertexFinish ("Panel finish", Float)=0
    }
    SubShader
    {
        Tags {"RenderType"="Opaque" "Queue"="Geometry"}
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            struct Input {float4 vertex:POSITION; fixed4 finish:COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID};
            struct Output {float4 pos:SV_POSITION; half3 finish:TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO};
            half4 _Color;
            half _VertexFinish;
            Output vert(Input v)
            {
                Output o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(Output,o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos = UnityObjectToClipPos(v.vertex);
                half3 shade = v.finish.rgb;
                #ifndef UNITY_COLORSPACE_GAMMA
                    shade = GammaToLinearSpace(shade);
                #endif
                o.finish = lerp(half3(1,1,1), shade, _VertexFinish);
                return o;
            }
            half4 frag(Output i):SV_Target {return half4(_Color.rgb * i.finish,1);}
            ENDHLSL
        }
    }
}
