# Waterfront, transport and water-treatment sectors

These five fictional sites use metres and a Y-up Unity frame. The local origin and +Z axis define the modelling frame. The simulator places the physical rover at the horizontal reference-camera station, aligns its heading with the reference and snaps its footprint to the dry NavMesh. Positions below use X, Y, Z in metres. The supplied original images set the camera composition. Equipment dimensions come from the cited physical analogues or an explicitly authored stage measurement.

## Inspection and presenter cards

| Site | Opening question | Operator sequence | Closing question |
| --- | --- | --- | --- |
| EXT-04, public waterfront | “Can a crew find a small raised edge from your report?” | Take a wide image with the moored buoy and dry promenade, drive to the EXT-04 plate, park, pivot the PTZ toward the edge and compare the intact and changed condition from two angles. | “What locates the chipped corner, and does the dark edge persist when you move?” |
| AP-B04, released airport service bay | “Is the ground-service item in its marked store?” | Observe the cart train from the released bay. Drive to AP-B04, check the painted chock cradle, compare the loose chock with the stored baseline, then capture the object in relation to the bay. | “Which bay and item should ground operations collect?” |
| Q-04, landside container quay | “What can a coating inspection establish from this lane?” | Hold back from the background transfer, approach Q-04 landside, inspect the side of the casting, then take a context frame and an oblique coating close-up. | “Which berth fixture needs a coating review, and what did the camera actually show?” |
| RO-02, desalination train | “What changed at train RO-02?” | Drive to the C-02 pressure tap, observe the gauge before and after the pressure transient, inspect the coupling and floor over several drip cycles, then retain two frames and their readings. Inspect the fixed dry deposit in the normal run. Use the inconclusive run to rehearse requesting another reading. | “Which train, coupling, units and observation times belong on the ticket?” |
| CL-02, west clarifier sector | “Is the pale patch moving with the bridge?” | Park on the dry perimeter, locate the west plate and level staff, then compare two observations while the bridge moves. Use normal speed for inspection. The SIM time-lapse control can demonstrate the bridge geometry. | “Where should the operator check or sample, and which frame locates the patch?” |

## Motion ledger

| Site | Fixed references | Moving parts and timing at 1× | Inspection state |
| --- | --- | --- | --- |
| EXT-04 | Waterfront blocks, domes, revetment, marker and bollards | The 1.25 m buoy has 0.065 m sinusoidal heave with 4.65 s period, ±1.6° pitch and ±2.8° roll. Its phase is spatially coupled to the water shading. | The changed paving corner rises by up to about 30 mm. The nearby bollard shadow and old joints stay fixed. |
| AP-B04 | Aircraft gear, bridge, apron, store and parked spare tug | The tractor follows a 73.70 m oval with 6 m end radii, two 18 m straights, two 4 s speed ramps, 52 s travel, then 6 s dwell. Four 0.306 m tyres rotate from travelled distance. Two dollies independently align each 2.45 m pintle-to-axle link with the preceding hitch and follow inside the bend. Dolly tyres have 0.23 m radius. | One 0.28 × 0.18 × 0.13 m chock sits either in the store or on the marked bay. |
| Q-04 | Crane portals, vessel, mooring lines, quay and cast bollards | One half-cycle takes 58 s. The spreader descends from 1–7 s, locks at 10 s, lifts during 10–17 s, travels 20 m during 19–29 s, and sets down during 30–36 s. After release the spreader withdraws during 39–45 s. The next half-cycle reverses direction. The cargo is a child of the spreader during the loaded interval. Four rope lengths follow the trolley and spreader. | The changed fixture adds localized bare-metal and rust patches around the marked face. |
| RO-02 | Vessel banks, saddles, return header, salt residue and pump casing | At each simulation time t, the physical needle and readable sensor use 48 + 0.35 sin(0.38t) bar. The changed variant adds a smooth rise of 12 bar between 10 and 28 s. The needle traverses 260° over a 0–80 bar scale. Starting at 13 s, a drop falls once every 1.6 s, visible during 43% of the period. The wet edge grows until 52 s. | Dry salt persists in all variants. Changed adds the wet edge and repeated droplets. Inconclusive introduces a narrow glass reflection over part of the dial. |
| CL-02 | Rim track, perimeter rail, level staff and its basin ID | The bridge, skimmer and onboard handrails rotate at 0.23°/s, about 26.1 minutes per revolution. The 0.24 m traction wheel rotates by the ratio of track radius (8.382 m) to wheel radius. The foam travels less than 0.4 m about a fixed west-side location while the bridge continues separately. | Normal water has no foam patch. Changed shows a localized near-west patch. The 0.060 m authored water-surface elevation stays constant in both runs. |

Each actor evaluates the shared simulation clock directly. Resetting its time reproduces its pose and event phase. For a physical control-room rehearsal, preserve the original stream preset and measure the human visit separately from the automated QA duration.

## Drive surfaces and camera poses

