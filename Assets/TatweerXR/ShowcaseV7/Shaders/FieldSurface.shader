Shader "TatweerXR7/Field surface"
{
    Properties { _Color ("Display colour",Color)=(0.25,0.78,0.72,1) }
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
            struct Input {float4 vertex:POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID};
            struct Output {float4 pos:SV_POSITION; UNITY_VERTEX_OUTPUT_STEREO};
            half4 _Color;
            Output vert(Input v)
            {
                Output o; UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_OUTPUT(Output,o); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos=UnityObjectToClipPos(v.vertex);return o;
            }
            half4 frag(Output i):SV_Target {return half4(_Color.rgb,1);}
            ENDHLSL
        }
    }
}
