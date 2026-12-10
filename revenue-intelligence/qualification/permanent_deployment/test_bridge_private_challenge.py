import io,json,unittest,copy,hashlib
from bridge_private_challenge import Challenge
from bridge_version_plan import canonical
from prepare import PINS
class Response(io.BytesIO):
    status=200
    headers={'Content-Type':'application/json'}
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000;self.c=Challenge('issuer',self.now+60,self.now+180)
        self.scope=self.c.public_scope()
        self.now+=61
        self.edge={'classification':'EDGE_CANDIDATE_STAGED_CLOSED','authority':'NONE','production_admission':False,'role':'issuer','scope':self.scope,'candidate_version':'abcdef01-1234-4123-8123-123456789abc','preview_url':'https://abcdef01-musitu-revenue-v2-issuer-edge.mft-education-nexus-93f395f5.workers.dev','ingress_closed':True}
        h=hashlib.sha256(canonical(self.scope).encode()).hexdigest()
        self.arms=[{'side':s,'role':'issuer','watchdog_run_id':i,'artifact_id':i+10,'scope_sha256':h,'expires':1800000180,'authority':'NONE'} for s,i in [('edge',101),('origin',102)]]
        self.requests=[]
        self.reply={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','role':'issuer','first':200,'second':200,'replay':403,'tamper':403,'unsigned':403,'production_admission':False}
    def transport(self,req,timeout):
        self.requests.append(req)
        return Response(canonical(self.reply).encode())
    def go(self):return self.c.probe(self.edge,self.arms,lambda:self.now,self.transport)
    def test_scope_only_digest_and_one_exact_probe(self):
        self.assertEqual(set(self.scope),{'role','challenge_sha256','public_pin','not_before','expires'})
        self.assertEqual(self.scope['public_pin'],PINS['issuer'])
        result=self.go();self.assertEqual(len(self.requests),1)
        req=self.requests[0]
        self.assertEqual(req.full_url,self.edge['preview_url']+'/__musitu_bridge_probe')
        self.assertEqual(req.get_method(),'GET')
        raw=req.get_header('X-musitu-probe')
        self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),self.scope['challenge_sha256'])
        self.assertNotIn(raw,repr(self.c));self.assertNotIn(raw,json.dumps(result));self.assertNotIn(raw,json.dumps(self.scope))
        self.assertEqual(result,self.reply)
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(len(self.requests),1)
    def test_denies_wrong_target_and_absent_arm_before_network(self):
        good=self.edge['preview_url'];self.edge['preview_url']='https://example.com'
        with self.assertRaises(ValueError):self.go()
        self.edge['preview_url']=good
        self.arms=self.arms[:1]
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.requests,[])
    def test_denies_wrong_scope_and_expired(self):
        good=self.arms[0]['scope_sha256'];self.arms[0]['scope_sha256']='f'*64
        with self.assertRaises(ValueError):self.go()
        self.arms[0]['scope_sha256']=good
        self.now=1800000180
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.requests,[])
    def test_ambiguous_network_no_retry(self):
        def bad(req,timeout):self.requests.append(req);raise TimeoutError('injected')
        with self.assertRaises(ValueError):self.c.probe(self.edge,self.arms,lambda:self.now,bad)
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(len(self.requests),1)
    def test_bad_signed_receipt_never_passes(self):
        self.reply['replay']=200
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(len(self.requests),1)
    def test_raw_not_serializable(self):
        import pickle
        with self.assertRaises(TypeError):pickle.dumps(self.c)
if __name__=='__main__':unittest.main()
