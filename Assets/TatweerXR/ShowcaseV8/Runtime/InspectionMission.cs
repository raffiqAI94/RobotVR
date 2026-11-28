using System;
using UnityEngine;
using UnityEngine.SceneManagement;
#if UNITY_EDITOR
using UnityEditor.SceneManagement;
#endif

namespace TatweerXR.Showcase8
{
    [DefaultExecutionOrder(10)]
    public sealed class InspectionMission : MonoBehaviour
    {
        public TextAsset exercise;
        public FieldOperator visitor;
        public Transform[] consoles;
        public Transform overviewConsole;
        public Material screenMaterial, textMaterial, cameraMaterial;
        public FieldInspection Inspection { get; private set; }
        Collider dwellAsset, dismissedGazeTarget;
        float assetDwellTime;
        bool assetLatched;
        public Color accent=Color.cyan;
        ScenarioSession session;
        FieldDisplay display;
        float started,finished;
        bool loading, viewingMap, lastHeadset;
        int gazeChoice=-1;
        float gazeTime;
        bool gazeLatched;
        Renderer[] stationLamps;
        MaterialPropertyBlock lampTint;
        string message;

        public Transform ActiveConsole => display==null ? null : display.Anchor;
        public bool IsReady => enabled && Inspection!=null && visitor && visitor.enabled && visitor.view &&
            display!=null && display.IsBound && RouteAvailable();
        bool RouteAvailable()
        {
            if(!overviewConsole || consoles==null || stationLamps==null || consoles.Length!=session.Definition.nodes.Length || stationLamps.Length!=consoles.Length)return false;
            for(int i=0;i<consoles.Length;i++)if(!consoles[i] || !stationLamps[i])return false;
            return true;
        }
        public VisitPhase Phase => session.Phase;
        public string StartupError {get;private set;}

        T UniqueInScene<T>() where T:Component
        {
            T match=null;
            foreach(var root in gameObject.scene.GetRootGameObjects())
            foreach(var component in root.GetComponentsInChildren<T>(true))
            {
                if(match)throw new InvalidOperationException("Multiple "+typeof(T).Name+" components in "+gameObject.scene.name+".");
                match=component;
            }
            if(!match)throw new InvalidOperationException("Missing "+typeof(T).Name+" in "+gameObject.scene.name+".");
            return match;
        }

        Transform ResolveConsole(Transform assigned,string expected)
        {
            if(assigned && assigned.gameObject.scene==gameObject.scene && assigned.name==expected)return assigned;
            Transform match=null;
            foreach(var root in gameObject.scene.GetRootGameObjects())
            foreach(var node in root.GetComponentsInChildren<Transform>(true))
            {
                if(node.name!=expected)continue;
                if(match)throw new InvalidOperationException("Ambiguous route console '"+expected+"'.");
                match=node;
            }
            if(!match)throw new InvalidOperationException("Missing route console '"+expected+"' in "+gameObject.scene.name+".");
            return match;
        }

        FieldOperator FindOperator()
        {
            return visitor && visitor.gameObject.scene==gameObject.scene ? visitor : UniqueInScene<FieldOperator>();
        }

        Transform[] FindConsoles(ScenarioDefinition definition,out Transform overview)
        {
            var previous=consoles;
            var resolved=new Transform[definition.nodes.Length];
            for(int i=0;i<resolved.Length;i++)
                resolved[i]=ResolveConsole(previous!=null && i<previous.Length ? previous[i] : null,definition.nodes[i].name);
            overview=ResolveConsole(overviewConsole,"Overview console");
            return resolved;
        }

        void BindConsoles(ScenarioDefinition definition)
        {
            consoles=FindConsoles(definition,out overviewConsole);
        }

        public void ValidateSceneBindings(ScenarioDefinition definition)
        {
            FindOperator().FindView();
            FindConsoles(definition,out _);
        }

        void Start()
        {
            string stage="scenario definition";
            try
            {
                if(!exercise)throw new InvalidOperationException("The mission JSON asset is missing.");
                var definition=JsonUtility.FromJson<ScenarioDefinition>(exercise.text);
                session=new ScenarioSession(definition);
                stage="operator camera";
                visitor=FindOperator();
                visitor.EnsureRig();
                if(!visitor.enabled)throw new InvalidOperationException("The field operator is disabled. See its initialization message.");
                stage="route consoles";
                BindConsoles(definition);
                stage="inspection geometry";
                var adaptive=UniqueInScene<AdaptiveDetails>();
                if(!adaptive.environment)throw new InvalidOperationException("AdaptiveDetails is missing the environment transform.");
                // Snapshot authored equipment and occluders before attaching the replaceable console UI.
                var equipment=new EquipmentPicker(adaptive.environment,definition.instruments);
                stage="display and station lamps";
                if(!screenMaterial || !textMaterial || !cameraMaterial)throw new InvalidOperationException("A field-display material is missing.");
                lampTint=new MaterialPropertyBlock();
                display=new FieldDisplay(consoles[0],screenMaterial,textMaterial,accent);
                stationLamps=new Renderer[consoles.Length];
                for(int i=0;i<consoles.Length;i++)stationLamps[i]=MakeLamp(consoles[i]);
                stage="briefing presentation";
                Return();
                Show();
                if(!display.IsBound || display.Anchor!=consoles[0])throw new InvalidOperationException("Briefing display did not bind to station zero.");
                stage="inspection tools and visitor archive";
                // A non-null Inspection means the rig, briefing and archive all finished startup.
                Inspection=new FieldInspection(visitor,definition,adaptive,screenMaterial,textMaterial,cameraMaterial,accent,NextScenario,ResetBriefing,equipment);
            }
            catch(Exception error){StopMission(stage,error);}
        }

