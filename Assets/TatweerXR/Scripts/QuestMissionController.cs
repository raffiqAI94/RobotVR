using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using UnityEngine.XR;

namespace Tatweer.XR
{
    // Tatweer XR v3: synthetic scenery inspection, desktop flight and Quest-compatible controls.
    // Live robot controls use the pre-existing separately gated MissionApiClient. This component
    // does not create any new physical-robot movement path.
    [RequireComponent(typeof(CharacterController))]
    public class QuestMissionController : MonoBehaviour
    {
        public Camera viewCamera;
        public float simSpeed = 2.2f;
        public float verticalSpeed = 2.4f;
        public float rotateDegreesPerSecond = 85f;
        public float targetRange = 85f;
        public bool liveRequested = false;

        private CharacterController cc;
        private MissionApiClient api;
        private readonly RaycastHit[] rayHits = new RaycastHit[64];
        private GameObject selectedObject;
        private InspectTarget selectedTarget;
        private Renderer selectedRenderer;
        private GameObject outline;
        private Material outlineMaterial;
        private Text statusText;
        private Text detailsText;
        private GameObject detailPanel;
        private GameObject zoomPanel;
        private RawImage zoomImage;
        private Camera zoomCamera;
        private RenderTexture zoomTexture;
        private string feedback = "Simulation ready. All scene findings are synthetic.";
        private string hoverName = "Look at any physical asset and select it";
        private bool oldTrigger, oldA, oldB, oldGrip, oldX, oldY, oldInspect;
        private float lastInspectAt;
        private float desktopPitch;
        private float desktopDefaultFov;
        private float magnification = 2f;
        private bool zoomVisible;
        private bool detailsVisible = true;
        private bool xrConnected;
        // Read-only data for the professional exhibition overlay.
        public bool IsHeadsetConnected { get { return xrConnected; } }
        public bool HasSelection { get { return selectedObject != null; } }
        public string HoverLabel { get { return hoverName; } }
        public string SelectedAssetName { get { return DisplayName(); } }
        public string SelectedAssetDetail { get { return selectedTarget != null ? selectedTarget.findingTitle : "Visual inspection target"; } }
        public bool SelectedWasReported { get { return selectedTarget != null && selectedTarget.inspected; } }
        public string OperatorFeedback { get { return feedback; } }
        private GameObject vrCompactStatus;


        private void Awake()
        {
            cc = GetComponent<CharacterController>();
            api = GetComponent<MissionApiClient>();
            if (viewCamera == null) viewCamera = Camera.main;
            if (viewCamera != null) desktopDefaultFov = viewCamera.fieldOfView;
        }

        private void Start()
        {
            if (viewCamera == null) { Debug.LogError("TatweerXR: Camera missing"); enabled = false; return; }
            MakeHud();
            MakeZoomViewer();
        }

        private static bool Button(InputDevice d, InputFeatureUsage<bool> usage)
        { return d.isValid && d.TryGetFeatureValue(usage, out bool value) && value; }

