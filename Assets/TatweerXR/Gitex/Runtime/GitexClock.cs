using System;
using UnityEngine;

namespace TatweerXR.Gitex
{
    // Only the simulation authority advances this clock. Rendering extra camera views is read-only.
    public static class GitexClock
    {
        public static float TimeSeconds { get; private set; }
        public static string Variant { get; private set; } = "changed";
        public static bool Changed => Variant == "changed";
        public static bool Inconclusive => Variant == "inconclusive";
        public static string Run { get; private set; }
        public static float Playback { get; private set; } = 1;

        public static void Reset(string variant)
        {
            Variant = variant;
            TimeSeconds = 0;
            Playback = 1;
            Run = Guid.NewGuid().ToString("N");
        }

        public static void SetPlayback(bool accelerated) => Playback = accelerated ? 24 : 1;
        public static void Advance(float dt) => TimeSeconds += Mathf.Max(0, dt) * Playback;
    }
}
