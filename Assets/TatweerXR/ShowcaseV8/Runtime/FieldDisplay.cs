using System;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    // The physical choice faces keep their original positions for ray, gaze and controller input.
    internal sealed class FieldDisplay : IDisposable
    {
        readonly GameObject root;
        readonly Material surface;
        readonly CardLabel section, title, prompt, feedback;
        readonly CardLabel[] captions = new CardLabel[2];
        readonly MeshRenderer[] buttons = new MeshRenderer[2];
        readonly MaterialPropertyBlock paint = new MaterialPropertyBlock();
        readonly Color accent;
        static readonly Color Graphite = new Color(.045f,.092f,.112f);
        static readonly Color Rim = new Color(.24f,.32f,.35f);
        static readonly Color Ink = new Color(.055f,.11f,.13f);
        static readonly Color Frost = new Color(.94f,.96f,.95f);
        static readonly Color Hint = new Color(.77f,.85f,.86f);
        int hover = -2;
        public Transform Anchor { get; private set; }
        public bool IsBound => root && Anchor && root.transform.parent == Anchor;

        public FieldDisplay(Transform console, Material displayMaterial, Material fontMaterial, Color color)
        {
            if (!console) throw new ArgumentNullException(nameof(console));
            accent = Color.Lerp(color, Frost, .26f);
            root = new GameObject("Active field display");
            surface = displayMaterial;
            Place(console);
            WorldCardBody.Create(root.transform, "Display face", Vector3.zero, new Vector3(2.235f,1.055f,.020f),
                .035f, surface, Graphite, Rim);
            WorldCardBody.Create(root.transform, "Header indicator", new Vector3(-.998f,.431f,-.017f),
                new Vector3(.018f,.071f,.006f), .006f, surface, accent, accent);
            section = Label("Exercise section", -.955f,.472f,1.99f,.087f,.071f,accent);
            title = Label("Exercise title", -1.015f,.365f,2.03f,.144f,.142f,Frost);
            prompt = Label("Exercise instruction", -1.015f,.186f,2.03f,.191f,.093f,Frost,2);
            feedback = Label("Exercise guidance", -1.015f,-.033f,2.03f,.158f,.078f,Hint,2);
            for (int i = 0; i < buttons.Length; i++)
            {
                float x = i == 0 ? -.534f : .534f;
                buttons[i] = WorldCardBody.Create(root.transform, "Choice "+(i+1), new Vector3(x,-.347f,-.027f),
                    new Vector3(1.015f,.211f,.032f), .033f, surface, Color.white, new Color(.85f,.89f,.90f), clickable:true);
                captions[i] = Label("Choice "+(i+1)+" caption", x-.448f,-.289f,.896f,.116f,.106f,
                    i == 0 ? Ink : Frost, 1, -.051f);
            }
        }

        CardLabel Label(string name, float x, float y, float width, float height, float em, Color ink,
            int lines = 1, float depth = -.024f)
        {
            return CardLabel.Create(root.transform, name, new Vector3(x,y,depth), width,height,em,ink,lines);
        }

        void Place(Transform console)
        {
            if (!console) throw new InvalidOperationException("The route console is unavailable.");
            root.transform.SetParent(console,false);
            root.transform.localPosition = new Vector3(0,1.51f,-.15f);
            root.transform.localRotation = Quaternion.identity;
            Anchor = console;
        }

        public void Set(Transform console, string top, string name, string body, string help, string a, string b)
        {
            Place(console);
            section.Set(top);
            title.Set(name);
            prompt.Set(body);
            feedback.Set(help);
            SetChoice(0,a);
            SetChoice(1,b);
            hover = -2;
            Hover(-1);
        }

        void SetChoice(int index, string caption)
        {
            bool show = !string.IsNullOrEmpty(caption);
            buttons[index].gameObject.SetActive(show);
            captions[index].gameObject.SetActive(show);
            captions[index].Set(caption ?? "");
        }

        public int Choice(Collider hit)
        {
            if (!hit) return -1;
            for (int i = 0; i < buttons.Length; i++)
                if (buttons[i].gameObject.activeSelf && hit.gameObject == buttons[i].gameObject) return i;
            return -1;
        }

        public void Hover(int target)
        {
            if (hover == target) return;
            hover = target;
            for (int i = 0; i < buttons.Length; i++)
            {
                bool highlighted = i == target;
                Color face = highlighted ? Frost : i == 0 ? accent : new Color(.16f,.25f,.29f);
                buttons[i].GetPropertyBlock(paint);
                paint.SetColor("_Color",face);
                buttons[i].SetPropertyBlock(paint);
                captions[i].SetColor(highlighted || i == 0 ? Ink : Frost);
            }
        }

        public void Dispose()
        {
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
