import base64
import copy
import hashlib
import json
import unittest
from origin_handoff import verify_handoff

PREFIX=bytes.fromhex('302a300506032b6570032100')
def fixtures():
    roles={}
    for role,host,octet in [('issuer','auth',1),('resource','stage',2)]:
        der=PREFIX+bytes([octet])*32
        roles[role]={'worker':'musitu-revenue-v2-'+role+'-edge','public_origin':'https://revenue-v2-'+host+'.mftintelligence.com','upstream_origin':'https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev','spki_b64':base64.b64encode(der).decode(),'spki_sha256':hashlib.sha256(der).hexdigest(),'state':'DISABLED_INGRESS_CLOSED'}
    return {'status':'DISABLED_FRONTS_VERIFIED','roles':roles}

def encode(obj):return (json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.data=fixtures()
        self.pins={role:r['spki_sha256'] for role,r in self.data['roles'].items()}
    def verify(self,data=None,pins=None):
        raw=encode(self.data if data is None else data)
        return verify_handoff(raw,sha(raw),self.pins if pins is None else pins)
    def test_exact_public_only_disabled_configuration(self):
        out=self.verify()
        self.assertEqual(out['authority'],'NONE')
        self.assertIs(out['production_admission'],False)
        self.assertIs(out['deployable'],False)
        self.assertEqual(set(out['origins']),{'issuer','resource'})
        for role,row in out['origins'].items():
            self.assertEqual(row['worker'],'musitu-revenue-v2-'+role+'-origin')
            b={v['name']:v for v in row['bindings']}
            self.assertEqual(b['BRIDGE_ENABLED']['text'],'false')
            self.assertEqual(b['BRIDGE_ROLE']['text'],role)
            self.assertEqual(b['BRIDGE_VERIFY_SPKI_SHA256']['text'],self.pins[role])
            self.assertEqual(b['BRIDGE_VERIFY_SPKI_B64']['text'],self.data['roles'][role]['spki_b64'])
            self.assertEqual(b['REVENUE_BRIDGE_DB']['id'],'93133f63-804d-4749-9a5a-684b2d9a19f8')
            self.assertNotIn('BRIDGE_SIGNING_PKCS8_B64',b)
            self.assertIs(row['workers_dev'],False)
            self.assertIs(row['previews_enabled'],False)
        issuer={v['name']:v for v in out['origins']['issuer']['bindings']}
        resource={v['name']:v for v in out['origins']['resource']['bindings']}
        self.assertEqual(issuer['REVENUE_OAUTH_DB']['id'],issuer['REVENUE_BRIDGE_DB']['id'])
        self.assertEqual(resource['MCP_BACKEND']['service'],'musitu-revenue-v2-resource-backend')
    def test_reject_unreviewed_artifact(self):
        raw=encode(self.data)
        with self.assertRaises(ValueError):verify_handoff(raw,'0'*64,self.pins)
    def test_reject_swapped_keys_even_with_matching_internal_hashes(self):
        x=copy.deepcopy(self.data)
        for key in ('spki_b64','spki_sha256'):
            x['roles']['issuer'][key],x['roles']['resource'][key]=x['roles']['resource'][key],x['roles']['issuer'][key]
        with self.assertRaises(ValueError):self.verify(x)
    def test_reject_partial_or_unexpected_fields(self):
        for key,val in [('state','UPLOAD_UNCERTAIN'),('public_origin','https://attacker.invalid'),('upstream_origin','https://attacker.workers.dev'),('worker','other'),('private_key','unexpected'),('spki_b64','invalid')]:
            x=copy.deepcopy(self.data);x['roles']['issuer'][key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):self.verify(x)
        x=copy.deepcopy(self.data);x['status']='INCOMPLETE_DO_NOT_RETRY'
        with self.assertRaises(ValueError):self.verify(x)
    def test_reject_duplicate_json_keys(self):
        raw=encode(self.data).replace(b'"status": "DISABLED_FRONTS_VERIFIED"',b'"status": "INCOMPLETE_DO_NOT_RETRY", "status": "DISABLED_FRONTS_VERIFIED"')
        self.assertNotEqual(raw,encode(self.data))
        with self.assertRaises(ValueError):verify_handoff(raw,sha(raw),self.pins)
    def test_reject_equal_keys_and_non_ed25519_der(self):
        x=copy.deepcopy(self.data)
        x['roles']['resource']['spki_b64']=x['roles']['issuer']['spki_b64']
        x['roles']['resource']['spki_sha256']=x['roles']['issuer']['spki_sha256']
        with self.assertRaises(ValueError):self.verify(x,{r:x['roles'][r]['spki_sha256'] for r in x['roles']})
        x=copy.deepcopy(self.data);der=b'not an Ed25519 public key'
        x['roles']['issuer']['spki_b64']=base64.b64encode(der).decode()
        x['roles']['issuer']['spki_sha256']=sha(der)
        with self.assertRaises(ValueError):self.verify(x,{r:x['roles'][r]['spki_sha256'] for r in x['roles']})
    def test_no_independent_role_pins_no_output(self):
        for pins in ({},{'issuer':self.pins['issuer']},{**self.pins,'other':'0'*64},None):
            with self.subTest(pins=pins),self.assertRaises(ValueError):verify_handoff(encode(self.data),sha(encode(self.data)),pins)
