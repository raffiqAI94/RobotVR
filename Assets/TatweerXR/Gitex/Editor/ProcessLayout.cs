using UnityEngine;
using static TatweerXR.Gitex.Editor.ProcessMesh;

namespace TatweerXR.Gitex.Editor
{
    public static partial class ProcessEnvironments
    {
        // Rigid assembly positions fitted against visible player landmarks. Physical feature markers share their datums.
        static readonly Vector3 RefineryRoadStart=V(.309f,0,2.70f), RefineryPipeRack=V(2.78f,0,1.555f);
        const float ForegroundTowerX=-3.145f;
        static readonly Vector3 BoilerHouse=V(-14.194f,0,18.736f), SteamElbow=V(8.463f,7.364f,.927f);
        static readonly Vector3 GasIntake=V(-7.049f,0,14.093f);
        const float GasIntakeYaw=-31.277f;
        static readonly Vector3 Exhaust1=V(13.599f,0,17.524f), Exhaust2=V(17.317f,0,22.193f);
        static readonly Vector3 EngineHouse=V(-8.874f,0,13.538f), RadiatorOffset=V(3.5f,0,-2.123f),
            DieselTankYard=V(14.338f,0,29.759f);
        const float DieselHouseYaw=-42.737f, SilencerOffsetX=2.6f;
        const float PotBridgeZ=18.246f, PotTrolleyX=-4.115f, PotBlockY=-4.17f;
    }
}
