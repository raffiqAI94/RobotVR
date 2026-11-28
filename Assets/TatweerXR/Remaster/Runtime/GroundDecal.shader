// Ground detail decal (V-009): stains, repairs, dust and sand drifts on asphalt, concrete and pavers.
// A flat quad a few millimetres above the ground, multiply x2 blended (Blend DstColor SrcColor: result = 2 * src * dst).
// The decal therefore inherits the ground's own lighting (lightmap, sun, shadows, probes): no lighting seam, no lights
// evaluated, one textured blend per pixel. The texture holds the decal's albedo and coverage (alpha); _Reference is the
// linear albedo of the ground it is placed on, so full coverage reproduces the decal's albedo on that ground (up to 2x
// brighter than the ground: sand drifts on concrete fit, sand on dark asphalt reads as dust).
// UV0: texture coordinates (stamp 0..1 or metric tile); UV1: quad coordinates 0..1 (elliptical edge fade);
// vertex colour alpha: per-decal strength. Fog fades the decal to neutral (0.5 = no change).
Shader "TatweerXR/Remaster/GroundDecal"
{
    Properties
    {
        _BaseMap ("Decal albedo (RGB) and coverage (A)", 2D) = "white" {}
        _Reference ("Ground albedo, linear", Color) = (0.25, 0.25, 0.25, 1)
        _Strength ("Strength", Range(0, 1)) = 1
        _EdgeFade ("Edge fade (fraction of the radius)", Range(0.02, 1)) = 0.45
        _Contrast ("Coverage exponent", Range(0.25, 4)) = 1
        _Shape ("Edge shape: 0 ellipse, 1 rectangle", Range(0, 1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull (Off for decals inside imported models)", Float) = 2
        _UseQuad ("Quad fade and vertex strength (0 for decals inside imported models: UV1 is their lightmap UV)", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-50" "RenderPipeline" = "UniversalPipeline" "IgnoreProjector" = "True" }
        Pass
        {
            Name "GroundDecal"
            Tags { "LightMode" = "UniversalForward" }
            Blend DstColor SrcColor
            ZWrite Off
            ZTest LEqual
            Cull [_Cull]
            Offset -1, -1

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                half4 _Reference;
                half _Strength, _EdgeFade, _Contrast, _Shape, _UseQuad;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float2 uv : TEXCOORD0; float2 quad : TEXCOORD1; half4 color : COLOR; };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float2 quad : TEXCOORD1; half fog : TEXCOORD2; half strength : TEXCOORD3; };

            Varyings Vert(Attributes i)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(i.positionOS.xyz);
                o.uv = TRANSFORM_TEX(i.uv, _BaseMap);
                o.quad = i.quad;
                o.fog = ComputeFogFactor(o.positionCS.z);
                o.strength = lerp(1.0h, i.color.a, _UseQuad) * _Strength;
                return o;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                half4 t = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv);
                half2 q = abs((half2(i.quad) - 0.5h) * 2.0h);
                half r = lerp(length(q), max(q.x, q.y), _Shape);
                half edge = lerp(1.0h, 1.0h - smoothstep(1.0h - _EdgeFade, 1.0h, r), _UseQuad);
                half coverage = saturate(pow(max(t.a, 0.0h), _Contrast) * edge * i.strength);
                half3 multiplier = saturate(0.5h * t.rgb / max(_Reference.rgb, 0.005h));
                half3 c = lerp(half3(0.5h, 0.5h, 0.5h), multiplier, coverage);
                c = MixFogColor(c, half3(0.5h, 0.5h, 0.5h), i.fog);
                return half4(c, 1.0h);
            }
            ENDHLSL
        }
    }
}
