using UnityEngine;
using UnityEngine.SceneManagement;

namespace Tatweer.XR
{
    /// <summary>
    /// Desktop exhibition overlay. Absolutely no full-screen floating text in the 3D scene.
    /// Uses only UnityEngine's built-in IMGUI (no TMP/UGUI package dependency).
    /// XR mode intentionally hides 2D overlay; in-headset UI needs its own comfort testing.
    /// This is a SYNTHETIC simulation and is clearly identified as such.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class TatweerXRShowcaseOverlay : MonoBehaviour
    {
        public QuestMissionController mission;
        private GUIStyle title, strap, small, tiny, heading, value, subheading;
        private bool stylesMade;
        private readonly Color ink = new Color(0.90f, 0.95f, 0.98f, 1f);
        private readonly Color muted = new Color(0.54f, 0.66f, 0.74f, 1f);
        private readonly Color accent = new Color(0.13f, 0.83f, 0.73f, 1f);

        private void Awake()
        {
            if (mission == null) mission = GetComponent<QuestMissionController>();
        }
        private GUIStyle Style(int size, Color color, FontStyle weight=FontStyle.Normal, TextAnchor align=TextAnchor.MiddleLeft)
        {
            var s = new GUIStyle(GUI.skin.label);
            s.fontSize = size;
            s.normal.textColor = color;
            s.fontStyle = weight;
            s.alignment = align;
            s.wordWrap = false;
            s.clipping = TextClipping.Clip;
            s.padding = new RectOffset(0,0,0,0);
            return s;
        }
        private void MakeStyles()
        {
            title = Style(28, ink, FontStyle.Bold);
            strap = Style(17, muted, FontStyle.Bold);
            small = Style(20, ink);
            tiny = Style(15, muted);
            heading = Style(25, ink, FontStyle.Bold);
            value = Style(21, ink);
            subheading = Style(17, accent, FontStyle.Bold);
            stylesMade = true;
        }
        private static void RectColor(Rect rect, Color c)
        {
            Color old = GUI.color;
            GUI.color = c;
            GUI.DrawTexture(rect, Texture2D.whiteTexture);
            GUI.color = old;
        }
        private static string Short(string s, int max)
        {
            if (string.IsNullOrEmpty(s)) return "—";
            return s.Length > max ? s.Substring(0,max-1) + "…" : s;
        }
        private void OnGUI()
        {
            if (mission == null || mission.IsHeadsetConnected) return;
            if (!stylesMade) MakeStyles();
            float k = Mathf.Min(Screen.width/1600f, Screen.height/900f);
            if (k <= 0.01f) return;
            Matrix4x4 oldMatrix = GUI.matrix;
            GUI.matrix = Matrix4x4.TRS(new Vector3((Screen.width-1600*k)*0.5f, (Screen.height-900*k)*0.5f, 0), Quaternion.identity, new Vector3(k,k,1));
            string scenario = SceneManager.GetActiveScene().name.Replace("_Showcase", "");
            string sector = scenario.ToLowerInvariant().Contains("civil") ? "EMERGENCY RESPONSE" :
                            scenario.ToLowerInvariant().Contains("police") ? "INCIDENT RECONNAISSANCE" : "INDUSTRIAL INSPECTION";
            // A clean translucent header and slim status strip rather than giant physical labels.
            RectColor(new Rect(0,0,1600,95), new Color(.020f,.035f,.054f,.93f));
            RectColor(new Rect(40,19,5,55), accent);
            GUI.Label(new Rect(64,14,490,41),"TATWEER  /  XR",title);
            GUI.Label(new Rect(65,52,660,26),"SPATIAL MISSION INTELLIGENCE",strap);
            GUI.Label(new Rect(955,26,395,32),sector,small);
            RectColor(new Rect(1360,29,10,10),accent);
            GUI.Label(new Rect(1380,22,190,24),"SIMULATION",strap);
            RectColor(new Rect(0,95,1600,1),new Color(.15f,.28f,.33f,.9f));

            // Unobtrusive centre reticle and target identification appear only while pointing.
            float cx = 800f,cy = 440f;
            RectColor(new Rect(cx-13,cy,8,2), accent); RectColor(new Rect(cx+5,cy,8,2),accent);
            RectColor(new Rect(cx,cy-13,2,8), accent); RectColor(new Rect(cx,cy+5,2,8),accent);
            string hover=mission.HoverLabel;
            if (!string.IsNullOrEmpty(hover) && !hover.StartsWith("No object") &&
                !hover.StartsWith("Look at any"))
            {
                RectColor(new Rect(572,472,456,42),new Color(.01f,.035f,.047f,.87f));
                GUI.Label(new Rect(589,478,418,30),Short(hover,42),small);
            }
            if (mission.HasSelection)
            {
                float right = 1193;
                RectColor(new Rect(right,127,377,306),new Color(.020f,.043f,.066f,.96f));
                RectColor(new Rect(right,127,377,3),accent);
                GUI.Label(new Rect(right+23,150,332,27),"SELECTED ASSET",subheading);
                GUI.Label(new Rect(right+23,189,332,58),Short(mission.SelectedAssetName,52),heading);
                GUI.Label(new Rect(right+23,245,332,25),Short(mission.SelectedAssetDetail,44),small);
                GUI.Label(new Rect(right+23,293,340,24),"OBSERVATION  /  SIMULATED",tiny);
                GUI.Label(new Rect(right+23,322,332,24),mission.SelectedWasReported ? "RECORDED" : "NOT YET REPORTED",value);
                RectColor(new Rect(right+23,370,330,1),new Color(.19f,.31f,.38f,.88f));
                GUI.Label(new Rect(right+23,384,330,28),"I  LOG      C  CAPTURE      F  FOCUS",strap);
            }
            RectColor(new Rect(0,831,1600,69),new Color(.015f,.032f,.049f,.94f));
            RectColor(new Rect(0,830,1600,1),new Color(.1f,.26f,.3f,.94f));
            GUI.Label(new Rect(39,846,1180,24),"WASD   MOVE     •     RMB   LOOK     •     SPACE / CTRL   ALTITUDE     •     SCROLL   ZOOM     •     E / CLICK   SELECT",strap);
            GUI.Label(new Rect(1290,848,277,23),"TRAINING / NOT LIVE",tiny);
            // Feedback only appears for important events and never obscures the environment.
            string feedback=mission.OperatorFeedback;
            if (!string.IsNullOrEmpty(feedback) && !feedback.Contains("Simulation ready"))
            {
                RectColor(new Rect(37,770,980,45),new Color(.01f,.037f,.052f,.87f));
                GUI.Label(new Rect(53,777,940,29),Short(feedback,95),small);
            }
            GUI.matrix = oldMatrix;
        }
    }
}
