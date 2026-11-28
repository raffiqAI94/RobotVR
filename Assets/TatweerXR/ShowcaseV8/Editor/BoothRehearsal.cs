using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
#endif

namespace TatweerXR.Showcase8.Editor
{
    // Runs the production selection, rendering, log, service and scene-transition code
    // in Play Mode. Test records are written to an isolated archive under Logs/.
    [InitializeOnLoad]
    public static class BoothRehearsal
    {
        const string Flag="TatweerXR8.Rehearsal.Active", OldScene="TatweerXR8.Rehearsal.PreviousScene";
        const string RootKey="TatweerXR8.Rehearsal.Root",ClockKey="TatweerXR8.Rehearsal.Start";
        const string Base="Assets/TatweerXR/ShowcaseV8/Scenes/";
        static IEnumerator work;
        static readonly List<string> results=new List<string>();
        static readonly List<string> verified=new List<string>();
        static readonly List<CardPresentationChecks.Shot> cardImages=new List<CardPresentationChecks.Shot>();
        const string RequestKey=Flag+".requestId";
        internal const string Protocol="tatweer-rehearsal/8.4.1";
#if ENABLE_INPUT_SYSTEM
        const string InputMode="input-system";
#elif ENABLE_LEGACY_INPUT_MANAGER
        const string InputMode="legacy";
#else
        const string InputMode="unavailable";
#endif
        const string FirstError=Flag+".firstError";
        static string error;
        internal static bool Running=>SessionState.GetBool(Flag,false);
        static bool complete;
#if ENABLE_INPUT_SYSTEM
        static InputSettings originalSettings, rehearsalSettings;
        static void ConfigureBatchInput()
        {
            if (!Application.isBatchMode) return;
            originalSettings = InputSystem.settings;
            rehearsalSettings = UnityEngine.Object.Instantiate(originalSettings);
            rehearsalSettings.hideFlags = HideFlags.HideAndDontSave;
            rehearsalSettings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            rehearsalSettings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings = rehearsalSettings;
        }
        static void RestoreBatchInput()
        {
            if (originalSettings != null) InputSystem.settings = originalSettings;
            if (rehearsalSettings != null) UnityEngine.Object.DestroyImmediate(rehearsalSettings);
            originalSettings = null;
            rehearsalSettings = null;
        }
        static Keyboard keyboard;
        static Mouse mouse;
        static Vector2 pointer;
#endif
        [Serializable] sealed class Result
        {
            public bool passed;
            public string unity, platform, utc, error, runId, protocol, inputMode;
            public string[] completed, checkIds;
            public CardPresentationChecks.Shot[] cards;
        }
        static BoothRehearsal()
        {
            EditorApplication.playModeStateChanged+=State;
            EditorApplication.update+=Update;
            if(Running)ArmConsole();
        }
        static void ArmConsole()
        {
            Application.logMessageReceived-=ConsoleMessage;
            Application.logMessageReceived+=ConsoleMessage;
        }
        [MenuItem("Tatweer XR/Showcase v8/Rehearse controls, evidence and reports")]
        public static void Start()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new InvalidOperationException("Exit Play Mode before running the rehearsal.");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            Begin(Application.isBatchMode?Environment.GetEnvironmentVariable("TATWEER_V8_REHEARSAL_ID"):null);
        }

