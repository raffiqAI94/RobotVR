using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace TatweerXR.LiveOps
{
    // Sensor head of the simulated robot. Four views leave the robot in every video frame, packed into one atlas:
    //   pano     surround view from fixed cameras, resampled to an equirectangular picture (never pans): three cameras for
    //            the front view (−110…+110°), four or five for the full circle (−180…+180°) in the same tile
    //   ptz      the pan-tilt-zoom inspection camera
    //   thermal  the ptz picture through the thermal pipeline
    //   uav      the overwatch camera
    // Cameras are rendered by hand each frame so the same code path works with and without a window.
    public sealed class RobotCameras : MonoBehaviour
    {
        public const int HeatLayer = 31;
        // Coverage of the surround view, nose-relative degrees.
        public const float FrontLeft = -110, FrontRight = 110, ElTop = 40, ElBottom = -50;
        const int MaxPano = 5, FrontCameras = 3;
        const float PanoPitch = -(ElTop + ElBottom) * .5f;             // cameras look 5° down: the middle of the range
        const float SeamBlend = .6f;                                   // degrees either side of a seam
        public bool Full { get; private set; }                         // the surround covers the full circle
        public int FullCameras = 4;                                    // cameras for the full circle: 4 (90° apart) or 5 (72°)
        public float AzLeft => Full ? -180f : FrontLeft;
        public float AzRight => Full ? 180f : FrontRight;
        int PanoCount => Full ? FullCameras : FrontCameras;
        float PanoStep => Full ? 360f / FullCameras : (FrontRight - FrontLeft) / FrontCameras;   // 73.33° for the front view
        float PanoFirst => Full ? 0f : FrontLeft + PanoStep * .5f;                             // yaw of the first camera
        // Lens of a surround camera: wide enough for the widest corner of its sector plus the seam blend.
        // The front view and the five-camera circle use the original lens (sectors of 73.3° and 72°).
        float PanoTanH => Full && FullCameras == 4 ? 1.07f : .89f;
        float PanoVerticalFov => Full && FullCameras == 4 ? 112f : 105f;

        public Transform PanPivot { get; private set; }
        public Transform TiltPivot { get; private set; }
        public Camera Ptz => ptz;
        public Vector3 EyeLocal { get; private set; }                  // surround-view eye in the robot body frame
        public Vector3 EyePosition => robot.TransformPoint(EyeLocal);
        public int Width { get; private set; }
        public int Height { get; private set; }
        public int FrameBytes => Width * Height * 3 / 2;
        public RectInt PanoTile { get; private set; }                  // pixels from the top-left of the frame
        public RectInt PtzTile { get; private set; }
        public RectInt ThermalTile { get; private set; }
        public RectInt UavTile { get; private set; }
        public Texture Preview => atlas;
        public float Pan, Tilt, Fov = 50;
        public Vector3 UavFocus;
        public bool AlertBeacon;
        public bool FirstRowIsBottom = true;   // how the graphics API hands back a read-back buffer
        public float PanoDetail = .8f;         // pano camera resolution relative to the tile's own pixel density
        // VR focus (the "vr" stream preset): three cameras at the surround eye render a sharp window around where the operator
        // in the headset looks, resampled into its own equirectangular tile at about the headset's own pixel density. Its
        // centre moves every frame and travels with the frame (see Capture), so the headset puts each frame's window
        // exactly where it belongs; the small surround tile fills everything outside it.
        public bool FocusOn { get; private set; }
        // 160° across: wider than the headset's own view (about 105°), so ordinary head movement never reaches its edge and the
        // window only moves when the operator really turns (gateway: 25° across, 10° up or down). A window as narrow as the view
        // had to follow every head movement, and the sweeping sharp/soft boundary made the whole picture look as if it shook.
        public const float FocusSpanAz = 160f, FocusSpanEl = 64f, FocusElLimit = 14f;
        public float FocusAz, FocusEl = -5f;              // wanted centre of the window, nose-relative degrees (set every frame)
        public float FrameFocusAz { get; private set; }   // the centre the current frame was rendered with
        public float FrameFocusEl { get; private set; }
        public RectInt FocusTile { get; private set; }
        public int PanoSamples = 2, TileSamples = 4;
        public bool HalfRateTiles = true;      // thermal and overwatch tiles refresh on alternate frames
        // The grade applied to every camera's picture (see SiteLook), and the ptz camera's bloom.
        public float Exposure = 1f, Contrast = 1f, Saturation = 1f, Bloom, BloomThreshold = 1.05f, Filmic = .3f, Lift = .012f;
        public Color Balance = Color.white;
        // The ptz camera meters its own picture like a real inspection camera, so a subject in shade is still exposed
        // for. The surround cameras never do: their pictures must match each other.
        public float AutoExposure = 1.9f;      // most the ptz exposure may be raised (1 switches metering off)
        public float MeterTarget = .43f;       // wanted mean of the middle of the ptz picture, 0..1 as displayed
        public float PtzGain { get; private set; } = 1f;
        // Called before each camera renders so the site's look can set what is per camera in the pipeline
        // (screen-space occlusion, shadow reach): 0 surround, 1 ptz, 2 overwatch, -1 when the frame is done.
        public System.Action<int> Prepare;

        Camera ptz, heat, uav;
        readonly Camera[] pano = new Camera[MaxPano];
        readonly RenderTexture[] panoRaw = new RenderTexture[MaxPano], panoPlain = new RenderTexture[MaxPano];
        readonly Camera[] focus = new Camera[3];
        readonly RenderTexture[] focusRaw = new RenderTexture[3], focusPlain = new RenderTexture[3];
        float FocusOffset(int k) => -FocusSpanAz * .5f + FocusSpanAz / focus.Length * (k + .5f);   // camera yaw from the window centre
        int panoWidth;   // frame width the surround cameras were sized for
        RenderTexture ptzRaw, ptzPlain, thermalPlain, thermalFeed, heatMap, uavRaw, uavPlain, atlas, nv12, meter;
        float metered = -1;
        bool metering;
        readonly RenderTexture[] haloChain = new RenderTexture[4];
        int savedMsaa = -1;
        Material thermal, beaconMaterial, atlasMaterial, nv12Material, grade;
        RenderTextureFormat hdr = RenderTextureFormat.ARGBHalf;
        Texture2D ramp;
        readonly List<Transform> heatBlobs = new List<Transform>();
        Transform robot, eye;
        Vector3 uavPosition;
        bool uavPlaced;
        int inFlight, frame;
        float uavOrbit;

        public void Build(Transform robotRoot, Camera template, Vector3 bodySize)
        {
            robot = robotRoot; templateCamera = template;
            float bodyTop = bodySize.y;
            float top = Mathf.Clamp(bodyTop + .28f, 1.0f, 1.65f);
            float forward = bodySize.z * .2f;   // the rover's sensor tower stands a fifth of its length ahead of centre

            var dark = LiveOpsFx.Solid(new Color(.09f, .10f, .12f));
            var shell = LiveOpsFx.Solid(new Color(.86f, .88f, .90f));
            var lens = LiveOpsFx.Solid(new Color(.02f, .03f, .05f), new Color(.0f, .12f, .2f));
            beaconMaterial = LiveOpsFx.Solid(new Color(.9f, .55f, .1f), new Color(1.6f, .8f, .1f));

            Part(PrimitiveType.Cylinder, robot, new Vector3(0, (bodyTop + top) * .5f - .03f, forward), new Vector3(.07f, (top - bodyTop) * .5f, .07f), dark);
            Part(PrimitiveType.Cylinder, robot, new Vector3(0, top + .11f, forward - .13f), new Vector3(.018f, .11f, .018f), dark);
            Part(PrimitiveType.Sphere, robot, new Vector3(0, top + .24f, forward - .13f), Vector3.one * .075f, beaconMaterial);

            PanPivot = new GameObject("Sensor head pan").transform;
            PanPivot.SetParent(robot, false); PanPivot.localPosition = new Vector3(0, top, forward);
            Part(PrimitiveType.Cylinder, PanPivot, Vector3.zero, new Vector3(.13f, .025f, .13f), dark);
            TiltPivot = new GameObject("Sensor head tilt").transform;
            TiltPivot.SetParent(PanPivot, false); TiltPivot.localPosition = new Vector3(0, .1f, 0);
            Part(PrimitiveType.Cube, TiltPivot, Vector3.zero, new Vector3(.27f, .13f, .17f), shell);
            Part(PrimitiveType.Cube, TiltPivot, new Vector3(0, 0, .082f), new Vector3(.23f, .09f, .012f), dark);
            for (int side = -1; side <= 1; side += 2)
            {
                var glass = Part(PrimitiveType.Cylinder, TiltPivot, new Vector3(side * .07f, 0, .088f), new Vector3(.05f, .006f, .05f), lens);
                glass.localRotation = Quaternion.Euler(90, 0, 0);
            }

            ptz = MakeCamera("PTZ camera", TiltPivot, new Vector3(0, 0, .125f), template, true);
            heat = MakeCamera("Thermal channel", TiltPivot, new Vector3(0, 0, .125f), template, false);
            heat.clearFlags = CameraClearFlags.SolidColor; heat.backgroundColor = Color.black; heat.cullingMask = 1 << HeatLayer;
            uav = MakeCamera("Overwatch UAV camera", null, Vector3.zero, template, true);
            uav.fieldOfView = 55;

            // The surround-view head stands on a short stalk above the ptz housing, clear of it. On the longer rovers the
            // nose shows at the bottom edge of the picture, like a bonnet. It is fixed to the body: it never pans.
            EyeLocal = new Vector3(0, top + .44f, forward);
            Part(PrimitiveType.Cylinder, robot, new Vector3(0, top + .31f, forward - .06f), new Vector3(.014f, .13f, .014f), dark);
            Part(PrimitiveType.Sphere, robot, EyeLocal, Vector3.one * .07f, dark);
            eye = new GameObject("Surround view head").transform;
            eye.SetParent(robot, false); eye.localPosition = EyeLocal;
            for (int i = 0; i < MaxPano; i++)
                pano[i] = MakeCamera("Surround camera " + (i + 1), eye, Vector3.zero, template, true);
            for (int i = 0; i < focus.Length; i++)
                focus[i] = MakeCamera("Focus camera " + (i + 1), eye, Vector3.zero, template, true);

            thermal = new Material(LiveOpsFx.Shader("Thermal")) { hideFlags = HideFlags.HideAndDontSave };
            ramp = BuildRamp();
            thermal.SetTexture("_Ramp", ramp);
            atlasMaterial = new Material(LiveOpsFx.Shader("Atlas")) { hideFlags = HideFlags.HideAndDontSave };
            grade = new Material(LiveOpsFx.Shader("Grade")) { hideFlags = HideFlags.HideAndDontSave };
            // Cameras render linear light into a compact floating-point target; the grade turns it into the picture.
            if (SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.RGB111110Float)) hdr = RenderTextureFormat.RGB111110Float;
            nv12Material = new Material(LiveOpsFx.Shader("Nv12")) { hideFlags = HideFlags.HideAndDontSave };
        }

        Quaternion PanoRotation(int index) => Quaternion.Euler(PanoPitch, PanoYaw(index), 0);
        float PanoYaw(int index) => Mathf.DeltaAngle(0, PanoFirst + index * PanoStep);

        static Transform Part(PrimitiveType type, Transform parent, Vector3 position, Vector3 scale, Material material)
        {
            var part = GameObject.CreatePrimitive(type);
            var collider = part.GetComponent<Collider>();
            if (collider) { collider.enabled = false; Destroy(collider); }
            part.name = "Sensor mast " + type;
            part.transform.SetParent(parent, false);
            part.transform.localPosition = position; part.transform.localScale = scale;
            var renderer = part.GetComponent<Renderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            return part.transform;
        }

        static Camera MakeCamera(string name, Transform parent, Vector3 position, Camera template, bool quality)
        {
            var holder = new GameObject(name);
            if (parent) holder.transform.SetParent(parent, false);
            holder.transform.localPosition = position;
            var camera = holder.AddComponent<Camera>();
            if (template) camera.CopyFrom(template);
            holder.transform.localPosition = position; holder.transform.localRotation = Quaternion.identity;
            camera.enabled = false; camera.allowMSAA = quality; camera.allowHDR = true;
            camera.nearClipPlane = .09f; camera.farClipPlane = Mathf.Max(camera.farClipPlane, 900f);
            camera.cullingMask &= ~(1 << HeatLayer);
            camera.rect = new Rect(0, 0, 1, 1); camera.targetTexture = null;
            var data = camera.GetUniversalAdditionalCameraData();
            // The v8 scenes are authored without post-processing. Edges are smoothed with MSAA on the render targets.
            data.renderPostProcessing = false;
            data.renderShadows = quality;
            data.antialiasing = AntialiasingMode.None;
            return camera;
        }

        static Texture2D BuildRamp()
        {
            // Ironbow-style palette: cold blue-black through magenta and orange to white-hot.
            var stops = new[] {
                new Color(.00f,.00f,.03f), new Color(.10f,.00f,.32f), new Color(.42f,.00f,.52f), new Color(.75f,.10f,.38f),
                new Color(.95f,.36f,.08f), new Color(1.0f,.68f,.05f), new Color(1.0f,.93f,.45f), new Color(1.0f,1.0f,1.0f) };
            var texture = new Texture2D(256, 1, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.HideAndDontSave };
            for (int i = 0; i < 256; i++)
            {
                float f = i / 255f * (stops.Length - 1);
                int a = Mathf.Min((int)f, stops.Length - 2);
                texture.SetPixel(i, 0, Color.Lerp(stops[a], stops[a + 1], f - a));
            }
            texture.Apply(false, true);
            return texture;
        }

        public Transform AddHeat(Vector3 position, float radius, float intensity, Transform parent = null)
        {
            var blob = GameObject.CreatePrimitive(PrimitiveType.Quad);
            var collider = blob.GetComponent<Collider>();
            if (collider) { collider.enabled = false; Destroy(collider); }
            blob.name = "Thermal signature"; blob.layer = HeatLayer;
            if (parent) blob.transform.SetParent(parent, true);
            blob.transform.position = position; blob.transform.localScale = Vector3.one * radius * 2;
            var material = new Material(LiveOpsFx.Shader("Heat")) { hideFlags = HideFlags.HideAndDontSave };
            material.SetFloat("_Intensity", intensity);
            var renderer = blob.GetComponent<Renderer>();
            renderer.sharedMaterial = material; renderer.shadowCastingMode = ShadowCastingMode.Off; renderer.receiveShadows = false;
            heatBlobs.Add(blob.transform);
            return blob.transform;
        }

        public static void SetHeat(Transform blob, float intensity)
        {
            if (blob) blob.GetComponent<Renderer>().sharedMaterial.SetFloat("_Intensity", intensity);
        }

        // Front view or full circle. Only the surround cameras change: the frame, its layout in pixels and the encoder stay.
        public void SetPano(bool full)
        {
            if (full == Full) return;
            Full = full;
            if (atlas) RigPano();
        }

        // Points and sizes the surround cameras for the current coverage: sized so the middle of each picture has PanoDetail
        // times the pixel density of the tile (in whichever direction the tile is denser).
        int RigPano()
        {
            ReleasePano();
            float tanV = Mathf.Tan(PanoVerticalFov * .5f * Mathf.Deg2Rad);
            float density = Mathf.Max(panoWidth / (AzRight - AzLeft), PanoTile.height / (ElTop - ElBottom));
            float focal = density * Mathf.Rad2Deg * PanoDetail;
            int camH = Mathf.Clamp(Mathf.RoundToInt(focal * tanV) * 2, 512, 2800);
            int camW = Mathf.Max(256, Mathf.RoundToInt(camH * PanoTanH / tanV * .5f) * 2);
            float tanH = tanV * camW / camH;
            var yaw = new float[MaxPano];
            for (int i = 0; i < MaxPano; i++)
            {
                yaw[i] = PanoYaw(i);
                if (i < PanoCount)
                {
                    panoRaw[i] = Scene(camW, camH, PanoSamples);
                    panoPlain[i] = Target(camW, camH, 0, 1, true);
                    pano[i].transform.localRotation = PanoRotation(i);
                    pano[i].targetTexture = panoRaw[i]; pano[i].ResetAspect(); pano[i].fieldOfView = PanoVerticalFov;
                    // With a focus window the surround only fills the periphery at low density: no shadow pass for it.
                    pano[i].GetUniversalAdditionalCameraData().renderShadows = !FocusOn;
                }
                atlasMaterial.SetTexture("_Cam" + i, i < PanoCount ? (Texture)panoPlain[i] : Texture2D.blackTexture);
                atlasMaterial.SetMatrix("_Rot" + i, Matrix4x4.Rotate(Quaternion.Inverse(PanoRotation(i))));
            }
            atlasMaterial.SetVector("_Yaw", new Vector4(yaw[0], yaw[1], yaw[2], yaw[3]));
            atlasMaterial.SetVector("_Rig", new Vector4(yaw[4], PanoCount, Full ? 1 : 0, 0));
            atlasMaterial.SetVector("_Range", new Vector4(AzLeft, AzRight, ElTop, ElBottom));
            atlasMaterial.SetVector("_Lens", new Vector4(tanH, tanV, PanoStep, SeamBlend));
            Debug.Log("Live Ops surround: " + (Full ? "full circle" : "front view") + " · " + PanoCount + " cameras " + camW + "x" + camH + " · " + PanoStep.ToString("0.#") + "° apart");
            return camW;
        }

        void ReleasePano()
        {
            for (int i = 0; i < MaxPano; i++)
            {
                if (pano[i]) pano[i].targetTexture = null;
                Free(ref panoRaw[i]); Free(ref panoPlain[i]);
            }
        }

        // Frame layout: the surround view over the full width on top; below it the ptz picture, the largest tile because
        // it is the main picture on the wall display, with the thermal and overwatch tiles beside it. All tiles are 16:9
        // and all edges fall on even pixels. Whatever no tile covers stays black.
        public void Configure(int width, int height, int panoHeight, int ptzWidth, int sideWidth)
        {
            Release();
            Width = width; Height = height; FocusOn = false; FocusTile = new RectInt(0, 0, 0, 0);
            int ptzH = ptzWidth * 9 / 16, sideH = sideWidth * 9 / 16;
            PanoTile = new RectInt(0, 0, width, panoHeight);
            PtzTile = new RectInt(0, panoHeight, ptzWidth, ptzH);
            ThermalTile = new RectInt(ptzWidth, panoHeight, sideWidth, sideH);
            UavTile = new RectInt(ptzWidth + sideWidth, panoHeight, sideWidth, sideH);
            Allocate(ptzWidth, ptzH, sideWidth, sideH);
        }

        // The "vr" layout: the focus window across the top; below it the ptz picture, thermal over overwatch, and the surround
        // view, small: it only fills what lies outside the focus window.
        public void ConfigureFocus(int width, int height, int focusWidth, int focusHeight, int ptzWidth, int sideWidth, int panoWidth)
        {
            Release();
            Width = width; Height = height; FocusOn = true;
            int ptzH = ptzWidth * 9 / 16, sideH = sideWidth * 9 / 16;
            int panoHeight = Mathf.RoundToInt(panoWidth * (ElTop - ElBottom) / (FrontRight - FrontLeft) * .5f) * 2;
            FocusTile = new RectInt(0, 0, focusWidth, focusHeight);
            PtzTile = new RectInt(0, focusHeight, ptzWidth, ptzH);
            ThermalTile = new RectInt(ptzWidth, focusHeight, sideWidth, sideH);
            UavTile = new RectInt(ptzWidth, focusHeight + sideH, sideWidth, sideH);
            PanoTile = new RectInt(ptzWidth + sideWidth, focusHeight, panoWidth, Mathf.Min(panoHeight, height - focusHeight));
            Allocate(ptzWidth, ptzH, sideWidth, sideH);
        }

        void Allocate(int ptzWidth, int ptzH, int sideWidth, int sideH)
        {
            var pipeline = UniversalRenderPipeline.asset;
            if (pipeline && savedMsaa < 0) { savedMsaa = pipeline.msaaSampleCount; pipeline.msaaSampleCount = 4; }

            panoWidth = PanoTile.width;
            int camW = RigPano();
            string focusNote = FocusOn ? RigFocus() : "";

            ptzRaw = Scene(ptzWidth, ptzH, TileSamples);
            for (int i = 0; i < haloChain.Length; i++) haloChain[i] = Glow(ptzWidth >> (i + 1), ptzH >> (i + 1));
            ptzPlain = Target(ptzWidth, ptzH, 0);
            thermalPlain = Target(sideWidth, sideH, 0);
            thermalFeed = Target(sideWidth, sideH, 0);
            meter = Target(64, 36, 0);
            // URP needs a depth buffer on a camera's output target (without one it warns on every render).
            heatMap = new RenderTexture(sideWidth / 2, sideH / 2, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear) { name = "LiveOps heat" };
            heatMap.Create();
            uavRaw = Scene(sideWidth, sideH, Mathf.Min(2, TileSamples));
            uavPlain = Target(sideWidth, sideH, 0);
            ptz.targetTexture = ptzRaw; ptz.ResetAspect();
            heat.targetTexture = heatMap; heat.ResetAspect();
            uav.targetTexture = uavRaw; uav.ResetAspect();
            atlasMaterial.SetTexture("_Ptz", ptzPlain);
            atlasMaterial.SetTexture("_Thermal", thermalPlain);
            atlasMaterial.SetTexture("_Uav", uavPlain);
            atlasMaterial.SetVector("_PanoRect", FrameRect(PanoTile));
            atlasMaterial.SetVector("_PtzRect", FrameRect(PtzTile));
            atlasMaterial.SetVector("_ThermalRect", FrameRect(ThermalTile));
            atlasMaterial.SetVector("_UavRect", FrameRect(UavTile));
            atlasMaterial.SetVector("_FocusRect", FocusOn ? FrameRect(FocusTile) : new Vector4(2, 2, 2, 2));

            atlas = Target(Width, Height, 0);
            nv12 = new RenderTexture(Width, Height * 3 / 2, 0, RenderTextureFormat.R8, RenderTextureReadWrite.Linear)
            { name = "LiveOps NV12", filterMode = FilterMode.Point, useMipMap = false };
            nv12.Create();
            frame = 0;
            Debug.Log("Live Ops cameras: frame " + Width + "x" + Height + " · surround cameras " + PanoCount + " x " + camW + " wide (" + PanoSamples + "x MSAA) · ptz " + ptzWidth + "x" + ptzH + " · thermal and overwatch " + sideWidth + "x" + sideH + focusNote);
        }

        // Sizes the focus cameras: the tile's pixel density at the middle of each picture, and a lens just wide enough
        // for every direction of its half of the window at any centre elevation the node allows (found by sampling).
        string RigFocus()
        {
            float density = FocusTile.width / FocusSpanAz, focal = density * Mathf.Rad2Deg;
            float sector = FocusSpanAz / focus.Length, half = FocusSpanAz * .5f, maxX = 0, maxY = 0;
            for (int k = 0; k < focus.Length; k++)
                foreach (float centre in new[] { -FocusElLimit, 0f, FocusElLimit })
                {
                    var inverse = Quaternion.Inverse(Quaternion.Euler(-centre, FocusOffset(k), 0));
                    float a0 = Mathf.Max(-half, FocusOffset(k) - sector * .5f - SeamBlend * 2), a1 = Mathf.Min(half, FocusOffset(k) + sector * .5f + SeamBlend * 2);
                    for (int i = 0; i <= 24; i++)
                        for (int j = 0; j <= 24; j++)
                        {
                            float a = Mathf.Lerp(a0, a1, i / 24f) * Mathf.Deg2Rad, e = (centre + Mathf.Lerp(-FocusSpanEl * .5f, FocusSpanEl * .5f, j / 24f)) * Mathf.Deg2Rad;
                            Vector3 d = inverse * new Vector3(Mathf.Cos(e) * Mathf.Sin(a), Mathf.Sin(e), Mathf.Cos(e) * Mathf.Cos(a));
                            if (d.z <= .05f) continue;
                            maxX = Mathf.Max(maxX, Mathf.Abs(d.x / d.z)); maxY = Mathf.Max(maxY, Mathf.Abs(d.y / d.z));
                        }
                }
            int camW = Mathf.RoundToInt(focal * maxX * 1.02f) * 2, camH = Mathf.RoundToInt(focal * maxY * 1.02f) * 2;
            float tanH = camW * .5f / focal, tanV = camH * .5f / focal;
            for (int k = 0; k < focus.Length; k++)
            {
                focusRaw[k] = Scene(camW, camH, PanoSamples);
                focusPlain[k] = Target(camW, camH, 0, 1, true);
                focus[k].targetTexture = focusRaw[k]; focus[k].ResetAspect();
                focus[k].fieldOfView = 2f * Mathf.Atan(tanV) * Mathf.Rad2Deg;
            }
            for (int k = 0; k < focus.Length; k++) atlasMaterial.SetTexture("_Foc" + k, focusPlain[k]);
            atlasMaterial.SetVector("_FocLens", new Vector4(tanH, tanV, sector * .5f, SeamBlend));
            return " · focus window " + FocusSpanAz.ToString("0") + "x" + FocusSpanEl.ToString("0") + "° at " + density.ToString("0.0", CultureInfo.InvariantCulture) + " px/° from " + focus.Length + " cameras " + camW + "x" + camH;
        }

        // A tile (pixels from the top-left of the frame) as left, bottom, right, top in the frame's 0..1 coordinates.
        Vector4 FrameRect(RectInt tile) => new Vector4((float)tile.x / Width, 1f - (float)(tile.y + tile.height) / Height, (float)(tile.x + tile.width) / Width, 1f - (float)tile.y / Height);

        // A camera's own target: linear light, floating point, anti-aliased.
        RenderTexture Scene(int width, int height, int samples)
        {
            var texture = new RenderTexture(width, height, 24, hdr, RenderTextureReadWrite.Linear)
            { name = "LiveOps scene " + width + "x" + height, antiAliasing = Mathf.Max(1, samples), useMipMap = false, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            texture.Create();
            return texture;
        }

        RenderTexture Glow(int width, int height)
        {
            var texture = new RenderTexture(Mathf.Max(8, width), Mathf.Max(8, height), 0, hdr, RenderTextureReadWrite.Linear)
            { name = "LiveOps glow", useMipMap = false, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            texture.Create();
            return texture;
        }

        // From a camera's linear picture to the graded one that goes into the frame. Only the ptz camera blooms.
        void Develop(RenderTexture scene, RenderTexture picture, RenderTexture[] halo, float gain = 1f)
        {
            float bloom = halo != null ? Bloom : 0, exposure = Exposure * gain;
            grade.SetVector("_Exposure", new Vector4(Balance.r * exposure, Balance.g * exposure, Balance.b * exposure, 1));
            grade.SetVector("_Look", new Vector4(Contrast, Saturation, bloom, BloomThreshold));
            grade.SetVector("_Curve", new Vector4(Filmic, Lift, 0, 0));
            if (bloom > 0)
            {
                Graphics.Blit(scene, halo[0], grade, 1);
                for (int i = 1; i < halo.Length; i++) Graphics.Blit(halo[i - 1], halo[i], grade, 2);
                grade.SetTexture("_BloomA", halo[1]); grade.SetTexture("_BloomB", halo[2]); grade.SetTexture("_BloomC", halo[3]);
            }
            Graphics.Blit(scene, picture, grade, 0);
        }

        static RenderTexture Target(int width, int height, int depth, int samples = 1, bool mips = false)
        {
            var texture = new RenderTexture(width, height, depth, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
            { name = "LiveOps " + width + "x" + height, antiAliasing = Mathf.Max(1, samples), useMipMap = mips, autoGenerateMips = mips,
              filterMode = mips ? FilterMode.Trilinear : FilterMode.Bilinear, anisoLevel = mips ? 4 : 0, wrapMode = TextureWrapMode.Clamp };
            texture.Create();
            return texture;
        }

        void Release()
        {
            if (ptz) ptz.targetTexture = null;
            if (heat) heat.targetTexture = null;
            if (uav) uav.targetTexture = null;
            ReleasePano();
            for (int k = 0; k < focus.Length; k++) { if (focus[k]) focus[k].targetTexture = null; Free(ref focusRaw[k]); Free(ref focusPlain[k]); }
            Free(ref ptzRaw); Free(ref ptzPlain); Free(ref thermalPlain); Free(ref thermalFeed); Free(ref meter); Free(ref heatMap); Free(ref uavRaw); Free(ref uavPlain); Free(ref atlas); Free(ref nv12);
            for (int i = 0; i < haloChain.Length; i++) Free(ref haloChain[i]);
        }

        static void Free(ref RenderTexture texture)
        {
            if (texture) { texture.Release(); Destroy(texture); }
            texture = null;
        }

        public void RenderFrame(float deltaTime)
        {
            if (!atlas || !robot) return;
            PanPivot.localRotation = Quaternion.Euler(0, Pan, 0);
            TiltPivot.localRotation = Quaternion.Euler(-Tilt, 0, 0);
            ptz.fieldOfView = heat.fieldOfView = Fov;

            bool blink = AlertBeacon ? Mathf.Repeat(Time.unscaledTime * 4f, 1f) < .5f : Mathf.Repeat(Time.unscaledTime * .8f, 1f) < .16f;
            Color glow = AlertBeacon ? new Color(2.4f, .15f, .08f) : new Color(1.8f, .9f, .1f);
            beaconMaterial.SetColor("_Emission", blink ? glow : Color.black);
            beaconMaterial.SetColor("_Color", AlertBeacon ? new Color(.8f, .1f, .08f) : new Color(.9f, .55f, .1f));

            Prepare?.Invoke(0);
            // The surround renders every frame, also around a focus window: refreshed on alternate frames only, it stood
            // still while the robot moved and then jumped two frames' worth, so the edge between it and the focus window
            // shook at 15 Hz whenever the robot drove or turned.
            for (int i = 0; i < PanoCount; i++)
            {
                pano[i].Render();
                Develop(panoRaw[i], panoPlain[i], null);
            }
            if (FocusOn)
            {
                // The window follows the operator's head; this frame's centre goes out with it.
                float c = Mathf.DeltaAngle(0, FocusAz), e = Mathf.Clamp(FocusEl, -FocusElLimit, FocusElLimit);
                FrameFocusAz = c; FrameFocusEl = e;
                for (int k = 0; k < focus.Length; k++)
                {
                    var rotation = Quaternion.Euler(-e, c + FocusOffset(k), 0);
                    focus[k].transform.localRotation = rotation;
                    atlasMaterial.SetMatrix("_FRot" + k, Matrix4x4.Rotate(Quaternion.Inverse(rotation)));
                    focus[k].Render();
                    Develop(focusRaw[k], focusPlain[k], null);
                }
                atlasMaterial.SetVector("_FocRange", new Vector4(c - FocusSpanAz * .5f, c + FocusSpanAz * .5f, e + FocusSpanEl * .5f, e - FocusSpanEl * .5f));
                atlasMaterial.SetVector("_FocYaw", new Vector4(c + FocusOffset(0), c + FocusOffset(1), c + FocusOffset(2), 0));
            }
            Prepare?.Invoke(1);
            ptz.Render();
            Prepare?.Invoke(-1);
            Meter(deltaTime);
            Develop(ptzRaw, ptzPlain, haloChain, PtzGain);

            PlaceUav(deltaTime);
            bool first = frame < 2;
            if (first || !HalfRateTiles || (frame & 1) == 0)
            {
                var facing = ptz.transform.rotation;
                for (int i = heatBlobs.Count - 1; i >= 0; i--)
                {
                    if (!heatBlobs[i]) { heatBlobs.RemoveAt(i); continue; }
                    heatBlobs[i].rotation = facing;
                }
                heat.Render();
                thermal.SetTexture("_HeatTex", heatMap);
                // The thermal channel is built on the ptz picture at the site's fixed exposure, so metering never changes what reads warm.
                Develop(ptzRaw, thermalFeed, null);
                Graphics.Blit(thermalFeed, thermalPlain, thermal);
            }
            if (first || !HalfRateTiles || (frame & 1) == 1)
            {
                Prepare?.Invoke(2);
                uav.Render();
                Prepare?.Invoke(-1);
                Develop(uavRaw, uavPlain, null);
            }
            frame++;

            Graphics.Blit(null, atlas, atlasMaterial);
            nv12Material.SetVector("_Size", new Vector4(Width, Height, FirstRowIsBottom ? 1 : 0, 0));
            Graphics.Blit(atlas, nv12, nv12Material);
        }

        // Centre-weighted metering of the ptz picture, a few times a second and without waiting for the GPU.
        // The exposure follows slowly, within limits, and ignores small differences so it never pumps.
        void Meter(float deltaTime)
        {
            if (AutoExposure <= 1.001f) { PtzGain = 1; return; }
            if (!metering && (frame % 6) == 0)
            {
                Graphics.Blit(ptzPlain, meter);
                metering = true;
                float used = PtzGain;
                AsyncGPUReadback.Request(meter, 0, TextureFormat.RGBA32, request =>
                {
                    metering = false;
                    if (request.hasError) return;
                    var pixels = request.GetData<Color32>();
                    if (pixels.Length != 64 * 36) return;
                    float sum = 0; int count = 0;
                    for (int y = 8; y < 28; y++)
                        for (int x = 14; x < 50; x++) { var c = pixels[y * 64 + x]; sum += c.r * .2126f + c.g * .7152f + c.b * .0722f; count++; }
                    float mean = Mathf.Clamp(sum / count / 255f, .02f, .98f);
                    // What exposure would have put that mean on the target, judged in linear light.
                    metered = used * Mathf.GammaToLinearSpace(MeterTarget) / Mathf.GammaToLinearSpace(mean);
                });
            }
            if (metered <= 0) return;
            float wanted = Mathf.Clamp(metered, .85f, AutoExposure);
            if (Mathf.Abs(Mathf.Log(wanted / PtzGain, 2)) < .12f) return;
            PtzGain = Mathf.Lerp(PtzGain, wanted, 1 - Mathf.Exp(-deltaTime / 1.1f));
        }

        void PlaceUav(float deltaTime)
        {
            // The UAV trails the robot and drifts slowly around it. It climbs when something blocks its line of sight.
            uavOrbit += deltaTime * 4f;
            Vector3 focus = robot.position + Vector3.up * .9f;
            if (UavFocus != Vector3.zero) focus = Vector3.Lerp(focus, UavFocus, .45f);
            Quaternion heading = Quaternion.Euler(0, robot.eulerAngles.y + 155f + Mathf.Sin(uavOrbit * Mathf.Deg2Rad) * 35f, 0);
            Vector3 wanted = robot.position + heading * new Vector3(0, 0, 7.5f) + Vector3.up * 6.2f;
            if (Physics.Linecast(focus, wanted, out var hit, ~0, QueryTriggerInteraction.Ignore))
                wanted = robot.position + heading * new Vector3(0, 0, 3.5f) + Vector3.up * 10.5f;
            if (!uavPlaced) { uavPosition = wanted; uavPlaced = true; }
            uavPosition = Vector3.Lerp(uavPosition, wanted, 1 - Mathf.Exp(-deltaTime * 1.4f));
            uav.transform.position = uavPosition;
            uav.transform.rotation = Quaternion.LookRotation(focus - uavPosition, Vector3.up);
        }

        public void ResetUav() { uavPlaced = false; }

        // Immediate read-back waits for the GPU on the same frame. On a workstation GPU that costs a few
        // milliseconds and removes about two frames of delay compared with the deferred path.
        public bool Immediate = true;

        // Each frame leaves with the ptz pose and the body pose it was taken at.
        public bool Capture(FramePump pump, long number, double captured, float heading, float x, float z)
        {
            if (pump == null || !pump.Open || inFlight >= 3) return false;
            int expected = FrameBytes;
            float pan = Mathf.DeltaAngle(0, Pan), tilt = Tilt, fov = Fov;
            float fa = FocusOn ? FrameFocusAz : float.NaN, fe = FocusOn ? FrameFocusEl : float.NaN;
            if (Immediate)
            {
                var now = AsyncGPUReadback.Request(nv12, 0, TextureFormat.R8);
                now.WaitForCompletion();
                if (now.hasError) return false;
                var pixels = now.GetData<byte>();
                if (pixels.Length != expected) return false;
                var target = pump.Rent();
                if (target.Length != expected) return false;
                pixels.CopyTo(target);
                pump.Offer(target, number, captured, pan, tilt, fov, heading, x, z, fa, fe);
                return true;
            }
            inFlight++;
            AsyncGPUReadback.Request(nv12, 0, TextureFormat.R8, request =>
            {
                inFlight--;
                if (request.hasError || !pump.Open) return;
                var data = request.GetData<byte>();
                if (data.Length != expected) return;
                var buffer = pump.Rent();
                if (buffer.Length != expected) return;
                data.CopyTo(buffer);
                pump.Offer(buffer, number, captured, pan, tilt, fov, heading, x, z, fa, fe);
            });
            return true;
        }

        // Evidence photo from the ptz camera, at full HD whatever the stream preset is, with the same grade as its tile.
        public byte[] Snapshot(int quality = 82, int width = 1920, int height = 1080)
        {
            if (!ptzRaw) return null;
            var shot = RenderTexture.GetTemporary(new RenderTextureDescriptor(width, height, hdr, 24) { msaaSamples = 4, sRGB = false });
            var plain = RenderTexture.GetTemporary(width, height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var halo = new RenderTexture[haloChain.Length];
            for (int i = 0; i < halo.Length; i++) halo[i] = RenderTexture.GetTemporary(Mathf.Max(8, width >> (i + 1)), Mathf.Max(8, height >> (i + 1)), 0, hdr, RenderTextureReadWrite.Linear);
            Prepare?.Invoke(1);
            ptz.targetTexture = shot; ptz.Render();
            ptz.targetTexture = ptzRaw;
            Prepare?.Invoke(-1);
            Develop(shot, plain, halo, PtzGain);
            var previous = RenderTexture.active;
            RenderTexture.active = plain;
            var picture = new Texture2D(width, height, TextureFormat.RGB24, false);
            picture.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
            picture.Apply(false);
            RenderTexture.active = previous;
            RenderTexture.ReleaseTemporary(shot); RenderTexture.ReleaseTemporary(plain);
            foreach (var texture in halo) RenderTexture.ReleaseTemporary(texture);
            byte[] jpg = picture.EncodeToJPG(quality);
            Destroy(picture);
            return jpg;
        }

        // ---------------------------------------------------------------- remaster QA captures (dev checkout)
        Camera templateCamera, captureCamera;

        // A fixed view rendered exactly like a surround camera (same pipeline settings, same grade, no bloom) and saved
        // as a PNG. Used for baseline/candidate comparisons at fixed camera ids; never part of the stream.
        public bool CaptureView(Vector3 position, Quaternion rotation, float verticalFov, int width, int height, string path, bool hideObserver = false)
        {
            if (!grade) return false;
            if (!captureCamera) captureCamera = MakeCamera("Remaster capture camera", null, Vector3.zero, templateCamera, true);
            captureCamera.transform.SetPositionAndRotation(position, rotation);
            captureCamera.fieldOfView = verticalFov;
            var shot = RenderTexture.GetTemporary(new RenderTextureDescriptor(width, height, hdr, 24) { msaaSamples = 4, sRGB = false });
            var plain = RenderTexture.GetTemporary(width, height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            captureCamera.targetTexture = shot; captureCamera.ResetAspect();
            Prepare?.Invoke(0);
            // A comparison lens can sit inside the shell (the solar match is at 0.92 m).
            // Hide this observer during its optical take. The robot and its mirrors remain visible in live views.
            Renderer[] observer = hideObserver && robot ? robot.GetComponentsInChildren<Renderer>(true) : null;
            bool[] prior = observer != null ? new bool[observer.Length] : null;
            try {
                if (observer != null) for(int i=0;i<observer.Length;i++) {
                    prior[i]=observer[i].forceRenderingOff; observer[i].forceRenderingOff=true;
                }
                captureCamera.Render();
            } finally {
                if (observer != null) for(int i=0;i<observer.Length;i++) observer[i].forceRenderingOff=prior[i];
            }
            Prepare?.Invoke(-1);
            captureCamera.targetTexture = null;
            Develop(shot, plain, null);
            bool ok = SavePng(plain, path);
            RenderTexture.ReleaseTemporary(shot); RenderTexture.ReleaseTemporary(plain);
            return ok;
        }

        // The source frame as it leaves for the encoder (before NV12 and H.264), and the ptz tile at its stream size.
        public bool SaveAtlas(string path) => atlas && SavePng(atlas, path);
        public bool SavePtzTile(string path) => ptzPlain && SavePng(ptzPlain, path);

        static bool SavePng(RenderTexture source, string path)
        {
            var previous = RenderTexture.active;
            RenderTexture.active = source;
            var picture = new Texture2D(source.width, source.height, TextureFormat.RGB24, false);
            picture.ReadPixels(new Rect(0, 0, source.width, source.height), 0, 0, false);
            picture.Apply(false);
            RenderTexture.active = previous;
            try
            {
                System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path));
                System.IO.File.WriteAllBytes(path, picture.EncodeToPNG());
                return true;
            }
            catch (System.Exception error) { Debug.LogWarning("Remaster capture: could not write " + path + " · " + error.Message); return false; }
            finally { Destroy(picture); }
        }

        // The `layout` object of the video message: where each view sits in the frame.
        public string LayoutJson()
        {
            var c = CultureInfo.InvariantCulture;
            string Tile(RectInt r, string more = "") => "{\"x\":" + r.x.ToString(c) + ",\"y\":" + r.y.ToString(c) + ",\"w\":" + r.width.ToString(c) + ",\"h\":" + r.height.ToString(c) + more + "}";
            string range = ",\"az\":[" + AzLeft.ToString(c) + "," + AzRight.ToString(c) + "],\"el\":[" + ElTop.ToString(c) + "," + ElBottom.ToString(c) + "]";
            string focusTile = FocusOn ? ",\"focus\":" + Tile(FocusTile, ",\"span\":[" + FocusSpanAz.ToString(c) + "," + FocusSpanEl.ToString(c) + "]") : "";
            return "{\"pano\":" + Tile(PanoTile, range) + ",\"ptz\":" + Tile(PtzTile) + ",\"thermal\":" + Tile(ThermalTile) + ",\"uav\":" + Tile(UavTile) + focusTile + "}";
        }

        void OnDestroy()
        {
            Release();
            if (savedMsaa >= 0 && UniversalRenderPipeline.asset) UniversalRenderPipeline.asset.msaaSampleCount = savedMsaa;
            if (uav) Destroy(uav.gameObject);
            if (captureCamera) Destroy(captureCamera.gameObject);
            if (thermal) Destroy(thermal);
            if (atlasMaterial) Destroy(atlasMaterial);
            if (nv12Material) Destroy(nv12Material);
            if (grade) Destroy(grade);
            if (ramp) Destroy(ramp);
        }
    }
}
