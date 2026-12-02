using UnityEngine;

namespace TatweerXR.ReferenceStudy
{
    public sealed class TatweerSolarMotion : MonoBehaviour
    {
        [SerializeField] private Transform hinge;
        [SerializeField] private Transform axisPoint;
        private Quaternion restingRotation;
        private Vector3 localAxis;
        private float elapsed;
        private bool moving;

        public void Bind(Transform trackerHinge, Transform marker)
        {
            hinge = trackerHinge;
            axisPoint = marker;
        }

        private void Awake()
        {
            if (hinge == null || axisPoint == null)
            {
                enabled = false;
                return;
            }

            restingRotation = hinge.localRotation;
            localAxis = hinge.InverseTransformPoint(axisPoint.position).normalized;
        }

        [ContextMenu("Play one tracker correction")]
        public void PlayCorrection()
        {
            if (!Application.isPlaying || !enabled) return;
            if (moving) return;
            ResetCorrection();
            moving = true;
        }

        [ContextMenu("Reset tracker")]
        public void ResetCorrection()
        {
            if (!Application.isPlaying || !enabled) return;
            moving = false;
            elapsed = 0f;
            hinge.localRotation = restingRotation;
        }

        private void Update()
        {
            if (!moving) return;
            const float durationSeconds = 4.04f;
            elapsed = Mathf.Min(elapsed + Time.deltaTime, durationSeconds);
            float angle = Mathf.SmoothStep(0f, 1.2f, elapsed / durationSeconds);
            hinge.localRotation = restingRotation * Quaternion.AngleAxis(angle, localAxis);
            if (elapsed >= durationSeconds) moving = false;
        }
    }
}