        internal static void Begin(string requestId)
        {
            ShowcaseBuilder.ValidateAll();
            string folder=Path.GetFullPath(Path.Combine("Logs","TatweerXR-v8",DateTime.UtcNow.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,6)));
            if(!string.IsNullOrEmpty(requestId)){
                if(!Guid.TryParseExact(requestId,"N",out _))throw new ArgumentException("Invalid local rehearsal ID.");
                folder=Path.GetFullPath(Path.Combine("Logs","TatweerXR-v8","repair-"+requestId));
            }
            Directory.CreateDirectory(folder);
            SessionState.SetString(RequestKey,string.IsNullOrEmpty(requestId)?Guid.NewGuid().ToString("N"):requestId);
            SessionState.SetString(RootKey,folder);
            SessionState.SetString(OldScene,AssetDatabase.GetAssetPath(EditorSceneManager.playModeStartScene));
            EditorSceneManager.playModeStartScene=AssetDatabase.LoadAssetAtPath<SceneAsset>(Base+"ADNOC_InspectionV8.unity");
            Environment.SetEnvironmentVariable("TATWEER_V8_TEST_ROOT",Path.Combine(folder,"Archive"));
            error=null;SessionState.SetString(FirstError,"");
            SessionState.SetBool(Flag,true);ArmConsole();
            SessionState.SetString(ClockKey,DateTime.UtcNow.ToString("o"));
            SessionState.SetBool(Flag+".success",false);
            EditorApplication.EnterPlaymode();
        }
        static void State(PlayModeStateChange change)
        {
            if(!SessionState.GetBool(Flag,false))return;
            if(change==PlayModeStateChange.EnteredPlayMode)
            {
                complete=false;error=SessionState.GetString(FirstError,"");if(error.Length==0)error=null;results.Clear();verified.Clear();cardImages.Clear();ArmConsole();
                work=Exercise();
            }
            if(change==PlayModeStateChange.EnteredEditMode)
            {
                Application.logMessageReceived-=ConsoleMessage;
                Environment.SetEnvironmentVariable("TATWEER_V8_TEST_ROOT",null);
                string old=SessionState.GetString(OldScene,"");EditorSceneManager.playModeStartScene=string.IsNullOrEmpty(old)?null:AssetDatabase.LoadAssetAtPath<SceneAsset>(old);
                string report=Path.Combine(SessionState.GetString(RootKey,""),"rehearsal.json");
                bool ok=SessionState.GetBool(Flag+".success",false) && File.Exists(report);SessionState.SetBool(Flag,false);work=null;
                if(!File.Exists(report))File.WriteAllText(report,JsonUtility.ToJson(new Result{runId=SessionState.GetString(RequestKey,""),protocol=Protocol,inputMode=InputMode,unity=Application.unityVersion,error="Play Mode ended before rehearsal completion.",completed=Array.Empty<string>()},true));
                if(ok)Debug.Log("Tatweer XR rehearsal passed. "+report);else Debug.LogError("Tatweer XR rehearsal incomplete or failed. "+report);
                if(Application.isBatchMode)EditorApplication.Exit(ok?0:1);
            }
        }
        static void ConsoleMessage(string message,string stack,LogType type)
        {
            if(type!=LogType.Error && type!=LogType.Exception && type!=LogType.Assert)return;
            if(!string.IsNullOrEmpty(SessionState.GetString(FirstError,"")))return;
            error=message+"\n"+stack;SessionState.SetString(FirstError,error);
        }
        static void Update()
        {
            if(work==null || complete || !EditorApplication.isPlaying)return;
            try
            {
                if(error!=null)throw new Exception(error);
                if(DateTime.UtcNow-DateTime.Parse(SessionState.GetString(ClockKey,""),null,System.Globalization.DateTimeStyles.RoundtripKind)>TimeSpan.FromMinutes(6))
                    throw new TimeoutException("Rehearsal did not complete within six minutes.");
                if(work.MoveNext())return;
            }
            catch(Exception ex){error=ex.ToString();}
            complete=true;work=null;
#if ENABLE_INPUT_SYSTEM
            if(keyboard!=null&&keyboard.added)InputSystem.RemoveDevice(keyboard);
            if(mouse!=null&&mouse.added)InputSystem.RemoveDevice(mouse);
            RestoreBatchInput();
#endif
            Application.logMessageReceived-=ConsoleMessage;
            string dest=Path.Combine(SessionState.GetString(RootKey,""),"rehearsal.json");
            File.WriteAllText(dest,JsonUtility.ToJson(new Result{passed=error==null,runId=SessionState.GetString(RequestKey,""),protocol=Protocol,inputMode=InputMode,checkIds=verified.ToArray(),unity=Application.unityVersion,platform=Application.platform.ToString(),utc=FieldFiles.Utc(),error=error??"",completed=results.ToArray(),cards=cardImages.ToArray()},true));
            SessionState.SetBool(Flag+".success",error==null);EditorApplication.ExitPlaymode();
        }
        static void Need(bool yes,string message,string id=null)
        {
            if(!yes)throw new InvalidOperationException(message);
            results.Add(message);
            if(id!=null)verified.Add(id);
        }
        static IEnumerable Frames(int count)
        {
            int until=Time.frameCount+count;while(Time.frameCount<until)yield return null;
        }
        static void CaptureCard(InspectionMission mission, Transform root, string sector, string kind, string heading, string action)
        {
            string relativePath = "cards/" + sector + "-" + kind + ".png";
            var shot = CardPresentationChecks.Capture(mission.visitor, root, heading, action,
                SessionState.GetString(RootKey, ""), relativePath);
            cardImages.Add(shot);
            verified.Add(sector + "/cards/" + kind);
            results.Add("Visible " + kind + " heading and action in " + sector + " (" + relativePath + ")");
        }
