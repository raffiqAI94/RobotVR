# Asset production, materials and rendering

## Deterministic production
Use a local asset generator with a fixed seed per stable asset ID and variants driven by parameters, not randomized placement each launch. Keep `.blend` masters, recipes, source textures and export manifests. Use bevel/weighted normals where appropriate; separate hero mesh, runtime mesh and simplified collider. Use real dimensions and pivots; validate with a 1 m calibration asset. Check mesh normals, UV0, lightmap UVs, tangent basis, texture orientation and coordinate conversion on actual import. No manual overwrite of existing GUIDs or scene YAML. Avoid accidentally exporting lights/cameras. Reuse modules and instancing for efficiency but break visible repetition.

## Geometry design
Industrial: construct curved pipes with bend radius, flanges, bolt circles, valve bodies, stems, motors, guards, equipment skids, grating, cable trays and structural supports. Route pipes to logical endpoints; never scatter disconnected cylinders. Architecture: assemblies of slabs/walls/doors/window frames/mullions/ceiling elements/services; seams and joins must be credible at eye level. Urban: road junctions and pavers as reusable modules, curbs aligned with edges, poles grounded, parking lines physically consistent. Vegetation: believable branching and layered fronds with low-cost distant LODs. Static vehicles should have credible body shape, wheels, glazing and materials; avoid blocky approximations in foreground. Use optional licensed CC0 assets when procedural versions fail visual review.

## PBR workflow
Maintain one canonical set: baseColor (sRGB), normal (linear/tangent), roughness (linear), metallic (linear), AO (linear), optional height (linear). Unity uses smoothness = 1 - roughness. URP Lit metallic map commonly packs metallic in R and smoothness in A; occlusion is conventionally G. Confirm exact shader/importer channels. HDRP mask convention differs (R metallic, G AO, B detail mask, A smoothness); verify installed version. Use Unity Normal Map import type, linear data textures and correct compression. Never use a Blender procedural node graph as if FBX automatically exports it; bake maps or implement equivalent Unity shader. Starter material generator outputs grayscale PNGs plus packed URP and HDRP maps; it is a seed, not hero material quality. Add details, physically plausible ranges, tile scale in metres, dust masks and varied roughness. Glass needs appropriate transmission/reflection approximations and performance checks. Avoid making all metal fully metallic where painted/coated. Keep AO restrained and avoid double-darkening baked GI.

## Asset budgets (initial, tune from measured baseline)
Hero close-up asset: 2K–4K material set when justified, mesh detail in silhouette and normal-map detail for microgeometry; medium/distant modules 1K–2K or atlas, distant impostors if useful. Use LODGroups with visually checked transition screens, per-platform max sizes, compression and mipmaps. Preserve quality at robot camera height. Do not enforce a universal triangle count; profile actual draw calls, fill rate, material count and memory. Atlas/trim-sheet reuse, decals and GPU instancing help; static batching may increase memory. Prefer well-designed repeatable modules over hundreds of unique low-quality assets.

## Lighting and post
Use current render pipeline first. Set natural daylight direction/sky, bake indirect and static shadows using appropriate Unity lightmapper, ensure nonoverlapping UVs and sufficient texel density. Use mixed lights only where useful; light probes/appropriate probe volumes on moving robots, reflection probes for metal/glass. Validate interior/exterior exposure, light leaks and contact shadows. Tone map neutrally; avoid oversaturated grading, artificial neon, strong bloom, aggressive SSAO, excessive fog, motion blur, DOF and chromatic aberration. Check feature compatibility for installed version/renderer/target. Baked lighting profiles may need separate lightmap data or scenes. Do not enable all graphics features blindly.

## Export and integration
Prefer FBX (built-in importer) or GLB with verified installed importer. Generate texture files separately, map material channels with an Editor importer, assign to renderer slots by manifest IDs. Create prefab variants or visual children, preserving functional parent transforms/scripts/collider contracts. Use Editor APIs, Undo and explicit saves; report modified files and GUID changes. Keep the project original pipeline. Integrator owns scene changes and captures; other agents can generate meshes/textures in isolated directories. No auto-run scripts that edit a production scene on import.

## Starter usage
From kit root with an empty output directory outside Assets:
```bash
python3 starter/materials/generate_pbr.py --out /tmp/uae-pbr-demo --size 256
blender --background --factory-startup --python-exit-code 1 --python starter/blender/generate_industrial_seed.py -- --out /tmp/uae-industrial-demo
```
Run Blender only in a separate process; the script clears only that fresh Blender session and refuses existing output files. Validate exported assets visually, bake/apply textures, generate LOD/colliders and expand into a complete kit. The seed is intentionally not final quality. Never overwrite existing assets with the seed.
