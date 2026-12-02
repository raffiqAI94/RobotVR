using UnityEngine;

namespace TatweerXR.Gitex
{
    public sealed class ProcessMotion : MonoBehaviour
    {
        public enum Joint { Carriage, Quill, Cable, Sock, CoolerFan, VentFan, RadiatorFan, WellGauge,
            IntakeGauge, Drop, Patch, LooseCover, LodgedFabric, RunLamp, StandbyLamp, MisalignedHood, Bridge, Trolley, Glare }
        public Joint joint;
        Vector3 origin, scale;
        Quaternion rest;
        Renderer surface;
        void Awake() { origin=transform.localPosition; scale=transform.localScale; rest=transform.localRotation; surface=GetComponent<Renderer>(); }
        static float Ramp(float from,float to,float t) => Mathf.SmoothStep(0f,1f,Mathf.InverseLerp(from,to,t));
        static float Stroke(float t) => 2.6f*(Ramp(1,6,t)-Ramp(9,14,t));
        static float FanAngle(float t)
        {
            // Integral of a linear spin-down; the rotor holds its final angle at rest.
            float run=Mathf.Min(t,8), coast=Mathf.Clamp(t-8,0,8);
            return 252*(run+coast-coast*coast/16);
        }
        public static float LocalPressure(int sector,float t,bool changed) =>
            sector==1 ? (changed?58f:72f) : Mathf.Lerp(2.4f,changed?6.2f:3.1f,Ramp(4,13,t));
        void Visible(bool value) { if(surface && surface.enabled!=value)surface.enabled=value; }
        void Update()
        {
            float t=GitexClock.TimeSeconds, phase=Mathf.Repeat(t,20); bool changed=GitexClock.Changed;
            switch(joint)
            {
                case Joint.Carriage: transform.localPosition=origin+Vector3.up*Stroke(phase);break;
                case Joint.Cable:
                    float travel=Stroke(phase); transform.localPosition=origin+Vector3.up*travel;
                    transform.localScale=new Vector3(scale.x,scale.y*(1-travel/14f),scale.z);break;
                case Joint.Quill: transform.localRotation=rest*Quaternion.AngleAxis(t*75,Vector3.up);break;
                case Joint.Sock: transform.localRotation=rest*Quaternion.Euler(0,3*Mathf.Sin(t*1.25f),5*Mathf.Sin(t*2.1f));break;
                case Joint.CoolerFan: transform.localRotation=rest*Quaternion.AngleAxis(215*t,Vector3.up);break;
                case Joint.VentFan:
                    float startup=Mathf.Clamp(t-3,0,4);
                    transform.localRotation=rest*Quaternion.AngleAxis(200*(startup*startup/8+Mathf.Max(t-7,0)),Vector3.forward);break;
                case Joint.RadiatorFan: transform.localRotation=rest*Quaternion.AngleAxis(FanAngle(t),Vector3.forward);break;
                case Joint.IntakeGauge:
                case Joint.WellGauge:
                    bool well=joint==Joint.WellGauge;float v=LocalPressure(well?1:5,t,changed);
                    transform.localRotation=rest*Quaternion.AngleAxis(125-250*v/(well?100:10),Vector3.forward);break;
                case Joint.Drop:
                    float fall=Mathf.Repeat(t-2.7f,1.6f);Visible(changed && t>=2.7f && fall<.39f);
                    transform.localPosition=origin-Vector3.up*(4.9f*fall*fall);break;
                case Joint.Patch:
                    Visible(changed && t>=3.08f);float ext=.35f+.65f*Ramp(3,19,t);
                    transform.localScale=Vector3.Scale(scale,new Vector3(ext,1,ext));break;
                case Joint.LooseCover: transform.localPosition=origin+(changed?new Vector3(.07f,.035f,.11f):Vector3.zero);break;
                case Joint.LodgedFabric: Visible(changed);break;
                case Joint.RunLamp: Visible(t<16);break;
                case Joint.StandbyLamp: Visible(t>=16);break;
                case Joint.MisalignedHood:
                    transform.localPosition=origin+(changed?new Vector3(-.055f,.105f,0):Vector3.zero);
                    transform.localRotation=rest*Quaternion.AngleAxis(changed?2.8f:0,Vector3.forward);break;
                case Joint.Bridge: transform.localPosition=origin+Vector3.forward*(9f*(Ramp(1,13,Mathf.Repeat(t,36))-Ramp(19,31,Mathf.Repeat(t,36))));break;
                case Joint.Trolley: transform.localPosition=origin+Vector3.right*(2.5f*(Ramp(11,16,Mathf.Repeat(t,36))-Ramp(27,32,Mathf.Repeat(t,36))));break;
                case Joint.Glare: Visible(GitexClock.Inconclusive);break;
            }
        }
    }
}