#if ENABLE_INPUT_SYSTEM
        static IEnumerable Press(Key key,int frames=3)
        {
            InputSystem.QueueStateEvent(keyboard,new KeyboardState(key));foreach(var f in Frames(frames))yield return f;
            InputSystem.QueueStateEvent(keyboard,new KeyboardState());foreach(var f in Frames(2))yield return f;
        }
        static IEnumerable MouseInput(MouseState state)
        {
            InputSystem.QueueStateEvent(mouse,state);foreach(var f in Frames(2))yield return f;
            InputSystem.QueueStateEvent(mouse,new MouseState{position=pointer});foreach(var f in Frames(2))yield return f;
        }
        static IEnumerable VerticalControls(InspectionMission m,string sector)
        {
            var op=m.visitor;
            var start=new Vector3(0,65,0);
            foreach(var binding in new[]{(key:Key.Space, id:"space"),(key:Key.Q, id:"q"),(key:Key.UpArrow, id:"uparrow"),(key:Key.LeftCtrl, id:"leftctrl"),(key:Key.RightCtrl, id:"rightctrl"),(key:Key.DownArrow, id:"downarrow")})
            {
                var key=binding.key;
                op.Warp(start,start+Vector3.forward);
                var root=op.transform.position;
                var eye=op.view.transform.position;
                var heading=op.transform.rotation;
                float before=op.view.transform.forward.y;
                foreach(var frame in Press(key,5))yield return frame;
                bool up=key==Key.Space || key==Key.Q || key==Key.UpArrow;
                float change=op.view.transform.forward.y-before;
                Need((up?change>0:change<0) && Vector3.Distance(root,op.transform.position)<.002f &&
                     Vector3.Distance(eye,op.view.transform.position)<.002f && Quaternion.Angle(heading,op.transform.rotation)<.01f,
                     key+" pitches the view in place in "+sector,sector+"/pitch/"+binding.id);
            }
            foreach(var binding in new[]{(key:Key.PageUp, id:"pageup"),(key:Key.PageDown, id:"pagedown")})
            {
                var key=binding.key;
                op.Warp(start,start+Vector3.forward);
                var root=op.transform.position;
                var eye=op.view.transform.position;
                var angle=op.view.transform.rotation;
                foreach(var frame in Press(key,5))yield return frame;
                var travel=op.transform.position-root;
                Need((key==Key.PageUp?travel.y>0:travel.y<0) && Mathf.Abs(travel.x)+Mathf.Abs(travel.z)<.002f &&
                     Vector3.Distance(travel,op.view.transform.position-eye)<.002f && Quaternion.Angle(angle,op.view.transform.rotation)<.01f,
                     key+" moves the body with a steady view in "+sector,sector+"/height/"+binding.id);
            }
        }
        static IEnumerable Controls(InspectionMission m)
        {
            var op=m.visitor;op.Warp(new Vector3(0,65,0),new Vector3(0,65,1));
            var start=op.transform.position;
            // Observe the test keyboard after player input updates. Editor reads use a separate state.
            bool wSeen = false;
            int playerInputUpdates = 0;
            void ObserveForward()
            {
                var phase = InputState.currentUpdateType;
                if (phase != InputUpdateType.Dynamic && phase != InputUpdateType.Fixed &&
                    phase != InputUpdateType.Manual) return;
                playerInputUpdates++;
                wSeen |= Keyboard.current == keyboard && keyboard.wKey.isPressed;
            }
            InputSystem.onAfterUpdate += ObserveForward;
            try
            {
                foreach(var f in Press(Key.W,6))yield return f;
            }
            finally { InputSystem.onAfterUpdate -= ObserveForward; }
            if (op.transform.position.z <= start.z)
                throw new InvalidOperationException($"W moves forward failed: playerInputUpdates={playerInputUpdates}, WSeenOnCurrentKeyboard={wSeen}, " +
                    $"keyboardEnabled={keyboard.enabled}, focused={Application.isFocused}, updateMode={InputSystem.settings.updateMode}, " +
                    $"operatorActive={op.isActiveAndEnabled}, typing={op.Typing}, headset={op.HasHeadset}, timeScale={Time.timeScale}, " +
                    $"start={start.ToString("F5")}, end={op.transform.position.ToString("F5")}");
            Need(op.transform.position.z>start.z,"W moves forward","desktop/forward");var z=op.transform.position.z;
            foreach(var f in Press(Key.S,6))yield return f;Need(op.transform.position.z<z,"S moves backward");
            var angle=op.transform.eulerAngles.y;foreach(var f in Press(Key.A,5))yield return f;
            Need(Mathf.DeltaAngle(angle,op.transform.eulerAngles.y)<0,"A turns left");angle=op.transform.eulerAngles.y;
            foreach(var f in Press(Key.D,5))yield return f;Need(Mathf.DeltaAngle(angle,op.transform.eulerAngles.y)>0,"D turns right");
            pointer=new Vector2(Screen.width*.5f,Screen.height*.5f);
            float fov=op.view.fieldOfView;
            foreach(var f in MouseInput(new MouseState{position=pointer,scroll=new Vector2(0,120)}))yield return f;
            Need(op.view.fieldOfView<fov,"Mouse wheel zooms in");float smaller=op.view.fieldOfView;
            foreach(var f in MouseInput(new MouseState{position=pointer,scroll=new Vector2(0,-120)}))yield return f;
            Need(op.view.fieldOfView>smaller,"Mouse wheel zooms out");
            var old=op.view.transform.rotation;
            foreach(var f in MouseInput(new MouseState{position=pointer,delta=new Vector2(38,24)}.WithButton(MouseButton.Right)))yield return f;
            Need(Quaternion.Angle(old,op.view.transform.rotation)>1,"Right mouse looks horizontally and vertically");
            foreach(var f in Press(Key.R))yield return f;Need(Mathf.Abs(op.view.fieldOfView-65)<.2f,"R restores default desktop zoom");
        }
