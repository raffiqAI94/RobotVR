using System.Collections.Generic;
using System.Linq;
using TatweerXR.Remaster;
using TatweerXR.Remaster.EditorTools;
using UnityEngine;
using Object = UnityEngine.Object;

namespace TatweerXR.Gitex.Editor
{
    // Ground wear for the demo sectors with the remaster's decal placer (RemasterScene.PlaceDecals): oil stains, dust,
    // repairs and sand against kerbs. Deterministic (seeded), only on flat ground of the named material, Scenery layer,
    // never in the bake or the navigation build.
    public static partial class GitexPhotoreal
    {
        const string DecalHolder = "GITEX photoreal decals";

        static RemasterScene.DecalSet D(string decal, string ground, float[] area, int count, float[] size, float[] strength = null, bool edge = false, bool axis = false, float[] aspect = null, string[] on = null, int seed = 1)
            => new RemasterScene.DecalSet { decal = decal, ground = ground, area = area, count = count, size = size, strength = strength, edge = edge, axisAligned = axis, aspect = aspect, on = on, seed = seed };

        static RemasterScene.DecalSet[] DecalSets(int n)
        {
            switch (n)
            {
                case 2: case 5:
                {
                    var road = n == 2 ? new[] { -48f, -6f, 16f, 84f } : new[] { -12f, -6f, 56f, 86f };
                    return new[] {
                        D("dirt_decal", "asphalt", road, 28, new[] { 1.5f, 4f }, new[] { .45f, .85f }, seed: n),
                        D("oil_stain", "asphalt", road, 9, new[] { .6f, 1.6f }, new[] { .5f, .9f }, seed: n + 10),
                        D("sand_drift_decal", "asphalt", road, 20, new[] { 2f, 5f }, new[] { .6f, 1f }, edge: true, aspect: new[] { .22f, .4f }, seed: n + 20),
                        D("cracked_asphalt_patch", "asphalt", road, 6, new[] { 1.2f, 3f }, new[] { .7f, 1f }, axis: true, seed: n + 30) };
                }
                case 9:
                {
                    var apron = new[] { -60f, -10f, 60f, 76f };
                    return new[] {
                        D("oil_stain", "concrete", apron, 18, new[] { .8f, 2.4f }, new[] { .45f, .9f }, seed: 9),
                        D("dirt_decal", "concrete", apron, 34, new[] { 2f, 5.5f }, new[] { .35f, .75f }, seed: 19),
                        D("cracked_asphalt_patch", "concrete", apron, 5, new[] { 1.5f, 3f }, new[] { .6f, .9f }, axis: true, seed: 29) };
                }
                case 11:
                {
                    var hall = new[] { -6f, -4f, 10f, 50f };
                    var floors = new[] { "ro_polished_floor", "concrete" };
                    return new[] {
                        D("dirt_decal", "concrete", hall, 12, new[] { 1.5f, 3f }, new[] { .25f, .5f }, on: floors, seed: 11),
                        D("oil_stain", "concrete", new[] { 1.5f, -4f, 7f, 50f }, 5, new[] { .4f, .9f }, new[] { .25f, .5f }, on: floors, seed: 21) };
                }
                case 12:
                {
                    var works = new[] { -8f, -6f, 60f, 70f };
                    return new[] {
                        D("dirt_decal", "concrete", works, 16, new[] { 1.5f, 3.5f }, new[] { .35f, .7f }, seed: 12),
                        D("sand_drift_decal", "concrete", works, 12, new[] { 1.5f, 4f }, new[] { .5f, .9f }, edge: true, aspect: new[] { .22f, .4f }, seed: 22) };
                }
            }
            return new RemasterScene.DecalSet[0];
        }

        static string PlaceSectorDecals(int n, Transform env)
        {
            var old = env.Find(DecalHolder);
            if (old) Object.DestroyImmediate(old.gameObject);
            var sets = DecalSets(n);
            if (sets.Length == 0) return "no decals";
            var group = new GameObject(DecalHolder).transform; group.SetParent(env, false); group.gameObject.layer = RemasterLayers.Scenery;
            // The coastal sectors draw their ground on the Scenery layer: mark it as ground for the placer, then unmark.
            var grounds = new HashSet<string>(sets.SelectMany(s => (s.on != null && s.on.Length > 0) ? s.on : new[] { s.ground }));
            var temp = new List<RemasterGround>();
            foreach (var r in env.GetComponentsInChildren<MeshRenderer>(true))
                if (r.gameObject.layer == RemasterLayers.Scenery && r.enabled && r.sharedMaterials.Any(m => m && grounds.Contains(m.name)) && !r.GetComponentInParent<RemasterGround>())
                    temp.Add(r.gameObject.AddComponent<RemasterGround>());
            var report = new RemasterScene.Report(GitexCatalog.Sectors[n - 1].Id, "photoreal-decals");
            try { RemasterScene.PlaceDecals(new RemasterScene.Plan { site = GitexCatalog.Sectors[n - 1].Id, decals = sets }, env, group, report, true); }
            finally { foreach (var g in temp) if (g) Object.DestroyImmediate(g); }
            int quads = group.GetComponentsInChildren<MeshFilter>().Sum(f => f.sharedMesh ? f.sharedMesh.vertexCount / 4 : 0);
            return quads + " decals in " + group.GetComponentsInChildren<MeshFilter>().Length + " batches (" + report.Errors + " errors, " + report.Warnings + " warnings)";
        }
    }
}
