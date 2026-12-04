import asyncio, hashlib, json, sqlite3, unittest, subprocess, base64
from contextlib import closing
from unittest.mock import patch
import test_trust_boundary as rt
from cloudflare_port import PortableBoundary,export_state,load_state,public_der,bearer_ok
from recovery_anchor import fingerprint_db

class PortableTests(unittest.TestCase):
    setUpClass=classmethod(rt.TrustTests.setUpClass.__func__)
    tearDownClass=classmethod(rt.TrustTests.tearDownClass.__func__)
    setUp=rt.TrustTests.setUp
    sign=rt.TrustTests.sign
    def setUp(self):
        rt.TrustTests.setUp(self)
        with closing(sqlite3.connect(self.db)) as db:
            self.body=export_state(db,'seller-test',self.pin)
            self.anchor=fingerprint_db(db,stream='seller-test',signer=self.pin)
        self.pem=self.public.read_bytes()
    async def crypto(self,der,msg,sig):
        # Node's actual Web Crypto, not a Cloudflare execution claim.
        code="const [k,m,s]=JSON.parse(require('fs').readFileSync(0,'utf8')).map(x=>Buffer.from(x,'base64'));(async()=>{const key=await crypto.subtle.importKey('spki',k,'Ed25519',false,['verify']);console.log(await crypto.subtle.verify('Ed25519',key,s,m))})().catch(()=>process.exit(2))"
        p=subprocess.run(['node','-e',code],input=json.dumps([base64.b64encode(x).decode() for x in (der,msg,sig)]),text=True,capture_output=True,check=True)
        return p.stdout.strip()=='true'
    async def witness(self,before,after):
        if self.anchor!=before or after[1]<before[1]:return False
        self.anchor=after;return True
    def commit(self,before,after):
        if self.body!=before:return False
        self.body=after;return True
    def review(self,e=None,commit=None):
        b=PortableBoundary(self.pem,self.body,stream='seller-test',expected_key_sha256=self.pin,minimum_sequence=1,clock=lambda:rt.NOW)
        return asyncio.run(b.review(e or self.sign(),self.crypto,self.witness,commit or self.commit))
    def test_signed_matches_legacy(self):
        e=self.sign();expected=self.boundary.evaluate(e)
        self.assertEqual(self.review(e),expected)
    def test_no_legacy_openssl_verifier(self):
        e=self.sign()
        with patch('trust_boundary.openssl_verify',side_effect=AssertionError('legacy forbidden')):
            self.assertEqual(self.review(e)['status'],'REVIEW_SIGNATURE_VALID')
    def test_bad_signature(self):
        self.assertEqual(self.review(self.sign(key=self.bad))['reason'],'SIGNATURE_REJECTED')
    def test_tampering(self):
        e=self.sign();e['document']['sequence']=2
        self.assertEqual(self.review(e)['reason'],'SIGNATURE_REJECTED')
    def test_restored_snapshot_denied(self):
        old=self.body;self.assertEqual(self.review()['status'],'REVIEW_SIGNATURE_VALID');self.body=old;self.doc['sequence']=2
        self.assertEqual(self.review()['reason'],'WITNESS_NOT_COMMITTED')
    def test_commit_refusal_never_success(self):
        old=self.body;self.assertEqual(self.review(commit=lambda before,after:False)['reason'],'STATE_NOT_COMMITTED');self.assertEqual(self.body,old)
        self.doc['sequence']=2;self.assertEqual(self.review()['reason'],'WITNESS_NOT_COMMITTED')
    def test_missing_state(self):
        self.body=None;self.assertEqual(self.review()['status'],'HOLD')
    def test_bad_pem(self):
        with self.assertRaises(ValueError):public_der(b'not PEM')
    def test_bearer(self):
        t='x'*43;h=hashlib.sha256(t.encode()).hexdigest();self.assertTrue(bearer_ok('Bearer '+t,h));self.assertFalse(bearer_ok('Bearer '+'y'*43,h))

import test_runtime_cli as cli

class PortableRoutes(cli.RuntimeCLI):
    """All 17 existing signed CLI route cases through the portable adapter."""
    def setUp(self):
        super().setUp()
        self.pem=self.public.read_bytes()
        with closing(sqlite3.connect(self.db)) as db:
            self.body=export_state(db,self.stream,self.pin)
            self.anchor=fingerprint_db(db,stream=self.stream,signer=self.pin)
    crypto=PortableTests.crypto
    witness=PortableTests.witness
    commit=PortableTests.commit
    def invoke(self,operation,subject,payload,sequence=1,tamper=None):
        from datetime import timedelta
        from trust_boundary import canonical
        d={'schema':'musitu-review-v1','stream':self.stream,'sequence':sequence,'issued_at':(self.now-timedelta(minutes=1)).isoformat(),'expires_at':(self.now+timedelta(minutes=4)).isoformat(),'operation':operation,'subject':subject,'payload':cli.shifted(payload,self.delta)}
        msg=self.dir/'msg';sig=self.dir/'sig';msg.write_bytes(canonical(d))
        subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(self.private),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
        e={'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}
        if tamper:tamper(e)
        b=PortableBoundary(self.pem,self.body,stream=self.stream,expected_key_sha256=self.pin,minimum_sequence=1,clock=lambda:self.now.isoformat())
        o=asyncio.run(b.review(e,self.crypto,self.witness,self.commit))
        return (0 if o['status']=='REVIEW_SIGNATURE_VALID' else 2),o
