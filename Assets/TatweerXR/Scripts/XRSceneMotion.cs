using UnityEngine;
namespace Tatweer.XR
{
    // Small, local animated cues, deliberately not attached to robot motors or actual sensors.
    public sealed class XRSceneMotion : MonoBehaviour
    {
        public bool pulseLight;
        public float pulseHz = 1.5f;
        public bool spin;
        public Vector3 degreesPerSecond = new Vector3(0,90,0);
        private Light effectLight;
        private float defaultIntensity;
        void Awake()
        {
            effectLight=GetComponent<Light>();
            if(effectLight!=null) defaultIntensity=effectLight.intensity;
        }
        void Update()
        {
            if(spin) transform.Rotate(degreesPerSecond*Time.deltaTime,Space.Self);
            if(pulseLight && effectLight!=null)
                effectLight.intensity=defaultIntensity*(.54f+.46f*Mathf.Sin(Time.time*pulseHz*Mathf.PI*2f));
        }
    }
}
