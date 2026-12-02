using TatweerXR.Gitex;
using UnityEngine;

namespace TatweerXR.LiveOps
{
    public sealed partial class RobotSite
    {
        GitexProximity gitexProximity;
        bool requiresGitexSensors;
        public bool GitexObstacleHold => requiresGitexSensors && (!gitexProximity || gitexProximity.Holding);
        public bool GitexSensorDataValid => gitexProximity && gitexProximity.DataValid;
        public string GitexObstacleSector => gitexProximity ? gitexProximity.Sector : "";
        public float GitexFrontMetres => gitexProximity ? gitexProximity.Front : -1;
        public float GitexRearMetres => gitexProximity ? gitexProximity.Rear : -1;
        public float GitexLeftMetres => gitexProximity ? gitexProximity.Left : -1;
        public float GitexRightMetres => gitexProximity ? gitexProximity.Right : -1;

        public void ConfigureGitexSafety()
        {
            requiresGitexSensors=Script!=null && GitexCatalog.Find(Script.id)!=null;
            if(!requiresGitexSensors)return;
            gitexProximity=robot.gameObject.AddComponent<GitexProximity>();
            gitexProximity.Configure(BeginHalt,rover.GetComponent<Renderer>());
        }
        public bool GitexSafety(string action)
        {
            if(!requiresGitexSensors || !gitexProximity)return false;
            if(action=="release" && (Mathf.Abs(driveForward)>.05f || Mathf.Abs(driveTurn)>.05f)
                    && Time.unscaledTime-lastDrive<.6f)return false;
            return gitexProximity.Command(action);
        }
    }
}
