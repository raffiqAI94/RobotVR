using TatweerXR.Gitex;
using UnityEngine;

namespace TatweerXR.LiveOps
{
    public sealed partial class RobotSite
    {
        GitexSector exhibition;
        Camera openingLens;
        bool atOpening;
        string fixtureVariant = "changed";
        public bool IsGitex => exhibition != null;
        public void ResetFixture(string value)
        {
            if (!IsGitex || (value != "normal" && value != "changed" &&
                !(value == "inconclusive" && (exhibition.Number==11 || exhibition.Number==1)))) return;
            fixtureVariant=value;
            RestartMission();
        }

        public void CloseReviewedRun()
        {
            if (!IsGitex || Node.EvidenceCount==0 || phase==Phase.Complete) return;
            ClearRoute(); driveForward=driveTurn=speedCommand=turnCommand=0; agent.isStopped=true;
            phase=Phase.Complete; phaseTime=0; restartIn=22;
            status="SIM · evidence reviewed";
            Node.Event("inspection","Operator closed the review at "+exhibition.Asset);
            SendReport();
        }

        float Gauge()
        {
            if (exhibition.Number==11) return CoastalMotion.PressureBar(GitexClock.TimeSeconds,GitexClock.Changed);
            return ProcessMotion.LocalPressure(exhibition.Number,GitexClock.TimeSeconds,GitexClock.Changed);
        }

        void BeginFixture()
        {
            if (!IsGitex) return;
            GitexClock.Reset(fixtureVariant);
            driveForward=driveTurn=speedCommand=turnCommand=panRate=tiltRate=0;
            lastDrive=aimHold=ptzHold=-10; tracking=false; zoomFactor=1;
            panTarget=Cameras.Pan=0; tiltTarget=Cameras.Tilt=-4; fovTarget=Cameras.Fov=50;
            paused=false; reticleFor=-2;
            GitexSafety("off"); GitexSafety("restore"); GitexSafety("release");
            if (!openingLens) {
                foreach (var c in FindObjectsByType<Camera>(FindObjectsInactive.Include,FindObjectsSortMode.None))
                    if (c.name == "QA:ReferenceCamera" || c.name == "Solar reference pose") {openingLens=c;break;}
            }
            atOpening = openingLens;
            if (atOpening) {
                tiltTarget=Cameras.Tilt=-Mathf.DeltaAngle(0,openingLens.transform.eulerAngles.x);
                fovTarget=Cameras.Fov=openingLens.fieldOfView;
            }
        }

        public GitexEvidence CaptureContext(string note)
        {
            if (!IsGitex) return null;
            bool gauge = exhibition.Number==1 || exhibition.Number==5 || exhibition.Number==11;
            return new GitexEvidence {run=GitexClock.Run,site=Script.id,fixture=exhibition.Asset,
                variant=fixtureVariant,simTime=GitexClock.TimeSeconds,playback=GitexClock.Playback,
                asset=selected?.profile.id ?? "",hasReading=gauge,value=gauge?Gauge():0,
                referenceReading=exhibition.Number==1?72:0,unit=gauge?(exhibition.Number==5?"kPa":"bar"):"",
                verticalFov=Cameras.Fov,heading=Heading,robot=Position,eye=Cameras.TiltPivot.position,
                forward=Cameras.TiltPivot.forward,operatorNote=note};
        }
    }
}
