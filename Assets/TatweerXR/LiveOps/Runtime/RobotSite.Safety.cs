using UnityEngine;
using UnityEngine.AI;

namespace TatweerXR.LiveOps
{
    // Stopping, holding and turning: the parts of the robot's behaviour an operator has to be able to trust.
    //
    //   Operator stop   the control room's STOP (and the assistant's emergency stop). The robot brakes to rest in about
    //                   0.3 s, its patrol or errand is frozen in place (not cancelled), the camera holds, drive input is
    //                   ignored. Only RESUME releases it, and it then carries on with exactly what was interrupted.
    //                   An incident response that is already under way (crew countdown, on scene, verification) carries on.
    //   Link hold       under manual control, losing the control room (no operator page, or the gateway link down) holds
    //                   the robot the same way; it is released by itself when an operator is back. Under autonomous
    //                   control the patrol carries on without the control room; an alert waits for a human unless
    //                   automatic acknowledgement was configured (the unattended booth loop).
    //   Comfort         the operator sits on the robot in the headset, so the body turns at a constant moderate rate with
    //                   a short ease in and out and never past the wanted heading; starts are gentle, ordinary stops firm.
    public sealed partial class RobotSite
    {
        const float StopDecel = 7f;            // m/s²: from full speed to rest in 0.27 s
        const float StopYawDecel = 300f;       // °/s²: a turn in progress ends in about 0.12 s
        const float ManualYaw = 35f;           // °/s at full stick
        const float AutoYaw = 30f;             // °/s when the robot steers itself
        const float YawAccel = 140f;           // °/s²: full turn rate in a quarter of a second
        const float DriveAccel = 1.0f;         // m/s² pulling away
        const float DriveDecel = 1.6f;         // m/s² when the stick is released
        const float CornerBrake = .7f;         // m/s² slowing down for a corner ahead

        // Set by the node every frame: no operator page is connected, or the link to the gateway is down.
        public bool LinkLost;

        bool linkHold;                         // the hold for a lost control room is in force
        bool hadControlRoom, announcedLoss;    // a control room was connected at some point; its loss was announced
        float yawRate;                         // body yaw rate, °/s, positive to the right
        string stoppedDuring = "";

        // Motion diagnostics for the state message: peaks since the last message.
        float diagHeading, diagRate, diagAlong, diagPeakYaw, diagPeakYawAccel, diagPeakAccel;
        Vector3 diagPosition;
        bool diagReady;
        float cornerLimit = MaxSpeed, nextCornerPlan, agentSpeed, lastSteer = -10;

        bool Halted => paused || linkHold || (IsGitex && GitexObstacleHold);

        // ---------------------------------------------------------------- operator stop

        public void SetPaused(bool value)
        {
            if (!Ready || paused == value) return;
            paused = value;
            if (paused)
            {
                stoppedDuring = Doing();
                BeginHalt();
                Node.Event("warn", "Robot stopped by the control room" + (stoppedDuring.Length > 0 ? " · " + stoppedDuring + " on hold" : ""));
            }
            else
            {
                if (!linkHold) EndHalt();
                string doing = Doing();
                Node.Event("info", "Robot released by the control room" + (doing.Length > 0 ? " · " + doing + " continues" : ""));
            }
        }

        // What the robot is busy with, in a few words, for the stop and release events.
        string Doing()
        {
            if (errand && errandTarget != null) return "drive to " + errandTarget.profile.label;
            if (manual) return phase == Phase.Inspect ? "inspection of " + stops[index].label : "";
            switch (phase)
            {
                case Phase.Transit: return "patrol to checkpoint " + (index + 1) + "/" + routeCount;
                case Phase.Inspect: return "inspection of " + stops[index].label;
                case Phase.Return: return "return to dock";
                default: return "";
            }
        }

        // ---------------------------------------------------------------- control room link