        private void Update()
        {
            if (api == null || viewCamera == null) return;
            InputDevice left = InputDevices.GetDeviceAtXRNode(XRNode.LeftHand);
            InputDevice right = InputDevices.GetDeviceAtXRNode(XRNode.RightHand);
            xrConnected = left.isValid || right.isValid;

            Vector2 leftStick = Vector2.zero, rightStick = Vector2.zero;
            if (xrConnected)
            {
                left.TryGetFeatureValue(CommonUsages.primary2DAxis, out leftStick);
                right.TryGetFeatureValue(CommonUsages.primary2DAxis, out rightStick);
                InputDevice head = InputDevices.GetDeviceAtXRNode(XRNode.Head);
                if (head.isValid)
                {
                    if (head.TryGetFeatureValue(CommonUsages.deviceRotation, out Quaternion rot))
                        viewCamera.transform.localRotation = rot;
                    if (head.TryGetFeatureValue(CommonUsages.devicePosition, out Vector3 pos))
                        viewCamera.transform.localPosition = pos.y > 0.6f ? pos : pos + Vector3.up * 1.65f;
                }
            }
            else
            {
                leftStick = new Vector2((Input.GetKey(KeyCode.D) ? 1f : 0f) - (Input.GetKey(KeyCode.A) ? 1f : 0f),
                                        (Input.GetKey(KeyCode.W) ? 1f : 0f) - (Input.GetKey(KeyCode.S) ? 1f : 0f));
                if (Input.GetMouseButton(1))
                {
                    transform.Rotate(0f, Input.GetAxis("Mouse X") * 1.6f, 0f);
                    desktopPitch = Mathf.Clamp(desktopPitch - Input.GetAxis("Mouse Y") * 1.4f, -83f, 83f);
                    viewCamera.transform.localRotation = Quaternion.Euler(desktopPitch, 0f, 0f);
                }
                float scroll = Input.GetAxis("Mouse ScrollWheel");
                if (Mathf.Abs(scroll) > .001f && !liveRequested)
                    viewCamera.fieldOfView = Mathf.Clamp(viewCamera.fieldOfView - scroll * 17f, 21f, desktopDefaultFov);
            }

            // The scene switch and any live-request UI retain their previous guarded behavior.
            bool x = (xrConnected && Button(left, CommonUsages.primaryButton)) || (!xrConnected && Input.GetKey(KeyCode.N));
            bool y = (xrConnected && Button(left, CommonUsages.secondaryButton)) || (!xrConnected && Input.GetKey(KeyCode.M));
            if (x && !oldX) CycleScenario();
            if (y && !oldY) ToggleMode();
            oldX = x; oldY = y;

            float forward = Mathf.Abs(leftStick.y) < .17f ? 0f : leftStick.y;
            float yaw = Mathf.Abs(leftStick.x) < .17f ? 0f : leftStick.x;
            bool deadman = (xrConnected && Button(left, CommonUsages.gripButton)) || (!xrConnected && Input.GetKey(KeyCode.LeftShift));
            if (!liveRequested)
            {
                transform.Rotate(Vector3.up, yaw * rotateDegreesPerSecond * Time.deltaTime);
                float climb = xrConnected ? (Mathf.Abs(rightStick.y) > .19f ? rightStick.y : 0f)
                    : ((Input.GetKey(KeyCode.Space) || Input.GetKey(KeyCode.Q) ? 1f : 0f)
                     - (Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl) ? 1f : 0f));
                Vector3 fwd = Vector3.ProjectOnPlane(viewCamera.transform.forward, Vector3.up).normalized;
                Vector3 motion = fwd * (forward * simSpeed) + Vector3.up * (climb * verticalSpeed);
                cc.Move(motion * Time.deltaTime);
                // Simulated flight is confined to the virtual exhibition scene.
                if (transform.position.y > 25f)
                {
                    Vector3 p = transform.position; p.y = 25f; transform.position = p;
                }
                if (xrConnected && Mathf.Abs(rightStick.x) > .24f)
                {
                    magnification = Mathf.Clamp(magnification + rightStick.x * 1.75f * Time.deltaTime, 1.3f, 6f);
                    zoomVisible = true;
                }
            }
            else
            {
                // Existing server and physical bridge independently reject unarmed commands.
                api.SendLiveInput(forward, yaw, deadman);
            }

            bool trigger = (xrConnected && Button(right, CommonUsages.triggerButton)) || (!xrConnected && Input.GetKey(KeyCode.E));
            bool click = !xrConnected && Input.GetMouseButtonDown(0);
            if ((trigger && !oldTrigger) || click) SelectVisibleObject(click);
            oldTrigger = trigger;

            bool inspect = (xrConnected && Button(right, CommonUsages.gripButton)) || (!xrConnected && Input.GetKey(KeyCode.I));
            if (inspect && !oldInspect && Time.time > lastInspectAt + .35f) RecordObservation();
            oldInspect = inspect;

            bool capture = (xrConnected && Button(right, CommonUsages.primaryButton)) || (!xrConnected && Input.GetKey(KeyCode.C));
            if (capture && !oldA) Capture();
            oldA = capture;

            bool zoomToggle = (xrConnected && Button(right, CommonUsages.secondaryButton)) || (!xrConnected && Input.GetKey(KeyCode.Z));
            if (zoomToggle && !oldB) { zoomVisible = !zoomVisible; if (zoomVisible) feedback = "Magnified inspection viewer — simulated camera"; }
            oldB = zoomToggle;

            if (!xrConnected && Input.GetKeyDown(KeyCode.R))
            { viewCamera.fieldOfView = desktopDefaultFov; magnification = 2f; zoomVisible = false; }
            if (!xrConnected && Input.GetKeyDown(KeyCode.Tab)) { detailsVisible = !detailsVisible; }
            if (!xrConnected && Input.GetKeyDown(KeyCode.F) && !liveRequested) FocusSelected();

            UpdateHover();
            UpdateHud();
        }

