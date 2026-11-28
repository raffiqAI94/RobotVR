Shader "TatweerXR/LiveOps/Solid"
{
    Properties { _Color ("Color", Color) = (1,1,1,1) _Emission ("Emission", Color) = (0,0,0,0) }
    SubShader
    {
        Tags {"RenderType"="Opaque" "Queue"="Geometry"}
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct Input { float4 vertex : POSITION; float3 normal : NORMAL; };
            struct Output { float4 pos : SV_POSITION; float3 normal : TEXCOORD0; };
            half4 _Color, _Emission;
            Output vert(Input v) { Output o; o.pos = UnityObjectToClipPos(v.vertex); o.normal = UnityObjectToWorldNormal(v.normal); return o; }
            half4 frag(Output i) : SV_Target
            {
                half light = saturate(dot(normalize(i.normal), normalize(half3(.35,.8,.3)))) * .7 + .3;
                return half4(_Color.rgb * light + _Emission.rgb, 1);
            }
            ENDHLSL
        }
    }
}
