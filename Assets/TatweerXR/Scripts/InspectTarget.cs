using UnityEngine;
namespace Tatweer.XR
{
    // Metadata is SIMULATED scenario content, not a sensor measurement.
    public class InspectTarget : MonoBehaviour
    {
        public string assetId;
        public string scenarioId;
        public string findingTitle;
        public string severity = "medium";
        [TextArea] public string description;
        public bool inspected;
        public void SetInspected() { inspected = true; }
    }
}
