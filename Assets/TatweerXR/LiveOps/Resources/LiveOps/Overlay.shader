Shader "TatweerXR/LiveOps/Overlay"
{
    Properties { _Color ("Color", Color) = (0,1,1,1) }
    SubShader
    {
        Tags {"Queue"="Overlay" "RenderType"="Transparent" "IgnoreProjector"="True"}
        Blend SrcAlpha OneMinusSrcAlpha
        ZWrite Off
        ZTest Always
        Cull Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            half4 _Color;
            float4 vert(float4 vertex : POSITION) : SV_POSITION { return UnityObjectToClipPos(vertex); }
            half4 frag() : SV_Target { return _Color; }
            ENDHLSL
        }
    }
}