The table records generated dry-floor edges before erosion for the 0.42 m NavMesh agent. A player run writes its actual walkable area, snapped stop and path length to each sector's `nav.json`. The successful player route and its actual path length are taken from the final capture for each row. The XZ stand-off is from the actual parked rover centre to the target. A body-edge clearance is shorter than this centre distance.

| Site | Floor X / Z edges (m) | Parked route (m) | XZ stand-off (m) | PTZ target (m) |
| --- | --- | ---: | ---: | --- |
| EXT-04 | −3.10 to 3.10 / −13 to 15.8 | 11.7 | 2.27 | (1.48, 0.11, 11.00) |
| AP-B04 | −3.10 to 3.10 / −13 to 20 | 8.5 | 2.20 | (1.32, 0.14, 9.73) |
| Q-04 | −2.65 to 3.10 / −13 to 20 | 6.8 | 2.27 | (−2.07, 0.49, 11.66) |
| RO-02 | −3.10 to 1.45 / −13 to 20 | 11.5 | 2.65 | (2.14, 1.36, 10.30) |
| CL-02 | −3.10 to 0.98 / −13 to 20 | 8.4 | 8.73 | (8.900, 0.072, 10.84) |

The matched views use a perspective lens and the original image aspect, with no crop. Their height of 1.458 m comes from the local InspectionRover mesh height of 1.078 m plus the existing sensor mounting distances of 0.28 m and 0.10 m. The robot's local yaw convention and live surround height remain independent of these QA lenses.

| Site | Camera X/Z (m) | Unity yaw / pitch | Vertical FOV | Width × height (px) |
| --- | --- | --- | ---: | --- |
| EXT-04 | 2.001 / −2.608 | −0.133° / −1.581° | 20.353° | 1024 × 510 |
| AP-B04 | −0.367 / −0.765 | 13.874° / −2.469° | 27.882° | 1024 × 510 |
| Q-04 | 2.550 / 3.918 | −28.983° / −11.769° | 61.490° | 1024 × 510 |
| RO-02 | 0.200 / −3.196 | 18.000° / 4.143° | 28.469° | 1024 × 507 |
| CL-02 | 0.510 / 17.266 | 71.234° / 11.804° | 58.353° | 1024 × 511 |

Each pose is saved as a disabled camera in its scene. Twenty named, non-rendering transforms map the supplied landmarks to geometry. The quay vanishing point projects the longitudinal lane direction. The supplied clarifier “left extremity” crosshair falls on the near concrete crest. The corresponding scene marker is on that crest. The “near yellow handrail bend” crosshair in the original falls on the adjacent walkway. Use the closest visible front rail point as a documented visual estimate and check the complete curve separately. A well-projected landmark alone cannot establish the visual quality of the image.

## Physical dimensions and source assets

The physical validator measures prefab-space FBX faces, applied transform, three model-space axis witnesses, a saved box collider and selected vertices of the generated Unity meshes. Regenerate the Blender input with the checkout's Blender executable, then run the Unity method after generating the scenes. The check writes measured values, deviations and pass/fail per feature to `Captures/gitex/physical-dimensions.json`.

```bash
Tools/blender-4.5.17-linux-x64/blender -b -t 1 -P RemasterPipeline/gitex/calibration.py
RemasterPipeline/unity/unity-batch.sh TatweerXR.Gitex.Editor.CoastalCalibration.Validate
```