        Renderer MakeLamp(Transform console)
        {
            var lamp=GameObject.CreatePrimitive(PrimitiveType.Cube);
            lamp.name="Station status bar";lamp.transform.SetParent(console,false);
            lamp.transform.localPosition=new Vector3(0,2.10f,-.110f);
            lamp.transform.localScale=new Vector3(1.91f,.035f,.024f);
            var collider=lamp.GetComponent<Collider>();collider.enabled=false;Destroy(collider);
            var renderer=lamp.GetComponent<Renderer>();renderer.sharedMaterial=screenMaterial;
            return renderer;
        }

        void StopMission(string stage,Exception cause)
        {
            if(!string.IsNullOrEmpty(StartupError))return;
            StartupError="Tatweer XR / "+gameObject.scene.name+" / "+stage+": "+cause.Message;
            enabled=false;
            Debug.LogException(new InvalidOperationException(StartupError,cause),this);
        }

        bool RestorePresentation()
        {
            try
            {
                if(!visitor || !visitor.enabled)throw new InvalidOperationException("The active field operator is unavailable.");
                visitor.ResolveView();
                if(display!=null && display.IsBound && RouteAvailable())return true;
                BindConsoles(session.Definition);
                if(display==null || !display.IsBound){
                    display?.Dispose();
                    display=new FieldDisplay(viewingMap?overviewConsole:consoles[session.Station],screenMaterial,textMaterial,accent);
                }
                for(int i=0;i<consoles.Length;i++)if(!stationLamps[i])stationLamps[i]=MakeLamp(consoles[i]);
                Show();
                return true;
            }
            catch(Exception error){StopMission("restoring the active console",error);return false;}
        }

        void ResetBriefing()
        {
            session=new ScenarioSession(session.Definition);
            viewingMap=false;message=null;Return();Show();
        }

        void Return()
        {
            if(viewingMap){visitor.Warp(session.Definition.mapLanding,overviewConsole.position);return;}
            int i=session.Station;
            visitor.Warp(session.Definition.nodes[i].landing,consoles[i].position);
        }

        void Show()
        {
            var d=session.Definition;string top=d.sector.ToUpperInvariant();
            for(int i=0;i<stationLamps.Length;i++)
            {
                bool done=i>0 && (session.Phase==VisitPhase.Debrief || i<=session.Index ||
                    (session.Phase==VisitPhase.Recorded && i==session.Station));
                Color color=done?new Color(.25f,.73f,.42f):i==session.Station?accent:new Color(.17f,.28f,.29f);
                lampTint.SetColor("_Color",color);stationLamps[i].SetPropertyBlock(lampTint);
            }
            if(viewingMap)
            {
                display.Set(overviewConsole,top+"   /   ORIENTATION","District model",
                    "The relief model shows the site and its inspection route.","The illuminated line connects the briefing point and the three stations.",
                    "Begin exercise","Back to briefing");
                Physics.SyncTransforms();return;
            }
            switch(session.Phase)
            {
                case VisitPhase.Briefing:
                    display.Set(consoles[0],top+"   /   FIELD EXERCISE",d.title,d.brief,
                        visitor.HasHeadset?"Trigger selects equipment. Y opens field tools. X changes sector.":"Click or E selects equipment. I logs. C captures. Tab opens tools.",
                        "Begin exercise","View site model");break;
                case VisitPhase.Inspecting:
                    display.Set(consoles[session.Station],top+"   /   "+(session.Index+1)+" OF "+d.steps.Length,session.Current.label,
                        session.Current.question,session.AttemptsHere>0?session.Current.hint:"Inspect the marked equipment beside this console.",
                        session.Current.options[0],session.Current.options[1]);break;
                case VisitPhase.Recorded:
                    display.Set(consoles[session.Station],top+"   /   OBSERVATION RECORDED",session.Current.label,
                        session.Current.record,"Select the destination when you are ready to travel.",
                        session.Index+1<d.steps.Length?"Next station":"Return for debrief",null);break;
                default:
                    int seconds=Mathf.RoundToInt(finished-started);
                    display.Set(consoles[0],top+"   /   DEBRIEF","Exercise complete",
                        $"{d.steps.Length} observations recorded. {session.FirstTry} correct on the first attempt.",
                        message??($"Elapsed {seconds/60}m {seconds%60}s   /   Corrections {session.Corrections}"),
                        "Replay exercise","Next scenario");break;
            }
            Physics.SyncTransforms();
        }

