using UnityEngine;

namespace TatweerXR.Gitex
{
    // Marks a Codex renderer the GITEX photoreal pass switched off because a Blender model replaces it
    // (GitexPhotoreal.Models). addedProxy: the pass also added the NavProxy that keeps it in the robot's navigation.
    public sealed class PhotorealHidden : MonoBehaviour { public bool addedProxy; }
}
