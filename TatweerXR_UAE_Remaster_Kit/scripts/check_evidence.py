#!/usr/bin/env python3
"""Check required release-gate records and local evidence paths, not their truth or quality."""
import argparse,json
from pathlib import Path
SPEC=Path(__file__).resolve().parents[1]/'specs/gates.json'

def check(report, root, spec=SPEC):
    root=root.resolve(); errors=[]
    required=json.loads(spec.read_text())['gates']; data=json.loads(report.read_text()); rows=data.get('gates',{})
    for gate in required:
        key=gate['id']; item=rows.get(key,{})
        if item.get('status')!='pass': errors.append(f'{key}: status {item.get("status","missing")} is not pass');continue
        if not isinstance(item.get('note'),str) or not item['note'].strip(): errors.append(f'{key}: missing note')
        if gate.get('reviewer_required') and not str(item.get('reviewer','')).strip(): errors.append(f'{key}: reviewer required')
        paths=item.get('artifacts',[])
        if not isinstance(paths,list) or not paths: errors.append(f'{key}: at least one artifact required');continue
        for rel in paths:
            if not isinstance(rel,str) or not rel or Path(rel).is_absolute(): errors.append(f'{key}: invalid relative artifact path');continue
            f=(root/rel).resolve()
            if not f.is_relative_to(root) or not f.is_file() or not f.stat().st_size: errors.append(f'{key}: missing, empty or outside report root: {rel}')
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True);p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    try: errors=check(a.report,a.root)
    except (OSError,ValueError,TypeError,KeyError) as e:p.exit(1,f'Invalid evidence: {e}\n')
    if errors: p.exit(1,'NOT RELEASE-READY (structural check):\n'+'\n'.join(errors)+'\n')
    print('All gate records and local artifact paths present. Human review of evidence and release approval still required.')
if __name__=='__main__': main()
