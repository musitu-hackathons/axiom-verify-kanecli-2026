"""Witness refusal must prevent a successful review and any local commit."""
import sqlite3
import unittest
from contextlib import closing
import test_trust_boundary as rt

class WitnessGuardTests(unittest.TestCase):
    setUpClass=classmethod(rt.TrustTests.setUpClass.__func__)
    tearDownClass=classmethod(rt.TrustTests.tearDownClass.__func__)
    setUp=rt.TrustTests.setUp
    sign=rt.TrustTests.sign
    call=rt.TrustTests.call
    def test_witness_refusal_prevents_commit(self):
        class RefusingWitness:
            def advance(self, before, after): return False
        self.boundary.witness=RefusingWitness()
        self.assertEqual(self.call().get('reason'),'WITNESS_NOT_COMMITTED')
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute('SELECT seq FROM review_head').fetchone(),(0,))

class WitnessProcessTests(unittest.TestCase):
    setUpClass=classmethod(rt.TrustTests.setUpClass.__func__)
    tearDownClass=classmethod(rt.TrustTests.tearDownClass.__func__)
    setUp=rt.TrustTests.setUp
    sign=rt.TrustTests.sign
    call=rt.TrustTests.call
    def start_witness(self):
        import hashlib,secrets,select,subprocess,sys
        from pathlib import Path
        from recovery_anchor import fingerprint
        from witness import WitnessStore,RemoteWitness
        self.initial=fingerprint(self.db,stream='seller-test',signer=self.pin)
        self.store=WitnessStore.enroll(self.root/'witness.db',self.initial)
        token=secrets.token_urlsafe(32)
        self.proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('witness.py')),'--state',str(self.store.path),'--auth-sha256',hashlib.sha256(('Bearer '+token).encode()).hexdigest()],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def cleanup():
            if self.proc.poll() is None:self.proc.terminate();self.proc.wait(timeout=5)
            self.proc.stdout.close();self.proc.stderr.close()
        self.addCleanup(cleanup)
        self.assertTrue(select.select([self.proc.stdout],[],[],5)[0])
        self.url='http://127.0.0.1:'+self.proc.stdout.readline().strip()+'/advance'
        self.token=token
        self.boundary.witness=RemoteWitness(self.url,token,loopback_test=True)
    def test_remote_commit_and_rollback_refusal(self):
        import shutil
        from recovery_anchor import fingerprint
        self.start_witness();old=self.root/'old.db';shutil.copyfile(self.db,old)
        self.assertEqual(self.call()['status'],'REVIEW_SIGNATURE_VALID')
        current=fingerprint(self.db,stream='seller-test',signer=self.pin)
        self.assertNotEqual(current,self.initial)
        self.assertTrue(self.store.advance(current,current))
        shutil.copyfile(old,self.db);self.doc['sequence']=2
        self.assertEqual(self.call().get('reason'),'WITNESS_NOT_COMMITTED')
        self.assertTrue(self.store.advance(current,current))
    def test_witness_outage_never_returns_success(self):
        from recovery_anchor import fingerprint
        self.start_witness();self.proc.terminate();self.proc.wait(timeout=5)
        self.assertEqual(self.call().get('reason'),'WITNESS_NOT_COMMITTED')
        self.assertEqual(fingerprint(self.db,stream='seller-test',signer=self.pin),self.initial)
    def test_unauthorized_and_stale_cas_denied(self):
        from witness import RemoteWitness
        self.start_witness();wrong=RemoteWitness(self.url,'x'*43,loopback_test=True)
        self.assertFalse(wrong.advance(self.initial,('a'*64,1)))
        self.assertTrue(self.store.advance(self.initial,('a'*64,2)))
        self.assertFalse(self.store.advance(self.initial,('b'*64,3)))
        self.assertFalse(self.store.advance(('a'*64,2),('b'*64,1)))
    def test_plaintext_remote_not_allowed(self):
        from witness import RemoteWitness
        with self.assertRaises(ValueError):RemoteWitness('http://example.com/advance','x'*43)
    def test_lost_acknowledgement_freezes_state(self):
        from recovery_anchor import fingerprint
        self.start_witness();remote=self.boundary.witness
        class LostReply:
            def advance(self,before,after):
                if not remote.advance(before,after):raise AssertionError('witness did not commit')
                return False
        self.boundary.witness=LostReply()
        self.assertEqual(self.call().get('reason'),'WITNESS_NOT_COMMITTED')
        self.assertEqual(fingerprint(self.db,stream='seller-test',signer=self.pin),self.initial)
        self.boundary.witness=remote
        self.assertEqual(self.call().get('reason'),'WITNESS_NOT_COMMITTED')
    def test_gateway_uses_configured_witness(self):
        import hashlib,http.client,json,secrets,select,subprocess,sys
        from datetime import datetime,timezone,timedelta
        from pathlib import Path
        from test_runtime_cli import shifted
        from test_evidence import NOW
        from evidence import stamp
        self.start_witness();token=secrets.token_urlsafe(32)
        tokenfile=self.root/'witness-token';tokenfile.write_text(self.token)
        proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('mcp_gateway.py')),'--public-key',str(self.public),'--state',str(self.db),'--stream','seller-test','--expected-key-sha256',self.pin,'--minimum-sequence','1','--token-sha256',hashlib.sha256(token.encode()).hexdigest(),'--witness-url',self.url,'--witness-token-file',str(tokenfile),'--allow-loopback-witness-test'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def cleanup():
            if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
            proc.stdout.close();proc.stderr.close()
        self.addCleanup(cleanup)
        self.assertTrue(select.select([proc.stdout],[],[],5)[0]);port=int(proc.stdout.readline())
        now=datetime.now(timezone.utc);self.doc=shifted(self.doc,now-stamp(NOW))
        def invoke():
            c=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
            try:
                c.request('POST','/mcp',json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'qualify','arguments':{'envelope':self.sign()}}}),{'Authorization':'Bearer '+token,'Content-Type':'application/json'})
                r=c.getresponse();self.assertEqual(r.status,200);return json.loads(r.read())['result']['structuredContent']
            finally:c.close()
        self.assertEqual(invoke()['status'],'REVIEW_SIGNATURE_VALID')
        self.proc.terminate();self.proc.wait(timeout=5);self.doc['sequence']=2
        self.assertEqual(invoke().get('reason'),'WITNESS_NOT_COMMITTED')

if __name__=='__main__':unittest.main()
