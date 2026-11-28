using UnityEngine;

namespace TatweerXR.Remaster
{
    // Marks remastered ground surfaces (roads, slabs, paving, terrain). The integration validator checks that they lie
    // within 3 cm of the original walkable ground; the robot's navigation never uses them.
    [DisallowMultipleComponent]
    public sealed class RemasterGround : MonoBehaviour { }
}
