using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Showcase8
{
    // A single mesh/draw for an inset panel, its rounded rim and optional captive fasteners.
    internal sealed class WorldCardBody : MonoBehaviour
    {
        const int CornerSteps = 4;
        const int RingSize = (CornerSteps + 1) * 4;
        static readonly int UseFinish = Shader.PropertyToID("_VertexFinish");
        Mesh shell;

        internal static MeshRenderer Create(Transform parent, string name, Vector3 position, Vector3 size,
            float radius, Material surface, Color face, Color rim, bool fasteners = false, bool clickable = false,
            float standHeight = 0f)
        {
            var go = new GameObject(name);
            go.layer = parent.gameObject.layer;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = position;
            var body = go.AddComponent<WorldCardBody>();
            body.shell = MakeShell(name, size, radius, face, rim, fasteners, standHeight);
            go.AddComponent<MeshFilter>().sharedMesh = body.shell;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = surface;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            var paint = new MaterialPropertyBlock();
            paint.SetFloat(UseFinish, 1f);
            paint.SetColor("_Color", Color.white);
            renderer.SetPropertyBlock(paint);
            if (clickable) go.AddComponent<BoxCollider>().size = size;
            return renderer;
        }

        static Mesh MakeShell(string name, Vector3 size, float radius, Color face, Color rim, bool fasteners, float standHeight)
        {
            float w = size.x / 2f, h = size.y / 2f, z = size.z / 2f;
            radius = Mathf.Min(radius, Mathf.Min(w,h) * .75f);
            float edge = Mathf.Min(radius * .48f, .010f);
            var vertices = new List<Vector3>();
            var colors = new List<Color32>();
            var indices = new List<int>();

            int Vert(float x, float y, float depth, Color shade)
            {
                int index = vertices.Count;
                vertices.Add(new Vector3(x, y, depth));
                colors.Add(shade);
                return index;
            }

            int Ring(float inset, float depth, Color shade)
            {
                int start = vertices.Count;
                float r = radius - inset;
                for (int corner = 0; corner < 4; corner++)
                {
                    float cx = corner < 2 ? w - radius : radius - w;
                    float cy = corner == 1 || corner == 2 ? h - radius : radius - h;
                    for (int step = 0; step <= CornerSteps; step++)
                    {
                        float angle = (-1 + corner + (float)step / CornerSteps) * Mathf.PI / 2;
                        Vert(cx + r * Mathf.Cos(angle), cy + r * Mathf.Sin(angle), depth, shade);
                    }
                }
                return start;
            }

            void Stitch(int outer, int inner, int count)
            {
                for (int i = 0; i < count; i++)
                {
                    int n = (i+1) % count;
                    indices.Add(outer+i); indices.Add(inner+n); indices.Add(outer+n);
                    indices.Add(outer+i); indices.Add(inner+i); indices.Add(inner+n);
                }
            }

            void Fill(int ring, int middle, int count)
            {
                for (int i = 0; i < count; i++)
                {
                    indices.Add(middle); indices.Add(ring+(i+1)%count); indices.Add(ring+i);
                }
            }

            int back = Ring(0, z, Color.Lerp(rim, Color.black, .43f));
            int shoulder = Ring(0, -z * .25f, rim);
            int lip = Ring(edge * .48f, -z, Color.Lerp(rim, Color.white, .18f));
            int trim = Ring(edge, -z, rim);
            int inset = Ring(edge * 1.35f, -z * .77f, face);
            Stitch(back, shoulder, RingSize);
            Stitch(shoulder, lip, RingSize);
            Stitch(lip, trim, RingSize);
            Stitch(trim, inset, RingSize);
            Fill(inset, Vert(0, 0, -z * .77f, face), RingSize);

            int backCenter = Vert(0,0,z,Color.Lerp(rim,Color.black,.43f));
            for (int i = 0; i < RingSize; i++)
            {
                indices.Add(backCenter); indices.Add(back+i); indices.Add(back+(i+1)%RingSize);
            }

            // Extrude a metal stem and foot into the same panel mesh when it stands on the floor.
            void Mount(float xRadius, float zRadius, float low, float high)
            {
                const int sides = 8;
                int bottomRing = vertices.Count;
                for (int level = 0; level < 2; level++)
                {
                    for (int i = 0; i < sides; i++)
                    {
                        float angle = (i + .5f) * 2f * Mathf.PI / sides;
                        float x = Mathf.Cos(angle), depth = Mathf.Sin(angle);
                        Color metal = Color.Lerp(rim,Color.white,.07f + .22f * Mathf.Max(0f,-x - depth*.3f));
                        Vert(xRadius*x, level == 0 ? low : high, .035f + zRadius*depth, metal);
                    }
                }
                int topRing = bottomRing + sides;
                for (int i = 0; i < sides; i++)
                {
                    int n = (i+1)%sides;
                    indices.Add(bottomRing+i); indices.Add(topRing+i); indices.Add(topRing+n);
                    indices.Add(bottomRing+i); indices.Add(topRing+n); indices.Add(bottomRing+n);
                }
                Fill(topRing, Vert(0, high, .035f, rim), sides);
            }
            if (standHeight > h)
            {
                Mount(.040f,.043f,-standHeight+.032f,-h+.047f);
                Mount(.183f,.128f,-standHeight,-standHeight+.042f);
            }

            if (fasteners)
            {
                const int sides = 8;
                float diameter = Mathf.Min(.016f, h * .09f);
                foreach (int dx in new[] {-1, 1})
                foreach (int dy in new[] {-1, 1})
                {
                    float x = dx * (w - radius * .90f), y = dy * (h - radius * .90f);
                    float headZ = -z - .0003f;
                    int ring = vertices.Count;
                    for (int i = 0; i < sides; i++)
                    {
                        float a = i * 2f * Mathf.PI / sides;
                        Vert(x + diameter * .5f * Mathf.Cos(a), y + diameter * .5f * Mathf.Sin(a), headZ,
                            Color.Lerp(rim, Color.white, .35f));
                    }
                    int socket = vertices.Count;
                    for (int i = 0; i < sides; i++)
                    {
                        float a = i * 2f * Mathf.PI / sides;
                        Vert(x + diameter * .21f * Mathf.Cos(a), y + diameter * .21f * Mathf.Sin(a), headZ,
                            Color.Lerp(rim, Color.black, .65f));
                    }
                    Stitch(ring, socket, sides);
                    Fill(socket, Vert(x, y, headZ, Color.Lerp(rim, Color.black, .65f)), sides);
                }
            }
            var mesh = new Mesh { name = name + " shell" };
            mesh.SetVertices(vertices);
            mesh.SetColors(colors);
            mesh.SetTriangles(indices, 0);
            mesh.RecalculateBounds();
            return mesh;
        }

        void OnDestroy()
        {
            if (shell) Destroy(shell);
        }
    }
}
