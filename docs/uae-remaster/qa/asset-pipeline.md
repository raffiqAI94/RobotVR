# P2 asset pipeline: clean double build (blender_rc2)

Generated 2026-11-28 21:02 by `RemasterPipeline/qa/asset-determinism.sh blender_rc2`. Builds: `RemasterPipeline/out/blender_rc2_a` (exit 0), `RemasterPipeline/out/blender_rc2_b` (exit 0); build logs and `_build/build_summary.json` in each. build_all.sh gates: library self-test (calibration 1 m cube), hard limits per recipe (box, diagonal, triangle range, material library, floating parts), UV stretch on LOD0 (> 1 % fails).

Determinism compares `geometry_sha256` per LOD (FBX/.blend files carry timestamps). Unity column compares the build with the manifest synced next to the FBX the scenes use (geometry only: problem lists come from the current build).

| asset | two builds | Unity copy | LOD0/1/2 triangles | problems |
|---|---|---|---|---|
| adnoc.exchanger_e08 | identical | matches | 83412 / 37534 / 15013 | — |
| adnoc.instrument_mast_m01 | identical | matches | 47710 / 21468 / 8587 | — |
| adnoc.pipe_rack_16m | identical | matches | 30628 / 13782 / 5513 | — |
| adnoc.pipe_rack_p203 | identical | matches | 33540 / 15092 / 6037 | — |
| adnoc.pump_skid_p14 | identical | matches | 59916 / 26962 / 10784 | — |
| adnoc.robot_dock_d01 | identical | matches | 45720 / 20574 / 8229 | — |
| adnoc.valve_manifold_v107 | identical | matches | 78304 / 35235 / 14094 | — |
| cd.generator_g02 | identical | matches | 40724 / 18325 / 7329 | — |
| cd.hose_trolley_h4 | identical | matches | 54430 / 24492 / 9796 | — |
| cd.hydrant_h3 | identical | matches | 42708 / 19217 / 7687 | — |
| cd.scba_rack_r2 | identical | matches | 90354 / 40659 / 16263 | — |
| cd.training_tower_t2 | identical | matches | 66406 / 29882 / 11952 | — |
| kit.cable_tray_3m | identical | matches | 4104 / 1846 / 738 | — |
| kit.drain_grate_1m | identical | matches | 944 / 424 / 168 | — |
| kit.eyewash_station | identical | matches | 4942 / 2222 / 889 | — |
| kit.fire_extinguisher_stand | identical | matches | 6424 / 2889 / 1156 | — |
| kit.flood_light_pole_8m | identical | matches | 3620 / 1628 / 650 | — |
| kit.junction_box_stand | identical | matches | 3852 / 1732 / 692 | — |
| kit.local_control_station | identical | matches | 4744 / 2133 / 852 | — |
| kit.manhole_cover_800 | identical | matches | 5304 / 2386 / 954 | — |
| kit.pipe_sleeper_3m | identical | matches | 1084 / 486 / 194 | — |
| kit.platform_stair_small | identical | matches | 9224 / 4150 / 1660 | — |
| kit.safety_bollard | identical | matches | 2866 / 1289 / 514 | — |
| kit.wind_sock_mast | identical | matches | 4402 / 1980 / 791 | — |
| people.rescue_specialist | identical | matches | 33090 / 14889 / 5955 | — |
| people.technician_adnoc | identical | matches | 32046 / 14419 / 5768 | — |
| people.traffic_officer | identical | matches | 27362 / 12311 / 4924 | — |
| po.cordon_barrier_b02 | identical | matches | 50560 / 22752 / 9100 | — |
| po.ev_charger_e3 | identical | matches | 42366 / 19064 / 7624 | — |
| po.lighting_mast_s3 | identical | matches | 40258 / 18116 / 7246 | — |
| veh.aerial_rescue_r01 | identical | matches | 103210 / 46444 / 18577 | — |
| veh.fire_engine_7m | identical | matches | 94608 / 42572 / 17029 | — |
| veh.incident_van_c1 | identical | matches | 86610 / 38974 / 15588 | — |
| veh.patrol_suv_p12 | identical | matches | 88012 / 39604 / 15842 | — |
| veh.sedan_a | identical | matches | 82219 / 36997 / 14799 | — |

**Result: PASS** (35 assets; 0 with a problem)