        void UpdateLinkHold()
        {
            if (!LinkLost) hadControlRoom = true;
            bool wanted = manual && LinkLost;
            if (wanted == linkHold) return;
            linkHold = wanted;
            bool onMission = phase != Phase.Standby && phase != Phase.Complete;
            if (linkHold)
            {
                BeginHalt();
                // Before any control room has connected (the node just started) there is nothing to report.
                announcedLoss = onMission && hadControlRoom;
                if (announcedLoss) Node.Event("warn", "Control room link lost · " + Script.robotName + " holding position");
            }
            else
            {
                if (!paused) EndHalt();
                if (announcedLoss) Node.Event("info", "Control room link restored · robot released");
                announcedLoss = false;
            }
        }

        // ---------------------------------------------------------------- halting

        void BeginHalt()
        {
            // The path is kept: an autonomous leg or a Go-to errand continues from here when the robot is released.
            if (agent.isOnNavMesh) agent.isStopped = true;
            driveForward = driveTurn = 0;
        }

        void EndHalt()
        {
            // Nothing to restart: the path was kept and SteerAgent drives on from rest, pulling away gently.
        }

        // Braking to rest, every frame while halted.
        void HaltMotion(float dt)
        {
            ApplyYaw(0, dt, StopYawDecel);
            speedCommand = Mathf.MoveTowards(speedCommand, 0, StopDecel * dt);
            agentSpeed = Mathf.MoveTowards(agentSpeed, 0, StopDecel * dt);
            float rolling = manual && !errand ? speedCommand : agentSpeed;
            if (agent.isOnNavMesh)
            {
                agent.isStopped = true;
                agent.velocity = Vector3.zero;
                if (Mathf.Abs(rolling) > 1e-3f) agent.Move(robot.forward * rolling * dt);
            }
        }

        // ---------------------------------------------------------------- comfortable turning

        // Moves the body yaw rate towards a target rate, no faster than the given angular acceleration, and turns the body.
        void ApplyYaw(float targetRate, float dt, float accel = YawAccel)
        {
            yawRate = Mathf.MoveTowards(yawRate, targetRate, accel * dt);
            if (Mathf.Abs(yawRate) > 1e-3f) robot.Rotate(0, yawRate * dt, 0);
        }

        // Turns towards a heading: constant rate, short ease in, eased arrival that never goes past the heading.
        void TurnTowards(float heading, float dt, float maxRate)
        {
            float error = Mathf.DeltaAngle(robot.eulerAngles.y, heading);
            // The fastest rate from which the turn can still end on the heading, and a gentle settle for the last degrees.
            float rate = Mathf.Min(maxRate, Mathf.Sqrt(2f * YawAccel * .8f * Mathf.Abs(error)), Mathf.Abs(error) * 3f);
            ApplyYaw(Mathf.Sign(error) * rate, dt);
        }

        // ---------------------------------------------------------------- route following

        // The route the robot is driving: corners from the navigation mesh, planned here, followed by SteerAgent.
        // (The navigation agent's own path following is not used: it only advances while the agent moves itself.)
        Vector3[] route = new Vector3[0];
        int routeAt;
        bool routeActive;
        float routeProgressAt, routeProgressLeft;
        const float StopShort = .2f;           // m before the end of a route where the robot comes to rest

        bool PlanRoute(Vector3 goal)
        {
            var filter = new NavMeshQueryFilter { agentTypeID = agentType, areaMask = NavMesh.AllAreas };
            Vector3 from = robot.position;
            if (NavMesh.SamplePosition(from, out var near, 1.5f, filter)) from = near.position;
            var path = new NavMeshPath();
            if (!NavMesh.CalculatePath(from, goal, filter, path) || path.status == NavMeshPathStatus.PathInvalid || path.corners.Length < 2)
            {
                Debug.LogWarning("Live Ops: no route from " + from + " to " + goal + " · driving straight");
                route = new[] { from, goal };
            }
            else route = path.corners;
            routeAt = 1; routeActive = true; routeProgressAt = Time.time; routeProgressLeft = RouteRemaining;
            nextCornerPlan = 0;
            return true;
        }

        void ClearRoute() { routeActive = false; route = new Vector3[0]; routeAt = 0; }

        static float Flat(Vector3 a, Vector3 b) { a.y = b.y = 0; return Vector3.Distance(a, b); }

