using UnityEngine;

namespace TatweerXR.Gitex
{
    // The clock owner applies elapsed scenario time. A camera switch cannot advance this mechanism.
    public sealed class SolarRowCondition : MonoBehaviour
    {
        public Transform foregroundHinge, inspectionHinge, deposit;
        public Vector3 localAxis;
        public Quaternion rest;
        void LateUpdate() => Evaluate(GitexClock.TimeSeconds, GitexClock.Changed);
        public void Evaluate(float seconds, bool changed)
        {
            // Authored 1.2-degree trim over 288 scenario seconds (mean 15 degrees/hour).
            float angle = 1.2f * Mathf.SmoothStep(0, 1, Mathf.Clamp01((seconds - 8f)/288f));
            var rotation = rest * Quaternion.AngleAxis(angle, localAxis);
            foregroundHinge.localRotation = rotation;
            inspectionHinge.localRotation = rotation;
            if (deposit.gameObject.activeSelf != changed) deposit.gameObject.SetActive(changed);
        }
    }
}
