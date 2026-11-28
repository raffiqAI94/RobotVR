using System;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    // Evidence photographs include this panel at the inspected point. The gaze marker stays clear below it.
    public sealed class InstrumentTag : IDisposable
    {
        readonly GameObject root;
        readonly CardLabel id, reading, status;
        static readonly Color White = new Color(.96f,.98f,.97f);
        static readonly Color Mint = new Color(.64f,.92f,.81f);
        static readonly Color Amber = new Color(1f,.77f,.46f);

        public InstrumentTag(Material surface, Material ink)
        {
            root = new GameObject("Live instrument tag");
            WorldCardBody.Create(root.transform, "Telemetry face", Vector3.zero, new Vector3(.98f,.295f,.027f),
                .031f,surface,new Color(.047f,.11f,.13f),new Color(.33f,.45f,.46f));
            id = CardLabel.Create(root.transform, "Selected equipment ID", new Vector3(-.44f,.119f,-.019f),
                .88f,.077f,.071f,White);
            reading = CardLabel.Create(root.transform, "Selected reading", new Vector3(-.44f,.023f,-.019f),
                .405f,.124f,.113f,White);
            status = CardLabel.Create(root.transform, "Reading state", new Vector3(.002f,.022f,-.019f),
                .44f,.129f,.060f,Mint,2);
            root.SetActive(false);
        }

        public void Place(Camera eye, EquipmentHit hit)
        {
            if (hit == null) { root.SetActive(false); return; }
            root.SetActive(true);
            Vector3 sight = hit.point - eye.transform.position;
            float distance = sight.magnitude;
            if (distance < .01f) { root.SetActive(false); return; }
            float scale = Mathf.Clamp(distance*.20f,.20f,4f);
            root.transform.localScale = Vector3.one*scale;
            root.transform.position = hit.point + Vector3.up*(scale*.32f) - sight/distance*(scale*.28f);
            var direction = root.transform.position - eye.transform.position;
            root.transform.rotation = Quaternion.LookRotation(direction,eye.transform.up);
        }

        public void Sample(Instrument profile, float value)
        {
            if (profile == null) return;
            id.Set(profile.id);
            bool outside = profile.Measured && !profile.InRange(value);
            reading.Set(profile.Format(value));
            string state = !profile.Measured ? "Visual inspection" : outside ? "Out of range" : "In range";
            status.Set("Simulation\n"+state,outside ? Amber : Mint);
        }

        public void Dispose()
        {
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
