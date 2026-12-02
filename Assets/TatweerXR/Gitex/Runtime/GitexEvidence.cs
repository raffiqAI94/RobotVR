using System;
using UnityEngine;

namespace TatweerXR.Gitex
{
    [Serializable]
    public sealed class GitexEvidence
    {
        public string source="Simulator Mode", run, site, fixture, variant, asset, camera="PTZ", unit, operatorNote;
        public float simTime, playback, value, referenceReading, verticalFov, heading;
        public bool hasReading;
        public Vector3 robot, eye, forward;
    }
}