        private bool TryRay(bool mouseClick, out RaycastHit best)
        {
            Ray ray = mouseClick ? viewCamera.ScreenPointToRay(Input.mousePosition)
                                 : new Ray(viewCamera.transform.position, viewCamera.transform.forward);
            int count = Physics.RaycastNonAlloc(ray, rayHits, targetRange, ~0, QueryTriggerInteraction.Collide);
            best = new RaycastHit();
            float dist = float.PositiveInfinity;
            bool found = false;
            for (int i = 0; i < count; i++)
            {
                Collider collider = rayHits[i].collider;
                if (collider == null || collider.transform.IsChildOf(transform)) continue;
                // Ignore selection box renderers and invisible utility triggers.
                if (rayHits[i].distance < dist)
                { dist = rayHits[i].distance; best = rayHits[i]; found = true; }
            }
            return found;
        }

        private void UpdateHover()
        {
            if (TryRay(false, out RaycastHit hit))
            {
                InspectTarget target = hit.collider.GetComponentInParent<InspectTarget>();
                hoverName = target != null ? target.assetId : hit.collider.gameObject.name;
            }
            else hoverName = "No object in view — move closer or turn";
        }

        private void SelectVisibleObject(bool mouseClick)
        {
            if (liveRequested) { feedback = "Selection only in simulation mode"; return; }
            if (!TryRay(mouseClick, out RaycastHit hit)) { feedback = "No selectable object along pointer"; return; }
            InspectTarget target = hit.collider.GetComponentInParent<InspectTarget>();
            GameObject obj = target != null ? target.gameObject : hit.collider.gameObject;
            if (obj == selectedObject) { detailsVisible = !detailsVisible; return; }
            selectedObject = obj;
            selectedTarget = target;
            selectedRenderer = target != null ? target.GetComponentInChildren<Renderer>() : obj.GetComponent<Renderer>();
            detailsVisible = true;
            ShowOutline();
            feedback = "Selected " + DisplayName() + " — press I / right grip to log observation";
        }

        private string DisplayName()
        {
            if (selectedObject == null) return "None";
            if (selectedTarget == null) return selectedObject.name;
            if (selectedTarget.assetId.StartsWith("SCENE-"))
                return selectedObject.name + "  /  " + selectedTarget.assetId;
            return selectedTarget.assetId;
        }

        private static string ScenarioId()
        {
            string name = SceneManager.GetActiveScene().name;
            if (name.StartsWith("CivilDefence", StringComparison.Ordinal)) return "civil_defense";
            if (name.StartsWith("Police", StringComparison.Ordinal)) return "police";
            return "adnoc";
        }

        private static string StableAssetId(Transform t)
        {
            string path = "";
            for (Transform p = t; p != null; p = p.parent)
                path = p.name + ":" + p.GetSiblingIndex() + "/" + path;
            unchecked
            {
                uint hash = 2166136261;
                foreach (char ch in path) { hash ^= ch; hash *= 16777619; }
                return "SCENE-" + hash.ToString("X8");
            }
        }

        private InspectTarget EnsureSelectedTarget()
        {
            if (selectedObject == null) return null;
            if (selectedTarget != null) return selectedTarget;
            var target = selectedObject.GetComponent<InspectTarget>();
            if (target == null) target = selectedObject.AddComponent<InspectTarget>();
            target.assetId = StableAssetId(selectedObject.transform);
            target.scenarioId = ScenarioId();
            target.findingTitle = "Operator observation: " + selectedObject.name;
            if (target.findingTitle.Length > 155) target.findingTitle = target.findingTitle.Substring(0, 155);
            target.severity = "info";
            target.description = "Synthetic 3D scene asset selected for visual review. This is a manually logged training observation, not an AI-detected fault or a physical sensor measurement.";
            selectedTarget = target;
            return target;
        }

        private void RecordObservation()
        {
            if (liveRequested) { feedback = "Simulation-only inspection logging"; return; }
            InspectTarget item = EnsureSelectedTarget();
            if (item == null) { feedback = "Select an object first: click or press E / trigger"; return; }
            lastInspectAt = Time.time;
            feedback = "Submitting simulated observation: " + item.assetId;
            api.CreateFinding(item, ok =>
            {
                feedback = api.Status;
                if (ok && item != null) item.SetInspected();
            });
        }

        private void Capture()
        {
            if (liveRequested) { feedback = "Real robot camera capture not integrated"; return; }
            feedback = "Uploading screenshot of virtual Unity scene...";
            api.UploadSimulationScreenshot(ok => feedback = api.Status);
        }

