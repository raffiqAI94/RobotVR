using System;
using UnityEngine;

namespace TatweerXR.LiveOps
{
    // Site script: the patrol and incident story for one scene. Loaded from Resources/LiveOps/<scene name>.json.
    [Serializable]
    public sealed class SensorScript
    {
        public string label, unit;
        public float baseline, noise, incident, warn;
    }

    [Serializable]
    public sealed class IncidentScript
    {
        public string at, severity, title, detail, metric, unit, response, crew, resolvedNote, fx;
        public float value, limit, resolved;
        public float bandMin;        // lower edge of the normal band of the incident's metric, when the catalogue measures something else
        public Vector3 offset;
    }

    [Serializable]
    public sealed class SiteScript
    {
        public string id, name, tagline, mission, robotName, robotObject, dockId;
        public float robotYaw;
        public float departure = 22f;   // seconds of pre-departure checks at the dock before an autonomous patrol leaves
        public string[] route, hide;
        public SensorScript[] sensors;
        public IncidentScript incident;
    }

    // Wire messages. One JSON object per line between the robot node and the gateway.
    [Serializable]
    public sealed class Command
    {
        public string cmd, s;
        public float a, b, c;
    }

    [Serializable]
    public sealed class MapInfo
    {
        public float x0, z0, x1, z1;
        public string jpg;
    }

    [Serializable]
    public sealed class CheckpointInfo
    {
        public string id, label, metric, unit;
        public float x, z;
    }

    [Serializable]
    public sealed class SiteMessage
    {
        public string t = "site";
        public string id, name, tagline, scene, robot, mission, response;
        public MapInfo map;
        public CheckpointInfo[] checkpoints;
        public float dockX, dockZ;
        public string[] siteIds, siteNames;
    }

    [Serializable]
    public sealed class CheckpointState
    {
        public int s;   // 0 pending, 1 en route, 2 scanning, 3 normal, 4 critical, 5 resolved, 6 out of band
        public string v;
    }

    [Serializable]
    public sealed class SensorState
    {
        public string label, unit;
        public float v;
        public bool warn;
    }

    [Serializable]
    public sealed class AlertState
    {
        public bool active;
        public string id, state, severity, title, detail, asset, metric, value, limit, response, crew, note;
        public float x, z, eta, responseSec;
        public double since;
        public int evidence;
    }

    [Serializable]
    public sealed class StateMessage
    {
        public string t = "state";
        public long n;
        public double ts;
        public string site, phase, mode, view, quality, status, target, reading, verdict;
        public bool stereo, loop, paused, headTrack, look;
        public float x, z, hdg, spd, batt, pan, tilt, fov, scan, elapsed, dist, rfps, workMs, autoAck, restartIn, lref;   // workMs: render and read-back time of a frame
        public string simRun, proximitySector;
        public float simTime, playback;
        public bool proximityHold, proximityValid;
        public float[] clearances;
        public int cp, done, total;
        public CheckpointState[] cps;
        public SensorState[] sensors;
        public AlertState alert;
        public float[] path;
        public string ptzOn = "";    // id of the asset the ptz camera is tracking, or ""
        public string pano = "front"; // surround coverage: "front" (−110…+110°) or "full" (−180…+180°)
        public string hold = "";     // why the robot is held: "operator" (STOP), "link" (no control room under manual control), or ""
        public float yawRate, peakYaw, peakYawAccel, peakAccel;
        public VisionItem[] vision;  // detections in the ptz picture
        public float visionMs;       // time the detector took for this state, milliseconds
        public string nav = "";      // navigation diagnostics: path state, remaining distance, distance to the next corner   // body yaw rate °/s now; peaks since the last state: °/s, °/s², m/s²
        public float aimAz, aimEl;   // where the ptz camera points, nose-relative
        public int route;            // the first 'route' assets are the patrol checkpoints
        public AssetBrief[] assets;  // live monitoring of every catalogue instrument
        public AssetCard card;       // the asset the operator has selected
    }

    [Serializable]
    public sealed class AssetBrief
    {
        public string id, label, value;
        public int s, o;             // status: 0 normal, 1 out of band, 2 critical. Work order step 0..4
        public float az, el, d, x, z; // nose-relative bearing from the surround-view head, range, map position
        public float min, max;        // the normal band of the reading (0, 0 for visual-only items)
        public bool sel, flag;
    }

    [Serializable]
    public sealed class AssetCard
    {
        public bool open, instrument, onRoute, flagged;
        public string id, label, metric, unit, value, band, statusText, check, task, note, inspected, orderId, orderText;
        public int status, order, inspections, photos, logCount;
        public float v, min, max, dist, eta, scan, az, el;
        public float[] trend;
        public string[] log;
    }

    [Serializable]
    public sealed class EventMessage
    {
        public string t = "event";
        public double ts;
        public string level, text;
    }

    [Serializable]
    public sealed class ReportMessage
    {
        public string t = "report";
        public string site, mission, robot, incident;
        public double ts;
        public float duration, distance, responseSec, resolveSec, battery;
        public int checkpoints, normal, anomalies, evidence;
    }

    [Serializable]
    public sealed class SnapshotMessage
    {
        public string t = "snapshot";
        public string id, caption, alert, jpg;
        public TatweerXR.Gitex.GitexEvidence sim;
        public double ts;
        public VisionItem[] vision;  // what the detector reported in the picture when it was taken
    }

    // One detection of the inspection camera's detector (section 8 of docs/protocol.md).
    [Serializable]
    public sealed class VisionItem
    {
        public string id, kind, label, value;   // kind: asset, hotspot, vapour, smoke, person, vehicle, gauge; value "" when none
        public float conf;
        public float[] box;                      // u0, v0, u1, v1 in the ptz picture, 0..1 from its top-left
    }
}
