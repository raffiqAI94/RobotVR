Shader "TatweerXR/LiveOps/Atlas"
{
    // Packs every robot camera into one video frame.
    //   pano tile     : surround view, equirectangular, resampled from the fixed cameras of the surround rig
    //                   (three for the front view, four or five for the full circle)
    //   ptz, thermal, uav tiles : wherever the layout puts them; anything outside a tile stays black
    Properties { _MainTex ("Unused", 2D) = "black" {} }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _Cam0, _Cam1, _Cam2, _Cam3, _Cam4, _Ptz, _Thermal, _Uav;
            float4x4 _Rot0, _Rot1, _Rot2, _Rot3, _Rot4;   // body frame -> camera frame, rotation only
            float4 _Yaw;                    // yaw of cameras 0..3 (degrees, nose-relative)
            float4 _Rig;                    // yaw of camera 4, camera count, 1 when the cameras close the full circle, unused
            float4 _Range;                  // azimuth left, azimuth right, elevation top, elevation bottom (degrees)
            float4 _Lens;                   // tan(horizontal half angle), tan(vertical half angle), camera yaw step, seam blend half width (degrees)
            float4 _PanoRect, _PtzRect, _ThermalRect, _UavRect;   // each tile as left, bottom, right, top in frame coordinates 0..1
            // VR focus window (the "vr" preset): three cameras resampled into their own equirectangular tile around this frame's centre.
            sampler2D _Foc0, _Foc1, _Foc2;
            float4x4 _FRot0, _FRot1, _FRot2;   // body frame -> focus camera frame
            float4 _FocusRect;              // the tile (outside 0..1 when there is none)
            float4 _FocRange;               // azimuth left, right, elevation top, bottom of the window this frame (degrees)
            float4 _FocLens;                // tan(horizontal half angle), tan(vertical half angle), half a camera's sector, seam blend (degrees)
            float4 _FocYaw;                 // yaw of focus cameras 0..2 this frame (degrees, nose-relative)

            float2 Inside(float4 rect, float2 uv) { return (uv - rect.xy) / (rect.zw - rect.xy); }
            bool Covers(float4 rect, float2 uv) { return uv.x >= rect.x && uv.x < rect.z && uv.y >= rect.y && uv.y < rect.w; }

            float2 Project(float4x4 rotation, float3 direction)
            {
                float3 d = mul((float3x3)rotation, direction);
                // Behind a camera: park the lookup in the middle of its picture. Those samples carry no weight.
                return d.z > .05 ? float2(d.x / d.z / _Lens.x, d.y / d.z / _Lens.y) * .5 + .5 : float2(.5, .5);
            }

            // How much camera k contributes at this azimuth: all of it inside its own sector, a short blend across each seam.
            float Weight(float az, float yaw, float k)
            {
                if (k >= _Rig.y) return 0;
                float d = az - yaw;
                if (_Rig.z > .5) d = d - 360 * round(d / 360);   // the full circle wraps round behind the robot
                float sector = _Lens.z * .5;
                return 1 - smoothstep(sector - _Lens.w, sector + _Lens.w, abs(d));
            }

            float2 ProjectFocus(float4x4 rotation, float3 direction)
            {
                float3 d = mul((float3x3)rotation, direction);
                return d.z > .05 ? float2(d.x / d.z / _FocLens.x, d.y / d.z / _FocLens.y) * .5 + .5 : float2(.5, .5);
            }

            half4 frag(v2f_img i) : SV_Target
            {
                if (Covers(_FocusRect, i.uv))
                {
                    float2 q = saturate(Inside(_FocusRect, i.uv));
                    float faz = lerp(_FocRange.x, _FocRange.y, q.x), fel = lerp(_FocRange.w, _FocRange.z, q.y);
                    float fa = radians(faz), fe = radians(fel);
                    float3 fd = float3(cos(fe) * sin(fa), sin(fe), cos(fe) * cos(fa));
                    float3 w = 1 - smoothstep(_FocLens.z - _FocLens.w, _FocLens.z + _FocLens.w, abs(faz - _FocYaw.xyz));
                    half3 f = tex2Dlod(_Foc0, float4(ProjectFocus(_FRot0, fd), 0, 0)).rgb * w.x + tex2Dlod(_Foc1, float4(ProjectFocus(_FRot1, fd), 0, 0)).rgb * w.y
                            + tex2Dlod(_Foc2, float4(ProjectFocus(_FRot2, fd), 0, 0)).rgb * w.z;
                    return half4(f / max(w.x + w.y + w.z, 1e-4), 1);
                }
                // Tiles are separate textures sampled without mips, clamped at their own edges: neighbours never bleed into each other.
                half3 ptz = tex2Dlod(_Ptz, float4(saturate(Inside(_PtzRect, i.uv)), 0, 0)).rgb;
                half3 thermal = tex2Dlod(_Thermal, float4(saturate(Inside(_ThermalRect, i.uv)), 0, 0)).rgb;
                half3 uav = tex2Dlod(_Uav, float4(saturate(Inside(_UavRect, i.uv)), 0, 0)).rgb;

                float2 p = saturate(Inside(_PanoRect, i.uv));
                float az = lerp(_Range.x, _Range.y, p.x);
                float el = lerp(_Range.w, _Range.z, p.y);
                float a = radians(az), e = radians(el);
                float3 direction = float3(cos(e) * sin(a), sin(e), cos(e) * cos(a));
                // Every camera is sampled (no branches, so texture filtering stays well defined); weights pick and blend.
                float w0 = Weight(az, _Yaw.x, 0), w1 = Weight(az, _Yaw.y, 1), w2 = Weight(az, _Yaw.z, 2), w3 = Weight(az, _Yaw.w, 3), w4 = Weight(az, _Rig.x, 4);
                half3 pano = tex2D(_Cam0, Project(_Rot0, direction)).rgb * w0 + tex2D(_Cam1, Project(_Rot1, direction)).rgb * w1
                           + tex2D(_Cam2, Project(_Rot2, direction)).rgb * w2 + tex2D(_Cam3, Project(_Rot3, direction)).rgb * w3
                           + tex2D(_Cam4, Project(_Rot4, direction)).rgb * w4;
                pano /= max(w0 + w1 + w2 + w3 + w4, 1e-4);

                half3 colour = Covers(_PanoRect, i.uv) ? pano : Covers(_PtzRect, i.uv) ? ptz : Covers(_ThermalRect, i.uv) ? thermal : Covers(_UavRect, i.uv) ? uav : half3(0, 0, 0);
                return half4(colour, 1);
            }
            ENDHLSL
        }
    }
}