        private void FocusSelected()
        {
            if (selectedRenderer == null) { feedback = "Select an object first"; return; }
            Bounds b = selectedRenderer.bounds;
            if (b.size.magnitude > 45f) { feedback = "Large environment selected — use movement keys instead"; return; }
            Vector3 forward = Vector3.ProjectOnPlane(viewCamera.transform.forward, Vector3.up).normalized;
            if (forward.sqrMagnitude < .05f) forward = transform.forward;
            float distance = Mathf.Clamp(b.extents.magnitude * 2.1f, 2.5f, 8f);
            Vector3 newCamera = b.center - forward * distance + Vector3.up * Mathf.Max(.4f, b.extents.y * .35f);
            Vector3 rootNew = newCamera - (viewCamera.transform.position - transform.position);
            rootNew.y = Mathf.Clamp(rootNew.y, 0f, 25f);
            cc.enabled = false; transform.position = rootNew; cc.enabled = true;
            feedback = "Focused on " + DisplayName() + " (virtual camera only)";
        }

        private void ToggleMode()
        {
            if (!api.Config.allowLiveRequestButton)
            { feedback = "LIVE REQUEST DISABLED. Simulation only."; return; }
            liveRequested = !liveRequested;
            api.RequestStop();
            feedback = liveRequested ? "LIVE INPUT REQUEST — requires independent hardware authorization"
                                    : "SIMULATION ACTIVE — robot commands stopped";
        }

        private void CycleScenario()
        {
            api.RequestStop();
            int current = SceneManager.GetActiveScene().buildIndex;
            if (current < 0) current = 0;
            SceneManager.LoadScene((current + 1) % 3);
        }

        private void MakeHud()
        {
            var exhibition = gameObject.GetComponent<TatweerXRShowcaseOverlay>();
            if (exhibition == null) exhibition = gameObject.AddComponent<TatweerXRShowcaseOverlay>();
            exhibition.mission = this;
            // Small VR-only status below eye line. The larger desktop HUD is screen-space,
            // so it never floats over tank/valve geometry in the simulated world.
            vrCompactStatus = MakePanel("Quest compact inspection status",new Vector3(0f,-.50f,1.85f),new Vector2(840,105),.00086f);
            statusText = MakeText(vrCompactStatus,"Quest compact status",23,TextAnchor.MiddleCenter);
            vrCompactStatus.SetActive(false);
        }

