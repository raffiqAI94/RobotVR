using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Showcase8
{
    public enum FieldAction { None, Block, Monitor, History, ServicePage, Tools, Log, Photo, Lens, Diagnose, Service, Verify, Previous, Following, Report, Focus, Reset, Travel, VisitAsset, PriorAsset, Next, Hide, NewVisitor, Cancel, Confirm, Guide, Note, TypeChar, Digits, Backspace, Space, SaveNote, CancelNote, ResizeTablet, Close }

    public sealed class FieldTablet : IDisposable
    {
        const float Width = 1.36f, Height = 1.02f, InkZ = -.031f;
        static readonly Color Background = new Color(.025f, .051f, .067f);
        static readonly Color Well = new Color(.052f, .107f, .13f);
        static readonly Color KeyFace = new Color(.085f, .148f, .176f);
        static readonly Color CloseFace = new Color(.32f, .15f, .16f);
        static readonly Color TextColor = new Color(.96f, .98f, .98f);
        static readonly Color Attention = new Color(1f, .68f, .31f);
        const float RangeLeft = .293f, RangeWidth = .276f;
        static readonly Color SecondaryText = new Color(.81f, .89f, .91f);
        static readonly int Tint = Shader.PropertyToID("_Color");

        sealed class Button
        {
            internal bool used;
            internal FieldAction action;
            internal MeshRenderer face;
            internal CardLabel caption;
            internal string label;
        }

        readonly GameObject root, picture, activeTab, rangeGauge;
        readonly MeshRenderer readingRail, rangeMarker;
        Color railColor;
        readonly Material surface, image;
        readonly MaterialPropertyBlock properties = new MaterialPropertyBlock();
        readonly Dictionary<Collider, Button> hits = new Dictionary<Collider, Button>();
        readonly Button[] actions = new Button[8], tabs = new Button[4];
        readonly Button resize, close;
        bool expanded;
        readonly List<Button> keyboard = new List<Button>();
        readonly CardLabel title, identity, reading, body, extra, foot, noteDraft;
        readonly Color accent;
        Camera desktopEye;
        Button hovered;
        FieldAction paintedPage = FieldAction.None;

        public string TypedKey { get; private set; }
        public int HitId { get; private set; }
        public bool Visible => root.activeSelf;
        public FieldAction Page { get; private set; } = FieldAction.Monitor;

        public FieldTablet(Material field, Material text, Material imageTemplate, Color accent)
        {
            surface = field;
            this.accent = Color.Lerp(accent, Color.white, .15f);
            root = new GameObject("Inspection tablet");
            root.layer = 2;
            image = new Material(imageTemplate) {name = "Inspection magnifier feed"};

            var chassis = WorldCardBody.Create(root.transform, "Tablet body", new Vector3(0, 0, .032f),
                new Vector3(Width, Height, .050f), .046f, surface,
                new Color(.17f, .22f, .24f), new Color(.37f, .42f, .43f), true, true);
            chassis.gameObject.layer = 2;
            var display = WorldCardBody.Create(root.transform, "Inset glass", new Vector3(0, 0, .001f),
                new Vector3(1.276f, .944f, .012f), .025f, surface, Background, new Color(.10f, .15f, .17f));
            display.gameObject.layer = 2;
            Box("Reading well", 0, -.008f, -.009f, 1.218f, .366f, .006f, Well, false);
            readingRail = Box("Reading indicator", -.606f, -.008f, -.014f, .009f, .362f, .003f, this.accent, false);

            railColor = this.accent;
            rangeGauge = new GameObject("Reference range gauge");
            rangeGauge.layer = root.layer;
            rangeGauge.transform.SetParent(root.transform, false);
            float midpoint = RangeLeft + RangeWidth * .5f;
            var track = Box("Range extent", midpoint, .121f, -.017f, RangeWidth, .015f, .004f, KeyFace, false);
            track.transform.SetParent(rangeGauge.transform, false);
            var band = Box("Reference interval", midpoint, .121f, -.021f, RangeWidth * .6f, .015f, .003f,
                Color.Lerp(KeyFace, this.accent, .48f), false);
            band.transform.SetParent(rangeGauge.transform, false);
            rangeMarker = Box("Current sample marker", midpoint, .121f, -.025f, .011f, .037f, .003f, TextColor, false);
            rangeMarker.transform.SetParent(rangeGauge.transform, false);
            rangeGauge.SetActive(false);

            identity = Label("Asset identification", -.593f, .445f, .819f, .045f, .034f, this.accent);
            close = NewButton("Close card", .507f, .433f, .192f, .068f, .040f);
            Set(close, FieldAction.Close, "Close");
            resize = NewButton("Desktop display size", .322f, .433f, .153f, .068f, .032f);
            Set(resize, FieldAction.None, "");
            title = Label("Equipment heading", -.597f, .395f, 1.19f, .091f, .070f, TextColor);
            var pages = new[] {FieldAction.Monitor, FieldAction.History, FieldAction.ServicePage, FieldAction.Tools};
            var names = new[] {"Monitor", "Logbook", "Maintenance", "Tools"};
            for (int i = 0; i < tabs.Length; i++)
            {
                tabs[i] = NewButton("Tab " + names[i], Column(i), .244f, .293f, .074f, .038f);
                Set(tabs[i], pages[i], names[i]);
            }
            activeTab = Box("Active tab underline", 0, .210f, -.025f, .264f, .006f, .003f, this.accent, false).gameObject;

            reading = Label("Current reading", -.572f, .156f, 1.15f, .072f, .056f, TextColor, 1);
            noteDraft = Label("Observation note", -.572f, .164f, 1.15f, .118f, .037f, TextColor, 4);
            noteDraft.gameObject.SetActive(false);
            body = Label("Inspection detail", -.571f, .078f, 1.15f, .109f, .037f, TextColor, 3);
            extra = Label("Record detail", -.571f, -.044f, 1.15f, .129f, .034f, SecondaryText, 4);
            for (int i = 0; i < actions.Length; i++)
            {
                actions[i] = NewButton("Action " + (i + 1), Column(i % 4), i < 4 ? -.252f : -.346f, .293f, .080f, .039f);
                Set(actions[i], FieldAction.None, "");
            }
            foot = Label("Activity feedback", -.591f, -.408f, 1.18f, .052f, .033f, this.accent, 2);

            picture = GameObject.CreatePrimitive(PrimitiveType.Quad);
            picture.name = "Magnified instrument image";
            picture.layer = 2;
            picture.transform.SetParent(root.transform, false);
            picture.transform.localPosition = new Vector3(.322f, -.039f, -.024f);
            picture.transform.localScale = new Vector3(.506f, .506f * 9f / 16f, 1);
            var pr = picture.GetComponent<MeshRenderer>();
            pr.sharedMaterial = image;
            pr.shadowCastingMode = ShadowCastingMode.Off;
            pr.receiveShadows = false;
            DisableCollider(picture);
            picture.SetActive(false);
            root.SetActive(false);
        }

        static float Column(int index) => -.459f + index * .306f;

        static void DisableCollider(GameObject go)
        {
            var collider = go.GetComponent<Collider>();
            if (collider)
            {
                collider.enabled = false;
                UnityEngine.Object.Destroy(collider);
            }
        }

        MeshRenderer Box(string name, float x, float y, float z, float w, float h, float d, Color tint, bool clickable)
        {
            var obj = GameObject.CreatePrimitive(PrimitiveType.Cube);
            obj.name = name;
            obj.layer = root.layer;
            obj.transform.SetParent(root.transform, false);
            obj.transform.localPosition = new Vector3(x, y, z);
            obj.transform.localScale = new Vector3(w, h, d);
            if (!clickable) DisableCollider(obj);
            var face = obj.GetComponent<MeshRenderer>();
            face.sharedMaterial = surface;
            face.shadowCastingMode = ShadowCastingMode.Off;
            face.receiveShadows = false;
            Paint(face, tint);
            return face;
        }

        CardLabel Label(string name, float x, float y, float w, float h, float em, Color tint, int maxLines = 1)
        {
            return CardLabel.Create(root.transform, name, new Vector3(x, y, InkZ), w, h, em, tint, maxLines);
        }

        void Paint(Renderer renderer, Color value)
        {
            properties.Clear();
            properties.SetColor(Tint, value);
            renderer.SetPropertyBlock(properties);
        }

        Button NewButton(string name, float x, float y, float w, float h, float em)
        {
            var face = Box(name, x, y, -.015f, w, h, .014f, KeyFace, true);
            float pad = w < .15f ? .029f : .016f;
            var button = new Button
            {
                face = face,
                caption = Label(name + " caption", x - w * .5f + pad, y + h * .32f, w - 2f * pad, h * .64f, em, TextColor)
            };
            hits.Add(face.GetComponent<Collider>(), button);
            return button;
        }

        void Refresh(Button button)
        {
            if (button == null) return;
            Color fill = button.action == Page ? Color.Lerp(KeyFace, accent, .23f) : KeyFace;
            if (button == close) fill = CloseFace;
            if (button == hovered) fill = Color.Lerp(fill, accent, .32f);
            Paint(button.face, fill);
        }

        void Set(Button button, FieldAction action, string label)
        {
            bool active = action != FieldAction.None;
            bool changed = button.action != action || button.label != label;
            button.used = active;
            button.action = action;
            if (button.face.gameObject.activeSelf != active)
            {
                button.face.gameObject.SetActive(active);
                button.caption.gameObject.SetActive(active);
            }
            if (!active || !changed) return;
            button.label = label;
            button.face.name = label;
            button.caption.Set(label);
            Refresh(button);
        }

        public void Recenter(Camera cam, bool headset)
        {
            desktopEye = headset ? null : cam;
            Set(resize, headset ? FieldAction.None : FieldAction.ResizeTablet, expanded ? "Dock" : "Expand");
            identity.SetBox(headset ? .982f : .819f, .045f);
            if (headset)
            {
                Vector3 forward = Vector3.ProjectOnPlane(cam.transform.forward, Vector3.up);
                if (forward.sqrMagnitude < .001f) forward = Vector3.Cross(cam.transform.right, Vector3.up);
                forward.Normalize();
                var right = Vector3.Cross(Vector3.up, forward).normalized;
                var position = cam.transform.position + forward * 1.43f + right * .76f;
                root.transform.localScale = Vector3.one;
                root.transform.SetPositionAndRotation(position, Quaternion.LookRotation(position - cam.transform.position, Vector3.up));
            }
            else DockOnScreen();
            root.SetActive(true);
            Physics.SyncTransforms();
        }

        void DockOnScreen()
        {
            var cam = desktopEye;
            // A close desktop dock keeps equipment behind its glass even at tight inspection points.
            float depth = Mathf.Max(.24f, cam.nearClipPlane + .13f);
            float halfY = depth * Mathf.Tan(cam.fieldOfView * .5f * Mathf.Deg2Rad);
            float halfX = halfY * Mathf.Max(cam.aspect, .1f);
            bool side = cam.aspect >= 1.13f;
            float widthFraction = expanded ? .90f : side ? .46f : .90f;
            float heightFraction = expanded ? .90f : side ? .79f : .42f;
            float scale = Mathf.Min(2 * halfX * widthFraction / Width, 2 * halfY * heightFraction / Height);
            float x = side && !expanded ? .94f * halfX - Width * scale * .5f : 0;
            float y = side || expanded ? 0 : -.88f * halfY + Height * scale * .5f;
            var eye = cam.transform;
            var position = eye.position + eye.right * x + eye.up * y + eye.forward * depth;
            var size = Vector3.one * scale;
            var panel = root.transform;
            if (panel.position == position && panel.rotation == eye.rotation && panel.localScale == size) return;
            panel.SetPositionAndRotation(position, eye.rotation);
            panel.localScale = size;
            if (Visible) Physics.SyncTransforms();
        }

        public void ToggleSize()
        {
            if (!desktopEye) return;
            expanded = !expanded;
            Set(resize, FieldAction.ResizeTablet, expanded ? "Dock" : "Expand");
            DockOnScreen();
        }

        public void Hide()
        {
            root.SetActive(false);
            expanded = false;
            SetHover(null);
        }

        public void SelectPage(FieldAction page) => Page = page;

        void SetHover(Button button)
        {
            if (button == hovered) return;
            var old = hovered;
            hovered = button;
            Refresh(old);
            Refresh(button);
        }

        public FieldAction Hit(Ray ray, out Vector3 point)
        {
            point = Vector3.zero;
            HitId = 0;
            TypedKey = "";
            if (Visible && desktopEye) DockOnScreen();
            if (!Visible || !Physics.Raycast(ray, out var hit, 4f, 1 << 2, QueryTriggerInteraction.Ignore)
                         || !hit.collider.transform.IsChildOf(root.transform))
            {
                SetHover(null);
                return FieldAction.None;
            }
            point = hit.point;
            HitId = hit.collider.GetInstanceID();
            hits.TryGetValue(hit.collider, out var button);
            SetHover(button);
            if (button == null) return FieldAction.Block;
            if (button.action == FieldAction.TypeChar) TypedKey = button.label;
            return button.action;
        }

        public void UpdateText(string heading, string id, string value, string description, string sub, string feedback, bool showLens, float? rangePosition = null)
        {
            bool writing = Page == FieldAction.Note;
            foreach (var key in keyboard) key.used = false;
            foreach (var action in actions) action.used = false;
            if (paintedPage != Page)
            {
                int index = Array.FindIndex(tabs, b => b.action == Page);
                activeTab.SetActive(index >= 0);
                if (index >= 0) activeTab.transform.localPosition = new Vector3(Column(index), .210f, -.025f);
                foreach (var tab in tabs) Refresh(tab);
                paintedPage = Page;
            }
            rangeGauge.SetActive(rangePosition.HasValue);
            bool warning = rangePosition.HasValue && (rangePosition.Value < 0 || rangePosition.Value > 1);
            var indicatorColor = warning ? Attention : accent;
            if (indicatorColor != railColor)
            {
                Paint(readingRail, indicatorColor);
                railColor = indicatorColor;
            }
            if (rangePosition.HasValue)
            {
                // The middle 60% represents the entire reference interval; the gutters show excursions.
                float relative = Mathf.Clamp01(.2f + .6f * rangePosition.Value);
                rangeMarker.transform.localPosition = new Vector3(RangeLeft + relative * RangeWidth, .121f, -.025f);
                Paint(rangeMarker, warning ? Attention : TextColor);
            }
            reading.SetBox(rangePosition.HasValue ? .824f : 1.15f, .072f);
            title.Set(heading);
            identity.Set(id);
            reading.gameObject.SetActive(!writing);
            noteDraft.gameObject.SetActive(writing);
            if (writing) noteDraft.Set(value);
            else reading.Set(value);
            body.gameObject.SetActive(!writing);
            extra.gameObject.SetActive(!writing);
            if (!writing)
            {
                float width = showLens ? .608f : 1.15f;
                body.SetBox(width, .109f);
                extra.SetBox(width, .129f);
                body.Set(description);
                extra.Set(sub);
            }
            foot.Set(feedback);
            picture.SetActive(showLens);
        }

        public void NoteKeyboard(bool numbers)
        {
            if (keyboard.Count == 0)
            {
                for (int n = 0; n < 30; n++)
                {
                    float x = -.5445f + .121f * (n % 10);
                    float y = .004f - .076f * (n / 10);
                    keyboard.Add(NewButton("Note key " + n, x, y, .111f, .067f, .047f));
                }
            }
            string keys = numbers ? "1234567890/.:,!?+-()[]%@#=_*  " : "QWERTYUIOPASDFGHJKL-ZXCVBNM.,?";
            for (int n = 0; n < keyboard.Count; n++)
            {
                string key = n < keys.Length ? keys[n].ToString() : "";
                Set(keyboard[n], string.IsNullOrWhiteSpace(key) ? FieldAction.None : FieldAction.TypeChar, key);
            }
            Key(0, FieldAction.Digits, numbers ? "ABC" : "123");
            Key(1, FieldAction.Space, "Space");
            Key(2, FieldAction.Backspace, "Delete");
            Key(3, FieldAction.SaveNote, "Save note");
            Key(7, FieldAction.CancelNote, "Cancel");
        }

        public void Key(int index, FieldAction action, string label) => Set(actions[index], action, label);

        public void FinishUpdate()
        {
            foreach (var key in keyboard) if (!key.used) Set(key, FieldAction.None, "");
            foreach (var action in actions) if (!action.used) Set(action, FieldAction.None, "");
        }

        public void Frame(Texture texture) => image.mainTexture = texture;

        public void Fit()
        {
            if (Visible && desktopEye) DockOnScreen();
        }

        public void Dispose()
        {
            UnityEngine.Object.Destroy(root);
            UnityEngine.Object.Destroy(image);
        }
    }
}
