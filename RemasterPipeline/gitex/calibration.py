"""Run with the project's Blender executable, from this checkout, to regenerate the FBX metre standard."""
from pathlib import Path
import shutil
import sys
import tempfile

checkout = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(checkout / "RemasterPipeline" / "blender"))
import rlib

with tempfile.TemporaryDirectory(prefix="gitex-calibration-") as work:
    rlib.calibration(Path(work))
    target = checkout / "Assets/TatweerXR/Gitex/Editor/Calibration/calibration_1m.fbx"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(work) / "calibration_1m.fbx", target)
    print(f"GITEX Blender metre and three half-metre axis witnesses exported to {target}")
