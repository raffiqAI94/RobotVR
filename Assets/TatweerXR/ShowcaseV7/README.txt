TatweerXR Showcase v7
Three editable VR field exercises for Unity 6.3 URP

Open a scene

1. Open the existing TatweerXR Universal Render Pipeline project and exit Play Mode.
2. In Assets > Import Package > Custom Package, select TatweerXR_Showcase_v7.unitypackage. Keep the package contents selected and choose Import.
3. Choose Tatweer XR > Showcase v7 > Open refinery, Open rescue station, or Open traffic district. Press Play. The visitor starts at a physical briefing console.
4. Choose View site model to study the route on the relief table, or Begin exercise to visit the first station. Read the local equipment or markings, choose an observation, then select the next destination. The debrief shows elapsed time, corrections and first-attempt results. Next scenario advances to the following district.

The three districts

ADNOC — Process inspection. Inspect a flanged valve manifold, an elevated pipe gallery and a storage tank. Look for the gauge pressure, support reference and vessel identification plate. Around the route are distillation towers, exchanger trains, storage spheres, a control gallery, an inspection rover and a flare stack.

Civil Defence — Rescue readiness. Visit the aerial appliance, hydrant and generator. Identify the deployed unit, marked water point and active status lamp. The district includes a four-bay rescue hall, aerial ladder, breathing-apparatus rack, hose trolleys, drill tower and rescue personnel.

Abu Dhabi Police — Traffic incident survey. Record a patrol call sign, incident vehicle finish and cordon reference. Explore the traffic operations building, electric patrol SUV, incident command van, pedestrian crossings, charging points, mobility pavilion and skyline.

These are fictional demonstration layouts inspired by the user's refinery reference and Abu Dhabi civic environments. The exercises use simulated readings and example unit identifiers.

Controls

Quest controllers — Aim with the right controller and squeeze the trigger. The left controller takes over if it is the only tracked hand. Select the next destination to teleport. Move the right stick sideways for a 30-degree snap turn. Left X returns to the active console. Right B toggles smooth walking with the left stick. With only the headset tracked, looking at an answer for 1.5 seconds selects it.

Desktop — Click an answer or use 1 and 2 at the active console. Hold the right mouse button to look. WASD moves, Shift moves faster, and T returns to the current station. O toggles a desktop-only aerial camera. E selects at the centre of the view.

Build and validate

Use Tatweer XR > Showcase v7 > Validate scenes and exercises to check the imported references, mesh and material slots, targets and both success and correction paths. Results appear in the Unity Console.

For a Quest player, use an Android build profile with the Android build module installed. Use the host project's URP asset, OpenXR loader and Touch controller interaction profile. Select APK in the Android build profile for direct headset installation. Choose Tatweer XR > Showcase v7 > Build all three scenes for active target, then choose an output path. This menu includes all three showcase scenes and runs the built-in validation. It also supports Windows 64-bit and Linux 64-bit desktop targets.

Scene and exercise editing

The Scenes folder contains the three native Unity scenes. Their shared native meshes, URP materials, textures, skies, and authored reflections are editable in the project. Mission text and answer choices are in Missions. If you move a console, update its landing position in the corresponding mission file. The steps' key values match named equipment objects in the scene.

The route uses large physical buttons, explicit teleport choices and optional free walking. Distant decorative assets use lower-detail meshes. The runtime samples frame timing to adjust switching distance and the shadow load on distant assets. Physics geometry and exercise targets stay in place when quality changes.

If your project already contains the generated v5 Premium scenes and reporting rig, Create separate v5 reporting scenes imports that rig into separate copies of the new environments. This optional workflow uses the existing nine v5 asset IDs and defaults to simulation mode. The standard v7 build menu uses the guided v7 exercises.

Previews and verification

The JPEGs in Previews are offline Blender renders of the authored meshes, materials and layouts. Desktop and headset lighting depend on the project's URP settings. Animated effects and interactive console text run in Unity Play Mode.

Package assembly checked native asset references, mesh buffers, index ranges, material slots, mission targets, sightlines and landing clearances. Unity Editor compilation, Android player generation and device frame-time measurements require the target installation. This distribution is an editable Unity package.

The daylight skies and reflection lighting use derivatives of the CC0 sunrise and sunset panoramas by Greg Zaal, Poly Haven, distributed with Blender. The landscapes, scene layouts, equipment, vehicle artwork and training signage were created for TatweerXR, including geometry carried forward from the earlier environments.
