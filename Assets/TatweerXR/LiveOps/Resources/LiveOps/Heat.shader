Shader "TatweerXR/LiveOps/Heat"
{
    Properties { _Intensity ("Intensity", Float) = 1 }
    SubShader
    {
        Tags {"Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True"}
        Blend One One
        ZWrite Off
        ZTest Always
        Cull Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct Output { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
            half _Intensity;
            Output vert(float4 vertex : POSITION, float2 uv : TEXCOORD0) { Output o; o.pos = UnityObjectToClipPos(vertex); o.uv = uv; return o; }
            half4 frag(Output i) : SV_Target
            {
                half d = length(i.uv - .5) * 2;
                half a = smoothstep(1, 0, d);
                half h = a * a * _Intensity;
                return half4(h, h, h, 1);
            }
            ENDHLSL
        }
    }
}
