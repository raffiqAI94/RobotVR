using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using TatweerXR.Showcase8;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.Rendering;

namespace TatweerXR.LiveOps
{
    // One simulated remote site: the robot, its patrol route and the staged incident.
    // It reuses the v8 scene and equipment catalogue without changing either.
    public sealed partial class RobotSite : MonoBehaviour
    {
        enum Phase { Standby, Transit, Inspect, Alert, Return, Complete }

        const float MaxSpeed = 1.9f;
        static readonly CultureInfo Culture = CultureInfo.InvariantCulture;

        public LiveOpsNode Node;
        public SiteScript Script;
        public RobotCameras Cameras { get; private set; }
        SiteLook look;
        public bool Ready { get; private set; }
        public string Failure { get; private set; }
        public SiteMessage SiteInfo { get; private set; }
        public bool Loop;
        public bool OperatorStart = true;   // the operator has the robot from the first second; autonomy is on request
        public float AutoAck = 30f;

        ScenarioDefinition catalog;
        Camera template;
        GameObject rover;
        Transform robot;
        NavMeshAgent agent;
        NavMeshData navigation;
        NavMeshDataInstance navigationInstance;
        int agentType = -1;
        Instrument[] stops;
        Vector3[] stopPoint, stopAim;
        Bounds[] stopBounds;
        CheckpointState[] checkpoints;
        Vector3 home;
        float homeYaw;
        int incidentIndex = -1;

        Phase phase = Phase.Standby;
        bool manual, paused, autoHandled, operatorActed;
        int index;
        float phaseTime, scan, missionStart, distance, speed, restartIn = 6f, settle;
        float driveForward, driveTurn, lastDrive = -10, speedCommand, turnCommand, departAt;
        float panTarget, tiltTarget = -4, fovTarget = 50, ptzHold = -10, aimHold = -10, zoomFactor = 1, fitFov = 50;
        float panRate, tiltRate, lastHeading;
        bool tracking;       // the ptz camera is following an asset by itself
        string ptzOn = "";   // id of that asset
        string status = "Docked · standing by", target = "", reading = "", verdict = "";
        Vector3 lastPosition;

        AlertState alert = new AlertState();
        float alertRaised, alertAcked, alertEta, incidentValue, resolveProgress;
        IncidentEffects effects;
        float effectLevel;

        GameObject reticle;
        MeshFilter reticleMesh;
        Material reticleMaterial;
        int reticleFor = -2;
        float[] sensorNoise;

        // Called from the scene-loaded callback, before any Start() in the scene runs.
        public void Init(LiveOpsNode node, SiteScript script)
        {
            Node = node; Script = script; exhibition = TatweerXR.Gitex.GitexCatalog.Find(script.id);
            var mission = FindFirstObjectByType<InspectionMission>(FindObjectsInactive.Include);
            if (!mission || !mission.exercise) { Failure = "This scene has no v8 inspection catalogue."; return; }
            catalog = JsonUtility.FromJson<ScenarioDefinition>(mission.exercise.text);
            mission.enabled = false;
            var visitor = FindFirstObjectByType<FieldOperator>(FindObjectsInactive.Include);
            if (visitor)
            {
                template = visitor.GetComponentInChildren<Camera>(true);
                visitor.enabled = false;
                var body = visitor.GetComponent<CharacterController>();
                if (body) body.enabled = false;
            }
            if (template) template.enabled = false;
            // The workstation renders the full-detail meshes everywhere: the headset LOD tiers are not needed here.
            var adaptive = FindFirstObjectByType<AdaptiveDetails>(FindObjectsInactive.Include);
            if (adaptive) adaptive.levels = new MeshPair[0];
            if (script.hide != null)
                foreach (string name in script.hide)
                {
                    var hidden = GameObject.Find(name);
                    if (hidden) hidden.SetActive(false);
                }
        }

        IEnumerator Start()
        {
            yield return null;
            if (Failure == null)
            {
                try { Build(); Ready = true; }
                catch (Exception error) { Failure = error.Message; Debug.LogException(error, this); }
            }
            if (Failure != null) Debug.LogError("Live Ops site could not start: " + Failure);
        }

        // ---------------------------------------------------------------- setup

        void Build()
        {
            var byId = new Dictionary<string, Instrument>();
            foreach (var instrument in catalog.instruments) byId[instrument.id] = instrument;
            var route = new List<Instrument>();
            foreach (string id in Script.route)
                if (byId.TryGetValue(id, out var instrument)) route.Add(instrument);
                else Debug.LogWarning("Live Ops route skips unknown asset " + id);
            if (route.Count == 0) throw new InvalidOperationException("The patrol route is empty.");

            rover = FindRover(byId);
            if (!rover) throw new InvalidOperationException("Robot object '" + Script.robotObject + "' is not in the scene.");
            rover.SetActive(false);

            var area = new Bounds(rover.transform.position, Vector3.zero);
            foreach (var instrument in route) { area.Encapsulate(instrument.landing); area.Encapsulate(instrument.aim); }

            BuildNavigation(area);
            var map = CaptureMap(area);
            rover.SetActive(true);

            routeCount = route.Count;
            foreach (var instrument in catalog.instruments)
                if (!route.Contains(instrument)) route.Add(instrument);   // off-route instruments are monitored and can be inspected on request
            stops = route.ToArray();
            stopPoint = new Vector3[stops.Length]; stopAim = new Vector3[stops.Length]; stopBounds = new Bounds[stops.Length];
            checkpoints = new CheckpointState[stops.Length];
            for (int i = 0; i < stops.Length; i++)
            {
                stopPoint[i] = OnNavMesh(stops[i].landing, 5f);
                stopAim[i] = stops[i].aim;
                stopBounds[i] = TargetBounds(stops[i]);
                checkpoints[i] = new CheckpointState();
                if (Script.incident != null && stops[i].id == Script.incident.at) incidentIndex = i;
            }

            BuildAssets();
            BuildRobot();
            if (IsGitex) ConfigureGitexSafety();
            Cameras = robot.gameObject.AddComponent<RobotCameras>();
            var body = new Vector3(.86f, 1.08f, 1.17f);   // width, height, length
            var hull = rover.GetComponent<MeshFilter>();
            if (hull && hull.sharedMesh)
            {
                Vector3 mesh = Vector3.Scale(hull.sharedMesh.bounds.size, rover.transform.lossyScale);
                bool noseAlongX = Mathf.Abs(Mathf.DeltaAngle(Mathf.Abs(Script.robotYaw), 90)) < 45;
                body = new Vector3(noseAlongX ? mesh.z : mesh.x, mesh.y, noseAlongX ? mesh.x : mesh.z);
            }
            Cameras.Build(robot, template, body);
            look = new SiteLook(Script.id, Cameras);
            Node.ConfigureCameras(Cameras);

            reticle = new GameObject("LiveOps target lock");
            reticleMesh = reticle.AddComponent<MeshFilter>();
            reticleMaterial = new Material(LiveOpsFx.Shader("Overlay")) { hideFlags = HideFlags.HideAndDontSave };
            var reticleRenderer = reticle.AddComponent<MeshRenderer>();
            reticleRenderer.sharedMaterial = reticleMaterial; reticleRenderer.shadowCastingMode = ShadowCastingMode.Off; reticleRenderer.receiveShadows = false;
            reticle.SetActive(false);

            if (incidentIndex >= 0)
                effects = new IncidentEffects(stopAim[incidentIndex] + Script.incident.offset, Script.incident.fx, Cameras);
            AddBodyHeat();
            BuildVision();
            sensorNoise = new float[Script.sensors != null ? Script.sensors.Length : 0];

            var info = new SiteMessage
            {
                id = Script.id, name = Script.name, tagline = Script.tagline, scene = gameObject.scene.name, robot = Script.robotName,
                mission = Script.mission, response = Script.incident != null ? Script.incident.response : "Dispatch response",
                map = map, dockX = home.x, dockZ = home.z, checkpoints = new CheckpointInfo[routeCount]
            };
            for (int i = 0; i < routeCount; i++)
                info.checkpoints[i] = new CheckpointInfo { id = stops[i].id, label = stops[i].label, metric = MetricOf(i), unit = UnitOf(i), x = stopPoint[i].x, z = stopPoint[i].z };
            SiteInfo = info;
            lastPosition = robot.position;
            if (OperatorStart)
            {
                manual = true;
                StartMission();
            }
        }