#endif
        static IEnumerable DismissCards(InspectionMission mission, Transform tablet, Transform tag,
            string sector, FieldEvent observation)
        {
            var inspection = mission.Inspection;
            var eye = mission.visitor.view;
            var selected = inspection.Selected;
            var run = inspection.ledger.Run.id;
            int count = inspection.ledger.Run.events.Count;
            const string draft = "Read the identification on site.";
            var pages = new[] { FieldAction.Monitor, FieldAction.History, FieldAction.ServicePage,
                FieldAction.Tools, FieldAction.NewVisitor, FieldAction.Lens, FieldAction.Note };
            foreach (var screen in pages)
            foreach (bool expand in new[] { false, true })
            {
                inspection.Act(screen);
                if (screen == FieldAction.Note) inspection.TypeNote(draft);
                var page = inspection.Page;
                if (expand) inspection.Act(FieldAction.ResizeTablet);
                var labels = CardPresentationChecks.Layout(tablet);
                // Check that the intended variant actually opened before probing its close control.
                string content = screen == FieldAction.Note ? draft :
                    screen == FieldAction.NewVisitor ? "Start a new visitor?" : null;
                if (content != null && !labels.Any(label => label.Text == content))
                    throw new InvalidOperationException("The requested " + screen + " content did not open in " + sector);
                if (!labels.Any(label => label.Text == (expand ? "Dock" : "Expand")) ||
                    (screen == FieldAction.Lens && !inspection.LensVisible))
                    throw new InvalidOperationException("Unexpected tablet mode on " + screen + " in " + sector);

                var close = labels.Single(label => label.Text == "Close");
                CardPresentationChecks.ExpectButton(eye, close, tablet.Find("Close")?.GetComponent<Collider>(), true);
                var center = close.transform.TransformPoint(close.LocalBounds.center);
#if ENABLE_INPUT_SYSTEM
                pointer = eye.WorldToScreenPoint(center);
                foreach (var frame in MouseInput(new MouseState {position=pointer}.WithButton(MouseButton.Left))) yield return frame;
#else
                if (!inspection.Input(new Ray(eye.transform.position, (center-eye.transform.position).normalized), true))
                    throw new InvalidOperationException("The Close ray fell through the " + screen + " tablet.");
                foreach (var frame in Frames(2)) yield return frame;
#endif
                if (inspection.TabletVisible || tag.gameObject.activeInHierarchy || inspection.LensVisible ||
                    mission.visitor.LensOpen || mission.visitor.Typing || inspection.Selected != selected ||
                    inspection.ledger.Run.id != run || inspection.ledger.Run.events.Count != count)
                    throw new InvalidOperationException(screen + " did not close cleanly in " + sector);
                inspection.Act(FieldAction.Close);
                if (inspection.TabletVisible) throw new InvalidOperationException("Repeated Close reopened the tablet.");
                inspection.Act(FieldAction.Hide);
                foreach (var frame in Frames(2)) yield return frame;
                if (!inspection.TabletVisible || !tag.gameObject.activeInHierarchy || inspection.Page != page ||
                    inspection.Selected != selected)
                    throw new InvalidOperationException("Reopen lost the " + screen + " view or selected equipment.");
                labels = CardPresentationChecks.Layout(tablet);
                if (!labels.Any(label => label.Text == "Expand") || labels.Any(label => label.Text == "Start a new visitor?"))
                    throw new InvalidOperationException("Reopen retained full-screen or stale visitor confirmation.");
                if (screen == FieldAction.Note)
                {
                    if (!mission.visitor.Typing || !labels.Any(label => label.Text == draft))
                        throw new InvalidOperationException("Reopened note lost its text or keyboard focus.");
                    inspection.Act(FieldAction.CancelNote);
                }
            }
            inspection.Act(FieldAction.Close);
            CardPresentationChecks.CheckHeadsetCloseTarget(mission);
            inspection.Act(FieldAction.Hide);
            Need(inspection.TabletVisible, "World-space Close accepts eye and hand-origin rays in " + sector, sector + "/cards/close-vr-ray");
            verified.Add(sector + "/cards/close-pages");
            results.Add("Close and reopen all seven tablet views docked and expanded in " + sector);

#if ENABLE_INPUT_SYSTEM
            inspection.Act(FieldAction.Monitor);
            // A simultaneous activation points the desktop center ray at the real selected equipment.
            // If the close edge falls through, that ray reselects the surface in the same frame.
            InputSystem.QueueStateEvent(keyboard, new KeyboardState(Key.Escape, Key.E));
            foreach (var frame in Frames(3)) yield return frame;
            InputSystem.QueueStateEvent(keyboard, new KeyboardState());
            foreach (var frame in Frames(2)) yield return frame;
            Need(!inspection.TabletVisible && !mission.visitor.Typing && !tag.gameObject.activeInHierarchy,
                "Escape closes the card with an overlapping selection edge in " + sector);
            foreach (var frame in Press(Key.Escape)) yield return frame;
            Need(!inspection.TabletVisible, "Escape stays closed on a hidden card in " + sector);
            foreach (var frame in Press(Key.Tab)) yield return frame;
            Need(inspection.TabletVisible && inspection.Selected == selected, "Tab reopens the selected asset in " + sector);
#endif
            inspection.Act(FieldAction.Note);
            inspection.TypeNote(draft);
#if ENABLE_INPUT_SYSTEM
            foreach (var frame in Press(Key.Escape)) yield return frame;
            Need(!inspection.TabletVisible && !mission.visitor.Typing, "Escape closes the note in " + sector);
            foreach (var frame in Press(Key.Tab)) yield return frame;
            Need(inspection.TabletVisible && mission.visitor.Typing, "Tab reopens the note in " + sector);
            foreach (var frame in Press(Key.Tab)) yield return frame;
            Need(!inspection.TabletVisible && !mission.visitor.Typing, "Tab closes during typing in " + sector);
            foreach (var frame in Press(Key.Tab)) yield return frame;
            verified.Add(sector + "/cards/close-input");
#else
            inspection.Act(FieldAction.Close);
            inspection.Act(FieldAction.Hide);
#endif
            Need(inspection.TabletVisible && mission.visitor.Typing && inspection.Page == FieldAction.Note &&
                CardPresentationChecks.Layout(tablet).Any(label => label.Text == draft),
                "Note draft survives dismissal and restores keyboard focus in " + sector);
            const string suffix = " ID verified.";
            inspection.TypeNote(suffix);
            inspection.Act(FieldAction.SaveNote);
            Need(inspection.ledger.Run.events.Count == count + 1 && inspection.ledger.Run.events.Any(e =>
                e.kind == "note" && e.observation == observation.id && e.detail == draft + suffix),
                "Resumed note saves once against its original observation in " + sector, sector + "/cards/close-note");
        }

        // Exercise actual Unity destroyed-object semantics while a live occluder still blocks the target.
        static IEnumerable RemovedPickerComponents(Material material)
        {
            var district=new GameObject("Temporary selection rehearsal");
            district.transform.position=new Vector3(5000,250,5000);
            var mesh=new Mesh();
            try
            {
                mesh.vertices=new[]{new Vector3(-1,-1,0),new Vector3(1,-1,0),new Vector3(0,1,0)};
                mesh.triangles=new[]{0,1,2};
                mesh.bounds=new Bounds(Vector3.zero,new Vector3(2.01f,2.01f,.02f));
                var surfaces=new GameObject[3];
                for(int i=0;i<surfaces.Length;i++){
                    var go=new GameObject(i==2?"QA-TARGET":"Test occluder "+i);
                    go.transform.SetParent(district.transform,false);
                    go.transform.localPosition=Vector3.forward*(2+i);
                    go.AddComponent<MeshFilter>().sharedMesh=mesh;
                    go.AddComponent<MeshRenderer>().sharedMaterial=material;
                    surfaces[i]=go;
                }
                var probe=new EquipmentPicker(district.transform,new[]{new Instrument{id="QA-TARGET"}});
                var ray=new Ray(district.transform.position,Vector3.forward);
                var hit=probe.Pick(ray,10);
                Need(hit!=null && hit.equipment.gameObject==surfaces[0],"Nearest live surface blocks the test instrument");
                UnityEngine.Object.Destroy(surfaces[0].GetComponent<MeshRenderer>());
                foreach(var f in Frames(2))yield return f;
                hit=probe.Pick(ray,10);
                Need(hit!=null && hit.equipment.gameObject==surfaces[1],"Destroyed renderer skipped and next live occluder retained");
                UnityEngine.Object.Destroy(surfaces[1].GetComponent<MeshFilter>());
                foreach(var f in Frames(2))yield return f;
                hit=probe.Pick(ray,10);
                Need(hit!=null && hit.profile.id=="QA-TARGET","Destroyed filter skipped and physical target selected","picker/recovery");
                Need(probe.Pick(ray,3)==null,"Selection range still applies after component removal");
            }
            finally{UnityEngine.Object.Destroy(district);UnityEngine.Object.Destroy(mesh);}
        }

        static IEnumerator Exercise()
        {
            foreach(var f in Frames(4))yield return f;
            var sectors=new[]{"ADNOC","CivilDefence","Police"};
            string runId="";
            for(int sectorIndex=0;sectorIndex<sectors.Length;sectorIndex++)
            {
                var sector=sectors[sectorIndex];
                InspectionMission m=null;
                while(!m || m.Inspection==null || m.gameObject.scene.name!=sector+"_InspectionV8")
                {
                    m=UnityEngine.Object.FindObjectsByType<InspectionMission>(FindObjectsSortMode.None).FirstOrDefault(mission=>mission.gameObject.scene.name==sector+"_InspectionV8");
                    if(m && !string.IsNullOrEmpty(m.StartupError))throw new InvalidOperationException(m.StartupError);
                    yield return null;
                }
                var x=m.Inspection;var cfg=JsonUtility.FromJson<ScenarioDefinition>(m.exercise.text);
                Need(!m.visitor.HasHeadset,"Desktop rehearsal in "+sector);
                if(runId=="")runId=x.ledger.Run.id;Need(runId==x.ledger.Run.id,"Visitor retained in "+sector);
#if ENABLE_INPUT_SYSTEM
                if(sectorIndex==0)
                {
                    ConfigureBatchInput();
                    keyboard=InputSystem.AddDevice<Keyboard>();mouse=InputSystem.AddDevice<Mouse>();
                    keyboard.MakeCurrent();mouse.MakeCurrent();foreach(var f in Controls(m))yield return f;
                }
                foreach(var frame in VerticalControls(m,sector))yield return frame;
#endif
                Need(m.IsReady && m.ActiveConsole==m.consoles[0],"Startup bound the briefing display and operator camera in "+sector);
                Need(m.ActiveConsole.gameObject.scene==m.gameObject.scene && m.visitor.view.transform.IsChildOf(m.visitor.transform),"Scene-local console and rig camera in "+sector);
                // Simulate the restored scene reference being empty. The retained child camera must be rebound.
                var originalEye=m.visitor.view;m.visitor.view=null;
                foreach(var f in Frames(3))yield return f;
                Need(m.IsReady && m.visitor.view==originalEye,"Recovered the original rig camera in "+sector);
                // Exercise loss of a display instance while the route itself is intact.
                var liveScreen=m.ActiveConsole.Find("Active field display");
                Need(liveScreen!=null,"Field display is attached in "+sector);
                var briefing=m.consoles[0];var overview=m.overviewConsole;
                m.consoles[0]=null;m.overviewConsole=null;
                UnityEngine.Object.Destroy(liveScreen.gameObject);
                foreach(var f in Frames(4))yield return f;
                Need(m.IsReady && m.ActiveConsole==briefing && m.consoles[0]==briefing && m.overviewConsole==overview &&
                    m.ActiveConsole.Find("Active field display")!=null,"Recovered both missing console references and rebuilt the display in "+sector);
                foreach(var f in Frames(120))yield return f;
                Need(m.IsReady,"120 error-monitored frames after recovery in "+sector,sector+"/recovery");
                if(sectorIndex==0)foreach(var frame in RemovedPickerComponents(m.screenMaterial))yield return frame;
                m.Submit(1);Need(m.ActiveConsole==m.overviewConsole,"Site overview opens in "+sector);
                CardPresentationChecks.Layout(m.ActiveConsole.Find("Active field display"));
                m.Submit(1);Need(m.ActiveConsole==m.consoles[0],"Overview returns to briefing in "+sector);
                foreach(var f in Frames(2))yield return f;
                CaptureCard(m,m.ActiveConsole.Find("Active field display"),sector,"briefing",cfg.title,"Begin exercise");
                m.Submit(0);
                for(int stop=0;stop<cfg.steps.Length;stop++){
                    Need(m.ActiveConsole==m.consoles[stop+1] && m.Phase==VisitPhase.Inspecting,"Route visits "+cfg.nodes[stop+1].name+" in "+sector);
                    CardPresentationChecks.Layout(m.ActiveConsole.Find("Active field display"));
                    m.Submit(1-cfg.steps[stop].correct);Need(m.Phase==VisitPhase.Inspecting,"Wrong answer keeps the route open");
                    m.Submit(cfg.steps[stop].correct);Need(m.Phase==VisitPhase.Recorded,"Correct observation recorded");
                    m.Submit(0);
                }
                Need(m.Phase==VisitPhase.Debrief && m.ActiveConsole==m.consoles[0],"Debrief reached in "+sector);
                x.Act(FieldAction.Guide);
                Need(m.Phase==VisitPhase.Briefing && m.IsReady,"Route restored for free inspection in "+sector);
                int plateCount=0;
                for(int i=0;i<cfg.instruments.Length;i++)
                {
                    var p=cfg.instruments[i];x.Act(FieldAction.VisitAsset);foreach(var f in Frames(2))yield return f;
                    if(x.Selected==null || x.Selected.profile.id!=p.id)
                        throw new InvalidOperationException("Expected physical ray to select "+p.id+" in "+sector+
                            ". Selected "+(x.Selected?.profile.id??"none")+". Eye "+m.visitor.view.transform.position.ToString("F3")+
                            ", aim "+p.aim.ToString("F3")+". "+x.Feedback);
                    results.Add("Physical ray selects "+p.id);
                    verified.Add("asset/"+p.id);
                    if(string.IsNullOrEmpty(p.plate)){CardPresentationChecks.CheckPlate(m,p);plateCount++;}
                    var tag=CardPresentationChecks.SceneCard(m.gameObject.scene,"Live instrument tag");
                    var tagLabels=CardPresentationChecks.Layout(tag,1);
                    if(!tagLabels.Any(label=>label.Text.IndexOf(p.id,StringComparison.OrdinalIgnoreCase)>=0))
                        throw new InvalidOperationException("The selected equipment tag does not identify "+p.id);
                    var tablet=CardPresentationChecks.SceneCard(m.gameObject.scene,"Inspection tablet");
                    CardPresentationChecks.Layout(tablet);
                    if(i==0)
                    {
                        CaptureCard(m,tablet,sector,"tablet",p.label,"Log reading");
                        CardPresentationChecks.CheckDeskSize(m,tablet);
                        foreach(var page in new[]{FieldAction.ServicePage,FieldAction.Tools,FieldAction.Monitor})
                        {
                            x.Act(page);
                            if(x.Page!=page)throw new InvalidOperationException("The tablet did not open "+page);
                            CardPresentationChecks.Layout(tablet);
                        }
                    }
                    if(i>0 && i<3){int prior=x.ledger.Run.events.Count;x.Act(FieldAction.Photo);Need(x.ledger.Run.events.Count==prior,"Prior asset observation cannot authorize photo of "+p.id);}
                    if(i>=3)continue;
                    var origin=m.visitor.view.transform.position;var ray=new Ray(origin,(p.aim-origin).normalized);
                    m.visitor.FocusOn(p.aim);
#if ENABLE_INPUT_SYSTEM
                    if(i==0){
                        if(x.TabletVisible)foreach(var f in Press(Key.Tab))yield return f;
                        Need(!x.TabletVisible,"Tab hides field tablet in "+sector);
                        foreach(var f in Press(Key.E))yield return f;Need(x.TabletVisible&&x.Selected.profile.id==p.id,"E selects the equipment in "+sector);
                        foreach(var f in Press(Key.Tab))yield return f;
                        pointer=m.visitor.view.WorldToScreenPoint(p.aim);
                        foreach(var f in MouseInput(new MouseState{position=pointer}.WithButton(MouseButton.Left)))yield return f;
                        Need(x.TabletVisible&&x.Selected.profile.id==p.id,"Left click selects the physical equipment in "+sector);
                        foreach(var f in Press(Key.Z))yield return f;Need(x.LensVisible,"Z opens the instrument magnifier");
                        CardPresentationChecks.Layout(tablet);
                        foreach(var f in Press(Key.R))yield return f;Need(!x.LensVisible,"R closes magnifier");
                        foreach(var f in Press(Key.F))yield return f;
                        Need(Vector3.Angle(m.visitor.view.transform.forward,ray.direction)<1,"F focuses the current selection");
                        foreach(var f in Press(Key.I))yield return f;
                    }else x.Act(FieldAction.Log);
#else
                    x.Act(FieldAction.Log);
#endif
                    var obs=x.ledger.Observation(cfg.sectorId,p.id);Need(obs!=null,"Saved observation for "+p.id);
                    if(i==0)
                    {
                        foreach(var frame in DismissCards(m,tablet,tag,sector,obs)) yield return frame;
                    }
                    else
                    {
                        x.Act(FieldAction.Note);CardPresentationChecks.Layout(tablet);
                        x.TypeNote("Checked the visible identification and the exercise reading.");x.Act(FieldAction.SaveNote);
                    }
                    Need(x.ledger.Has(obs.id,"note"),"Free-text inspector note linked to "+p.id);
                    x.Act(FieldAction.Verify);Need(!x.ledger.Has(obs.id,"validation"),"Validation requires a completed service");
                    if(i==0)x.Act(FieldAction.Close);
#if ENABLE_INPUT_SYSTEM
                    if(i==0){foreach(var f in Press(Key.C))yield return f;}else x.Act(FieldAction.Photo);
#else
                    x.Act(FieldAction.Photo);
#endif
                    var photo=x.ledger.Run.events.LastOrDefault(e=>e.kind=="evidence"&&e.observation==obs.id);
                    if(i==0)
                    {
                        Need(!x.TabletVisible && !tag.gameObject.activeInHierarchy && x.Selected.profile.id==p.id &&
                            photo!=null && photo.observation==obs.id, "Capturing evidence keeps the closed card dismissed in "+sector);
                        x.Act(FieldAction.Hide);
                    }
                    Need(photo!=null&&photo.asset==p.id,"Evidence bound to "+p.id);
                    var jpg=File.ReadAllBytes(Path.Combine(x.ledger.Folder,photo.image));Need(jpg.Length>1500&&FieldFiles.Digest(jpg)==photo.sha256,"Evidence file and hash agree");
                    var decoded=new Texture2D(2,2);bool validImage=ImageConversion.LoadImage(decoded,jpg);
                    Need(validImage && decoded.width==1280&&decoded.height==720,"Decoded 1280 x 720 evidence");
                    var pixels=decoded.GetPixels32();int min=255,max=0;for(int z=0;z<pixels.Length;z+=137){int l=(pixels[z].r+pixels[z].g+pixels[z].b)/3;min=Math.Min(min,l);max=Math.Max(max,l);}
                    UnityEngine.Object.Destroy(decoded);Need(max-min>18,"Camera captured visible scene contrast");
                    x.Act(FieldAction.Diagnose);x.Act(FieldAction.Service);
                    var until=DateTime.UtcNow.AddSeconds(2.25);while(DateTime.UtcNow<until)yield return null;
                    if(i==0){
                        string file=Path.Combine(x.ledger.Folder,photo.image);FieldFiles.Write(file,new byte[]{255,216,0,0});
                        try{x.Act(FieldAction.Verify);Need(!x.ledger.Has(obs.id,"validation"),"Damaged photo prevents verification");}
                        finally{FieldFiles.Write(file,jpg);}
                    }
                    x.Act(FieldAction.Verify);Need(x.ledger.Run.events.Exists(e=>e.observation==obs.id&&e.kind=="validation"&&e.status=="Verified"),"Independent service recheck for "+p.id);
                    x.Act(FieldAction.History);Need(x.Page==FieldAction.History,"Equipment history opens");
                    CardPresentationChecks.Layout(tablet);
                    x.Act(FieldAction.Report);Need(File.Exists(Path.Combine(x.ledger.Folder,"report.html"))&&File.Exists(Path.Combine(x.ledger.Folder,"report.csv")),"Local HTML and CSV generated");
                }
                var restored=new InspectionLedger(FieldFiles.Root);Need(restored.Run.id==runId && restored.Run.events.Count==x.ledger.Run.events.Count,"Journal restores from disk after "+sector);
                verified.Add(sector+"/cards/layout");
                results.Add("Route displays, selected equipment tags and inspection tablet labels fit in "+sector);
                Need(plateCount>0 && plateCount==cfg.instruments.Count(asset=>string.IsNullOrEmpty(asset.plate)),
                    plateCount+" freestanding ID plates open the correct equipment record from their landings in "+sector,
                    sector+"/cards/plates");
                if(sectorIndex<2){
#if ENABLE_INPUT_SYSTEM
                    foreach(var f in Press(Key.N))yield return f;
#else
                    x.Act(FieldAction.Next);
#endif
                }else{
                    x.Act(FieldAction.NewVisitor);x.Act(FieldAction.Confirm);
                    Need(x.ledger.Run.id!=runId && x.ledger.Run.events.Count==0,"Visitor handover archives and resets");
                    string nextRun=x.ledger.Run.id;
                    x.Act(FieldAction.Next);
                    InspectionMission first=null;
                    while(!first || first.Inspection==null){
                        first=UnityEngine.Object.FindObjectsByType<InspectionMission>(FindObjectsSortMode.None).FirstOrDefault(a=>a.gameObject.scene.name=="ADNOC_InspectionV8");yield return null;}
                    Need(first.Inspection.ledger.Run.id==nextRun,"Scenario loop returns to the refinery with the new visitor","visitor/loop");
                }
            }
#if !ENABLE_INPUT_SYSTEM
            results.Add("Hardware input injection unavailable in legacy-only project. Check physical keys in the operator guide.");
#endif
        }
    }

    // Only accepts a local rehearsal ticket. No executable, asset path or method comes from the file.
    [InitializeOnLoad]
    internal static class LocalRehearsalRequest
    {
        const string Request="Temp/TatweerXR-v8/rehearsal-8.4.1.request";
        static double next;
        [Serializable] sealed class Failure {public bool passed;public string error;}
        static LocalRehearsalRequest(){EditorApplication.update+=Poll;}
        static void Poll()
        {
            if(Application.isBatchMode || EditorApplication.timeSinceStartup<next)return;
            next=EditorApplication.timeSinceStartup+1;
            if(BoothRehearsal.Running || EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling || EditorApplication.isUpdating || !File.Exists(Request))return;
            string id;
            try{id=File.ReadAllText(Request).Trim();}
            catch(IOException){return;}
            if(!Guid.TryParseExact(id,"N",out _))return;
            string folder=Path.Combine("Logs","TatweerXR-v8","repair-"+id);
            try
            {
                Directory.CreateDirectory(folder);
                if(File.Exists(Path.Combine(folder,"rehearsal.json"))){File.Delete(Request);return;}
                // Leave a modified scene in the operator's hands through Unity's standard prompt.
                if(!UnityEditor.SceneManagement.EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                    throw new OperationCanceledException("Rehearsal cancelled in the Unity save dialog.");
                File.Delete(Request);
                BoothRehearsal.Begin(id);
            }
            catch(Exception e)
            {
                if(File.Exists(Request))File.Delete(Request);
                Directory.CreateDirectory(folder);
                File.WriteAllText(Path.Combine(folder,"rehearsal.json"),JsonUtility.ToJson(new Failure{passed=false,error=e.ToString()},true));
                Debug.LogException(e);
            }
        }
    }
}
