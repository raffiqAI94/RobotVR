using System;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    // Supplemental plates for assets without an authored identification board.
    public sealed class EquipmentPlacards : IDisposable
    {
        readonly GameObject root;

        public EquipmentPlacards(Instrument[] instruments, Material surface, Material ink,
            EquipmentPicker picker = null)
        {
            root = new GameObject("Field equipment identification");
            var enamel = new Color(.87f,.91f,.87f);
            var alloy = new Color(.36f,.45f,.46f);
            var charcoal = new Color(.055f,.115f,.14f);
            foreach (var instrument in instruments)
            {
                if (!string.IsNullOrEmpty(instrument.plate)) continue;
                var carrier = new GameObject(instrument.id+" identification").transform;
                carrier.SetParent(root.transform,false);
                Vector3 forward = instrument.aim - instrument.landing;
                forward.y = 0;
                if (forward.sqrMagnitude < .01f) forward = Vector3.forward;
                forward.Normalize();
                // Stock missions have a surveyed foot on a walkable surface beside the instrument.
                // Derive a placement for custom missions written before the foot was authored.
                Vector3 foot = instrument.plateFoot;
                if (foot == Vector3.zero)
                {
                    foot = instrument.aim - forward + Vector3.Cross(Vector3.up,forward)*.60f;
                    foot.y = instrument.landing.y;
                }
                const float stand = 1.44f;
                carrier.position = foot + Vector3.up*stand;
                carrier.rotation = Quaternion.LookRotation(forward,Vector3.up);

                var plateFace = WorldCardBody.Create(carrier, "Enamel ID plate", Vector3.zero, new Vector3(.92f,.285f,.032f),
                    .035f, surface, enamel, alloy, fasteners:true, clickable:true, standHeight:stand);
                picker?.RegisterPlate(instrument,plateFace.GetComponent<MeshFilter>());
                CardLabel.Create(carrier, "Equipment ID", new Vector3(-.386f,.104f,-.022f),
                    .772f,.118f,.109f,charcoal).Set(instrument.id);
                CardLabel.Create(carrier, "Equipment name", new Vector3(-.386f,-.027f,-.022f),
                    .772f,.072f,.065f,charcoal).Set(instrument.label);
            }
        }

        public void Dispose()
        {
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
