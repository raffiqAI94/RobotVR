using UnityEngine;

namespace TatweerXR.Showcase8
{
    public sealed class TrainingPlume : MonoBehaviour
    {
        public Material smoke;
        public bool flare;
        void Start()
        {
            if (!smoke) return;
            var ps=gameObject.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main=ps.main;
            main.loop=true;
            main.duration=12;
            main.startLifetime=flare ? 7.5f : 4f;
            main.startSpeed=new ParticleSystem.MinMaxCurve(.2f,.48f);
            main.startSize=flare ? 1.0f : .32f;
            main.startRotation=new ParticleSystem.MinMaxCurve(0,Mathf.PI*2);
            main.maxParticles=100;
            main.simulationSpace=ParticleSystemSimulationSpace.World;
            var emission=ps.emission; emission.rateOverTime=flare ? 8f : 5f;
            var shape=ps.shape;shape.shapeType=ParticleSystemShapeType.Sphere;shape.radius=flare ? .38f : .12f;
            var velocity=ps.velocityOverLifetime;velocity.enabled=true;
            velocity.space=ParticleSystemSimulationSpace.World;velocity.x=flare ? .95f : .20f;velocity.y=flare ? 2.1f : .70f;
            var size=ps.sizeOverLifetime;size.enabled=true;
            size.size=new ParticleSystem.MinMaxCurve(1,AnimationCurve.Linear(0,.5f,1,flare?4.8f:3f));
            var color=ps.colorOverLifetime;color.enabled=true;
            Color c=flare ? new Color(.33f,.32f,.30f) : new Color(.48f,.47f,.43f);
            var gradient=new Gradient();
            gradient.SetKeys(new[]{new GradientColorKey(c,0),new GradientColorKey(c,1)},
                new[]{new GradientAlphaKey(0,0),new GradientAlphaKey(.37f,.15f),new GradientAlphaKey(0,1)});
            color.color=gradient;
            var r=GetComponent<ParticleSystemRenderer>();r.sharedMaterial=smoke;
            r.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;r.receiveShadows=false;
            ps.Simulate(main.startLifetime.constant,true,true,true);ps.Play();
        }
    }
}
