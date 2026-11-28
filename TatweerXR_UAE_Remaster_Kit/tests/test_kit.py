import unittest, tempfile, sys, json, struct, zlib
from pathlib import Path
K=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(K/'scripts'),str(K/'starter/materials')]
from install_templates import install
from preflight import audit
from check_evidence import check
from generate_pbr import generate

def fake_project(p):
    (p/'Assets').mkdir();(p/'Packages').mkdir();(p/'ProjectSettings').mkdir()
    (p/'ProjectSettings/ProjectVersion.txt').write_text('m_EditorVersion: 6000.0.0f1\n')
    (p/'Packages/manifest.json').write_text(json.dumps({'dependencies':{'com.unity.xr.management':'test','private-package':'secret-private-url'}}))
    (p/'Assets/Test.unity').write_text('scene')

class KitTests(unittest.TestCase):
    def test_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);fake_project(p);r=audit(p)
            self.assertEqual(r['scenes'],['Assets/Test.unity']);self.assertNotIn('secret-private-url',json.dumps(r));self.assertIn('com.unity.xr.management',r['relevant_package_names'])
    def test_install_preview_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);fake_project(p);(p/'CLAUDE.md').write_text('existing')
            result=install(p);self.assertFalse((p/'.claude').exists());self.assertIn(('CONFLICT_MERGE_MANUALLY','CLAUDE.md'),result)
            install(p,True);self.assertEqual((p/'CLAUDE.md').read_text(),'existing');self.assertEqual(len(list((p/'.claude/agents').glob('*.md'))),8)
            self.assertTrue(all(s in ('UNCHANGED','CONFLICT_MERGE_MANUALLY') for s,_ in install(p,True)))
    def test_symlink_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);project=p/'project';project.mkdir();fake_project(project);outside=p/'outside';outside.mkdir();(project/'.claude').symlink_to(outside,target_is_directory=True)
            res=install(project,True);self.assertTrue(any(s=='CONFLICT_PATH' for s,_ in res));self.assertFalse(any(outside.iterdir()))
    def test_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);report=p/'evidence.json';data=json.loads((K/'tests/evidence.example.json').read_text());report.write_text(json.dumps(data));self.assertTrue(check(report,p))
            (p/'proof.txt').write_text('synthetic test only');
            for g in data['gates'].values():g.update(status='pass',note='synthetic test',reviewer='test',artifacts=['proof.txt'])
            report.write_text(json.dumps(data));self.assertEqual(check(report,p),[])
            data['gates']['audit']['artifacts']=['../outside.txt'];report.write_text(json.dumps(data));self.assertTrue(check(report,p))
    def test_material_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);a=p/'a';b=p/'b';generate(a,32,42);generate(b,32,42)
            maps=list(a.rglob('*.png'));self.assertEqual(len(maps),40)
            for f in maps:
                raw=f.read_bytes();self.assertEqual(raw,(b/f.relative_to(a)).read_bytes());self.assertEqual(raw[:8],b'\x89PNG\r\n\x1a\n');self.assertEqual(struct.unpack('!II',raw[16:24]),(32,32))
            with self.assertRaises(ValueError):generate(a,32,42)
    def test_specs_and_templates(self):
        scenes=json.loads((K/'specs/scenarios.json').read_text())['scenarios'];self.assertEqual({s['id'] for s in scenes},{'adnoc','civil_defence','police'});self.assertTrue(all(len(s['views'])==6 for s in scenes))
        self.assertEqual(len(list((K/'templates/.claude/skills').glob('*/SKILL.md'))),5)
        for f in list((K/'templates/.claude/agents').glob('*.md'))+list((K/'templates/.claude/skills').glob('*/SKILL.md')):
            self.assertTrue(f.read_text().startswith('---\nname: '));self.assertIn('\ndescription: ',f.read_text())
if __name__=='__main__':unittest.main()
