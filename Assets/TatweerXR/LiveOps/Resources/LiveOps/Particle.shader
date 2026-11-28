Shader "TatweerXR/LiveOps/Particle"
{
    Properties { _Glow ("Additive glow", Float) = 0 }
    SubShader
    {
        Tags {"Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True"}
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        Cull Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct Input { float4 vertex : POSITION; float4 color : COLOR; float2 uv : TEXCOORD0; };
            struct Output { float4 pos : SV_POSITION; float4 color : COLOR; float2 uv : TEXCOORD0; };
            half _Glow;
            Output vert(Input v) { Output o; o.pos = UnityObjectToClipPos(v.vertex); o.color = v.color; o.uv = v.uv; return o; }
            half4 frag(Output i) : SV_Target
            {
                half d = length(i.uv - .5) * 2;
                half a = smoothstep(1, .15, d);
                return half4(i.color.rgb * (1 + _Glow * 2), i.color.a * a * a);
            }
            ENDHLSL
        }
    }
}
