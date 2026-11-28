Shader "TatweerXR/LiveOps/Sky"
{
    // The site's own cloud panorama as a physically plausible sky: brighter than the ground it lights, hazing to the
    // fog colour at the horizon so distant structures sink into it, with the sun where the sun light comes from.
    // Everything depends on the view direction only, so every camera of the surround rig draws the same sky.
    // The look values are set by SiteLook at run time; declared here as well so a saved material (used to bake
    // reflection probes and lighting in remastered scenes) keeps them.
    Properties
    {
        _MainTex ("Cloud panorama", 2D) = "white" {}
        _Haze ("Haze colour (rgb), band (a)", Vector) = (0.72, 0.8, 0.88, 0.12)
        _SunDir ("Towards the sun", Vector) = (0.4, 0.6, 0.4, 0)
        _SunColor ("Sun colour x strength", Vector) = (2.15, 2.06, 1.9, 0)
        _SkyLook ("Exposure, deepen, disc, glow", Vector) = (1.1, 0.5, 6, 1)
        _SkyRotation ("Panorama rotation about up (degrees)", Float) = 0
        _SkyGain ("Panorama gain (HDR panoramas)", Float) = 1
    }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct Output { float4 pos : SV_POSITION; float3 ray : TEXCOORD0; };
            sampler2D _MainTex;
            float4 _Haze;       // rgb haze colour at the horizon, a: height of the haze band (sine of the elevation)
            float4 _SunDir;     // xyz towards the sun
            float4 _SunColor;   // rgb sun colour times strength
            float4 _SkyLook;    // exposure, zenith deepening, sun disc strength, glow strength
            float _SkyRotation; // remaster: aligns an HDR panorama's own sun with the scene sun (0 = as before)
            float _SkyGain;     // remaster: brings an HDR panorama to the LDR panoramas' level (1 = as before)
            Output vert(float4 vertex : POSITION) { Output o; o.pos = UnityObjectToClipPos(vertex); o.ray = vertex.xyz; return o; }
            half4 frag(Output i) : SV_Target
            {
                float3 d = normalize(i.ray);
                // Level 0 on purpose: the wrap of the longitude would otherwise pick the smallest mip and draw a seam line.
                float r = radians(_SkyRotation), cr = cos(r), sr = sin(r);
                float3 p = float3(cr * d.x - sr * d.z, d.y, sr * d.x + cr * d.z);
                float2 uv = float2(.5 + atan2(p.z, p.x) / 6.2831853, .5 + asin(clamp(p.y, -1, 1)) / 3.14159265);
                float3 sky = tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb * _SkyLook.x * _SkyGain;
                sky *= lerp(1, .78, saturate(d.y) * _SkyLook.y);                     // a deeper blue overhead
                float haze = pow(1 - saturate(d.y / _Haze.a), 2.4);
                sky = lerp(sky, _Haze.rgb, d.y > 0 ? haze * .92 : 1);
                float toSun = saturate(dot(d, normalize(_SunDir.xyz)));
                float glow = pow(toSun, 9) * .22 + pow(toSun, 90) * .9;
                float disc = smoothstep(.99990, .99996, toSun);
                sky += _SunColor.rgb * (glow * _SkyLook.w + disc * _SkyLook.z) * saturate(d.y * 30 + .3);
                return half4(sky, 1);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
