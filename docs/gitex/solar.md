# Solar PV aisle and row inspection

The Linux player renders the supplied tracker study in the project's PC Universal Render Pipeline. The booth sector uses the same imported geometry, surfaces and lighting. Operator drive and PTZ use the existing Live Ops robot rig. The separately fitted comparison camera is 0.92 m above the ground with a vertical field of view of 68.59559° and native aspect 1024 × 511. Its original image SHA-256 is `141618aa0e58aa257baa79f7c622c4cfe3edc44aa528c00b7bc2286c5b`.

[Original and final standalone frame](../../Captures/gitex/03-solar/final/comparison.jpg) · [First comparison](../../Captures/gitex/03-solar/initial/comparison.jpg) · [Final camera and build record](../../Captures/gitex/03-solar/final/locked.json) · [Final manual comparator export](../../Captures/gitex/03-solar/final/comparator.json) · [Integrated player frame](../../Captures/gitex/player/gitex-03/locked.png)

## Inspection

The presenter can open with “The monitoring desk flagged row PV-R17. Can you photograph the affected module?” The delivery player measured a complete 16.8 m navigation path from the dock to the inspection stop at (4.100, 0.047, 16.340) m. Drive along the aisle to the small fixed sign, park, and compare the neighbouring panels and the normal PTZ capture. In the changed fixture, irregular opaque residue remains on the inner module as reflections move. Save its position and apparent coverage. Close with “Which row and module should the maintenance crew inspect?”

[Normal PTZ](../../Captures/gitex/03-solar/final/ptz-clean.png) · [Changed PTZ](../../Captures/gitex/03-solar/final/ptz-deposit.png) · [Oblique view](../../Captures/gitex/03-solar/final/lateral.png)

## Geometry, motion and material evidence

| Component | Evidence and implementation |
| --- | --- |
| Near module | The study uses the JinkoSolar JKM550–570N-72HL4-BDV family, nominal envelope 2.278 × 1.134 × 0.030 m. The FBX supplies face glass, back, rails, wiring and junctions. Its module, mount and field placement are an exhibit reconstruction. [Catalogue](https://www.jinkosolar.com/uploads/2201212.pdf) |
| Tracking tables | The two articulated rows use the supplied hinge and axis-point pair. In the imported stage the opening hinge is at (1.49, 0.50, −1.20) m and the axis marker is at (0.99, 0.50, −1.30) m. PV-R17 uses the same hinge at z = −18.00 m. Only the tube and mounted assembly rotate. The piles, plinths, sign and cabin remain fixed. Installed form is informed by [RayTracker installation, Msrt10, public-domain release](https://commons.wikimedia.org/wiki/File:RayTracker_Utility_Scale_Solar_Tracker_Installation.JPG). |
| Movement | Each reset establishes the same rest pose. The first eight scenario seconds are stationary. A smooth 1.2° trim then takes 288 scenario seconds, an authored mean rate of 15°/hour. The labelled 24× presenter mode shortens the trim to 12 real seconds. The Unity runtime applies the authoritative simulation time once to both rows. |
| Right landscape bank | Individually restaged rows retain their physical sizes and supports. A source FBX check found zero faces spanning different stage translations among 27,280 field faces and 124,152 fixed support faces. The audit used the supplied binary FBX reimported in Blender 3.0.1. |
| Cabin and gravel | Cabin details, PV glass and galvanized surface swatches originate in the user-supplied local study. The study uses Matterfield photography processed by Jenelle van Heerden for ground albedo and normals. The GITEX overlay uses the same CC0 grain in a deterministic cutout attached to the glass. [Gravel Floor](https://polyhaven.com/a/gravel_floor) · [CC0 terms](https://polyhaven.com/license) |
| Calibration | A 36° exhibit sun shortens the initial right-bank shadow. The solar sky is the study's sky texture. Its UVs cover only the sky. Near terrain, panels, equipment, cabin and all supports use independent geometry. |

## Measured optical pass

A standalone player on the NVIDIA RTX PRO 6000 Blackwell produced the captured frames. The 0.62 m lateral/forward move held lens orientation and height. Opening and closing poses, timestamps, projection matrices, graphics device and build GUID are recorded alongside the PNGs. The manually marked right-front corner moved from (+60.99, +11.09) pixels against the original to (−3.01, +0.27) pixels. The other three final manual picks are within one pixel per axis. The pick positions have approximately one to two pixels of edge uncertainty.

| sRGB patch | Original median | First player | Final optical player |
| --- | --- | --- | --- |
| Foreground PV | 5, 32, 80 | 20, 40, 87 | 20, 38, 86 |
| Aggregate | 182, 167, 158 | 191, 179, 171 | 186, 169, 158 |
| Clear sky | 136, 176, 234 | 133, 173, 231 | 136, 177, 235 |
| Cabin face | 230, 212, 196 | 247, 229, 216 | 225, 208, 198 |

A second pass assigned the right-hand landscape glass a separate anti-reflection treatment while preserving the geometric module positions and sky response. The median of a 44 × 43-pixel right-panel sample changed from clipped white (255, 255, 255) to (35, 64, 119), compared with the original (26, 50, 94). Pixels with all three channels above 225 fell from 1,647 to 124, compared with 13 in the original. Ground-shadow coverage, foreground piles, lower module edge details and the close cell grid still differ. [Coating measurements](../../Captures/gitex/03-solar/final/right-glass.json) · [Earlier player frame](../../Captures/gitex/03-solar/before-coating/locked.png) The integrated player, actual receiver and standalone optical review have separate output folders. The optical test has no connected encoder or headset.

## Reproduce the optical review

Run at the Unity project root on the workstation. Choose a fresh capture directory to preserve earlier evidence. The process opens its own window and exits after writing the four capture PNGs and corresponding JSON records.

```bash
RemasterPipeline/unity/unity-batch.sh TatweerXR.Gitex.Editor.SolarReviewBuild.Build -buildTarget Linux64
DISPLAY=:1 XDG_CONFIG_HOME="$PWD/Staging/xdg" Staging/gitex-solar/player/SolarReview.x86_64 \
  -force-vulkan -screen-fullscreen 0 -screen-width 1024 -screen-height 511 \
  -solarReviewOut "$PWD/Captures/gitex/03-solar/recheck" -logFile "$PWD/Staging/gitex-solar/recheck.log"
```

Load the resulting locked.png for scene 03 in the supplied COMPARE.html. Pick the four corresponding physical features on the actual image, then export the review. The manual picks and swatch rectangles used in the final review remain in the evidence directory.
