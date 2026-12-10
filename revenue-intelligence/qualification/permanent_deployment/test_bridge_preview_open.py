import io,json,unittest
from bridge_preview_open import open_guarded,OpenOnly
from test_bridge_preview_watchdog import Tests as Fixture
class Fake:
    side='origin';role='issuer'
    def __init__(self):self.calls=[];self.fail=False
    def verify_staged(self,l):self.calls.append('closed')
    def open(self,l):
        self.calls.append('open')
        if self.fail:raise TimeoutError()
    def verify_opened(self,l):self.calls.append('opened');return 'https://abcdef01-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev'
class Response(io.BytesIO):
    status=200
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Opener:
    def __init__(self):self.calls=[]
    def __call__(self,req,timeout):
        self.calls.append(req)
        return Response(json.dumps({'success':True,'errors':[],'result':{'enabled':False,'previews_enabled':True}}).encode())
class Tests(unittest.TestCase):
    def setUp(self):
        f=Fixture('test_exact_lease_separate_run_only');f.setUp();self.l=f.lease;self.now=f.now+10
        self.api=Fake();self.rows=[];self.verified=0
        self.arms=[{'side':s,'role':'issuer','watchdog_run_id':rid,'artifact_id':rid+100,'scope_sha256':self.l['scope_sha256'],'expires':self.l['expires'],'authority':'NONE'} for s,rid in [('origin',self.l['watchdog_run_id']),('edge',203)]]
    def verify(self):self.verified+=1;return self.arms
    def go(self):return open_guarded(self.api,self.l,self.verify,lambda:self.now,self.rows.append)
    def test_open_requires_two_fresh_arms_and_exact_readback(self):
        d=self.go();self.assertEqual(self.verified,2)
        self.assertEqual(self.api.calls,['closed','open','opened'])
        self.assertEqual(d['classification'],'SCOPED_PREVIEW_OPENED')
        self.assertEqual(d['candidate_version'],self.l['candidate_version'])
        self.assertIs(d['production_admission'],False);self.assertIs(d['worker_ingress_enabled'],False)
        self.assertEqual([r['stage'] for r in self.rows],['open_attempt','open_verified'])
    def test_missing_or_mismatched_arm_denied_before_write(self):
        for arms in (self.arms[:1],[self.arms[0],{**self.arms[1],'scope_sha256':'f'*64}],[{**self.arms[0],'watchdog_run_id':999},self.arms[1]]):
            old=self.arms;self.arms=arms
            with self.assertRaises(ValueError):self.go()
            self.arms=old
        self.assertEqual(self.api.calls,[])
    def test_second_arm_check_failure_prevents_open(self):
        def verify():
            self.verified+=1
            return self.arms if self.verified==1 else []
        self.verify=verify
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.api.calls,['closed'])
    def test_outside_pre_window_and_ambiguous_no_retry(self):
        self.now=self.l['not_before']
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.api.calls,[])
        self.now=self.l['not_before']-30;self.api.fail=True
        with self.assertRaises(TimeoutError):self.go()
        self.assertEqual(self.api.calls,['closed','open'])
        self.assertEqual([r['stage'] for r in self.rows],['open_attempt'])
    def test_fixed_provider_post_never_enables_worker_ingress(self):
        op=Opener();api=OpenOnly('a'*32,'b'*32,'origin','issuer',op)
        api.open(self.l);req=op.calls[0]
        self.assertEqual(req.full_url,'https://api.cloudflare.com/client/v4/accounts/'+'a'*32+'/workers/scripts/musitu-revenue-v2-issuer-origin/subdomain')
        self.assertEqual(req.get_method(),'POST')
        self.assertEqual(json.loads(req.data),{'enabled':False,'previews_enabled':True})
        with self.assertRaises(ValueError):api.open(self.l)
        self.assertEqual(len(op.calls),1)
if __name__=='__main__':unittest.main()