        // Distance still to drive along the route.
        float RouteRemaining
        {
            get
            {
                if (!routeActive || routeAt >= route.Length) return 0;
                float left = Flat(robot.position, route[routeAt]);
                for (int i = routeAt; i < route.Length - 1; i++) left += Flat(route[i], route[i + 1]);
                return left;
            }
        }

        // Autonomous driving and Go-to errands. The robot drives itself along its nose like a vehicle, so it never slides
        // sideways: the body turns towards the next corner of the route at the comfortable rate, and the speed follows a
        // plan that pulls away gently, brakes early for sharp corners and for the destination, and slows to a crawl
        // (turning almost on the spot) while the nose is far from the way ahead.
        void SteerAgent(float dt)
        {
            agent.updateRotation = false;
            if (agent.isOnNavMesh) agent.isStopped = true;
            if (Time.time - lastSteer > .25f) agentSpeed = speed;   // taking over from manual driving or a standstill
            lastSteer = Time.time;
            float wanted = 0;
            if (routeActive && agent.isOnNavMesh)
            {
                // A corner counts as passed within 0.45 m; the last one is the destination.
                while (routeAt < route.Length - 1 && Flat(robot.position, route[routeAt]) < .45f) { routeAt++; nextCornerPlan = 0; }
                float left = RouteRemaining;
                Vector3 towards = route[routeAt] - robot.position; towards.y = 0;
                if (left > StopShort && towards.sqrMagnitude > .0025f)
                {
                    float heading = Mathf.Atan2(towards.x, towards.z) * Mathf.Rad2Deg;
                    TurnTowards(heading, dt, AutoYaw);
                    float off = Mathf.Abs(Mathf.DeltaAngle(robot.eulerAngles.y, heading));
                    if (Time.time >= nextCornerPlan) { nextCornerPlan = Time.time + .1f; PlanCorner(left); }
                    // Turn first, then drive: full speed within 6° of the way ahead, standing still beyond 28°.
                    float aligned = MaxSpeed * Mathf.SmoothStep(1f, 0f, Mathf.InverseLerp(6f, 28f, off));
                    wanted = Mathf.Max(Mathf.Min(aligned, cornerLimit), off < 28f ? .05f : 0f);
                }
                else ApplyYaw(0, dt);
                // Blocked (pressed against an edge of the walkable area): plan the way again from here.
                if (left < routeProgressLeft - .3f) { routeProgressLeft = left; routeProgressAt = Time.time; }
                else if (Time.time - routeProgressAt > 4f && left > StopShort + .3f)
                {
                    Debug.LogWarning("Live Ops: robot made no progress for 4 s · planning the route again");
                    PlanRoute(route[route.Length - 1]);
                }
            }
            else ApplyYaw(0, dt);
            agentSpeed = Mathf.MoveTowards(agentSpeed, wanted, (wanted > agentSpeed ? DriveAccel : DriveDecel) * dt);
            RollForward(dt);
        }

        // Moves the robot along its nose at the planned speed. If the edge of the walkable area holds it back (it slides
        // along instead of going straight), the plan eases down to what it really makes, so it does not lurch free later.
        void RollForward(float dt)
        {
            if (!agent.isOnNavMesh || agentSpeed <= 1e-3f || dt <= 0) return;
            Vector3 before = robot.position;
            agent.Move(robot.forward * agentSpeed * dt);
            float made = Vector3.Dot(robot.position - before, robot.forward) / dt;
            if (agentSpeed > .2f && made < agentSpeed * .7f)
                agentSpeed = Mathf.MoveTowards(agentSpeed, Mathf.Max(made, .2f), DriveDecel * dt);
        }

        // When a drive ends (arrival, inspection, the dock) the robot rolls the last centimetres to rest instead of halting.
        void Coast(float dt)
        {
            agentSpeed = Mathf.MoveTowards(agentSpeed, 0, DriveDecel * dt);
            RollForward(dt);
        }

