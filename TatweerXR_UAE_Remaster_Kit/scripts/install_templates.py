#!/usr/bin/env python3
"""Preview or exclusively create project instructions; never overwrite or follow symlinks."""
import argparse, os, shutil
from pathlib import Path

TEMPLATES=Path(__file__).resolve().parents[1]/'templates'

def install(root, apply=False, source=TEMPLATES):
    root=root.resolve()
    if not ((root/'Assets').is_dir() and (root/'ProjectSettings/ProjectVersion.txt').is_file() and (root/'Packages').is_dir()):
        raise ValueError('Specify the existing Unity project root.')
    results=[]
    for src in sorted(source.rglob('*')):
        if not src.is_file() or src.is_symlink(): continue
        rel=src.relative_to(source); dst=root/rel
        # Existing symbolic link anywhere in the path is an explicit conflict.
        parts=[root.joinpath(*rel.parts[:i]) for i in range(1,len(rel.parts)+1)]
        if any(x.is_symlink() for x in parts) or any(x.exists() and not x.is_dir() for x in parts[:-1]):
            results.append(('CONFLICT_PATH',str(rel)));continue
        if dst.exists():
            same=dst.is_file() and dst.read_bytes()==src.read_bytes()
            results.append(('UNCHANGED' if same else 'CONFLICT_MERGE_MANUALLY',str(rel)));continue
        if not apply:
            results.append(('WOULD_CREATE',str(rel)));continue
        dst.parent.mkdir(parents=True,exist_ok=True)
        try:
            # O_EXCL ensures an existing destination is never overwritten.
            fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o644)
            with os.fdopen(fd,'wb') as f: f.write(src.read_bytes())
            results.append(('CREATED',str(rel)))
        except FileExistsError:
            results.append(('CONFLICT_MERGE_MANUALLY',str(rel)))
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',required=True,type=Path);p.add_argument('--apply',action='store_true');a=p.parse_args()
    try:
        for status,name in install(a.project,a.apply): print(f'{status:26} {name}')
        print('Review conflicts manually; existing files were not replaced.')
    except (OSError,ValueError) as e:p.exit(1,f'Installation failed: {e}\n')
if __name__=='__main__':main()
