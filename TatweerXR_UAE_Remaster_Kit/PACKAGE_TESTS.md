# Package verification

Checks run in the packaging environment:

- Six standard-library unit tests passed: synthetic Unity preflight, installer preview and conflict protection, symlink rejection, evidence checker positive/negative cases, deterministic material map output, scenario and agent/skill structure.
- All Python sources parsed successfully; all JSON files parsed successfully.
- Generated five example 256×256 PBR seed sets (40 PNG maps) using the supplied script; all decoded successfully with Pillow. These are simple procedural starting textures, not realistic final production materials.
- ZIP integrity verified after packaging.

Not run: Blender asset export, Unity C# compilation/editor integration, scene generation, actual Unity rendering, browser/Tailscale streaming, Quest 3, live robot behavior. Blender, Unity and the target project are not available in the packaging environment. The Claude agent must execute and validate those stages on the real workstation. The example evidence ledger intentionally marks every release gate not_run. No visual-quality or runtime-performance claim is made.

Repeat Python tests from the kit root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```
