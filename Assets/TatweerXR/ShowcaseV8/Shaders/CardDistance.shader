Shader "TatweerXR8/Card distance lettering"
{
    Properties
    {
        _MainTex("Glyph atlas", 2D) = "white" {}
        _Color("Ink", Color) = (1,1,1,1)
        _Bitmap("Bitmap fallback", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Transparent+5" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Cull Off ZTest LEqual ZWrite Off
        Blend SrcAlpha OneMinusSrcAlpha
        Pass
        {
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            half4 _Color;
            half _Bitmap;
            struct Vertex
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };
            Varyings vert(Vertex v)
            {
                Varyings o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_OUTPUT(Varyings,o);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                return o;
            }
            half4 frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                float4 texel = tex2D(_MainTex,i.uv);
                float edge = max(fwidth(texel.r), 1.0 / 255.0);
                float alpha = saturate((texel.r - 0.5) / edge + 0.5);
                return half4(_Color.rgb, _Color.a * lerp(alpha, texel.a, _Bitmap));
            }
            ENDHLSL
        }
    }
}
