using System;
using System.Collections.Generic;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    public sealed class EquipmentHit
    {
        public Instrument profile;
        public Renderer equipment;
        public Vector3 point;
    }

    // Test original mesh triangles only for renderer bounds crossed by the ray.
    // Scene geometry therefore blocks selection even if a prop has no physics collider.
    public sealed class EquipmentPicker
    {
        sealed class Entry
        {
            internal MeshFilter filter;
            internal Renderer renderer;
            internal Instrument profile;
            internal Renderer primary;
            internal MeshFilter test;      // triangles used for the hit test: the original mesh (remaster proxy) when there is one
            internal bool proxy;           // an original whose look was replaced: invisible, but still picked by its triangles
        }
        sealed class Geometry { internal Vector3[] vertices; internal int[] indices; }
        struct Candidate { internal Entry entry; internal float near; }
        readonly List<Entry> entries = new List<Entry>();
        readonly List<Candidate> candidates = new List<Candidate>();
        readonly Dictionary<Mesh,Geometry> geometry = new Dictionary<Mesh,Geometry>();
        readonly Dictionary<string,Renderer> main = new Dictionary<string,Renderer>();
        readonly Dictionary<string,Entry> fieldPlates = new Dictionary<string,Entry>();

        public EquipmentPicker(Transform district, Instrument[] instruments)
        {
            var profiled = new Dictionary<string,Instrument>();
            foreach(var p in instruments){profiled.Add(p.id,p);if(!string.IsNullOrEmpty(p.plate))profiled.Add(p.plate,p);}
            foreach(var f in district.GetComponentsInChildren<MeshFilter>(true))
            {
                var r=f.GetComponent<Renderer>(); if(!r||!f.sharedMesh)continue;
                // Remaster: an equipment's own original-mesh proxy is tested through its equipment entry, and decorative
                // Scenery is not pickable (selection keeps testing the original triangles, as before the remaster).
                bool isProxy=f.GetComponent<TatweerXR.Remaster.NavProxy>()!=null;
                if(isProxy && f.transform.parent!=district)continue;
                profiled.TryGetValue(f.name,out var p);
                // An upgraded original (person, vehicle) keeps its name and an invisible "<name>.nav" child: still pickable.
                bool upgraded=f.transform.Find(f.name+".nav")!=null;
                if(p==null && !isProxy && !upgraded && f.gameObject.layer==TatweerXR.Remaster.RemasterLayers.Scenery)continue;
                if(p!=null && f.name==p.id)main.Add(p.id,r);
                MeshFilter test=f;
                if(p!=null || upgraded)
                {
                    // Remastered equipment: test its LOD2 visual (same silhouette as what the operator sees, few triangles);
                    // without one, the original mesh kept as its navigation proxy. LOD2 is the LODGroup's last level
                    // (children are named neutrally, never after the parent, so name keywords match only the parent).
                    MeshFilter lodFilter=null;
                    var group=f.GetComponent<LODGroup>();
                    if(group){var lods=group.GetLODs(); if(lods.Length>1 && lods[lods.Length-1].renderers.Length>0 && lods[lods.Length-1].renderers[0]) lodFilter=lods[lods.Length-1].renderers[0].GetComponent<MeshFilter>();}
                    if(!lodFilter){var lod2=f.transform.Find(f.name+"_lod2"); lodFilter=lod2?lod2.GetComponent<MeshFilter>():null;}
                    if(lodFilter && lodFilter.sharedMesh) test=lodFilter;
                    else
                        foreach(var child in f.GetComponentsInChildren<TatweerXR.Remaster.NavProxy>(true))
                        {
                            var proxyFilter=child.GetComponent<MeshFilter>();
                            if(child.transform.parent==f.transform && proxyFilter && proxyFilter.sharedMesh){test=proxyFilter;break;}
                        }
                }
                var entry = new Entry {filter=f, renderer=r, profile=p, test=test, proxy=isProxy};
                if(p==null)
                {
                    string id=f.transform.parent==district
                        ? "VIS-"+f.transform.GetSiblingIndex().ToString("D4")
                        : "VIS-"+f.transform.parent.GetSiblingIndex().ToString("D4")+"."+f.transform.GetSiblingIndex().ToString("D3");
                    entry.profile=new Instrument{id=id,label=f.name.Replace("_"," "),check="Review the visible condition and capture the inspected viewpoint.",prior="Scenery item. Visual findings can be documented.",task="Record visual follow-up."};
                }
                entries.Add(entry);
                // Remastered (upgraded) objects are also hit through their invisible original mesh: a ray along an
                // asset's reported bearing (aimed at a point on the original) must still select it when it passes a
                // gap in the new, more open model (P6 pickdir: V-107's bearing hit the vessel behind it).
                if(p!=null || upgraded)
                {
                    var nav=f.transform.Find(f.name+".nav");
                    var navFilter=nav?nav.GetComponent<MeshFilter>():null; var navRenderer=nav?nav.GetComponent<Renderer>():null;
                    if(navFilter && navFilter.sharedMesh && navRenderer && navFilter!=entry.test)
                        entries.Add(new Entry{filter=f, renderer=navRenderer, profile=entry.profile, test=navFilter, proxy=true, primary=r});
                }
            }
            foreach(var e in entries) if(!e.primary) e.primary=main.TryGetValue(e.profile.id,out var r)?r:e.renderer;
            if(main.Count!=instruments.Length)throw new InvalidOperationException("One or more physical inspection targets are missing.");
        }

        // A freestanding identification plate selects the same instrument as its physical equipment.
        // Its visible triangles participate in the same nearest-surface test as the authored scenery.
        public void RegisterPlate(Instrument instrument, MeshFilter face)
        {
            if (!face || !face.sharedMesh || !main.TryGetValue(instrument.id, out var equipment))
                throw new ArgumentException("Cannot bind the identification plate for " + instrument.id);
            if (fieldPlates.TryGetValue(instrument.id, out var previous))
                entries.Remove(previous);
            var plate = new Entry {
                filter = face, renderer = face.GetComponent<MeshRenderer>(), profile = instrument, primary = equipment, test = face
            };
            entries.Add(plate);
            fieldPlates[instrument.id] = plate;
        }

        public EquipmentHit Pick(Ray ray, float limit)
        {
            candidates.Clear();
            for(int index=0;index<entries.Count;index++)
            {
                var e=entries[index];
                // Unity retains a managed wrapper after destroying its native renderer or filter.
                if(!e.renderer || !e.filter)
                {
                    entries.RemoveAt(index);
                    index--;
                    continue;
                }
                if((e.renderer.enabled || e.proxy) && !e.renderer.isPartOfStaticBatch && e.renderer.gameObject.activeInHierarchy && e.renderer.bounds.IntersectRay(ray,out float t) && t<=limit)
                    candidates.Add(new Candidate{entry=e,near=t});
            }
            candidates.Sort((a,b)=>a.near.CompareTo(b.near));
            Entry best=null;
            foreach(var c in candidates)
            {
                if(c.near>limit)break;
                var tested=c.entry.test?c.entry.test:c.entry.filter;
                var mesh=tested.sharedMesh;
                if(!mesh)continue;
                if(!geometry.TryGetValue(mesh,out var g))
                {
                    if(!mesh.isReadable)continue;
                    g=new Geometry{vertices=mesh.vertices,indices=mesh.triangles};geometry.Add(mesh,g);
                }
                var matrix=tested.transform.worldToLocalMatrix;
                var origin=matrix.MultiplyPoint3x4(ray.origin);var direction=matrix.MultiplyVector(ray.direction);
                var v=g.vertices;var indices=g.indices;
                for(int i=0;i<indices.Length;i+=3)
                {
                    Vector3 a=v[indices[i]], ab=v[indices[i+1]]-a, ac=v[indices[i+2]]-a;
                    var cross=Vector3.Cross(direction,ac);float det=Vector3.Dot(ab,cross);if(Mathf.Abs(det)<1e-9f)continue;
                    var offset=origin-a;float u=Vector3.Dot(offset,cross)/det;if(u<0||u>1)continue;
                    var q=Vector3.Cross(offset,ab);float vv=Vector3.Dot(direction,q)/det;if(vv<0||u+vv>1)continue;
                    float t=Vector3.Dot(ac,q)/det;
                    if(t>.015f && t<limit){limit=t;best=c.entry;}
                }
            }
            return best==null?null:new EquipmentHit{profile=best.profile,equipment=best.primary?best.primary:best.renderer,point=ray.GetPoint(limit)};
        }
    }
}
