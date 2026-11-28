using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.LiveOps
{
    public static class LiveOpsFx
    {
        public static Shader Shader(string name)
        {
            var shader = Resources.Load<Shader>("LiveOps/" + name);
            if (!shader) throw new InvalidOperationException("Live Ops shader missing: " + name);
            return shader;
        }

        public static Material Solid(Color color, Color? emission = null)
        {
            var material = new Material(Shader("Solid")) { hideFlags = HideFlags.HideAndDontSave };
            material.SetColor("_Color", color);
            material.SetColor("_Emission", emission ?? Color.black);
            return material;
        }

        // Corner brackets of a box: the "target lock" drawn around the asset under inspection.
        public static Mesh Brackets(Vector3 size, float thickness)
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            Vector3 half = size * .5f;
            for (int corner = 0; corner < 8; corner++)
            {
                var sign = new Vector3((corner & 1) == 0 ? -1 : 1, (corner & 2) == 0 ? -1 : 1, (corner & 4) == 0 ? -1 : 1);
                var point = Vector3.Scale(half, sign);
                for (int axis = 0; axis < 3; axis++)
                {
                    float arm = Mathf.Min(size[axis] * .28f, .45f);
                    var centre = point; centre[axis] -= sign[axis] * arm * .5f;
                    var extent = Vector3.one * thickness * .5f; extent[axis] = arm * .5f;
                    AddBox(vertices, triangles, centre, extent);
                }
            }
            var mesh = new Mesh { name = "LiveOps target brackets", hideFlags = HideFlags.HideAndDontSave };
            mesh.SetVertices(vertices); mesh.SetTriangles(triangles, 0); mesh.RecalculateBounds();
            return mesh;
        }

        static readonly int[] BoxFaces = { 0,2,1, 1,2,3, 4,5,6, 5,7,6, 0,1,4, 1,5,4, 2,6,3, 3,6,7, 0,4,2, 2,4,6, 1,3,5, 3,7,5 };

        static void AddBox(List<Vector3> vertices, List<int> triangles, Vector3 centre, Vector3 extent)
        {
            int start = vertices.Count;
            for (int i = 0; i < 8; i++)
                vertices.Add(centre + new Vector3((i & 1) == 0 ? -extent.x : extent.x, (i & 2) == 0 ? -extent.y : extent.y, (i & 4) == 0 ? -extent.z : extent.z));
            foreach (int index in BoxFaces) triangles.Add(start + index);
        }
    }

    // Visible and thermal effects of the staged incident. Level 0 is nothing, 1 is fully developed.
    public sealed class IncidentEffects
    {
        readonly GameObject root;
        readonly ParticleSystem smoke, flames;
        readonly Light glow;
        readonly Transform heat;
        readonly float smokeRate, heatPeak;
        public float Level { get; private set; }
        public bool Fire { get; }
        public Vector3 HeatPoint => heat ? heat.position : root.transform.position;

        // Where the plume is in the world (its particles' bounds), once there is enough of it to see.
        public bool PlumeBounds(out Bounds bounds)
        {
            bounds = default;
            if (!smoke || smoke.particleCount < 8) return false;
            bounds = smoke.GetComponent<ParticleSystemRenderer>().bounds;
            return bounds.size.sqrMagnitude > .01f;
        }

        public IncidentEffects(Vector3 position, string kind, RobotCameras cameras)
        {
            bool fire = kind == "fire";
            Fire = fire;
            root = new GameObject("LiveOps incident source");
            root.transform.position = position;
            smokeRate = fire ? 30f : 26f;
            heatPeak = fire ? .9f : .95f;
            Color tone = fire ? new Color(.16f, .16f, .17f) : new Color(.86f, .88f, .90f);
            smoke = Plume(root.transform, "Plume", tone, fire ? .62f : .5f, fire ? 5.5f : 4.2f, fire ? .7f : .5f, fire ? 4.2f : 3.4f, 0);
            if (fire)
            {
                flames = Plume(root.transform, "Flames", new Color(1f, .5f, .12f), .9f, .75f, .42f, .5f, 1);
                var lamp = new GameObject("Fire glow");
                lamp.transform.SetParent(root.transform, false); lamp.transform.localPosition = Vector3.up * .5f;
                glow = lamp.AddComponent<Light>();
                glow.type = LightType.Point; glow.color = new Color(1f, .55f, .2f); glow.range = 9; glow.intensity = 0; glow.shadows = LightShadows.None;
            }
            heat = cameras.AddHeat(position + Vector3.up * .25f, fire ? 1.05f : 1.1f, 0, root.transform);
            Set(0);
        }

        static ParticleSystem Plume(Transform parent, string name, Color tone, float opacity, float lifetime, float size, float growth, float glowAmount)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(parent, false);
            var system = holder.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true; main.duration = 10; main.playOnAwake = false;
            main.startLifetime = new ParticleSystem.MinMaxCurve(lifetime * .75f, lifetime);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.25f, .7f);
            main.startSize = new ParticleSystem.MinMaxCurve(size * .7f, size * 1.2f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            main.maxParticles = 400; main.simulationSpace = ParticleSystemSimulationSpace.World;
            var emission = system.emission; emission.rateOverTime = 0;
            var shape = system.shape; shape.shapeType = ParticleSystemShapeType.Sphere; shape.radius = glowAmount > 0 ? .28f : .2f;
            var velocity = system.velocityOverLifetime; velocity.enabled = true; velocity.space = ParticleSystemSimulationSpace.World;
            velocity.x = new ParticleSystem.MinMaxCurve(.25f, .55f);
            velocity.y = new ParticleSystem.MinMaxCurve(glowAmount > 0 ? 1.3f : .9f, glowAmount > 0 ? 2.2f : 1.6f);
            velocity.z = new ParticleSystem.MinMaxCurve(-.1f, .15f);
            var grow = system.sizeOverLifetime; grow.enabled = true;
            grow.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.Linear(0, glowAmount > 0 ? 1f : .55f, 1, growth));
            var fade = system.colorOverLifetime; fade.enabled = true;
            var gradient = new Gradient();
            Color end = glowAmount > 0 ? new Color(.8f, .12f, .02f) : tone;
            gradient.SetKeys(new[] { new GradientColorKey(tone, 0), new GradientColorKey(end, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(opacity, .14f), new GradientAlphaKey(opacity * .6f, .6f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            var renderer = holder.GetComponent<ParticleSystemRenderer>();
            var material = new Material(LiveOpsFx.Shader("Particle")) { hideFlags = HideFlags.HideAndDontSave };
            material.SetFloat("_Glow", glowAmount);
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off; renderer.receiveShadows = false;
            renderer.sortingFudge = glowAmount > 0 ? -1 : 0;
            system.Play();
            return system;
        }

        public void Set(float level)
        {
            Level = Mathf.Clamp01(level);
            var emission = smoke.emission; emission.rateOverTime = smokeRate * Level;
            if (flames)
            {
                var burn = flames.emission; burn.rateOverTime = 46f * Mathf.Clamp01((Level - .45f) * 2.2f);
            }
            if (glow) glow.intensity = Mathf.Clamp01((Level - .45f) * 2.2f) * (2.6f + Mathf.PerlinNoise(Time.time * 9f, 0) * 1.8f);
            RobotCameras.SetHeat(heat, heatPeak * Mathf.Sqrt(Level));
        }

        public void Dispose()
        {
            if (root) UnityEngine.Object.Destroy(root);
        }
    }
}
