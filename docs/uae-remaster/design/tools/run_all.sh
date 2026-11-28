#!/usr/bin/env bash
# Re-runs the read-only P1 scene analysis. Run it from an empty scratch directory; intermediate JSON/NPY files are written there.
# Reads: the three V8 scenes, ShowcaseV8/Meshes/*.asset, Missions/*.json, LiveOps/Resources/LiveOps/*.json, Captures/baseline/unity/*/nav.json,
#        ~/.local/share/TatweerXR/LiveOps/maps/*.jpg (production overview maps, read only).
# Writes: <cwd>/* intermediates; docs/uae-remaster/design/inventory/*.csv and docs/uae-remaster/design/img/*.png.
# It never writes to Assets/, ProjectSettings/ or the scenes.
set -euo pipefail
T="$(cd "$(dirname "$0")" && pwd)"
P=/data/Raffiq/TatweerXR_Remaster/Assets/TatweerXR/ShowcaseV8/Scenes
for s in ADNOC CivilDefence Police; do python3 "$T/parse_scene.py" "$P/${s}_InspectionV8.unity" "$s.json"; done
python3 "$T/spatial.py"
python3 "$T/occupancy.py"          # approximate walkability, not the NavMesh
python3 "$T/gen_tables.py"         # <site>_replacement_table.md + inventory CSVs
python3 "$T/design_imgs.py"        # img/*.png
python3 "$T/sun.py"                # Abu Dhabi date/time matches for the site suns
