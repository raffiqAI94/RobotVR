using UnityEngine;

namespace TatweerXR.Remaster
{
    // An original V8 mesh whose look has been replaced by remastered Scenery. The object keeps its name, transform,
    // mesh and collider; only its renderer is switched off. The robot's runtime navigation and the equipment picker
    // still use its triangles, so walkable space, stop points and selection stay exactly as in the original scene.
    [DisallowMultipleComponent]
    public sealed class NavProxy : MonoBehaviour { }

    public static class RemasterLayers
    {
        // Remastered visuals: seen by every camera, never a navigation source.
        public const int Scenery = 28;
        public const string SceneryName = "Scenery";
    }
}
