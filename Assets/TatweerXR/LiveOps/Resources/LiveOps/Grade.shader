Shader "TatweerXR/LiveOps/Grade"
{
    // Develops a camera's linear HDR picture for the stream: exposure and white balance, contrast, filmic tone
    // mapping, saturation. Every step is per pixel, so pictures from neighbouring cameras still match at their seams.
    // The ptz camera adds a restrained bloom from sources brighter than display white (passes 1 and 2 build it).
    Properties { _MainTex ("Scene", 2D) = "black" {} }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always

        HLSLINCLUDE
        #include "UnityCG.cginc"
        sampler2D _MainTex, _BloomA, _BloomB, _BloomC;
        float4 _MainTex_TexelSize;
        float4 _Exposure;   // rgb: exposure times white balance
        float4 _Look;       // contrast, saturation, bloom strength, bloom threshold
        float4 _Curve;      // share of the filmic curve (0 neutral .. 1 filmic), black lift

        float3 Scene(float2 uv) { return max(tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb, 0); }

        // Four taps on the corners between pixels: with bilinear filtering this is a 4x4 box, enough for a halving step.
        float3 Box(float2 uv)
        {
            float4 d = _MainTex_TexelSize.xyxy * float4(-1, -1, 1, 1);
            return (Scene(uv + d.xy) + Scene(uv + d.zy) + Scene(uv + d.xw) + Scene(uv + d.zw)) * .25;
        }

        // ACES filmic curve (fit by Stephen Hill). Highlights roll off instead of clipping, shadows keep a soft toe.
        float3 Filmic(float3 c)
        {
            static const float3x3 toAces = { .59719, .35458, .04823,  .07600, .90834, .01566,  .02840, .13383, .83777 };
            static const float3x3 fromAces = { 1.60475, -.53108, -.07367,  -.10208, 1.10813, -.00605,  -.00327, -.07276, 1.07602 };
            c = mul(toAces, c);
            c = (c * (c + .0245786) - .000090537) / (c * (.983729 * c + .4329510) + .238081);
            return saturate(mul(fromAces, c));
        }

        // Neutral curve (Khronos PBR Neutral): tones below the shoulder stay exactly as lit, highlights compress
        // and lose a little colour on the way to white. Shadows keep their detail.
        float3 Neutral(float3 c)
        {
            const float start = .76, desaturate = .15;
            float low = min(c.r, min(c.g, c.b));
            c -= low < .08 ? low - 6.25 * low * low : .04;
            float peak = max(c.r, max(c.g, c.b));
            if (peak < start) return c;
            float d = 1 - start, compressed = 1 - d * d / (peak + d - start);
            c *= compressed / peak;
            return lerp(c, compressed.xxx, 1 - 1 / (desaturate * (peak - compressed) + 1));
        }
        ENDHLSL

        Pass   // 0: develop
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            half4 frag(v2f_img i) : SV_Target
            {
                float3 c = Scene(i.uv) * _Exposure.rgb;
                if (_Look.z > 0)
                    c += (tex2Dlod(_BloomA, float4(i.uv, 0, 0)).rgb + tex2Dlod(_BloomB, float4(i.uv, 0, 0)).rgb + tex2Dlod(_BloomC, float4(i.uv, 0, 0)).rgb) * (_Look.z / 3);
                c = pow(c / .18, _Look.x) * .18;           // contrast about middle grey, before the curve
                // The filmic curve sits about half a stop lower in the mid-tones; feed it accordingly so the blend only changes contrast.
                c = lerp(Neutral(c), Filmic(c * 1.45), _Curve.x);
                c += _Curve.y * (1 - c);                    // veiling glare of a real lens: blacks are never zero
                c = lerp(dot(c, float3(.2126, .7152, .0722)).xxx, c, _Look.y);
                return half4(saturate(c), 1);
            }
            ENDHLSL
        }

        Pass   // 1: bloom source, half size: only what is brighter than display white after exposure
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            half4 frag(v2f_img i) : SV_Target
            {
                float3 c = min(Box(i.uv) * _Exposure.rgb, 24);
                float peak = max(c.r, max(c.g, c.b)), knee = .5;
                float soft = clamp(peak - _Look.w + knee, 0, 2 * knee);
                soft = soft * soft / (4 * knee);
                return half4(c * max(soft, peak - _Look.w) / max(peak, 1e-4), 1);
            }
            ENDHLSL
        }

        Pass   // 2: halve
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            half4 frag(v2f_img i) : SV_Target { return half4(Box(i.uv), 1); }
            ENDHLSL
        }
    }
}
