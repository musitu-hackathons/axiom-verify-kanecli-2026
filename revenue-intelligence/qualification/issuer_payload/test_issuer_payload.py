"""Actual pinned source plus synthetic public-only custody fixture."""
import base64,copy,hashlib,json,os,pathlib,unittest
from origin_handoff import verify_handoff
from issuer_payload import build
ROOT=pathlib.Path(os.environ['GITHUB_WORKSPACE'])
SRC=ROOT/'revenue-intelligence/qualification/cross_account'
CANONICAL=ROOT/'canonical-issuer/auth/revenue_v2_oauth_worker.mjs'
MODULES={'bridge.mjs':(SRC/'bridge.mjs').read_bytes(),'entrypoints.mjs':(SRC/'entrypoints.mjs').read_bytes(),'issuer_origin_worker.mjs':(SRC/'issuer_origin_worker.mjs').read_bytes(),'issuer.mjs':CANONICAL.read_bytes()}
def fixture():
    roles={}
    for role,host,byte in [('issuer','auth',1),('resource','stage',2)]:
        der=bytes.fromhex('302a300506032b6570032100')+bytes([byte])*32
        roles[role]={'worker':'musitu-revenue-v2-'+role+'-edge','public_origin':'https://revenue-v2-'+host+'.mftintelligence.com','upstream_origin':'https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev','spki_b64':base64.b64encode(der).decode(),'spki_sha256':hashlib.sha256(der).hexdigest(),'state':'DISABLED_INGRESS_CLOSED'}
    raw=json.dumps({'status':'DISABLED_FRONTS_VERIFIED','roles':roles},sort_keys=True).encode()
    receipt={'run_id':1,'artifact_id':2,'head_sha':'a'*40,'archive_sha256':'b'*64,'manifest_sha256':hashlib.sha256(raw).hexdigest(),'role_pins':{k:v['spki_sha256'] for k,v in roles.items()}}
    plan=verify_handoff(raw,receipt['manifest_sha256'],receipt['role_pins'])
    observed={'classification':'OBSERVED_PUBLIC_CUSTODY_NOT_DEPLOYMENT_AUTHORITY','receipt':receipt,'disabled_preflight':plan,'independent_pin_approval':False}
    return observed,receipt
class Candidate(unittest.TestCase):
    def test_disabled_exact_pinned_payload(self):
        observed,receipt=fixture()
        out=build(observed,receipt,MODULES)
        self.assertEqual(out['authority'],'NONE')
        self.assertIs(out['deployable'],False)
        self.assertIs(out['production_admission'],False)
        self.assertEqual(out['worker'],'musitu-revenue-v2-issuer-origin')
        self.assertEqual(out['expected_ingress'],{'enabled':False,'previews_enabled':False})
        self.assertEqual(out['metadata']['main_module'],'issuer_origin_worker.mjs')
        self.assertEqual(out['metadata']['compatibility_date'],'2026-09-04')
        b={x['name']:x for x in out['metadata']['bindings']}
        self.assertEqual(len(b),8)
        self.assertEqual(b['BRIDGE_ENABLED']['text'],'false')
        self.assertEqual(b['BRIDGE_ROLE']['text'],'issuer')
        self.assertEqual(b['BRIDGE_VERIFY_SPKI_SHA256']['text'],receipt['role_pins']['issuer'])
        self.assertEqual(b['REVENUE_BRIDGE_DB']['id'],b['REVENUE_OAUTH_DB']['id'])
        self.assertEqual(b['REVENUE_OAUTH_DB']['id'],'93133f63-804d-4749-9a5a-684b2d9a19f8')
        self.assertEqual(set(out['module_sha256']),set(MODULES))
        self.assertTrue(all(b['type'] in ('plain_text','d1') for b in out['metadata']['bindings']))
        self.assertNotIn('REVENUE_INTROSPECTION_SECRET_SHA256',b)
        self.assertNotIn('BRIDGE_SIGNING_PKCS8_B64',b)
    def test_module_tamper_or_extra_module_rejected(self):
        observed,receipt=fixture()
        for modules in ({**MODULES,'issuer.mjs':MODULES['issuer.mjs']+b'\n//changed'},{**MODULES,'other.mjs':b'export {}'}, {k:v for k,v in MODULES.items() if k!='bridge.mjs'}):
            with self.subTest(modules=list(modules)),self.assertRaises(ValueError):build(observed,receipt,modules)
    def test_pin_config_and_authority_tampering_rejected(self):
        observed,receipt=fixture()
        for name,value in [('BRIDGE_ENABLED','true'),('BRIDGE_ROLE','resource'),('BRIDGE_PUBLIC_ORIGIN','https://unapproved.invalid'),('BRIDGE_VERIFY_SPKI_SHA256','0'*64),('REVENUE_OAUTH_DB','00000000-0000-0000-0000-000000000000')]:
            o=copy.deepcopy(observed)
            b=next(x for x in o['disabled_preflight']['origins']['issuer']['bindings'] if x['name']==name)
            b['id' if b['type']=='d1' else 'text']=value
            with self.subTest(name=name),self.assertRaises(ValueError):build(o,receipt,MODULES)
        for field in ('deployable','production_admission'):
            o=copy.deepcopy(observed);o['disabled_preflight'][field]=True
            with self.subTest(field=field),self.assertRaises(ValueError):build(o,receipt,MODULES)
        o=copy.deepcopy(observed);o['independent_pin_approval']=True
        with self.assertRaises(ValueError):build(o,receipt,MODULES)
        o=copy.deepcopy(observed);o['disabled_preflight']['origins']['issuer']['bindings'].append({'name':'BRIDGE_SIGNING_PKCS8_B64','type':'secret_text','text':'fixture'})
        with self.assertRaises(ValueError):build(o,receipt,MODULES)
    def test_observed_receipt_not_expected_rejected(self):
        observed,receipt=fixture()
        wrong=dict(receipt,artifact_id=3)
        with self.assertRaises(ValueError):build(observed,wrong,MODULES)
if __name__=='__main__':unittest.main(verbosity=2)