        public void Submit(int index)
        {
            if(!IsReady || loading || index<0 || index>1)return;
            switch(session.Phase)
            {
                case VisitPhase.Briefing:
                    if(index==1){viewingMap=!viewingMap;Return();Show();return;}
                    viewingMap=false;session.Begin();started=Time.unscaledTime;message=null;Return();break;
                case VisitPhase.Inspecting:
                    bool correct=session.Observe(index);
                    visitor.Acknowledge(correct);
                    Inspection.RecordRoute(session.Current.key,correct,session.Current.question+" Selected "+session.Current.options[index]+".");
                    break;
                case VisitPhase.Recorded:
                    if(index!=0)return;
                    session.Continue();
                    if(session.Phase==VisitPhase.Debrief)finished=Time.unscaledTime;
                    Return();break;
                case VisitPhase.Debrief:
                    if(index==1){NextScenario();return;}
                    session.Begin();started=Time.unscaledTime;message=null;Return();break;
            }
            Show();
        }

        public void NextScenario()
        {
            string name=session.Definition.nextScene;
            if(Application.CanStreamedLevelBeLoaded(name))
            {
                loading=true;SceneManager.LoadSceneAsync(name);return;
            }
#if UNITY_EDITOR
            string path="Assets/TatweerXR/ShowcaseV8/Scenes/"+name+".unity";
            if(UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEditor.SceneAsset>(path)!=null)
            {
                loading=true;
                EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));return;
            }
#endif
            message="Include the three Showcase scenes when building the player.";Show();
        }

        // The next surface behind a dismissed card must not activate just because the gaze stayed still.
        public static bool CanDwellAfterDismissal(ref Collider dismissedTarget, Collider currentTarget)
        {
            if (dismissedTarget && dismissedTarget == currentTarget) return false;
            dismissedTarget = null;
            return true;
        }

        void Update()
        {
            if(loading || Inspection==null)return;
            if(!IsReady && !RestorePresentation())return;
            Inspection.Tick();
            if(visitor.HasHeadset!=lastHeadset){lastHeadset=visitor.HasHeadset;Inspection.RefreshTabletPose();Show();}
            if(visitor.ReturnToStation){Return();Show();}
            Ray ray=visitor.Aim;
            bool wasVisible = Inspection.TabletVisible;
            if (Inspection.Input(ray))
            {
                if (wasVisible && !Inspection.TabletVisible && visitor.HasHeadset && !visitor.HasTrackedPointer)
                {
                    Physics.Raycast(ray, out var exposed, 140f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
                    dismissedGazeTarget = exposed.collider;
                }
                display.Hover(-1);
                gazeChoice=-1; gazeTime=0; gazeLatched=false;
                dwellAsset=null; assetDwellTime=0; assetLatched=false;
                return;
            }
            int choice=-1;Vector3 point=ray.GetPoint(3.5f);
            if(Physics.Raycast(ray,out RaycastHit hit,5.5f,Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore))
            {choice=display.Choice(hit.collider);point=hit.point;}
            float consoleDistance=(visitor.view.transform.position-(display.Anchor.position+Vector3.up*1.5f)).sqrMagnitude;
            bool near=consoleDistance<5.5f*5.5f;
            display.Hover(choice);
            bool physical=Physics.Raycast(ray,out var assetHit,140f,Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore);
            if(choice<0 && physical)point=assetHit.point;
            visitor.Highlight(choice>=0||physical,point,near||physical);
            bool gazeOnly = visitor.HasHeadset && !visitor.HasTrackedPointer;
            bool gazeReady = CanDwellAfterDismissal(ref dismissedGazeTarget, gazeOnly ? assetHit.collider : null) && gazeOnly;
            if(gazeReady && choice>=0)
            {
                if(choice!=gazeChoice){gazeChoice=choice;gazeTime=0;gazeLatched=false;}
                gazeTime+=Time.unscaledDeltaTime;
                if(!gazeLatched && gazeTime>1.5f){gazeLatched=true;Submit(choice);return;}
            }
            else{gazeChoice=-1;gazeTime=0;gazeLatched=false;}
            if(gazeReady && choice<0 && physical && !Inspection.TabletVisible)
            {
                if(assetHit.collider!=dwellAsset){dwellAsset=assetHit.collider;assetDwellTime=0;assetLatched=false;}
                assetDwellTime+=Time.unscaledDeltaTime;
                if(assetDwellTime>=1.5f && !assetLatched){assetLatched=true;Inspection.Select(ray);}
            }
            else {dwellAsset=null;assetDwellTime=0;assetLatched=false;}
            if(visitor.Activate&&choice>=0) Submit(choice);
            else if(visitor.Activate)Inspection.Select(ray);
            else if(visitor.Shortcut>=0 && consoleDistance<4.25f*4.25f)
                Submit(visitor.Shortcut);
        }

        void OnGUI(){if(enabled && Inspection!=null)Inspection.DesktopCue();}
        void OnDestroy(){Inspection?.Dispose();display?.Dispose();}
    }
}