        private GameObject MakePanel(string name, Vector3 localPos, Vector2 pixels, float scale)
        {
            var go = new GameObject(name,typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler));
            go.transform.SetParent(viewCamera.transform,false);
            go.transform.localPosition = localPos; go.transform.localRotation = Quaternion.identity;
            go.transform.localScale = Vector3.one * scale;
            Canvas canvas = go.GetComponent<Canvas>(); canvas.renderMode = RenderMode.WorldSpace;
            RectTransform rect = go.GetComponent<RectTransform>(); rect.sizeDelta = pixels;
            var bg = new GameObject("Panel backdrop",typeof(RectTransform),typeof(Image));
            bg.transform.SetParent(go.transform,false);
            bg.GetComponent<Image>().color = new Color(.014f,.051f,.083f,.85f);
            var bgRect = bg.GetComponent<RectTransform>();
            bgRect.anchorMin = Vector2.zero; bgRect.anchorMax = Vector2.one;
            bgRect.offsetMin = Vector2.zero; bgRect.offsetMax = Vector2.zero;
            return go;
        }

        private Text MakeText(GameObject panel,string name,int size,TextAnchor alignment)
        {
            var go = new GameObject(name,typeof(RectTransform),typeof(Text));
            go.transform.SetParent(panel.transform,false);
            Text text = go.GetComponent<Text>();
            text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            text.color = new Color(.89f,.96f,1f); text.fontSize = size;
            text.alignment = alignment; text.horizontalOverflow = HorizontalWrapMode.Wrap;
            text.verticalOverflow = VerticalWrapMode.Truncate;
            RectTransform rect = go.GetComponent<RectTransform>();
            rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one;
            rect.offsetMin = new Vector2(22,12); rect.offsetMax = new Vector2(-22,-12);
            return text;
        }

        private void MakeZoomViewer()
        {
            var cameraGo = new GameObject("Magnified Virtual Inspection Camera",typeof(Camera));
            zoomCamera = cameraGo.GetComponent<Camera>();
            zoomCamera.enabled = false;
            // StereoTargetEyeMask not used by URP/Quest zoom camera.
            zoomCamera.clearFlags = CameraClearFlags.Skybox;
            zoomCamera.nearClipPlane = .06f;
            zoomCamera.farClipPlane = 160f;
            zoomCamera.cullingMask = ~(1 << 5); // Don't render the world-space UI panel inside itself.
            zoomTexture = new RenderTexture(640,360,16,RenderTextureFormat.ARGB32);
            zoomTexture.name = "TatweerXR Zoomed Inspection";
            zoomTexture.Create();
            zoomCamera.targetTexture = zoomTexture;
            zoomPanel = MakePanel("Magnified viewer 2D (comfort view)",new Vector3(0f,-.08f,1.95f),new Vector2(760,460),.00112f);
            var raw = new GameObject("Magnified 3D scene image",typeof(RectTransform),typeof(RawImage));
            raw.transform.SetParent(zoomPanel.transform,false);
            zoomImage = raw.GetComponent<RawImage>(); zoomImage.texture = zoomTexture;
            zoomImage.color = Color.white;
            RectTransform rect = raw.GetComponent<RectTransform>();
            rect.anchorMin=Vector2.zero; rect.anchorMax=Vector2.one;
            rect.offsetMin = new Vector2(12,12); rect.offsetMax = new Vector2(-12,-12);
            SetLayer(zoomPanel.transform,5);
            zoomPanel.SetActive(false);
        }

        private static void SetLayer(Transform root,int layer)
        {
            root.gameObject.layer=layer;
            foreach(Transform child in root) SetLayer(child,layer);
        }

        private void LateUpdate()
        {
            if (zoomCamera == null || viewCamera == null) return;
            if (zoomPanel != null) zoomPanel.SetActive(zoomVisible && !liveRequested);
            zoomCamera.enabled = zoomVisible && !liveRequested;
            if (zoomCamera.enabled)
            {
                zoomCamera.transform.SetPositionAndRotation(viewCamera.transform.position,viewCamera.transform.rotation);
                zoomCamera.fieldOfView = Mathf.Clamp(desktopDefaultFov / magnification,12f,65f);
            }
        }

        private void UpdateHud()
        {
            if (vrCompactStatus != null) vrCompactStatus.SetActive(xrConnected && !liveRequested);
            if (statusText != null)
                statusText.text = "TATWEER XR  •  SIMULATION ONLY  •  " +
                    (selectedObject != null ? ("ASSET: " + DisplayName()) : "TRIGGER: SELECT   /   GRIP: REPORT");
        }

        private void ShowOutline()
        {
            if (outline != null) Destroy(outline);
            if (selectedRenderer == null) return;
            Bounds b=selectedRenderer.bounds;
            if (b.size.magnitude > 90f) return; // Ground / building superstructure.
            if (outlineMaterial == null)
            {
                Shader s=Shader.Find("Sprites/Default");
                if (s==null) s=Shader.Find("Universal Render Pipeline/Unlit");
                if (s==null) return;
                outlineMaterial=new Material(s);
                outlineMaterial.color=new Color(.06f,.96f,.78f,.96f);
            }
            outline = new GameObject("Tatweer selection bounding box (visual only)");
            Vector3 c=b.center,e=b.extents+Vector3.one*.035f;
            Vector3[] pts=new Vector3[8];
            for(int i=0;i<8;i++) pts[i]=c+new Vector3((i&1)==0?-e.x:e.x,(i&2)==0?-e.y:e.y,(i&4)==0?-e.z:e.z);
            int[,] edges={ {0,1},{2,3},{4,5},{6,7},{0,2},{1,3},{4,6},{5,7},{0,4},{1,5},{2,6},{3,7} };
            for(int i=0;i<12;i++)
            {
                var go=new GameObject("Selection line " + i);
                go.transform.SetParent(outline.transform,true);
                var line=go.AddComponent<LineRenderer>();
                line.useWorldSpace=true;line.positionCount=2;
                line.startWidth=.026f;line.endWidth=.026f;
                line.sharedMaterial=outlineMaterial;
                line.shadowCastingMode=ShadowCastingMode.Off;
                line.receiveShadows=false;
                line.SetPosition(0,pts[edges[i,0]]);line.SetPosition(1,pts[edges[i,1]]);
            }
        }

        private void OnApplicationPause(bool paused)
        { if(paused && api!=null) api.RequestStop(); }

        private void OnDestroy()
        {
            if(outline!=null)Destroy(outline);
            if(outlineMaterial!=null)Destroy(outlineMaterial);
            if(zoomCamera!=null) { zoomCamera.targetTexture=null;Destroy(zoomCamera.gameObject); }
            if(zoomTexture!=null) { zoomTexture.Release();Destroy(zoomTexture); }
            // Robot bridge watchdog remains the primary safety stop when a scene unloads.
        }
    }
}