        GameObject FindRover(Dictionary<string, Instrument> byId)
        {
            Vector3 near = byId.TryGetValue(Script.dockId ?? "", out var dock) ? dock.aim : Vector3.zero;
            GameObject best = null; float bestDistance = float.MaxValue;
            foreach (var filter in FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
            {
                if (filter.name != Script.robotObject) continue;
                float d = (filter.transform.position - near).sqrMagnitude;
                if (d < bestDistance) { bestDistance = d; best = filter.gameObject; }
            }
            return best;
        }

        void BuildNavigation(Bounds area)
        {
            // Built at run time from the scene's render meshes, so the v8 scenes need no baked data.
            var settings = NavMesh.CreateSettings();
            settings.agentRadius = .42f; settings.agentHeight = 1.8f; settings.agentClimb = .3f; settings.agentSlope = 28f;
            agentType = settings.agentTypeID;
            var bounds = new Bounds(new Vector3(area.center.x, 5f, area.center.z), new Vector3(area.size.x + 40f, 14f, area.size.z + 40f));
            var sources = new List<NavMeshBuildSource>();
            NavMeshBuilder.CollectSources(bounds, 1, NavMeshCollectGeometry.RenderMeshes, 0, new List<NavMeshBuildMarkup>(), sources);
            // Remastered scenes: originals whose look was replaced keep their triangles as navigation proxies (renderer
            // off, see TatweerXR.Remaster.NavProxy). They are added here, so the walkable space is the original one.
            int proxies = 0;
            foreach (var proxy in FindObjectsByType<TatweerXR.Remaster.NavProxy>(FindObjectsSortMode.InstanceID))
            {
                var filter = proxy.GetComponent<MeshFilter>();
                if (!filter || !filter.sharedMesh || proxy.gameObject.layer != 0) continue;
                var renderer = proxy.GetComponent<Renderer>();
                if (renderer && renderer.enabled) continue;   // an enabled renderer is already collected above
                var world = filter.sharedMesh.bounds; var m = filter.transform.localToWorldMatrix;
                var box = new Bounds(m.MultiplyPoint3x4(world.center), Vector3.zero);
                for (int corner = 0; corner < 8; corner++)
                    box.Encapsulate(m.MultiplyPoint3x4(world.center + Vector3.Scale(world.extents, new Vector3((corner & 1) == 0 ? -1 : 1, (corner & 2) == 0 ? -1 : 1, (corner & 4) == 0 ? -1 : 1))));
                if (!box.Intersects(bounds)) continue;
                sources.Add(new NavMeshBuildSource { shape = NavMeshBuildSourceShape.Mesh, sourceObject = filter.sharedMesh, transform = m, area = 0, component = filter });
                proxies++;
            }
            if (proxies > 0) Debug.Log("Live Ops navigation: " + sources.Count + " sources, of which " + proxies + " remaster proxies");
            navigation = NavMeshBuilder.BuildNavMeshData(settings, sources, bounds, Vector3.zero, Quaternion.identity);
            if (!navigation) throw new InvalidOperationException("Navigation mesh could not be built for this site.");
            navigationInstance = NavMesh.AddNavMeshData(navigation);
        }

        Vector3 OnNavMesh(Vector3 point, float reach)
        {
            var filter = new NavMeshQueryFilter { agentTypeID = agentType, areaMask = NavMesh.AllAreas };
            // Prefer ground level: rooftops are walkable surfaces too.
            var ground = new Vector3(point.x, Mathf.Min(point.y, .4f), point.z);
            if (NavMesh.SamplePosition(ground, out var hit, 1.2f, filter)) return hit.position;
            if (NavMesh.SamplePosition(ground, out hit, reach, filter)) return hit.position;
            Debug.LogWarning("Live Ops: no navigable ground near " + point);
            return point;
        }

        Bounds TargetBounds(Instrument instrument)
        {
            var found = GameObject.Find(instrument.id);
            var renderer = found ? found.GetComponent<Renderer>() : null;
            if (renderer && renderer.bounds.size.magnitude < 4.5f)
            {
                var bounds = renderer.bounds; bounds.Expand(.12f); return bounds;
            }
            return new Bounds(instrument.aim, Vector3.one * 1.3f);
        }

        MapInfo CaptureMap(Bounds area)
        {
            float span = Mathf.Max(area.size.x, area.size.z) + 30f;
            var holder = new GameObject("LiveOps map camera");
            var camera = holder.AddComponent<Camera>();
            if (template) camera.CopyFrom(template);
            camera.enabled = false; camera.orthographic = true; camera.orthographicSize = span * .5f;
            camera.nearClipPlane = 1; camera.farClipPlane = 400; camera.cullingMask = 1 | (1 << TatweerXR.Remaster.RemasterLayers.Scenery); camera.rect = new Rect(0, 0, 1, 1);
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.05f, .07f, .09f);
            holder.transform.position = new Vector3(area.center.x, 180, area.center.z);
            holder.transform.rotation = Quaternion.Euler(90, 0, 0);
            var texture = new RenderTexture(1024, 1024, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            camera.targetTexture = texture; camera.Render();
            var previous = RenderTexture.active; RenderTexture.active = texture;
            var picture = new Texture2D(1024, 1024, TextureFormat.RGB24, false);
            picture.ReadPixels(new Rect(0, 0, 1024, 1024), 0, 0, false); picture.Apply(false);
            RenderTexture.active = previous;
            string jpg = Convert.ToBase64String(picture.EncodeToJPG(80));
            camera.targetTexture = null; texture.Release();
            Destroy(picture); Destroy(texture); Destroy(holder);
            return new MapInfo { x0 = area.center.x - span * .5f, z0 = area.center.z - span * .5f, x1 = area.center.x + span * .5f, z1 = area.center.z + span * .5f, jpg = jpg };
        }

        void BuildRobot()
        {
            var renderer = rover.GetComponent<Renderer>();
            Vector3 pivot = rover.transform.position;
            Vector3 foot = renderer ? new Vector3(renderer.bounds.center.x, renderer.bounds.min.y, renderer.bounds.center.z) : pivot;
            foreach (var collider in rover.GetComponents<Collider>()) collider.enabled = false;

            home = OnNavMesh(foot, 4f);
            homeYaw = rover.transform.eulerAngles.y - Script.robotYaw;
            var root = new GameObject("LiveOps robot");
            root.SetActive(false);   // the agent must know its agent type before it first looks for the navigation mesh
            robot = root.transform;
            robot.SetPositionAndRotation(foot, Quaternion.Euler(0, homeYaw, 0));
            rover.transform.SetParent(robot, true);
            robot.position = home;

            agent = root.AddComponent<NavMeshAgent>();
            agent.agentTypeID = agentType;
            agent.radius = .42f; agent.height = 1.6f; agent.baseOffset = 0;
            // The agent finds the way and moves the robot; the body is turned by SteerAgent at a comfortable rate.
            // Its acceleration is high enough to follow the path through corners; how fast it goes is shaped in SteerAgent.
            agent.speed = MaxSpeed; agent.angularSpeed = 115; agent.acceleration = 6f; agent.stoppingDistance = .2f;
            agent.updateRotation = false;
            agent.autoBraking = true; agent.obstacleAvoidanceType = ObstacleAvoidanceType.NoObstacleAvoidance;
            root.SetActive(true);
            agent.Warp(home);
        }

        void AddBodyHeat()
        {
            // People and running vehicles read warm on the thermal channel.
            foreach (var filter in FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
            {
                string name = filter.name;
                var renderer = filter.GetComponent<Renderer>();
                if (!renderer || !renderer.enabled) continue;   // remaster navigation proxies are invisible originals
                if (name.Contains("Technician") || name.Contains("Specialist") || name.Contains("Officer"))
                    Cameras.AddHeat(renderer.bounds.center + Vector3.up * renderer.bounds.extents.y * .25f, renderer.bounds.extents.y * .8f, .5f);
                else if (name.StartsWith("PATROL-UNIT") || name.StartsWith("RESCUE-UNIT") || name.StartsWith("Fire_Engine"))
                    Cameras.AddHeat(renderer.bounds.center, Mathf.Min(renderer.bounds.extents.magnitude * .45f, 1.6f), .28f);
            }
        }

        void OnDestroy()
        {
            effects?.Dispose();
            look?.Dispose();
            if (reticle) Destroy(reticle);
            if (navigationInstance.valid) navigationInstance.Remove();
            if (navigation) Destroy(navigation);
            if (agentType != -1) NavMesh.RemoveSettings(agentType);
        }

        // ---------------------------------------------------------------- commands

        public void Drive(float forward, float turn)
        {
            if (Mathf.Abs(forward)+Mathf.Abs(turn)>.05f) atOpening=false;
            driveForward = Mathf.Clamp(forward, -1, 1); driveTurn = Mathf.Clamp(turn, -1, 1); lastDrive = Time.unscaledTime;
        }

        public void SetManual(bool value)
        {
            if (!Ready || manual == value) return;
            manual = value; operatorActed = true;
            if (manual)
            {
                ClearRoute();
                // The operator takes over a moving robot: it slows down gently unless the stick says otherwise.
                agent.updateRotation = false; speedCommand = agentSpeed; turnCommand = 0;
                Node.Event("info", "Operator took manual control of " + Script.robotName);
                if (phase == Phase.Transit) status = ManualHint();
                else if (phase == Phase.Return) status = "Manual control · drive back to the dock, or switch to autonomous";
            }
            else
            {
                ptzHold = aimHold = -10;
                Node.Event("info", "Autonomous patrol engaged");
                if (phase == Phase.Standby || phase == Phase.Complete) StartMission();
                else if (phase == Phase.Transit) GoTo(index);
                else if (phase == Phase.Inspect && scan < 1) GoTo(index);
                else if (phase == Phase.Return) Destination(home);
            }
        }

        // Adjusts one value of the site's look while it runs (see SiteLook.Set) and logs the whole set.
        public void Tune(string name, float a, float b, float c)
        {
            if (name == "vision") { VisionDebug = true; return; }
            if (look == null) return;
            if (!string.IsNullOrEmpty(name) && !look.Set(name, a, b, c)) Debug.LogWarning("Live Ops look: unknown value '" + name + "'");
            Debug.Log("Live Ops look · " + Script.id + " · " + look.Describe());
        }

        public float Heading => robot ? Mathf.Repeat(robot.eulerAngles.y, 360) : 0;
        public Vector3 Position => robot ? robot.position : Vector3.zero;

        // Operator nudge of the ptz camera: pan and tilt in degrees, zoom as a logarithmic step.
        // While the camera follows an asset by itself, pan and tilt are its own business and the zoom acts on its framing.
        public void PtzNudge(float pan, float tilt, float zoom)
        {
            atOpening=false;
            if (!Ready || Halted) return;   // the camera holds while the robot is stopped
            float step = Mathf.Exp(-Mathf.Clamp(zoom, -1, 1));
            if (tracking)
            {
                if (zoom != 0) zoomFactor = Mathf.Clamp(zoomFactor * step, .2f, 4f);
                return;
            }
            if (Time.unscaledTime - ptzHold > 6f && Time.unscaledTime - aimHold > 1.5f) { panTarget = Cameras.Pan; tiltTarget = Cameras.Tilt; }
            panTarget = Mathf.Clamp(panTarget + Mathf.Clamp(pan, -40, 40), -165, 165);
            tiltTarget = Mathf.Clamp(tiltTarget + Mathf.Clamp(tilt, -30, 30), -40, 70);
            fovTarget = Mathf.Clamp(fovTarget * step, 6f, 76f);
            ptzHold = Time.unscaledTime;
        }

        // Point the ptz camera in a nose-relative direction (the operator's line of sight in the headset).
        // Ignored while the camera follows an asset.
        public void Aim(float azimuth, float elevation)
        {
            atOpening=false;
            if (!Ready || tracking || Halted) return;
            panTarget = Mathf.Clamp(Mathf.DeltaAngle(0, azimuth), -165, 165);
            tiltTarget = Mathf.Clamp(elevation, -40, 70);
            aimHold = Time.unscaledTime;
        }

        public void CentrePtz() { if (Halted) return; ptzHold = aimHold = -10; panTarget = 0; tiltTarget = -4; fovTarget = 50; zoomFactor = 1; }

        public void SetFov(float degrees)
        {
            atOpening=false;
            if (!Ready || Halted) return;
            degrees = Mathf.Clamp(degrees, 6f, 76f);
            if (tracking) { zoomFactor = Mathf.Clamp(degrees / Mathf.Max(1f, fitFov), .2f, 4f); return; }
            if (Time.unscaledTime - ptzHold > 6f && Time.unscaledTime - aimHold > 1.5f) { panTarget = Cameras.Pan; tiltTarget = Cameras.Tilt; }
            fovTarget = degrees; ptzHold = Time.unscaledTime;
        }

        public void Acknowledge(bool automatic = false)
        {
            if (!Ready || !alert.active || alert.state != "ACTIVE") return;
            alert.state = "ACKNOWLEDGED"; alertAcked = Time.time;
            alert.responseSec = Mathf.Round((Time.time - alertRaised) * 10) / 10f;
            if (!automatic) operatorActed = true;
            Node.Event("ack", (automatic ? "Alert auto-acknowledged" : "Alert acknowledged by control room") + " · response time " + alert.responseSec.ToString("0.0", Culture) + " s");
        }

        public void Dispatch(bool automatic = false)
        {
            if (!Ready || !alert.active) return;
            if (alert.state == "ACTIVE") Acknowledge(automatic);
            if (alert.state != "ACKNOWLEDGED") return;
            alert.state = "DISPATCHED"; alertEta = 14f; alert.eta = alertEta;
            if (!automatic) operatorActed = true;
            Node.Event("dispatch", Script.incident.crew + " dispatched · ETA " + Mathf.CeilToInt(alertEta) + " s");
        }

        public void NoteEvidence(string evidenceId, bool automatic)
        {
            if (alert.active) alert.evidence++;
            if (!automatic) AssetPhotographed(evidenceId);
        }

        public string SnapshotCaption => selected != null ? selected.profile.label + (selected.Instrument ? " · " + LiveText(selected.stop) : " · visual record") : !string.IsNullOrEmpty(target) ? target + (string.IsNullOrEmpty(reading) ? "" : " · " + reading) : Script.name + " · PTZ camera";
        public string ActiveAlertId => alert.active ? alert.id : null;

        public void RestartMission()
        {
            if (!Ready) return;
            agent.Warp(home); robot.rotation = Quaternion.Euler(0, homeYaw, 0); ClearRoute();
            speedCommand = turnCommand = yawRate = 0; lastHeading = homeYaw;
            Cameras.ResetUav();
            StartMission();
        }

        public void SendToDock()
        {
            if (!Ready || phase == Phase.Standby || phase == Phase.Complete) return;
            if (manual) SetManual(false);
            if (alert.active && alert.state != "RESOLVED") ResolveNow();
            BeginReturn();
        }

        public void TriggerIncident()
        {
            if (!Ready || incidentIndex < 0) return;
            if (alert.active && alert.state != "RESOLVED") return;
            if (manual) SetManual(false);
            if (phase == Phase.Standby || phase == Phase.Complete || checkpoints[incidentIndex].s >= 3) StartMission();
            for (int i = 0; i < incidentIndex; i++)
                if (checkpoints[i].s < 3) { checkpoints[i].s = 3; checkpoints[i].v = FormatOf(i, Live(i)); }
            // Stage the robot a short drive away so the detection plays out on camera.
            Vector3 approach = incidentIndex > 0 ? stopPoint[incidentIndex - 1] : home;
            var path = new NavMeshPath();
            var filter = new NavMeshQueryFilter { agentTypeID = agentType, areaMask = NavMesh.AllAreas };
            if (NavMesh.CalculatePath(stopPoint[incidentIndex], approach, filter, path) && path.corners.Length > 1)
            {
                float remaining = 9f; approach = stopPoint[incidentIndex];
                for (int i = 1; i < path.corners.Length && remaining > 0; i++)
                {
                    float leg = Vector3.Distance(path.corners[i - 1], path.corners[i]);
                    approach = Vector3.MoveTowards(path.corners[i - 1], path.corners[i], Mathf.Min(leg, remaining));
                    remaining -= leg;
                }
            }
            agent.Warp(approach); ClearRoute();
            robot.rotation = Quaternion.LookRotation(Vector3.ProjectOnPlane(stopPoint[incidentIndex] - approach, Vector3.up).normalized + robot.forward * .001f);
            Cameras.ResetUav();
            lastHeading = robot.eulerAngles.y; yawRate = 0;
            // The presenter jumps ahead in the story: the fault has been building for most of the patrol already.
            degradeClock = StayInBand + 25f; degrading = true;
            Node.Event("info", "Presenter: jump to the incident checkpoint");
            GoTo(incidentIndex);
            departAt = 0;   // no pre-departure checks: the story is already under way
        }

        public void ClearIncident()
        {
            if (Ready && alert.active && alert.state != "RESOLVED") { ResolveNow(); if (phase == Phase.Alert) Next(); }
        }

        // ---------------------------------------------------------------- scenario

        void StartMission()
        {
            foreach (var checkpoint in checkpoints) { checkpoint.s = 0; checkpoint.v = ""; }
            alert = new AlertState(); index = 0; distance = 0; missionStart = Time.time; scan = 0;
            autoHandled = operatorActed = false; resolvedAt = 0; effectLevel = incidentIndex >= 0 ? .18f : 0; resolveProgress = 0;
            target = reading = verdict = "";
            lastPosition = robot.position;
            ResetAssets();
            BeginFixture();
            Node.MissionStarted();
            if (IsGitex) Node.Event("inspection", "SIM inspection request · " + exhibition.Brief);
            Node.Event("mission", "Mission started · " + Script.mission + " · " + routeCount + " checkpoints · " + stops.Length + " assets monitored");
            // An autonomous patrol checks its drive, sensors and link at the dock before it leaves.
            departAt = manual ? 0 : Time.time + Script.departure;
            GoTo(0);
        }

        void Destination(Vector3 point)
        {
            if (manual || !agent.isOnNavMesh) return;
            agent.isStopped = true; PlanRoute(point);   // SteerAgent drives it
        }

        void GoTo(int checkpoint)
        {
            index = checkpoint; phase = Phase.Transit; phaseTime = 0; scan = 0; settle = 0;
            checkpoints[index].s = 1;
            target = stops[index].label; reading = ""; verdict = "";
            status = manual ? ManualHint() : "En route to checkpoint " + (index + 1) + "/" + routeCount + " · " + stops[index].label;
            Destination(stopPoint[index]);
        }

        string ManualHint() => "Manual control · drive to checkpoint " + (index + 1) + " · " + stops[index].label + ", or switch to autonomous";

        void Next()
        {
            for (int i = 0; i < routeCount; i++)
                if (checkpoints[i].s < 3) { GoTo(i); return; }
            if (phase == Phase.Return || phase == Phase.Complete || phase == Phase.Standby) return;
            BeginReturn();
        }

        // Under manual control the operator may drive up to any checkpoint that is still open.
        int NearbyOpenCheckpoint(float reach)
        {
            int best = -1; float bestGap = reach;
            for (int i = 0; i < routeCount; i++)
            {
                if (checkpoints[i].s >= 3) continue;
                float gap = Vector3.Distance(robot.position, stopPoint[i]);
                if (gap < bestGap) { bestGap = gap; best = i; }
            }
            return best;
        }

        void BeginInspect()
        {
            phase = Phase.Inspect; phaseTime = 0; scan = 0; settle = 0;
            ClearRoute();
            checkpoints[index].s = 2;
            target = stops[index].label;
            status = (index < routeCount ? "Checkpoint " + (index + 1) + "/" + routeCount : "Asset check") + " · AI vision inspecting " + stops[index].label;
        }

        void BeginReturn()
        {
            phase = Phase.Return; phaseTime = 0; target = reading = verdict = "";
            status = manual ? "All checkpoints done · drive back to the dock, or switch to autonomous" : "Patrol complete · returning to dock";
            Node.Event("info", "All checkpoints visited · returning to dock");
            Destination(home);
        }

        bool Arrived(Vector3 point)
        {
            float gap = Vector3.Distance(robot.position, point);
            if (manual) return gap < 1.4f && speed < .3f;   // the operator may drive to a checkpoint by hand
            if (!agent.isOnNavMesh) return false;
            // Arrived once it has also slowed down: the last metres are a gentle braking curve, never a sudden halt.
            if (speed > .25f) return false;
            if (gap < .55f) return true;
            return phaseTime > 1f && RouteRemaining <= StopShort + .12f;
        }

        void RaiseAlert()
        {
            var incident = Script.incident;
            phase = Phase.Alert; phaseTime = 0;
            checkpoints[index].s = 4; checkpoints[index].v = Value(incident.value, incident.unit);
            alertRaised = Time.time; incidentValue = incident.value;
            alert = new AlertState
            {
                active = true, id = Script.id + "-" + DateTime.Now.ToString("HHmmss"), state = "ACTIVE", severity = incident.severity,
                title = incident.title, detail = incident.detail, asset = stops[index].label, metric = incident.metric,
                value = Value(incident.value, incident.unit), limit = Value(incident.limit, incident.unit), response = incident.response,
                crew = incident.crew, note = "", x = stopAim[index].x, z = stopAim[index].z, since = LiveOpsNode.UnixMs()
            };
            verdict = "ABOVE LIMIT " + alert.limit;
            status = "ALERT · holding position · awaiting control room";
            Node.Event("alert", "ALERT · " + incident.title + " · " + alert.value + " (limit " + alert.limit + ")");
            AssetAlertRaised(index);
            Node.AutoEvidence("Detection frame · " + stops[index].label + " · " + alert.value);
        }

        void ResolveNow()
        {
            alert.state = "RESOLVED"; alert.eta = 0; alert.note = Script.incident.resolvedNote; resolvedAt = Time.time;
            incidentValue = Script.incident.resolved; effectLevel = 0; resolveProgress = 1;
            alert.value = Value(incidentValue, Script.incident.unit);
            if (incidentIndex >= 0) { checkpoints[incidentIndex].s = 5; checkpoints[incidentIndex].v = alert.value; AssetResolved(incidentIndex); }
            verdict = "Back within limit " + alert.limit;
        }

        static string Value(float value, string unit) => value.ToString("0.#", Culture) + " " + unit;

        void UpdateScenario(float dt)
        {
            // While the robot is stopped or holding, its own work (patrol legs, scans, timers) is frozen. An incident response
            // already under way is not: the crew's countdown, the on-scene work and the verification carry on.
            if (Halted) { if (phase == Phase.Alert) UpdateAlert(dt); return; }
            phaseTime += dt;
            switch (phase)
            {
                case Phase.Standby:
                    status = Loop ? "Docked · next patrol in " + Mathf.CeilToInt(restartIn) + " s" : "Docked · awaiting the operator";
                    if (Loop && !manual) { restartIn -= dt; if (restartIn <= 0) StartMission(); }
                    else if (manual && OperatorDriving()) StartMission();
                    break;

                case Phase.Transit:
                    if (manual && !errand)   // a Go-to errand ends at its own asset, not at whatever it stands beside
                    {
                        int near = NearbyOpenCheckpoint(2.4f);
                        if (near >= 0 && speed < .35f && !OperatorDriving())
                        {
                            if (near != index && checkpoints[index].s == 1) checkpoints[index].s = 0;
                            index = near; BeginInspect();
                        }
                    }
                    else if (Arrived(stopPoint[index]) || phaseTime > 120f) BeginInspect();
                    break;

                case Phase.Inspect:
                    if (manual && scan < 1 && Vector3.Distance(robot.position, stopPoint[index]) > 4.5f)
                    {
                        checkpoints[index].s = 0; reading = verdict = "";   // the operator drove off before the scan finished
                        GoTo(index); break;
                    }
                    FaceTarget(dt);
                    bool incidentHere = index == incidentIndex && !(alert.active && alert.state == "RESOLVED");
                    float live = incidentHere ? Script.incident.value : Live(index);
                    string unit = UnitOf(index);
                    if (scan < 1)
                    {
                        scan = Mathf.Min(1, scan + dt / 4.2f);
                        float wobble = (Mathf.PerlinNoise(Time.time * 3f, index) - .5f) * Mathf.Abs(live) * .04f * (1 - scan);
                        reading = scan > .3f ? Value(live + wobble, unit) : "acquiring";
                        verdict = "AI vision · analysing " + Mathf.RoundToInt(scan * 100) + "%";
                        if (scan >= 1)
                        {
                            if (incidentHere) { RaiseAlert(); break; }
                            RecordInspection(index, live);
                        }
                    }
                    else
                    {
                        settle += dt;
                        if (settle > 1.6f) Next();
                    }
                    break;

                case Phase.Alert:
                    FaceTarget(dt);
                    UpdateAlert(dt);
                    break;

                case Phase.Return:
                    if ((manual ? Vector3.Distance(robot.position, home) < 1.8f && speed < .35f && !OperatorDriving() : Arrived(home)) || (!manual && phaseTime > 150f))
                    {
                        phase = Phase.Complete; phaseTime = 0; restartIn = 22f;
                        ClearRoute();
                        status = "Docked · mission complete";
                        SendReport();
                    }
                    break;

                case Phase.Complete:
                    TurnTowards(homeYaw, dt, AutoYaw);
                    if (Loop && !manual)
                    {
                        restartIn -= dt;
                        status = "Docked · mission complete · next patrol in " + Mathf.CeilToInt(Mathf.Max(0, restartIn)) + " s";
                        if (restartIn <= 0) { if (!Node.TourNext()) StartMission(); }
                    }
                    else
                    {
                        status = "Docked · mission complete · start a new mission when ready";
                        if (manual && phaseTime > 8f && OperatorDriving()) StartMission();
                    }
                    break;
            }
        }

        void UpdateAlert(float dt)
        {
            var incident = Script.incident;
            float since = Time.time - alertRaised;
            bool automatic = AutoAck > 0 && !operatorActed;
            switch (alert.state)
            {
                case "ACTIVE":
                    effectLevel = Mathf.MoveTowards(effectLevel, 1, dt * .35f);
                    incidentValue = incident.value + (Mathf.PerlinNoise(Time.time * .8f, 3) - .5f) * 2.4f;
                    alert.value = Value(incidentValue, incident.unit); reading = alert.value;
                    if (automatic && since > AutoAck) { autoHandled = true; Acknowledge(true); }
                    break;
                case "ACKNOWLEDGED":
                    effectLevel = Mathf.MoveTowards(effectLevel, 1, dt * .35f);
                    incidentValue = incident.value + (Mathf.PerlinNoise(Time.time * .8f, 3) - .5f) * 2.4f;
                    alert.value = Value(incidentValue, incident.unit); reading = alert.value;
                    status = "Alert acknowledged · robot holding and tracking the source";
                    if (autoHandled && Time.time - alertAcked > 5f) Dispatch(true);
                    break;
                case "DISPATCHED":
                    alertEta = Mathf.Max(0, alertEta - dt); alert.eta = Mathf.Ceil(alertEta);
                    status = incident.crew + " en route · ETA " + Mathf.CeilToInt(alertEta) + " s";
                    alert.value = Value(incidentValue, incident.unit); reading = alert.value;
                    if (alertEta <= 0)
                    {
                        alert.state = "ON SCENE"; resolveProgress = 0;
                        Node.Event("dispatch", incident.crew + " on scene · " + incident.resolvedNote);
                    }
                    break;
                case "ON SCENE":
                    resolveProgress = Mathf.Min(1, resolveProgress + dt / 9f);
                    effectLevel = 1 - Mathf.SmoothStep(0, 1, resolveProgress);
                    incidentValue = Mathf.Lerp(incident.value, incident.resolved, Mathf.SmoothStep(0, 1, resolveProgress));
                    alert.value = Value(incidentValue, incident.unit); reading = alert.value;
                    alert.note = incident.resolvedNote;
                    verdict = incidentValue > incident.limit ? "ABOVE LIMIT " + alert.limit : "Back within limit " + alert.limit;
                    status = incident.crew + " on scene · robot verifying the reading";
                    if (resolveProgress >= 1)
                    {
                        ResolveNow(); settle = 0;
                        Node.Event("ok", "Incident closed · " + stops[index].label + " verified at " + alert.value + " · patrol resumes");
                        Node.AutoEvidence("Verification frame · " + stops[index].label + " · " + alert.value);
                    }
                    break;
                case "RESOLVED":
                    settle += dt;
                    status = "Incident closed · resuming patrol";
                    if (settle > 3.5f && !Halted) Next();
                    break;
            }
        }

        void SendReport()
        {
            int normal = 0, anomalies = 0;
            for (int i = 0; i < routeCount; i++) { int s = checkpoints[i].s; if (s == 3) normal++; else if (s >= 4) anomalies++; }
            float duration = Time.time - missionStart;
            Node.Report(new ReportMessage
            {
                site = Script.name, mission = Script.mission, robot = Script.robotName, ts = LiveOpsNode.UnixMs(),
                incident = alert.active ? alert.title : "", duration = Mathf.Round(duration), distance = Mathf.Round(distance),
                responseSec = alert.active ? alert.responseSec : 0, resolveSec = alert.active ? Mathf.Round(AlertResolveTime()) : 0,
                battery = Battery(), checkpoints = routeCount, normal = normal, anomalies = anomalies, evidence = Node.EvidenceCount
            });
            Node.Event("mission", "Mission complete · " + routeCount + " checkpoints · " + anomalies + " findings · " + Mathf.RoundToInt(distance) + " m travelled");
        }

        float resolvedAt;
        float AlertResolveTime() => resolvedAt > alertRaised ? resolvedAt - alertRaised : 0;

        // ---------------------------------------------------------------- motion and sensors

        bool OperatorDriving() => !Halted && Time.unscaledTime - lastDrive < .6f && Mathf.Abs(driveForward) + Mathf.Abs(driveTurn) > .2f;

        void FaceTarget(float dt)
        {
            if (manual) return;
            Vector3 to = Vector3.ProjectOnPlane(stopAim[index] - robot.position, Vector3.up);
            if (to.sqrMagnitude < .04f) return;
            TurnTowards(Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg, dt, AutoYaw);
        }

        void UpdateDrive(float dt)
        {
            UpdateLinkHold();
            if (Halted) HaltMotion(dt);
            else if (manual)
            {
                bool live = Time.unscaledTime - lastDrive < .6f;
                float forward = live ? driveForward : 0, turn = live ? driveTurn : 0;
                // Gentle when pulling away, firm when the stick is released or reversed: the robot never lurches.
                float wanted = forward * MaxSpeed;
                bool pullingAway = Mathf.Abs(wanted) > Mathf.Abs(speedCommand) && wanted * speedCommand >= 0;
                speedCommand = Mathf.MoveTowards(speedCommand, wanted, (pullingAway ? DriveAccel : DriveDecel) * dt);
                if (UpdateErrand()) { SteerAgent(dt); speedCommand = agentSpeed; }   // a takeover continues from the errand's speed
                else
                {
                    // Vehicle-style: forward and back along the nose, left and right turn the body at a constant, eased rate.
                    ApplyYaw(turn * ManualYaw, dt);
                    if (agent.isOnNavMesh) agent.Move(robot.forward * speedCommand * dt);
                }
            }
            else if (phase == Phase.Transit && Time.time < departAt) { Coast(dt); ApplyYaw(0, dt); }   // pre-departure checks
            else if (phase == Phase.Transit || phase == Phase.Return) SteerAgent(dt);
            else { Coast(dt); if (phase == Phase.Standby) ApplyYaw(0, dt); }
            // Inspect, Alert and Complete: the scenario turns the body (towards the asset, or to the dock heading).
            float moved = Vector3.Distance(robot.position, lastPosition);
            lastPosition = robot.position;
            if (moved < 3f) distance += moved;
            speed = Mathf.Lerp(speed, dt > 0 ? moved / dt : 0, 1 - Mathf.Exp(-dt * 6f));
        }

        // What the ptz camera does, in priority order:
        //   1. an asset the operator selected: track it and frame it
        //   2. the checkpoint under inspection or the source of an alert: track it
        //   3. recent operator input (aim: 1.5 s, ptz nudge: 6 s): follow it
        //   4. otherwise ease to straight ahead, slightly down, 50 degrees
        void UpdatePtz(float dt)
        {
            float heading = robot.eulerAngles.y, turned = Mathf.DeltaAngle(lastHeading, heading), now = Time.unscaledTime;
            lastHeading = heading;
            if (Halted)
            {
                // The camera holds where it was while the robot is stopped.
                panRate = tiltRate = 0;
                Cameras.AlertBeacon = alert.active && alert.state != "RESOLVED";
                return;
            }
            bool busy = phase == Phase.Inspect || (phase == Phase.Alert && !(manual && OperatorDriving()));
            // A selection the robot made itself (a finding, an alert) does not keep the camera once the robot moves on.
            Asset follow = selected != null && !selectedByRobot && Vector3.Distance(robot.position, selected.anchor) < 90f ? selected : null;
            string on = "";
            float smooth, limit;
            if (atOpening && !busy && follow==null) return;
            if (follow != null || busy)
            {
                atOpening=false;
                Vector3 point; float size;
                if (follow != null && follow.Instrument) { point = follow.stop == index && busy ? TrackPoint() : stopAim[follow.stop]; size = stopBounds[follow.stop].size.magnitude; on = follow.profile.id; }
                else if (follow != null)
                {
                    Bounds bounds = follow.renderer ? follow.renderer.bounds : new Bounds(follow.anchor, Vector3.one * 1.6f);
                    if (bounds.size.magnitude > 9f) bounds = new Bounds(follow.anchor, Vector3.one * 1.6f);
                    point = bounds.center; size = bounds.size.magnitude; on = follow.profile.id;
                }
                else { point = TrackPoint(); size = stopBounds[index].size.magnitude; on = stops[index].id; }
                if (on != ptzOn) zoomFactor = 1;
                Vector3 local = robot.InverseTransformPoint(point) - Cameras.PanPivot.localPosition - Vector3.up * .1f;
                panTarget = Mathf.Atan2(local.x, local.z) * Mathf.Rad2Deg;
                tiltTarget = Mathf.Clamp(Mathf.Atan2(local.y, new Vector2(local.x, local.z).magnitude) * Mathf.Rad2Deg, -60, 75);
                size = Mathf.Clamp(size, 1.1f, 4.2f);
                float tight = Mathf.Clamp(2 * Mathf.Atan(size * .95f / Mathf.Max(1f, local.magnitude)) * Mathf.Rad2Deg, 13f, 50f);
                // Frame the asset; stay wide when it is very close. An inspection opens wide and closes in as the scan runs.
                fitFov = local.magnitude < 3.6f ? 60f : follow != null ? tight
                    : phase == Phase.Inspect ? Mathf.Lerp(50, tight, Mathf.SmoothStep(0, 1, scan * 2.2f)) : Mathf.Lerp(50, tight, .75f);
                if (IsGitex && follow!=null && follow.Instrument)
                    fitFov = Mathf.Clamp(2*Mathf.Atan(.48f/Mathf.Max(.6f,local.magnitude))*Mathf.Rad2Deg,7,44);
                fovTarget = Mathf.Clamp(fitFov * zoomFactor, 4f, 76f);
                tracking = true;
                // The head is gyro-steady while it tracks: body rotation is cancelled at once.
                Cameras.Pan -= turned;
                smooth = follow != null ? .25f : .4f; limit = follow != null ? 170f : 85f;
            }
            else
            {
                tracking = false; zoomFactor = 1;
                bool aimed = now - aimHold < 1.5f, nudged = now - ptzHold < 6f;
                if (!aimed && !nudged) { panTarget = 0; tiltTarget = -4; fovTarget = Mathf.Lerp(fovTarget, 50, 1 - Mathf.Exp(-dt * 2.5f)); }
                // Quick under the operator's hand, unhurried when the camera returns by itself.
                smooth = aimed ? .12f : nudged ? .1f : .4f; limit = aimed ? 500f : nudged ? 400f : 85f;
            }
            ptzOn = on;
            panTarget = Mathf.Clamp(Mathf.DeltaAngle(0, panTarget), -165f, 165f);   // the cabled range of the head
            Cameras.Pan = Mathf.SmoothDamp(Mathf.DeltaAngle(0, Cameras.Pan), panTarget, ref panRate, smooth, limit, dt);
            Cameras.Tilt = Mathf.SmoothDamp(Cameras.Tilt, tiltTarget, ref tiltRate, smooth, limit * .75f, dt);
            Cameras.Fov = Mathf.Lerp(Cameras.Fov, fovTarget, 1 - Mathf.Exp(-dt * 3.5f));
            Cameras.AlertBeacon = alert.active && alert.state != "RESOLVED";
            Cameras.UavFocus = phase == Phase.Inspect || phase == Phase.Alert ? TrackPoint() : Vector3.zero;
        }

        Vector3 TrackPoint()
        {
            return index == incidentIndex && effects != null && phase == Phase.Alert ? stopAim[index] + Script.incident.offset * .5f : stopAim[index];
        }

        void UpdateEffects(float dt)
        {
            if (effects != null && Mathf.Abs(effects.Level - effectLevel) > .001f || (effects != null && effectLevel > .4f))
                effects.Set(Mathf.MoveTowards(effects.Level, effectLevel, dt * .5f));

            bool scanning = (phase == Phase.Inspect || phase == Phase.Alert) && !(alert.active && alert.state == "RESOLVED" && settle > 1.5f);
            bool marking = !scanning && selected != null && (selected.renderer || selected.Instrument);
            bool show = scanning || marking;
            if (IsGitex) show=false;
            if (show != reticle.activeSelf) reticle.SetActive(show);
            if (!show) return;
            int key = scanning ? index : 1000 + selectionSerial;
            if (reticleFor != key)
            {
                reticleFor = key;
                if (reticleMesh.sharedMesh) Destroy(reticleMesh.sharedMesh);
                Bounds bounds;
                if (scanning) bounds = stopBounds[index];
                else if (selected.Instrument) bounds = stopBounds[selected.stop];
                else { bounds = selected.renderer.bounds; if (bounds.size.magnitude > 9f) bounds = new Bounds(selected.anchor, Vector3.one * 1.6f); else bounds.Expand(.1f); }
                reticleMesh.sharedMesh = LiveOpsFx.Brackets(bounds.size, Mathf.Clamp(bounds.size.magnitude * .007f, .011f, .026f));
                reticle.transform.position = bounds.center;
            }
            Color color;
            if (marking) color = selected.Instrument && StatusOf(selected.stop) == 1 ? new Color(1f, .7f, .15f, .95f) : new Color(.95f, .97f, 1f, .9f);
            else if (phase == Phase.Alert && alert.state != "RESOLVED")
                color = new Color(1f, .16f, .1f, .55f + .45f * Mathf.Abs(Mathf.Sin(Time.time * 5f)));
            else if (scan < 1) color = new Color(.1f, .9f, 1f, .45f + .5f * Mathf.Abs(Mathf.Sin(Time.time * 7f)));
            else color = checkpoints[index].s == 6 ? new Color(1f, .7f, .15f, .95f) : new Color(.2f, 1f, .5f, .95f);
            reticleMaterial.SetColor("_Color", color);
        }

        float Battery() => Mathf.Clamp(96f - distance * .022f - (Time.time - missionStart) * .006f, 5, 100);

        void Update()
        {
            if (!Ready) return;
            float dt = Time.deltaTime;
            if (IsGitex && !paused) TatweerXR.Gitex.GitexClock.Advance(dt);
            UpdateDrive(dt);
            UpdateScenario(dt);
            UpdatePtz(dt);
            UpdateEffects(dt);
            UpdateAssets(dt);
            MeasureMotion(dt);
        }

        // ---------------------------------------------------------------- telemetry

        public StateMessage BuildState()
        {
            var state = new StateMessage
            {
                site = Script.id, phase = phase.ToString().ToUpperInvariant(), mode = manual ? "MANUAL" : "AUTO", view = "robot",
                status = status, target = target, reading = reading, verdict = verdict, loop = Loop, paused = paused,
                ptzOn = ptzOn, aimAz = Cameras.Pan, aimEl = Cameras.Tilt,
                x = robot.position.x, z = robot.position.z, hdg = Mathf.Repeat(robot.eulerAngles.y, 360), spd = speed,
                batt = phase == Phase.Standby ? 96 : Battery(), pan = Cameras.Pan, tilt = Cameras.Tilt, fov = Cameras.Fov,
                scan = phase == Phase.Inspect ? scan : 0, elapsed = phase == Phase.Standby ? 0 : Time.time - missionStart, dist = distance,
                autoAck = AutoAck, restartIn = phase == Phase.Complete || phase == Phase.Standby ? Mathf.Max(0, restartIn) : 0,
                cp = index, total = routeCount, cps = checkpoints, alert = alert
            };
            if (IsGitex)
            {
                state.simTime = TatweerXR.Gitex.GitexClock.TimeSeconds; state.simRun = TatweerXR.Gitex.GitexClock.Run;
                state.playback = TatweerXR.Gitex.GitexClock.Playback;
                state.proximityHold = GitexObstacleHold; state.proximitySector = GitexObstacleSector;
                state.proximityValid = GitexSensorDataValid;
                state.clearances = new[] {GitexFrontMetres,GitexRearMetres,GitexLeftMetres,GitexRightMetres};
            }
            int done = 0;
            for (int i = 0; i < routeCount; i++) if (checkpoints[i].s >= 3) done++;
            state.done = done;
            FillAssets(state);
            FillMotion(state);
            state.vision = Detect(); state.visionMs = Mathf.Round(visionMs * 100) / 100f;

            if (Script.sensors != null)
            {
                float near = 0;
                if (incidentIndex >= 0 && effects != null)
                    near = Mathf.Clamp01(1 - Vector3.Distance(robot.position, stopAim[incidentIndex]) / 16f) * effects.Level;
                state.sensors = new SensorState[Script.sensors.Length];
                for (int i = 0; i < Script.sensors.Length; i++)
                {
                    var sensor = Script.sensors[i];
                    sensorNoise[i] = Mathf.Lerp(sensorNoise[i], (UnityEngine.Random.value - .5f) * 2 * sensor.noise, .25f);
                    float value = Mathf.Max(0, sensor.baseline + sensorNoise[i] + sensor.incident * near * near);
                    state.sensors[i] = new SensorState { label = sensor.label, unit = sensor.unit, v = Mathf.Round(value * 10) / 10f, warn = sensor.warn > 0 && value >= sensor.warn };
                }
            }

            if (routeActive && (!manual || errand) && routeAt < route.Length)
            {
                int count = Mathf.Min(route.Length - routeAt + 1, 24);
                state.path = new float[count * 2];
                state.path[0] = robot.position.x; state.path[1] = robot.position.z;
                for (int k = 1; k < count; k++) { state.path[k * 2] = route[routeAt + k - 1].x; state.path[k * 2 + 1] = route[routeAt + k - 1].z; }
            }
            return state;
        }
    }
}
