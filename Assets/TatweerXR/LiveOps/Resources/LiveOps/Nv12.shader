Shader "TatweerXR/LiveOps/Nv12"
{
    // Converts the finished frame to NV12 on the GPU: a single-channel target, W wide and 1.5 H tall.
    // Buffer rows 0..H-1 are the luma plane from the top of the picture down; rows H..1.5H-1 hold the
    // interleaved Cb/Cr plane at half resolution. BT.709, limited range. The encoder takes it as it is.
    Properties { _MainTex ("Frame", 2D) = "black" {} }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            float4 _Size;   // picture width, picture height, 1 when the first row read back is the bottom of this target

            float3 Picture(float2 uv)
            {
                float3 c = tex2Dlod(_MainTex, float4(uv, 0, 0)).rgb;
            #ifndef UNITY_COLORSPACE_GAMMA
                c = LinearToGammaSpace(c);
            #endif
                return saturate(c);
            }

            float4 frag(v2f_img i) : SV_Target
            {
                float W = _Size.x, H = _Size.y;
                float column = floor(i.uv.x * W);
                float row = floor(i.uv.y * H * 1.5);
                if (_Size.z < .5) row = H * 1.5 - 1 - row;
                float value;
                if (row < H)
                {
                    float3 c = Picture(float2((column + .5) / W, 1 - (row + .5) / H));
                    value = (16 + 219 * dot(c, float3(.2126, .7152, .0722))) / 255;
                }
                else
                {
                    // The lookup sits on the corner shared by the four pixels of the chroma sample: bilinear filtering averages them.
                    float chromaRow = row - H, chromaColumn = floor(column * .5);
                    float3 c = Picture(float2((chromaColumn * 2 + 1) / W, 1 - (chromaRow * 2 + 1) / H));
                    float cb = (128 + 224 * dot(c, float3(-.114572, -.385428, .5))) / 255;
                    float cr = (128 + 224 * dot(c, float3(.5, -.454153, -.045847))) / 255;
                    value = fmod(column, 2) < .5 ? cb : cr;
                }
                return float4(value, value, value, 1);
            }
            ENDHLSL
        }
    }
}
