import base64,copy,hashlib,json,pathlib,unittest
from bridge_version_plan import origin_plan,edge_plan
from live_inputs import reader,bundle,UPLOAD_ID
from prepare import parse_form,PINS,NAMES
from probe_receipt import unique
ROOT=pathlib.Path(__file__).resolve().parent.parent/'cross_account'
SOURCES={n:(ROOT/n).read_bytes() for n in ('bridge.mjs','entrypoints.mjs','scoped_preview_probe.mjs')}
BASE={'issuer':'38043b17-545e-4cc9-821e-0e121b74e019','resource':'29a5bf35-bad7-451f-86a3-5793948b1c9c'}
def scope(role):return {'role':role,'challenge_sha256':'a'*64,'public_pin':PINS[role],'not_before':1796820000,'expires':1796820299}
def upstream(role):return 'https://12345678-'+NAMES[role]+'.musitu-revenue-intelligence.workers.dev'
def decoded(p):return {r['name']:base64.b64decode(r['content_base64'],validate=True) for r in p['modules']}
class Plans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read=reader();_,cls.forms=bundle(read('actions/artifacts/'+str(UPLOAD_ID)),read('actions/artifacts/'+str(UPLOAD_ID)+'/zip',True))
    def test_origin_preserves_exact_bindings_and_only_approved_module_changes(self):
        for r in BASE:
            p=origin_plan(r,self.forms,scope(r),SOURCES)
            original=parse_form(*self.forms[r]);m=json.loads(original.pop('metadata')[1],object_pairs_hook=unique)
            self.assertEqual(p['bindings'],m['bindings'])
            self.assertEqual(p['main_module'],r+'_origin_worker.mjs')
            actual=decoded(p);self.assertEqual(set(actual),set(original)|{'scoped_preview_probe.mjs'})
            for name in SOURCES:self.assertEqual(actual[name],SOURCES[name])
            if r=='issuer':self.assertEqual(actual['issuer.mjs'],original['issuer.mjs'][1])
            self.assertIn(b'originProbe(req,env,scope',actual[p['main_module']])
            self.assertNotIn(b'BRIDGE_ENABLED',actual[p['main_module']])
    def test_edge_only_inherits_original_retained_key(self):
        for r,base in BASE.items():
            p=edge_plan(r,base,scope(r),upstream(r),SOURCES);by={x['name']:x for x in p['bindings']}
            self.assertEqual(len(by),6)
            self.assertEqual(by['BRIDGE_SIGNING_PKCS8_B64'],{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'inherit','version_id':base})
            self.assertEqual(by['BRIDGE_ENABLED']['text'],'false')
            self.assertEqual(by['BRIDGE_CUSTODY_PIN']['text'],PINS[r])
            self.assertEqual(by['BRIDGE_UPSTREAM_ORIGIN']['text'],'https://'+NAMES[r]+'.musitu-revenue-intelligence.workers.dev')
            actual=decoded(p);self.assertEqual(set(actual),set(SOURCES)|{'front_worker.mjs'})
            self.assertIn(upstream(r).encode(),actual['front_worker.mjs'])
            self.assertEqual(actual['bridge.mjs'],SOURCES['bridge.mjs'])
    def test_reject_wrong_origin_pin_role_and_lifetime(self):
        for bad in ({**scope('issuer'),'public_pin':'0'*64},{**scope('issuer'),'role':'resource'},{**scope('issuer'),'expires':1796820301},{**scope('issuer'),'challenge_sha256':'not-a-hash'}):
            with self.assertRaises(ValueError):origin_plan('issuer',self.forms,bad,SOURCES)
    def test_reject_wrong_edge_baseline_destination_and_source(self):
        for base,url,src in ((BASE['resource'],upstream('issuer'),SOURCES),(BASE['issuer'],upstream('resource'),SOURCES),(BASE['issuer'],'https://example.invalid',SOURCES),(BASE['issuer'],upstream('issuer'),{**SOURCES,'bridge.mjs':b'changed'})):
            with self.assertRaises(ValueError):edge_plan('issuer',base,scope('issuer'),url,src)
    def test_reject_tampered_original_form(self):
        f=dict(self.forms);raw,ct=f['issuer'];f['issuer']=(raw.replace(b'BRIDGE_ENABLED',b'BRIDGE_ALTERED'),ct)
        with self.assertRaises(ValueError):origin_plan('issuer',f,scope('issuer'),SOURCES)
if __name__=='__main__':unittest.main()
