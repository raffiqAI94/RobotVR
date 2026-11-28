Shader "TatweerXR7/Field lettering"
{
    Properties { _MainTex ("Glyph atlas",2D)="white"{} }
    SubShader
    {
        Tags {"RenderType"="Transparent" "Queue"="Transparent+5" "IgnoreProjector"="True"}
        Cull Off ZWrite Off ZTest LEqual Blend SrcAlpha OneMinusSrcAlpha
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            struct Input {float4 vertex:POSITION; float2 uv:TEXCOORD0; fixed4 color:COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID};
            struct Output {float4 pos:SV_POSITION; float2 uv:TEXCOORD0; fixed4 color:COLOR; UNITY_VERTEX_OUTPUT_STEREO};
            Output vert(Input v)
            {
                Output o;UNITY_SETUP_INSTANCE_ID(v);UNITY_INITIALIZE_OUTPUT(Output,o);UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos=UnityObjectToClipPos(v.vertex);o.uv=v.uv;o.color=v.color;return o;
            }
            half4 frag(Output i):SV_Target {return half4(i.color.rgb,i.color.a*tex2D(_MainTex,i.uv).a);}
            ENDHLSL
        }
    }
}