        // Looks at the corner the robot is heading for: the sharper the turn there, the slower the robot arrives,
        // braking gently on the way so the corner itself is taken almost on the spot instead of swung wide.
        // At the destination the same gentle braking brings it to rest.
        void PlanCorner(float left)
        {
            cornerLimit = MaxSpeed;
            if (!routeActive || routeAt >= route.Length) return;
            float toCorner = Flat(robot.position, route[routeAt]);
            if (routeAt == route.Length - 1)
            {
                cornerLimit = Mathf.Min(MaxSpeed, Mathf.Sqrt(2f * CornerBrake * Mathf.Max(0, left - StopShort)));
                return;
            }
            Vector3 inbound = route[routeAt] - robot.position, outbound = route[routeAt + 1] - route[routeAt];
            inbound.y = outbound.y = 0;
            if (outbound.sqrMagnitude < .01f) return;
            float turn = Vector3.Angle(inbound, outbound);
            float atCorner = MaxSpeed * Mathf.Lerp(1f, .12f, Mathf.InverseLerp(10f, 90f, turn));
            cornerLimit = Mathf.Min(MaxSpeed, Mathf.Sqrt(atCorner * atCorner + 2f * CornerBrake * toCorner),
                Mathf.Sqrt(2f * CornerBrake * Mathf.Max(0, left - StopShort)));   // never too fast to stop at the end
        }

        // ---------------------------------------------------------------- diagnostics

        void MeasureMotion(float dt)
        {
            float heading = robot.eulerAngles.y;
            if (!diagReady || dt <= 0) { diagHeading = heading; diagPosition = robot.position; diagReady = true; return; }
            float rate = Mathf.DeltaAngle(diagHeading, heading) / dt;
            Vector3 moved = robot.position - diagPosition; moved.y = 0;
            float along = Vector3.Dot(moved, robot.forward) / dt;
            // Teleports (mission restart, presenter jump) are not motion: start measuring afresh after one.
            if (moved.magnitude >= 1f || Mathf.Abs(rate) >= 400f) { diagRate = 0; diagAlong = 0; }
            else
            {
                float smoothRate = Mathf.Lerp(diagRate, rate, 1 - Mathf.Exp(-dt / .05f));
                float smoothAlong = Mathf.Lerp(diagAlong, along, 1 - Mathf.Exp(-dt / .05f));
                diagPeakYaw = Mathf.Max(diagPeakYaw, Mathf.Abs(smoothRate));
                diagPeakYawAccel = Mathf.Max(diagPeakYawAccel, Mathf.Abs(smoothRate - diagRate) / dt);
                diagPeakAccel = Mathf.Max(diagPeakAccel, Mathf.Abs(smoothAlong - diagAlong) / dt);
                diagRate = smoothRate; diagAlong = smoothAlong;
            }
            diagHeading = heading; diagPosition = robot.position;
        }

        void FillMotion(StateMessage state)
        {
            var c = System.Globalization.CultureInfo.InvariantCulture;
            state.nav = !agent.isOnNavMesh ? "off the navigation mesh" : !routeActive ? "no route"
                : "route corner " + routeAt + "/" + (route.Length - 1) + " · " + RouteRemaining.ToString("0.0", c) + " m left · speed plan "
                  + agentSpeed.ToString("0.00", c) + " (limit " + cornerLimit.ToString("0.00", c) + ")";
            state.hold = paused ? "operator" : linkHold ? "link" : "";
            if (paused)
                state.status = phase == Phase.Alert ? "Stopped by the control room · " + status : "Stopped by the control room";
            else if (!manual && phase == Phase.Transit && Time.time < departAt)
                state.status = "Pre-departure checks at the dock · drive, sensors and link · patrol leaves in " + Mathf.CeilToInt(departAt - Time.time) + " s";
            else if (linkHold && phase != Phase.Standby && phase != Phase.Complete)
            {
                string why = hadControlRoom ? "Holding: control room link lost" : "Holding: waiting for the control room";
                state.status = phase == Phase.Alert ? why + " · " + status : why;
            }
            state.yawRate = Mathf.Round(diagRate * 10) / 10f;
            state.peakYaw = Mathf.Round(diagPeakYaw * 10) / 10f;
            state.peakYawAccel = Mathf.Round(diagPeakYawAccel);
            state.peakAccel = Mathf.Round(diagPeakAccel * 100) / 100f;
            diagPeakYaw = diagPeakYawAccel = diagPeakAccel = 0;
        }
    }
}
