# Unity integration and safe editing

1. Audit existing editor version, render pipeline, packages, loaded scenes and build profiles. Determine active render pipeline per quality profile and target. Inspect all scene identity contracts, object names/IDs, tags, layers, input, robot coordinates, navmesh, collision and ROS data interface. Preserve original scene GUIDs and meta files; track changes with Git plus approved snapshot of required ignored files. Do not migrate Unity versions/packages without approval.
2. Create a dev checkout outside production with same version/dependencies. Isolate simulator network and disable live command publishers/outputs at actual boundary; do not rely on a UI label. Keep existing production service untouched. Use distinct approved staging endpoint.
3. Build mapping of original renderer asset -> proposed replacement, parent transform, bounds, preserved collider/script references, materials and LOD. Preserve functionality; use non-colliding decorative visual layers where appropriate. Changes to walkable space require navmesh revalidation and explicit review. Verify parent scale and coordinate conversions.
4. Install optional `starter/unity/UaeRemasterAudit.cs` into a new Editor folder only after approval. It creates a read-only inventory of the currently open scene(s); no automatic execution, no scene modifications. Run via Tools > UAE Remaster > Export Open Scene Inventory. Integrate with existing batch scripts, adapt API to actual Unity version, and compile on the workstation. It does not capture visual evidence or prove full functionality.
5. Implement dedicated idempotent import, prefab assembly and scene mapping Editor tools. Make preview/dry-run default. Use actual pipeline shaders and validate map packing. Verify no missing scripts/materials/pink shaders. If asset updates change GUIDs, report and resolve references before saving. Use additive visuals only with approval if scene loading behavior changes.
6. Bake static lighting with GPU graphics initialized; use actual editor or verified batch graphics context. A single Unity process per checkout. Use `-executeMethod` only for implemented static entry points. Avoid `-nographics` for screenshot/light baking; graphics context on Linux must be verified (display/Xorg/other supported setup). Capture actual app views in play mode with safe scene startup, not only scene-view or Blender renders.
7. Preserve build targets and package lockfile. Build test candidate using existing project scripts, not an invented export. Run browser and headset tests as applicable. Publish to staging only with approval.

## Compatibility decision
| Observed path | Strategy |
|---|---|
| Unity Web build in browser | Keep supported pipeline (typically URP/built-in), client GPU constraints; no HDRP conversion. |
| Native Unity on workstation streamed as video | Maintain current pipeline first; test higher render quality and bitrate separately; isolated HDRP A/B only if supported and approved. |
| Native Quest APK | Mobile XR-compatible rendering profile, baked lighting, actual refresh budget; no HDRP. |
| WebXR | Verify secure context and browser support; separate native/client stereo tests. |
| Unknown/mixed | Do not change render pipeline until traced. |

Never equate a successful build with correct runtime visuals or functioning live integration.
