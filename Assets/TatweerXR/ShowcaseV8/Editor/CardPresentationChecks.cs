using System;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TatweerXR.Showcase8.Editor
{
    // These proofs use the actual operator pose, scene depth, UI layers and materials.
    // Suppress one label for a second render in the same frame to measure its visible ink.
    internal static class CardPresentationChecks
    {
        internal const int MinimumInkPixels = 16;

        [Serializable]
        internal sealed class Shot
        {
            public string path, sha256;
            public int width, height, headingPixels, actionPixels, closePixels;
        }

        internal static Transform SceneCard(Scene scene, string name)
        {
            var root = scene.GetRootGameObjects().FirstOrDefault(o => o.name == name && o.activeInHierarchy);
            if (!root) throw new InvalidOperationException(scene.name + ": active card missing: " + name);
            return root.transform;
        }

        internal static CardLabel[] Layout(Transform card, int minimum = 3)
        {
            if (!card) throw new InvalidOperationException("Missing card root.");
            var ink = card.GetComponentsInChildren<CardLabel>()
                .Where(label => !string.IsNullOrWhiteSpace(label.Text)).ToArray();
            if (ink.Length < minimum)
                throw new InvalidOperationException(card.name + ": expected at least " + minimum + " populated labels, found " + ink.Length);
            foreach (var label in ink)
            {
                var renderer = label.GetComponent<MeshRenderer>();
                var mesh = label.GetComponent<MeshFilter>();
                var material = renderer ? renderer.sharedMaterial : null;
                if (!material || !material.shader || !material.shader.isSupported || !material.mainTexture ||
                    material.shader.name != "TatweerXR8/Card distance lettering")
                    throw new InvalidOperationException(card.name + "/" + label.name + ": missing or unsupported lettering shader or atlas.");
                if (!label.Fits || !renderer || !renderer.enabled || renderer.forceRenderingOff ||
                    !mesh || !mesh.sharedMesh || mesh.sharedMesh.vertexCount == 0)
                    throw new InvalidOperationException(card.name + "/" + label.name +
                        ": empty, hidden or overflowing label '" + label.Text + "'");
            }
            return ink;
        }

        static CardLabel WithText(CardLabel[] labels, string text)
        {
            var match = labels.FirstOrDefault(l => string.Equals(l.Text.Trim(), text.Trim(), StringComparison.OrdinalIgnoreCase));
            if (!match) throw new InvalidOperationException("Missing expected visible card text '" + text + "'.");
            return match;
        }

        internal static void ExpectButton(Camera eye, CardLabel label, Collider target, bool tablet)
        {
            if (!target) throw new InvalidOperationException("Missing hit target for " + label.Text);
            var center = label.transform.TransformPoint(label.LocalBounds.center);
            var ray = new Ray(eye.transform.position, (center - eye.transform.position).normalized);
            int mask = tablet ? 1 << 2 : Physics.DefaultRaycastLayers;
            Physics.SyncTransforms();
            if (!Physics.Raycast(ray, out var hit, tablet ? 4f : 5.5f, mask, QueryTriggerInteraction.Ignore) ||
                hit.collider != target)
                throw new InvalidOperationException(label.Text + " does not hit " + target.name +
                    " from the operator viewpoint. Hit " + (hit.collider ? hit.collider.name : "none"));
        }

        internal static void CheckDeskSize(InspectionMission mission, Transform tablet)
        {
            var x = mission.Inspection;
            var size = tablet.Find("Desktop display size caption").GetComponent<CardLabel>();
            if (size.Text != "Expand") throw new InvalidOperationException("Expected the docked tablet.");
            var previousScale = tablet.localScale.x;
            ExpectButton(mission.visitor.view, size, tablet.Find("Expand")?.GetComponent<Collider>(), true);
            x.Act(FieldAction.ResizeTablet);
            Layout(tablet);
            var eye = mission.visitor.view;
            var center = eye.WorldToViewportPoint(tablet.position);
            if (size.Text != "Dock" || tablet.localScale.x < previousScale - .0001f ||
                (eye.aspect >= 1.13f && tablet.localScale.x <= previousScale) ||
                Mathf.Abs(center.x - .5f) > .005f || Mathf.Abs(center.y - .5f) > .005f)
                throw new InvalidOperationException("The expanded tablet did not occupy its centered reading position.");
            ExpectButton(mission.visitor.view, size, tablet.Find("Dock")?.GetComponent<Collider>(), true);
            x.Act(FieldAction.ResizeTablet);
            if (size.Text != "Expand" || Mathf.Abs(tablet.localScale.x - previousScale) > .001f)
                throw new InvalidOperationException("The tablet did not return to its docked size.");
        }

        internal static void CheckHeadsetCloseTarget(InspectionMission mission)
        {
            // Exercise the production world-locked layout without a headset or tracking.
            // The active desktop tablet must be dismissed while this probe owns its UI layer.
            if (mission.Inspection.TabletVisible) throw new InvalidOperationException("Close the desktop tablet before the XR layout probe.");
            var eye = mission.visitor.view;
            using (var panel = new FieldTablet(mission.screenMaterial, mission.textMaterial, mission.cameraMaterial, mission.accent))
            {
                panel.Recenter(eye, true);
                try
                {
                    var active = SceneCard(mission.gameObject.scene, "Inspection tablet");
                    var labels = active.GetComponentsInChildren<CardLabel>();
                    var close = WithText(labels, "Close");
                    if (labels.Any(label => label.Text == "Expand" || label.Text == "Dock"))
                        throw new InvalidOperationException("Desktop resize control overlaps the headset layout.");
                    var background = mission.ActiveConsole.GetComponentInChildren<Collider>();
                    var next = active.Find("Close").GetComponent<Collider>();
                    if (!background || !next) throw new InvalidOperationException("Missing dwell test targets.");
                    var blocked = background;
                    if (InspectionMission.CanDwellAfterDismissal(ref blocked, background) ||
                        InspectionMission.CanDwellAfterDismissal(ref blocked, background) ||
                        !InspectionMission.CanDwellAfterDismissal(ref blocked, next) || blocked != null)
                        throw new InvalidOperationException("A stationary gaze reopened a dismissed target or a new gaze could not re-arm.");
                    blocked = background;
                    InspectionMission.CanDwellAfterDismissal(ref blocked, null);
                    if (blocked != null || !InspectionMission.CanDwellAfterDismissal(ref blocked, background))
                        throw new InvalidOperationException("Looking away did not re-arm the original target.");
                    var target = close.transform.TransformPoint(close.LocalBounds.center);
                    var position = eye.transform.position;
                    foreach (var origin in new[] { position, position + eye.transform.right * .22f - eye.transform.up * .20f + eye.transform.forward * .20f })
                    {
                        var ray = new Ray(origin, (target - origin).normalized);
                        if (panel.Hit(ray, out _) != FieldAction.Close)
                            throw new InvalidOperationException("Headset Close control missed by a gaze or hand-origin ray.");
                    }
                }
                finally { panel.Hide(); }
            }
        }

        internal static void CheckPlate(InspectionMission mission, Instrument instrument)
        {
            var root = SceneCard(mission.gameObject.scene, "Field equipment identification");
            var carrier = root.Find(instrument.id + " identification");
            var labels = Layout(carrier, 2);
            WithText(labels, instrument.id);
            WithText(labels, instrument.label);
            var plate = carrier.Find("Enamel ID plate");
            var eye = mission.visitor.view.transform.position;
            var ray = new Ray(eye, (plate.position - eye).normalized);
            var hit = mission.Inspection.picker.Pick(ray, 140f);
            // The picker returns the primary equipment and the actual surface contact.
            if (hit == null || hit.profile.id != instrument.id || hit.equipment.name != instrument.id ||
                Vector3.Distance(hit.point, plate.position) > .060f)
                throw new InvalidOperationException(instrument.id + ": visible ID plate failed selection from its landing.");
        }

        static int InkPixels(CardLabel label, Camera eye, InspectionCamera capture,
            Texture2D frame, Color32[] reference)
        {
            var b = label.LocalBounds;
            var xMin = 1f; var xMax = 0f; var yMin = 1f; var yMax = 0f;
            foreach (float x in new[]{b.min.x, b.max.x})
                foreach (float y in new[]{b.min.y, b.max.y})
                {
                    var v = eye.WorldToViewportPoint(label.transform.TransformPoint(new Vector3(x, y, b.center.z)));
                    if (v.z <= 0 || v.x < -.001f || v.y < -.001f || v.x > 1.001f || v.y > 1.001f)
                        throw new InvalidOperationException(label.name + " is clipped at the operator viewpoint: " + v);
                    xMin = Mathf.Min(xMin, v.x); xMax = Mathf.Max(xMax, v.x);
                    yMin = Mathf.Min(yMin, v.y); yMax = Mathf.Max(yMax, v.y);
                }

            var renderer = label.GetComponent<MeshRenderer>();
            bool hidden = renderer.forceRenderingOff;
            try
            {
                renderer.forceRenderingOff = true;
                capture.ReadCardView(frame);
            }
            finally { renderer.forceRenderingOff = hidden; }

            var withoutInk = frame.GetPixels32();
            int count = 0;
            var left = Mathf.Max(0, Mathf.FloorToInt(xMin * frame.width) - 2);
            var right = Mathf.Min(frame.width, Mathf.CeilToInt(xMax * frame.width) + 2);
            var bottom = Mathf.Max(0, Mathf.FloorToInt(yMin * frame.height) - 2);
            var top = Mathf.Min(frame.height, Mathf.CeilToInt(yMax * frame.height) + 2);
            for (int y = bottom; y < top; ++y)
                for (int x = left; x < right; ++x)
                {
                    int i = y * frame.width + x;
                    var a = reference[i]; var c = withoutInk[i];
                    if (Math.Abs(a.r - c.r) >= 32 || Math.Abs(a.g - c.g) >= 32 || Math.Abs(a.b - c.b) >= 32)
                        count++;
                }
            if (count < MinimumInkPixels)
                throw new InvalidOperationException(label.name + " ('" + label.Text + "') changed only " + count +
                    " pixels when hidden in the operator view.");
            return count;
        }

        internal static Shot Capture(FieldOperator visitor, Transform card, string heading, string action,
            string runFolder, string relativePath)
        {
            var ink = Layout(card);
            var title = WithText(ink, heading);
            var button = WithText(ink, action);
            var eye = visitor.view;
            bool tablet = card.name == "Inspection tablet";
            var close = tablet ? WithText(ink, "Close") : null;
            if (close) ExpectButton(eye, close, card.Find("Close")?.GetComponent<Collider>(), true);
            ExpectButton(eye, button, card.Find(tablet ? action : "Choice 1")?.GetComponent<Collider>(), tablet);
            var height = Mathf.Clamp(Mathf.RoundToInt(1600 / eye.aspect), 1, 1200);
            var width = Mathf.Clamp(Mathf.RoundToInt(height * eye.aspect), 1, 1600);
            var frame = new Texture2D(width, height, TextureFormat.RGBA32, false);
            try
            {
                using (var capture = new InspectionCamera(visitor))
                {
                    capture.ReadCardView(frame);
                    var original = frame.GetPixels32();
                    var png = frame.EncodeToPNG();
                    FieldFiles.Write(Path.Combine(runFolder, relativePath), png);
                    return new Shot
                    {
                        path = relativePath, sha256 = FieldFiles.Digest(png), width = width, height = height,
                        headingPixels = InkPixels(title, eye, capture, frame, original),
                        actionPixels = InkPixels(button, eye, capture, frame, original),
                        closePixels = close ? InkPixels(close, eye, capture, frame, original) : 0
                    };
                }
            }
            finally { UnityEngine.Object.Destroy(frame); }
        }
    }
}
