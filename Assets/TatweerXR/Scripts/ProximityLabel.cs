using UnityEngine;
namespace Tatweer.XR
{
    // Keep asset signs readable near the visitor without floating text cluttering whole corridors.
    public sealed class ProximityLabel : MonoBehaviour
    {
        public float maxDistance = 10f;
        private Renderer cachedRenderer;
        private float nextCheck;
        void Awake() { cachedRenderer = GetComponent<Renderer>(); }
        void LateUpdate()
        {
            if (Time.unscaledTime < nextCheck) return;
            nextCheck = Time.unscaledTime + .18f;
            Camera cam = Camera.main;
            if (cam == null || cachedRenderer == null) return;
            Vector3 d=cam.transform.position-transform.position;
            cachedRenderer.enabled=d.sqrMagnitude<maxDistance*maxDistance;
        }
    }
}
