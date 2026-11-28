using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;
using UnityEngine.AI;

namespace TatweerXR.LiveOps
{
    // Remaster QA hooks (dev checkout): a fingerprint of the navigation the robot actually uses, and a way to put the
    // robot at a patrol stop for fixed robot-camera captures. Used only by RemasterCapture; nothing here runs otherwise.
    public sealed partial class RobotSite
    {
        public int StopCount => stops != null ? stops.Length : 0;
        public string StopId(int i) => stops[i].id;
        public Vector3 StopPoint(int i) => stopPoint[i];
        public Vector3 StopAim(int i) => stopAim[i];
        public Vector3 Home => home;

        // A stable description of the walkable space: counts and a hash of the triangulation (vertices rounded to a
        // millimetre), plus the dock and every snapped stop point. Equal fingerprints mean the robot drives and stops
        // exactly as before.
        public string NavFingerprint()
        {
            var c = CultureInfo.InvariantCulture;
            var tri = NavMesh.CalculateTriangulation();
            var bytes = new System.Collections.Generic.List<byte>(tri.vertices.Length * 12 + tri.indices.Length * 4);
            foreach (var v in tri.vertices)
            {
                bytes.AddRange(System.BitConverter.GetBytes(Mathf.RoundToInt(v.x * 1000)));
                bytes.AddRange(System.BitConverter.GetBytes(Mathf.RoundToInt(v.y * 1000)));
                bytes.AddRange(System.BitConverter.GetBytes(Mathf.RoundToInt(v.z * 1000)));
            }
            foreach (int i in tri.indices) bytes.AddRange(System.BitConverter.GetBytes(i));
            string hash;
            using (var sha = SHA256.Create())
            {
                var digest = sha.ComputeHash(bytes.ToArray());
                var hex = new StringBuilder();
                foreach (byte b in digest) hex.Append(b.ToString("x2"));
                hash = hex.ToString();
            }
            float area = 0;
            for (int i = 0; i + 2 < tri.indices.Length; i += 3)
                area += Vector3.Cross(tri.vertices[tri.indices[i + 1]] - tri.vertices[tri.indices[i]], tri.vertices[tri.indices[i + 2]] - tri.vertices[tri.indices[i]]).magnitude * .5f;
            string P(Vector3 p) => "[" + p.x.ToString("0.000", c) + "," + p.y.ToString("0.000", c) + "," + p.z.ToString("0.000", c) + "]";
            var json = new StringBuilder();
            json.Append("{\"site\":\"").Append(Script.id).Append("\",\"vertices\":").Append(tri.vertices.Length.ToString(c))
                .Append(",\"triangles\":").Append((tri.indices.Length / 3).ToString(c))
                .Append(",\"areaM2\":").Append(area.ToString("0.00", c))
                .Append(",\"sha256\":\"").Append(hash).Append("\",\"dock\":").Append(P(home)).Append(",\"stops\":{");
            for (int i = 0; i < stops.Length; i++)
                json.Append(i > 0 ? "," : "").Append('"').Append(stops[i].id).Append("\":").Append(P(stopPoint[i]));
            // Reachability from the dock (pre-existing behaviour is recorded, not changed): status and path length.
            json.Append("},\"paths\":{");
            var filter = new NavMeshQueryFilter { agentTypeID = agentType, areaMask = NavMesh.AllAreas };
            for (int i = 0; i < stops.Length; i++)
            {
                var path = new NavMeshPath();
                NavMesh.CalculatePath(home, stopPoint[i], filter, path);
                float length = 0; var corners = path.corners;
                for (int k = 1; k < corners.Length; k++) length += Vector3.Distance(corners[k - 1], corners[k]);
                json.Append(i > 0 ? "," : "").Append('"').Append(stops[i].id).Append("\":{\"status\":\"").Append(path.status).Append("\",\"m\":").Append(length.ToString("0.0", c)).Append('}');
            }
            json.Append("}}");
            return json.ToString();
        }

        // Puts the robot at a stop, facing its asset, with the inspection camera tracking it (as on a patrol).
        public bool PlaceForCapture(string id)
        {
            if (!Ready) return false;
            for (int i = 0; i < stops.Length; i++)
            {
                if (stops[i].id != id) continue;
                agent.Warp(stopPoint[i]);
                agent.ResetPath();
                Vector3 to = stopAim[i] - stopPoint[i]; to.y = 0;
                if (to.sqrMagnitude > .01f) robot.rotation = Quaternion.LookRotation(to, Vector3.up);
                Select(assets[i]);
                return true;
            }
            return false;
        }

        public void PlaceAtDock()
        {
            if (!Ready) return;
            agent.Warp(home); agent.ResetPath();
            robot.rotation = Quaternion.Euler(0, homeYaw, 0);
            Deselect();
        }
    }
}
