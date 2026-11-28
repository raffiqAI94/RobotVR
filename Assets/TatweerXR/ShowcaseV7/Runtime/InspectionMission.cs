using System;
using UnityEngine;
using UnityEngine.SceneManagement;
#if UNITY_EDITOR
using UnityEditor.SceneManagement;
#endif

namespace TatweerXR.Showcase7
{
    [DefaultExecutionOrder(10)]
    public sealed class InspectionMission : MonoBehaviour
    {
        public TextAsset exercise;
        public FieldOperator visitor;
        public Transform[] consoles;
        public Transform overviewConsole;
        public Material screenMaterial, textMaterial;
        public Color accent=Color.cyan;
        ScenarioSession session;
        FieldDisplay display;
        float started,finished;
        bool loading, viewingMap, lastHeadset;
        int gazeChoice=-1;
        float gazeTime;
        bool gazeLatched;
        Renderer[] stationLamps;
        readonly MaterialPropertyBlock lampTint=new MaterialPropertyBlock();
        string message;

        void Start()
        {
            var definition=JsonUtility.FromJson<ScenarioDefinition>(exercise.text);
            session=new ScenarioSession(definition);
            if(consoles==null || consoles.Length!=definition.nodes.Length)
                throw new InvalidOperationException("Scenario consoles and route stops do not match.");
            display=new FieldDisplay(screenMaterial,textMaterial,accent);
            stationLamps=new Renderer[consoles.Length];
            for(int i=0;i<consoles.Length;i++)
            {
                var lamp=GameObject.CreatePrimitive(PrimitiveType.Cube);
                lamp.name="Station status bar";lamp.transform.SetParent(consoles[i],false);
                lamp.transform.localPosition=new Vector3(0,2.10f,-.110f);
                lamp.transform.localScale=new Vector3(1.91f,.035f,.024f);
                var collider=lamp.GetComponent<Collider>();collider.enabled=false;Destroy(collider);
                stationLamps[i]=lamp.GetComponent<Renderer>();stationLamps[i].sharedMaterial=screenMaterial;
            }
            Return();Show();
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
                        visitor.HasHeadset?"Trigger selects. B toggles free walk. Left X returns here.":"Click a button or press 1. T returns to the active station.",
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

        void Submit(int index)
        {
            if(loading)return;
            switch(session.Phase)
            {
                case VisitPhase.Briefing:
                    if(index==1){viewingMap=!viewingMap;Return();Show();return;}
                    viewingMap=false;session.Begin();started=Time.unscaledTime;message=null;Return();break;
                case VisitPhase.Inspecting:
                    visitor.Acknowledge(session.Observe(index));break;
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

        void NextScenario()
        {
            string name=session.Definition.nextScene;
            if(Application.CanStreamedLevelBeLoaded(name))
            {
                loading=true;SceneManager.LoadSceneAsync(name);return;
            }
#if UNITY_EDITOR
            string path="Assets/TatweerXR/ShowcaseV7/Scenes/"+name+".unity";
            if(UnityEditor.AssetDatabase.LoadAssetAtPath<UnityEditor.SceneAsset>(path)!=null)
            {
                loading=true;
                EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));return;
            }
#endif
            message="Include the three Showcase scenes when building the player.";Show();
        }

        void Update()
        {
            if(display==null||loading)return;
            if(visitor.HasHeadset!=lastHeadset){lastHeadset=visitor.HasHeadset;Show();}
            if(visitor.ReturnToStation){Return();Show();}
            display.Fit();
            Ray ray=visitor.Aim;int choice=-1;Vector3 point=ray.GetPoint(3.5f);
            if(Physics.Raycast(ray,out RaycastHit hit,5.5f,Physics.DefaultRaycastLayers,QueryTriggerInteraction.Ignore))
            {choice=display.Choice(hit.collider);point=hit.point;}
            bool near=Vector3.Distance(visitor.view.transform.position,display.Anchor.position+Vector3.up*1.5f)<5.5f;
            display.Hover(choice);visitor.Highlight(choice>=0,point,near);
            if(visitor.HasHeadset && !visitor.HasTrackedPointer && choice>=0)
            {
                if(choice!=gazeChoice){gazeChoice=choice;gazeTime=0;gazeLatched=false;}
                gazeTime+=Time.unscaledDeltaTime;
                if(!gazeLatched && gazeTime>1.5f){gazeLatched=true;Submit(choice);return;}
            }
            else{gazeChoice=-1;gazeTime=0;gazeLatched=false;}
            if(visitor.Activate&&choice>=0) Submit(choice);
            else if(visitor.Shortcut>=0 && Vector3.Distance(visitor.view.transform.position,display.Anchor.position+Vector3.up*1.5f)<4.25f)
                Submit(visitor.Shortcut);
        }

        void OnDestroy(){display?.Dispose();}
    }
}