| Component | Datum, value and evidence class | Use and source |
| --- | --- | --- |
| RO-02 vessel | Opposed outer closure faces, 6.684 m. Published 80S100 dash −6 analogue. | Centre-to-centre saddle spacing is 2.337 m. External ports extend beyond the separately measured vessel body. [Pentair drawing, p. 1](https://www.pentair.com/assets/co-ds-drawing-80s100-coded-model-11041-en.pdf#page=1) |
| RO-02 dial | Outer diameter across front case rim, 0.101 m. Published NS 100 G ½ B analogue. | The reading, face artwork, mounting and event are authored simulation content. [WIKA PM 02.02, p. 8](https://www.wika.com/media/Data-sheets/Pressure/Pressure-gauges/ds_pm0202_en_co.pdf#page=8) |
| CL-02 | 16.764 m nominal diameter on the bridge running track. Published clarifier precedent and authored tread datum. | The model has 0.33 m of concrete kerb across the radial section and a 1.015 m perimeter rail above the scene's floor datum. [City of Corona environmental notice](https://ceqanet.lci.ca.gov/2024020566) |
| AP-B04 aircraft | Tail to nose 37.57 m, wingtip to wingtip 35.80 m, tyre-ground to fin top 11.76 m. Published A320neo analogue. | Fuselage loft, wing outlines, bridge, engine nacelles, glazing and landing gear are original representative geometry. [Airbus technical table, p. 5](https://www.airbus.com/sites/default/files/2025-11/Airbus-A320-Family-Facts-and-Figures-November-2025.pdf#page=5) |
| Q-04 containers | External casting extents. Published 20 ft (6.058 × 2.438 × 2.591 m) and 40 ft high-cube (12.192 × 2.438 × 2.896 m). | The construction includes end posts, corrugations, corner castings and locking rods. [Hapag-Lloyd specification, p. 4](https://www.hapag-lloyd.com/content/dam/website/downloads/local_info/HPL-CONTAINER_SPECIFICATION.pdf#page=4) |
| EXT-04 waterfront | Fictional dome centreline spacing 36.219 m, promenade bollard spacing 4.882 m, chippable slab 0.62 × 0.32 m. Authored. | The generic, public waterfront represents an exterior civil inspection. The plant silhouette and circulation have no surveyed-site basis. |
| AP-B04 tow tractor | Authored kit vehicle with separate 0.306 m tyre pivots. | Local original `vehicle_study/Electric_service_tractor.fbx` in the user's kit. The editor replaces clip motion with the deterministic SIM route. [Goldhofer cargo tractor family, visual precedent](https://www.goldhofer.com/en/cargo-and-pushback/sherpa-e) |
| Q-04 crane | 20 m authored trolley traverse, 0.18 m landside and 3.80 m vessel-side seating datums. | Original modelling and animation. [Liebherr STS crane operation](https://www.liebherr.com/en-int/n/liebherr-container-cranes-delivers-semi-automated-ship-to-shore-container-crane-to-patrick-terminals-brisbane-autostrad-27431-3935641) |

The project already records the sources and licenses of its remaster materials. Procedural equipment, water and animation are authored in this checkout. The sector PNGs, motion clips and photographs remain reference material in the user's local build kit. The player carries the supplied tractor model and existing project materials. [Remaster material license ledger](../uae-remaster/licences.md)

The photographic credits in the supplied kit identify James Grellier's El Prat RO hall, KSB Aktiengesellschaft's Etanorm pump, Annabel's Harelbeke clarifier and Bjoertvedt's Jebel Ali cranes under CC BY-SA 3.0. Oleg Yunakov's Zayed passenger bridge uses CC BY-SA 4.0. Luke Jones / Accretion Disc's San Onofre coastal exterior uses CC BY 2.0. The model generator uses the equipment forms as modelling references. Retain the kit credit files and license links when distributing the photographs.

## Visual review of the polished player

The independent pixel picks in `coastal-visible.json` use top-left coordinates in the final native `locked.png` files. A reviewer used visible outlines and a 25 px coordinate grid. The road's converging paint lines establish its vanishing point. The upper RO closure is partly covered by the train plate, so its visible rim and outlet locate its centre. The coordinate estimates are generally accurate to a few pixels; a broad crown or mechanism can have several plausible centres.

| Site | Comparison with original PNG and photograph | Remaining visible differences |
| --- | --- | --- |
| EXT-04 | The two pale dome crowns, public bollards and band of sea appear in the intended order and positions. The ribs, foreground rocks and wave highlights are visible. The coastal photograph provides the broad dome and shoreline precedent. | The shoreline planting looks sparse, the façades repeat, and the water highlights are more regular than the reference. |
| AP-B04 | The nose tyre contacts the apron and the near intake sits below the wing. The attached bridge has a folded head and real truss depth similar to the Zayed bridge photo. | Terminal panes and window rows are uniform, the aircraft skin lacks service-panel detail, and the visible tractor is prominent in the foreground. |
| Q-04 | The low bollard, flared bow, rigging, trolley and paired crane towers separate against the horizon. Steel members and transverse framing follow the Jebel Ali crane photograph. | The ship is lightly loaded relative to the source image. The prototype cranes have wider foreground members and fewer sheaves, access platforms and port-side details. |
| RO-02 | The four near pressure-housing ends, upper return elbow and pump silhouette are visible. The PTZ resolves the separate mechanical pointer, dial face, train ID, C-02 tag and unit. The genuine RO hall and pump photographs supplied the grouping of racks, supports and coupled motor. | The floor is darker, the end ports have less depth variation and there is less machinery beyond the first train. The second motor-skid correction moved the visible centre from (927, 353) to about (904, 368), within 3 px on both axes of the original (906, 366). The gauge frame crops the floor and requires a separate view for the wet patch. |
| CL-02 | The circular concrete rim, separate pivot housing, truss, fixed rail, water and background treatment works resemble the Harelbeke equipment photo. | The restaged 58.353° camera, the near guard return and the right utility building recover the diagonal foreground and roof corner. The backdrop remains more regular and the software-generated water highlights are broader. The projected circle’s literal leftmost crest and the supplied named “left extremity” point are different places on both images. |

The coarse equipment envelopes and calibration checks run separately from the image comparison. `coastal-motion.json` records 62 Editor-side kinematic probes on the serialized scenes. The normal and changed player images, the sampled live stream, and the representative hypothetical inspection reports are independent evidence.
