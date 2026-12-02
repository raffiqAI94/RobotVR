using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace TatweerXR.Gitex.Editor
{
    internal static class CoastalMotionChecks
    {
        [Serializable] class Probe {public int sector;public string condition,assertion;public float expected,observed,tolerance,time;public bool pass;}
        [Serializable] class Trace {public string unity,testSurface;public Probe[] samples;public bool pass;}
        public static void Verify()
        {
            var rows=new List<Probe>();
            foreach(int sector in new[]{8,9,10,11,12}) {
                string path=GitexCatalog.ScenesPath+"Gitex"+sector.ToString("00")+"_InspectionV8.unity";
                var scene=EditorSceneManager.OpenPreviewScene(path);
                try {
                    var a=scene.GetRootGameObjects().SelectMany(g=>g.GetComponentsInChildren<CoastalMotion>(true)).Single();
                    // The editor does not dispatch frame messages to a preview scene. Call the actor method directly.
                    var advance=(Action)typeof(CoastalMotion).GetMethod("LateUpdate",BindingFlags.Instance|BindingFlags.NonPublic).CreateDelegate(typeof(Action),a);
                    void Sample(float t,string variant="changed"){
                        GitexClock.Reset(variant);GitexClock.Advance(t);advance();
                    }
                    void Test(string name,float measured,float expected,float tol=.001f) =>
                        rows.Add(new Probe{sector=sector,time=GitexClock.TimeSeconds,condition=GitexClock.Variant,assertion=name,observed=measured,expected=expected,tolerance=tol,pass=Mathf.Abs(measured-expected)<=tol});
                    void PoseReset(Transform target){
                        Sample(19);var point=target.position;var rot=target.rotation;
                        Sample(37);Sample(19);Test("Reset position deviation (m)",Vector3.Distance(point,target.position),0);
                        Test("Reset rotation deviation (degrees)",Quaternion.Angle(rot,target.rotation),0,.06f);
                    }
                    switch(sector) {
                        case 8:
                            Sample(0,"normal");Test("Intact pavement visible",a.normalPart.gameObject.activeSelf?1:0,1);
                            Sample(3);Test("Raised pavement visible",a.changedPart.gameObject.activeSelf?1:0,1);
                            float phi=3*1.35f+a.buoy.localPosition.z*.38f+a.buoy.localPosition.x*.16f;
                            Test("Buoy heave at recorded phase (m)",a.buoy.localPosition.y,.17f+.065f*Mathf.Sin(phi));
                            PoseReset(a.buoy);break;
                        case 9:
                            foreach(float t in new[]{0f,12,20,39,54}){
                                Sample(t);Vector3 hitch=a.tractor.position-a.tractor.forward*1.38f;
                                foreach(var dolly in a.dollies){
                                    Test("Pintle to preceding hitch gap (m)",Vector3.Distance(hitch,dolly.position+dolly.forward*2.45f),0);
                                    hitch=dolly.position-dolly.forward*1.14f;
                                }
                            }
                            Sample(53);var parked=a.tractor.position;Sample(57);Test("Dwell movement (m)",Vector3.Distance(parked,a.tractor.position),0);
                            PoseReset(a.tractor);break;
                        case 10:
                            foreach(float t in new[]{0f,8,15,25,36,49,58,73,99,114}){
                                Sample(t);float phase=t%58;bool carried=phase>=10 && phase<36;
                                Test("Cargo coupled to spreader",a.cargo.parent==a.spreader?1:0,carried?1:0);
                                if(carried)Test("Container casting height to spreader (m)",a.spreader.position.y-a.cargo.position.y,2.591f);
                                else{
                                    bool shore=(t<58)==(phase<10);Test("Supported container base datum (m)",a.cargo.position.y,shore?.18f:3.80f);
                                }
                            }
                            PoseReset(a.cargo);break;
                        case 11:
                            foreach(float t in new[]{0f,10,14,19,28,54}){
                                Sample(t);float yaw=Mathf.Atan2(a.needle.up.x,a.needle.up.y)*Mathf.Rad2Deg;
                                float decoded=(yaw+130)*80/260;
                                Test("Physical needle position decoded to bar",decoded,CoastalMotion.PressureBar(t,true),.002f);
                                Test("Wet edge visible",a.stain.gameObject.activeSelf?1:0,t>=13?1:0);
                            }
                            Sample(52,"normal");Test("Normal floor dry",a.stain.gameObject.activeSelf?1:0,0);
                            Sample(52,"inconclusive");Test("Optical glare in place",a.glare.gameObject.activeSelf?1:0,1);
                            PoseReset(a.needle);break;
                        case 12:
                            Sample(49);Test("Bridge rotation (degrees)",a.bridge.localEulerAngles.y,49*.23f,.01f);
                            Test("Wheel radius vector (m)",Vector2.Distance(new Vector2(a.wheel.position.x,a.wheel.position.z),new Vector2(a.bridge.position.x,a.bridge.position.z)),8.382f,.001f);
                            Sample(5,"normal");Test("Normal water shows foam",a.foam.gameObject.activeSelf?1:0,0);
                            Sample(5);Test("Changed water shows foam",a.foam.gameObject.activeSelf?1:0,1);PoseReset(a.bridge);break;
                    }
                }finally{EditorSceneManager.ClosePreviewScene(scene);}
            }
            var trace=new Trace{unity=Application.unityVersion,testSurface="Unity Editor, serialized scene actors evaluated against explicit SIM clock; kinematic checks",samples=rows.ToArray(),pass=rows.All(row=>row.pass)};
            File.WriteAllText("Captures/gitex/coastal-motion.json",JsonUtility.ToJson(trace,true)+"\n");
            if(!trace.pass)throw new InvalidOperationException("Coastal actor probes failed: "+string.Join(", ",rows.Where(row=>!row.pass).Select(row=>row.sector+"/"+row.assertion)));
        }
    }
}
