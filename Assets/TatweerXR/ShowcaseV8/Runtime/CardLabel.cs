using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Showcase8
{
    // Coordinates are in metres on the front of the card. The origin is its upper left corner.
    public sealed class CardLabel : MonoBehaviour
    {
        [Serializable] sealed class Entry
        {
            public int c, x, y, w, h, left, top;
            public float advance;
        }

        [Serializable] sealed class Sheet
        {
            public int size, em;
            public Entry[] glyphs;
        }

        struct Glyph
        {
            public float left, right, top, bottom, advance;
            public Vector2 uvTL, uvTR, uvBR, uvBL;
        }

        struct Placed
        {
            public Glyph glyph;
            public float x, baseline;
        }

        const float LinePitch = 1.22f;
        const float Baseline = .91f;
        const int FallbackSize = 64;
        static readonly int Ink = Shader.PropertyToID("_Color");
        static readonly int Bitmap = Shader.PropertyToID("_Bitmap");
        static readonly int MainTex = Shader.PropertyToID("_MainTex");
        static readonly char[] Separators = { ' ', '\t' };
        static readonly Dictionary<char, Glyph> atlas = new Dictionary<char, Glyph>();
        static Material face;
        static Font fallback;
        readonly Dictionary<char, Glyph> fallbackGlyphs = new Dictionary<char, Glyph>();
        readonly List<Placed> placed = new List<Placed>();
        readonly List<Vector3> vertices = new List<Vector3>();
        readonly List<Vector2> uvs = new List<Vector2>();
        readonly List<int> indices = new List<int>();

        MaterialPropertyBlock tint;
        Mesh mesh;
        MeshRenderer output;
        float width, height, em;
        int maxLines;
        Color color;
        bool bitmap, fontDirty;
        string[] words;
        float left, right, top, bottom;

        public string Text { get; private set; } = "";
        public Rect Box => new Rect(0, -height, width, height);
        public Bounds LocalBounds => mesh ? mesh.bounds : new Bounds();
        public bool Fits
        {
            get
            {
                var b = LocalBounds;
                const float tolerance = .00005f;
                return b.min.x >= -tolerance && b.max.x <= width + tolerance &&
                       b.min.y >= -height - tolerance && b.max.y <= tolerance;
            }
        }

        static void LoadAtlas()
        {
            if (face && atlas.Count > 0) return;
            face = Resources.Load<Material>("TatweerCards/CardFace");
            var data = Resources.Load<TextAsset>("TatweerCards/CardMetrics");
            if (!face || !data || !face.mainTexture)
                throw new InvalidOperationException("Missing TatweerCards lettering resources. Import the complete card update.");
            var sheet = JsonUtility.FromJson<Sheet>(data.text);
            atlas.Clear();
            foreach (var g in sheet.glyphs)
            {
                float px = 1f / sheet.em, uv = 1f / sheet.size;
                float u0 = g.x * uv, u1 = (g.x + g.w) * uv;
                float v1 = 1f - g.y * uv, v0 = 1f - (g.y + g.h) * uv;
                atlas[(char)g.c] = new Glyph {
                    left = g.left * px, right = (g.left + g.w) * px,
                    top = g.top * px, bottom = (g.top - g.h) * px, advance = g.advance * px,
                    uvTL = new Vector2(u0,v1), uvTR = new Vector2(u1,v1),
                    uvBR = new Vector2(u1,v0), uvBL = new Vector2(u0,v0)
                };
            }
        }

        public static CardLabel Create(Transform parent, string name, Vector3 topLeft, float width,
                                       float height, float em, Color color, int maxLines = 1)
        {
            LoadAtlas();
            var obj = new GameObject(name);
            obj.layer = parent.gameObject.layer;
            obj.transform.SetParent(parent,false);
            obj.transform.localPosition = topLeft;
            var label = obj.AddComponent<CardLabel>();
            label.mesh = new Mesh { name = name + " lettering" };
            label.mesh.MarkDynamic();
            obj.AddComponent<MeshFilter>().sharedMesh = label.mesh;
            label.output = obj.AddComponent<MeshRenderer>();
            label.output.sharedMaterial = face;
            label.output.shadowCastingMode = ShadowCastingMode.Off;
            label.output.receiveShadows = false;
            label.output.lightProbeUsage = LightProbeUsage.Off;
            label.output.reflectionProbeUsage = ReflectionProbeUsage.Off;
            label.output.enabled = false;
            label.tint = new MaterialPropertyBlock();
            label.width = width;
            label.height = height;
            label.em = em;
            label.color = color;
            label.maxLines = Mathf.Max(1,maxLines);
            label.Paint();
            return label;
        }

        public void SetBox(float width, float height)
        {
            if (this.width == width && this.height == height) return;
            this.width = width;
            this.height = height;
            Rebuild();
        }

        public void SetColor(Color value)
        {
            if (color == value) return;
            color = value;
            Paint();
        }

        public void Set(string value, Color ink)
        {
            SetColor(ink);
            Set(value);
        }

        public void Set(string value)
        {
            value = value ?? "";
            if (Text == value) return;
            Text = value;
            words = value.Replace("\r","").Replace("\n"," \n ").Split(Separators,StringSplitOptions.RemoveEmptyEntries);
            bitmap = false;
            foreach (char c in value)
                if (!char.IsWhiteSpace(c) && !atlas.ContainsKey(c)) { bitmap = true; break; }
            Font.textureRebuilt -= FontUpdated;
            if (bitmap && isActiveAndEnabled) Font.textureRebuilt += FontUpdated;
            Rebuild();
        }

        void Paint()
        {
            tint.Clear();
            tint.SetColor(Ink,color);
            tint.SetFloat(Bitmap,bitmap ? 1f : 0f);
            if (bitmap && fallback) tint.SetTexture(MainTex,fallback.material.mainTexture);
            output.SetPropertyBlock(tint);
        }

        void OnEnable()
        {
            if (!bitmap) return;
            Font.textureRebuilt += FontUpdated;
            fontDirty = true;
        }

        void OnDisable() => Font.textureRebuilt -= FontUpdated;

        void FontUpdated(Font changed)
        {
            if (changed == fallback) fontDirty = true;
        }

        void LateUpdate()
        {
            if (fontDirty) Rebuild();
        }

        void OnDestroy()
        {
            Font.textureRebuilt -= FontUpdated;
            if (mesh) Destroy(mesh);
        }

        // Preserve user-entered Unicode with Unity's native fallback font, as in earlier releases.
        // All supplied scene copy and controls use the immutable signed-distance atlas.
        void LoadFallback()
        {
            if (!fallback) fallback = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            fallback.RequestCharactersInTexture(Text + " ?",FallbackSize,FontStyle.Normal);
            fallbackGlyphs.Clear();
            foreach (char c in Text + " ?")
            {
                if (fallbackGlyphs.ContainsKey(c)) continue;
                if (!fallback.GetCharacterInfo(c,out var info,FallbackSize,FontStyle.Normal) &&
                    !fallback.GetCharacterInfo('?',out info,FallbackSize,FontStyle.Normal)) continue;
                const float px = 1f / FallbackSize;
                fallbackGlyphs[c] = new Glyph {
                    left = info.minX * px, right = info.maxX * px,
                    top = info.maxY * px, bottom = info.minY * px, advance = info.advance * px,
                    uvTL = info.uvTopLeft, uvTR = info.uvTopRight, uvBR = info.uvBottomRight, uvBL = info.uvBottomLeft
                };
            }
        }

        bool Layout(float scale, int lineLimit)
        {
            var glyphs = bitmap ? fallbackGlyphs : atlas;
            float space = glyphs.TryGetValue(' ',out var blank) ? blank.advance : .3f;
            float x = 0;
            int line = 0;
            left = right = top = bottom = 0;
            placed.Clear();
            foreach (string word in words)
            {
                if (word == "\n") { x = 0; line++; continue; }
                float wordWidth = 0;
                foreach (char c in word)
                    if (glyphs.TryGetValue(c,out var metric)) wordWidth += metric.advance;
                if (x > 0 && maxLines > 1 && (x + space + wordWidth) * scale > width)
                {
                    x = 0;
                    line++;
                }
                if (x > 0) x += space;
                float baseline = -Baseline - line * LinePitch;
                foreach (char c in word)
                {
                    if (!glyphs.TryGetValue(c,out var g)) continue;
                    if (g.right > g.left && g.top > g.bottom)
                    {
                        placed.Add(new Placed { glyph=g, x=x, baseline=baseline });
                        left = Mathf.Min(left,x + g.left);
                        right = Mathf.Max(right,x + g.right);
                        bottom = Mathf.Min(bottom,baseline + g.bottom);
                        top = Mathf.Max(top,baseline + g.top);
                    }
                    x += g.advance;
                }
            }
            return line + 1 <= lineLimit && (right-left) * scale <= width && (top-bottom) * scale <= height;
        }

        void Rebuild()
        {
            mesh.Clear();
            if (words == null || words.Length == 0 || width <= 0 || height <= 0 || em <= 0)
            {
                output.enabled = false;
                mesh.bounds = new Bounds();
                fontDirty = false;
                return;
            }
            if (bitmap) LoadFallback();
            Paint();
            int paragraphs = 1;
            foreach (string word in words) if (word == "\n") paragraphs++;
            int limit = Mathf.Max(paragraphs,maxLines);
            float size = em;
            if (!Layout(size,limit))
            {
                float low = 0, high = em;
                for (int i=0; i<12; i++)
                {
                    float mid = (low+high)*.5f;
                    if (Layout(mid,limit)) low=mid;
                    else high=mid;
                }
                size = low;
                Layout(size,limit);
            }
            vertices.Clear();
            uvs.Clear();
            indices.Clear();
            foreach (var letter in placed)
            {
                var g = letter.glyph;
                float x0 = (letter.x+g.left-left)*size, x1 = (letter.x+g.right-left)*size;
                float y1 = (letter.baseline+g.top-top)*size, y0 = (letter.baseline+g.bottom-top)*size;
                int k = vertices.Count;
                vertices.Add(new Vector3(x0,y1,0)); vertices.Add(new Vector3(x1,y1,0));
                vertices.Add(new Vector3(x1,y0,0)); vertices.Add(new Vector3(x0,y0,0));
                uvs.Add(g.uvTL); uvs.Add(g.uvTR); uvs.Add(g.uvBR); uvs.Add(g.uvBL);
                indices.Add(k); indices.Add(k+1); indices.Add(k+2);
                indices.Add(k); indices.Add(k+2); indices.Add(k+3);
            }
            mesh.SetVertices(vertices);
            mesh.SetUVs(0,uvs);
            mesh.SetTriangles(indices,0,true);
            output.enabled = vertices.Count > 0;
            fontDirty = false;
        }
    }
}
