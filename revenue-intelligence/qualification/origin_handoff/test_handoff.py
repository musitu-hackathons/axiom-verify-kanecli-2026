import base64, hashlib, json, subprocess, unittest
from handoff import validate

ROLES = ('issuer', 'resource')
HOSTS = {'issuer': 'revenue-v2-auth', 'resource': 'revenue-v2-stage'}

def encode(obj):
    return json.dumps(obj, sort_keys=True).encode()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def fixture():
    rows = {}
    for role in ROLES:
        private = subprocess.run(['openssl','genpkey','-algorithm','ED25519','-outform','DER'], check=True, capture_output=True).stdout
        pub = subprocess.run(['openssl','pkey','-inform','DER','-pubout','-outform','DER'], input=private, check=True, capture_output=True).stdout
        rows[role] = dict(worker=f'musitu-revenue-v2-{role}-edge', public_origin=f'https://{HOSTS[role]}.mftintelligence.com', upstream_origin=f'https://musitu-revenue-v2-{role}-origin.musitu-revenue-intelligence.workers.dev', spki_b64=base64.b64encode(pub).decode(), spki_sha256=digest(pub), state='DISABLED_INGRESS_CLOSED')
    return {'status':'DISABLED_FRONTS_VERIFIED','roles':rows}

class Handoff(unittest.TestCase):
    def setUp(self):
        self.obj=fixture()
        self.pins={r:self.obj['roles'][r]['spki_sha256'] for r in ROLES}
    def run_validator(self, obj=None, pins=None, expected=None):
        raw=encode(self.obj if obj is None else obj)
        return validate(raw, digest(raw) if expected is None else expected, self.pins if pins is None else pins)
    def test_valid_public_keys_produce_disabled_origin_configuration(self):
        plan=self.run_validator()
        self.assertIsInstance(plan,dict)
        self.assertEqual(set(plan),set(ROLES))
        for r in ROLES:
            self.assertEqual(plan[r]['BRIDGE_ENABLED'],'false')
            self.assertEqual(plan[r]['BRIDGE_VERIFY_SPKI_SHA256'],self.pins[r])
            self.assertEqual(plan[r]['BRIDGE_VERIFY_SPKI_B64'],self.obj['roles'][r]['spki_b64'])
            self.assertNotIn('BRIDGE_SIGNING_PKCS8_B64',plan[r])
    def test_independently_pinned_artifact_and_role_keys_must_match(self):
        with self.assertRaises(ValueError):self.run_validator(expected='0'*64)
        with self.assertRaises(ValueError):self.run_validator(pins={**self.pins,'issuer':'0'*64})
    def test_incomplete_or_unknown_fields_rejected(self):
        self.obj['status']='INCOMPLETE_DO_NOT_RETRY'
        with self.assertRaises(ValueError):self.run_validator()
        self.obj['status']='DISABLED_FRONTS_VERIFIED'
        self.obj['roles']['issuer']['extra']='not permitted'
        with self.assertRaises(ValueError):self.run_validator()
    def test_wrong_destination_and_duplicate_keys_rejected(self):
        row=self.obj['roles']['issuer']; prior=row['upstream_origin']; row['upstream_origin']='https://unrelated.workers.dev'
        with self.assertRaises(ValueError):self.run_validator()
        row['upstream_origin']=prior
        for k in ('spki_b64','spki_sha256'):self.obj['roles']['resource'][k]=row[k]
        with self.assertRaises(ValueError):self.run_validator(pins={r:row['spki_sha256'] for r in ROLES})
    def test_non_spki_der_and_duplicate_json_rejected(self):
        row=self.obj['roles']['issuer']; raw=b'not a public key'; row['spki_b64']=base64.b64encode(raw).decode(); row['spki_sha256']=digest(raw)
        with self.assertRaises(ValueError):self.run_validator(pins={**self.pins,'issuer':digest(raw)})
        raw=b'{"status":"INCOMPLETE_DO_NOT_RETRY",'+encode(fixture())[1:]
        with self.assertRaises(ValueError):validate(raw,digest(raw),self.pins)
if __name__=='__main__':unittest.main()
