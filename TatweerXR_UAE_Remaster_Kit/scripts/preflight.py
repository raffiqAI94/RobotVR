#!/usr/bin/env python3
"""Read-only, local Unity project inventory. Avoids credentials and config dumps."""
import argparse, json, shutil, subprocess
from pathlib import Path

def run(args, cwd=None):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=10)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def audit(root):
    root = root.resolve()
    version = root/'ProjectSettings/ProjectVersion.txt'
    if not (version.is_file() and (root/'Assets').is_dir() and (root/'Packages').is_dir()):
        raise ValueError('Not a Unity project root (Assets, Packages, ProjectVersion.txt required)')
    manifest = root/'Packages/manifest.json'
    packages = json.loads(manifest.read_text()).get('dependencies', {}) if manifest.exists() else {}
    # Only package names, never values (private registry credentials can be embedded in URLs).
    names = [n for n in packages if n.startswith(('com.unity.render-pipelines','com.unity.xr','com.unity.inputsystem','com.unity.webrtc'))]
    scenes = sorted(str(p.relative_to(root)) for p in (root/'Assets').rglob('*.unity'))
    editor = version.read_text().splitlines()[0] if version.stat().st_size else 'unknown'
    git = run(['git','rev-parse','--is-inside-work-tree'], root) == 'true'
    status = run(['git','status','--porcelain'], root) if git else None
    return dict(unity_version=editor, relevant_package_names=sorted(names), scenes=scenes,
                git_repository=git, git_dirty=None if status is None else bool(status),
                tools={n:bool(shutil.which(n)) for n in ['git','blender','claude','nvidia-smi','tailscale','Unity','unity']},
                gpu=run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader']),
                limitations=['No active render pipeline or streaming mode inferred from package names.', 'Ignored/untracked essential assets require independent backup review.', 'No network calls, scene edits, live commands or external uploads performed.'])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',required=True,type=Path);a=p.parse_args()
    try: print(json.dumps(audit(a.project),indent=2))
    except (ValueError,OSError) as e: p.exit(1,f'Preflight failed: {e}\n')
if __name__=='__main__': main()
