"""Actual authenticated public custody and exact archived Python build; local-only."""
import copy,hashlib,json,os,pathlib,unittest
from resource_payload import build
TMP=pathlib.Path(os.environ['RUNNER_TEMP'])
ROOT=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'revenue-intelligence/qualification'
OBS=json.loads((TMP/'observed-live-custody.json').read_text())
EXPECTED=json.loads((ROOT/'origin_handoff/LIVE-CUSTODY-OBSERVED.json').read_text())
RAW=(TMP/'exact-locked-build.zip').read_bytes()
MODS={n:(ROOT/'cross_account'/n).read_bytes() for n in ('bridge.mjs','entrypoints.mjs','resource_origin_worker.mjs')}
class Candidate(unittest.TestCase):
    def test_actual_non_deployable_payload(self):
        out,files=build(OBS,EXPECTED,RAW,MODS)
        self.assertEqual(out.get('resource_worker'),'musitu-revenue-v2-resource-origin')
        self.assertEqual(out['backend_worker'],'musitu-revenue-v2-resource-backend')
        self.assertEqual(out['authority'],'NONE')
        self.assertIs(out['deployable'],False)
        self.assertIs(out['production_admission'],False)
        self.assertEqual(out['expected_ingress'],{'enabled':False,'previews_enabled':False})
        b={r['name']:r for r in out['resource_metadata']['bindings']}
        self.assertEqual(len(b),8)
        self.assertEqual(b['BRIDGE_ENABLED']['text'],'false')
        self.assertEqual(b['BRIDGE_VERIFY_SPKI_SHA256']['text'],EXPECTED['role_pins']['resource'])
        self.assertEqual(b['MCP_BACKEND']['service'],out['backend_worker'])
        self.assertEqual(b['REVENUE_BRIDGE_DB']['id'],'93133f63-804d-4749-9a5a-684b2d9a19f8')
        self.assertEqual(len([n for n in files if n.startswith('backend/') and not n.endswith('wrangler.toml')]),41)
        self.assertIn('backend/cloudflare_oauth_gateway.py',files)
        self.assertIn('backend/wrangler.toml',files)
        cfg=files['backend/wrangler.toml'].decode()
        self.assertIn('name = "musitu-revenue-v2-resource-backend"',cfg)
        self.assertIn('workers_dev = false',cfg)
        self.assertIn('preview_urls = false',cfg)
        self.assertIn('new_sqlite_classes = ["TenantReviewState"]',cfg)
        self.assertNotIn('staging',cfg)
        self.assertNotIn('[vars]',cfg)
        self.assertFalse(any('probe.py' in n or '/test_' in n or n.startswith('witness/') for n in files))
        self.assertEqual(out['files_sha256'],{n:hashlib.sha256(b).hexdigest() for n,b in sorted(files.items())})
    def test_tampered_archive_and_modules_rejected(self):
        for raw,mods in [(RAW+b'x',MODS),(RAW,{**MODS,'bridge.mjs':MODS['bridge.mjs']+b'x'}),(RAW,{**MODS,'other.mjs':b'x'})]:
            with self.subTest(raw_size=len(raw),modules=list(mods)),self.assertRaises(ValueError):build(OBS,EXPECTED,raw,mods)
    def test_binding_and_receipt_tampering_rejected(self):
        for name,value in [('BRIDGE_ENABLED','true'),('BRIDGE_VERIFY_SPKI_SHA256','0'*64),('MCP_BACKEND','wrong-worker'),('REVENUE_BRIDGE_DB','wrong-db')]:
            o=copy.deepcopy(OBS)
            r=next(x for x in o['disabled_preflight']['origins']['resource']['bindings'] if x['name']==name)
            r['service' if r['type']=='service' else 'id' if r['type']=='d1' else 'text']=value
            with self.subTest(name=name),self.assertRaises(ValueError):build(o,EXPECTED,RAW,MODS)
        o=copy.deepcopy(OBS);o['independent_pin_approval']=True
        with self.assertRaises(ValueError):build(o,EXPECTED,RAW,MODS)
        with self.assertRaises(ValueError):build(OBS,dict(EXPECTED,artifact_id=0),RAW,MODS)
if __name__=='__main__':unittest.main(verbosity=2)
