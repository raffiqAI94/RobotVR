using UnityEngine;

namespace TatweerXR.Gitex
{
    // All actors are derived from one elapsed simulation time. No animation accumulators survive a reset.
    public sealed class CoastalMotion : MonoBehaviour
    {
        public int sector;
        public Transform needle, drop, stain, glare, changedPart, normalPart;
        public Transform buoy, bridge, wheel, foam, tractor, trolley, spreader, cargo;
        public Transform[] dollies, rollingWheels, hoistLines;
        public Quaternion[] initialWheelRotations;
        public Vector3 foamOrigin;
        public static float PressureBar(float t, bool changed)
        {
            float f=changed ? Mathf.SmoothStep(0,1,Mathf.InverseLerp(10,28,t)) : 0;
            return 48+12*f+.35f*Mathf.Sin(t*.38f);
        }
        void LateUpdate()
        {
            float t=GitexClock.TimeSeconds;
            bool changed=GitexClock.Changed;
            Shader.SetGlobalFloat("_GitexWaterTime",t);
            if(changedPart) changedPart.gameObject.SetActive(changed);
            if(normalPart) normalPart.gameObject.SetActive(!changed);
            switch(sector) {
                case 8:
                    float phi=t*1.35f+buoy.localPosition.z*.38f+buoy.localPosition.x*.16f;
                    var p=buoy.localPosition;p.y=.17f+.065f*Mathf.Sin(phi);buoy.localPosition=p;
                    buoy.localRotation=Quaternion.Euler(1.6f*Mathf.Sin(phi+.4f),0,2.8f*Mathf.Cos(phi));break;
                case 9: UpdateTrain(t);break;
                case 10: UpdateCrane(t);break;
                case 11:
                    needle.localRotation=Quaternion.Euler(0,0,130-260*PressureBar(t,changed)/80f);
                    bool leaking=changed && t>=13;
                    float phase=Mathf.Repeat((t-13)/1.6f,1);
                    drop.gameObject.SetActive(leaking && phase<.43f);
                    var pos=drop.localPosition;pos.y=Mathf.Lerp(.92f,.082f,Mathf.Pow(phase/.43f,2));drop.localPosition=pos;
                    stain.gameObject.SetActive(leaking);
                    float growth=Mathf.SmoothStep(.2f,1,Mathf.InverseLerp(13,52,t));
                    stain.localScale=new Vector3(growth,1,growth);
                    glare.gameObject.SetActive(GitexClock.Inconclusive);
                    break;
                case 12:
                    float angle=t*.23f;
                    bridge.localRotation=Quaternion.Euler(0,angle,0);
                    wheel.localRotation=Quaternion.Euler(-angle*8.382f/.24f,0,0);
                    foam.gameObject.SetActive(changed);
                    foam.localPosition=foamOrigin+new Vector3(.16f*Mathf.Sin(t*.12f),0,.35f*Mathf.Sin(t*.08f));
                    break;
            }
        }
        // A closed service-lane oval with 6 m end radii. Acceleration, dwell and deceleration are analytic.
        const float Radius=6, Straight=18, Circuit=2*Straight+2*Mathf.PI*Radius;
        static float Travel(float t)
        {
            const float run=52;
            float q=Mathf.Repeat(t,run+6);
            if(q>run) return Circuit;
            const float ramp=4;
            float v=Circuit/(run-ramp);
            if(q<ramp) return .5f*v*q*q/ramp;
            if(q>run-ramp) return Circuit-.5f*v*(run-q)*(run-q)/ramp;
            return v*(q-ramp*.5f);
        }
        static Vector3 Lane(float d)
        {
            d=Mathf.Repeat(d,Circuit);
            if(d<Straight) return new Vector3(-12+d,0,16);
            d-=Straight;
            if(d<Mathf.PI*Radius) {float a=d/Radius;return new Vector3(6+Radius*Mathf.Sin(a),0,22-Radius*Mathf.Cos(a));}
            d-=Mathf.PI*Radius;
            if(d<Straight) return new Vector3(6-d,0,28);
            float b=(d-Straight)/Radius;
            return new Vector3(-12-Radius*Mathf.Sin(b),0,22+Radius*Mathf.Cos(b));
        }
        static void Pose(Transform part,Vector3 axle,Vector3 hitch)
        {
            part.localPosition=axle;
            part.localRotation=Quaternion.LookRotation((hitch-axle).normalized,Vector3.up);
        }
        void UpdateTrain(float t)
        {
            float d=Travel(t)+4;
            Pose(tractor,Lane(d),Lane(d+.04f));
            Vector3 hitch=tractor.localPosition-tractor.forward*1.38f;
            float back=1.38f;
            for(int i=0;i<dollies.Length;i++){
                back+=2.45f;
                var from=Lane(d-back);
                var direction=(hitch-from).normalized;
                var axle=hitch-direction*2.45f;
                Pose(dollies[i],axle,hitch);
                hitch=axle-direction*1.14f;back+=1.14f;
            }
            for(int i=0;i<rollingWheels.Length;i++)
                rollingWheels[i].localRotation=initialWheelRotations[i]*Quaternion.AngleAxis(d/(i<4?.306f:.23f)*Mathf.Rad2Deg,Vector3.right);
        }
        static float Ease(float t,float a,float b)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,t));
        void UpdateCrane(float time)
        {
            float t=Mathf.Repeat(time,58);
            bool reverse=Mathf.FloorToInt(time/58)%2!=0;
            float start=reverse?-22f:-2f,end=reverse?-2f:-22f;
            float x=Mathf.Lerp(start,end,Ease(t,19,29));
            float startDeck=reverse?3.80f:.18f,endDeck=reverse?.18f:3.80f;
            float low=startDeck+2.591f,dropTo=endDeck+2.591f,high=10;
            float bottom=high+(low-high)*Ease(t,1,7)+(high-low)*Ease(t,10,17)+(dropTo-high)*Ease(t,30,36)+(high-dropTo)*Ease(t,39,45);
            trolley.localPosition=new Vector3(x,17.55f,0);
            spreader.localPosition=new Vector3(x,bottom,0);
            foreach(var line in hoistLines) {
                var p=line.localPosition;p.x=x+Mathf.Sign(p.z)*.78f;p.y=(17.45f+bottom+.23f)/2;line.localPosition=p;
                line.localScale=new Vector3(1,17.45f-bottom-.23f,1);
            }
            // The return trip reverses the complete loaded cycle. Each end is supported throughout the dwell.
            float loadX=t<10?start:t<=36?x:end;
            float loadY=t<10?startDeck:t<=36?bottom-2.591f:endDeck;
            var parent=(t>=10 && t<36)?spreader:spreader.parent;
            if(cargo.parent!=parent)cargo.SetParent(parent,true);
            cargo.position=spreader.parent.TransformPoint(new Vector3(loadX,loadY,0));
        }
    }
}
