Shader "TatweerXR/LiveOps/Thermal"
{
    Properties { _MainTex ("Scene", 2D) = "black" {} _HeatTex ("Heat", 2D) = "black" {} _Ramp ("Palette", 2D) = "white" {} }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _MainTex, _HeatTex, _Ramp;
            float4 _MainTex_TexelSize;
            half4 frag(v2f_img i) : SV_Target
            {
                half3 c = tex2D(_MainTex, i.uv).rgb;
                half3 blur = (tex2D(_MainTex, i.uv + _MainTex_TexelSize.xy * half2(2.5, 0)).rgb + tex2D(_MainTex, i.uv - _MainTex_TexelSize.xy * half2(2.5, 0)).rgb
                    + tex2D(_MainTex, i.uv + _MainTex_TexelSize.xy * half2(0, 2.5)).rgb + tex2D(_MainTex, i.uv - _MainTex_TexelSize.xy * half2(0, 2.5)).rgb) * .25;
                half lum = dot(lerp(c, blur, .6), half3(.299, .587, .114));
                half heat = tex2D(_HeatTex, i.uv).r;
                half t = saturate(pow(saturate(lum), .55) * .46 + .05 + heat);
                half2 p = i.uv - .5;
                half3 color = tex2D(_Ramp, half2(t, .5)).rgb * (1 - dot(p, p) * .35);
                return half4(color, 1);
            }
            ENDHLSL
        }
    }
}
