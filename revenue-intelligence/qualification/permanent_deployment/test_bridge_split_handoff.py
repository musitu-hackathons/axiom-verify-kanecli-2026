import hashlib,json,unittest,io,zipfile
from bridge_split_handoff import verify
from prepare import PINS
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000
        self.head='a'*40
        self.version='12345678-1234-4234-8234-123456789abc'
        self.active='87654321-1234-4234-8234-123456789abc'
        self.scope={'role':'issuer','public_pin':PINS['issuer'],'challenge_sha256':'b'*64,'not_before':self.now+120,'expires':self.now+400}
        self.expected={'head':self.head,'run_id':100,'artifact_id':101,'role':'issuer','scope':self.scope,'active_version':self.active,'plan_sha256':'c'*64}
        self.receipt={'classification':'ORIGIN_CANDIDATE_STAGED_CLOSED','authority':'NONE','production_admission':False,'head':self.head,'run_id':100,'role':'issuer','scope':self.scope,'active_version':self.active,'candidate_version':self.version,'plan_sha256':'c'*64,'preview_url':'https://12345678-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev','ingress_closed':True}
        self.run={'id':100,'head_sha':self.head,'head_branch':'engineering/revenue-intelligence-v2','event':'push','run_attempt':1,'status':'completed','conclusion':'success','repository':{'id':1464287806},'head_repository':{'id':1464287806},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':'.github/workflows/revenue-origin-bridge-stage.yml'}
        self.artifact={'id':101,'name':'revenue-origin-stage-100-issuer','expired':False,'workflow_run':{'id':100,'repository_id':1464287806,'head_repository_id':1464287806,'head_sha':self.head,'head_branch':'engineering/revenue-intelligence-v2'}}
    def archive(self,body,extra=False):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('origin-stage-result.json',body)
            if extra:z.writestr('unexpected.txt','not allowed')
        return out.getvalue()
    def call(self,raw=None,rehash=True):
        if raw is None:raw=self.archive(json.dumps(self.receipt,sort_keys=True).encode())
        if rehash:self.artifact.update(size_in_bytes=len(raw),digest='sha256:'+hashlib.sha256(raw).hexdigest())
        return verify(raw,self.artifact,self.run,self.expected,self.now)
    def test_valid_staged_handoff_only(self):
        self.assertEqual(self.call(),{'role':'issuer','candidate_version':self.version,'preview_url':self.receipt['preview_url'],'scope':self.scope,'authority':'NONE'})
    def test_wrong_repo(self):
        self.run['head_repository']['id']=1356837528
        with self.assertRaises(ValueError):self.call()
    def test_wrong_actor_or_attempt(self):
        for k,v in [('triggering_actor',{'id':362307020}),('run_attempt',2),('conclusion','failure')]:
            original=self.run[k];self.run[k]=v
            with self.assertRaises(ValueError):self.call()
            self.run[k]=original
    def test_tampered_artifact(self):
        self.call()
        with self.assertRaises(ValueError):self.call(b'{}',False)
    def test_role_confusion_and_url(self):
        self.receipt['preview_url']=self.receipt['preview_url'].replace('issuer','resource')
        with self.assertRaises(ValueError):self.call()
    def test_candidate_not_active_and_no_admission(self):
        for k,v in [('candidate_version',self.active),('production_admission',True),('ingress_closed',False),('authority','RELEASE')]:
            orig=self.receipt[k];self.receipt[k]=v
            with self.assertRaises(ValueError):self.call()
            self.receipt[k]=orig
    def test_expired(self):
        self.now=self.scope['expires']
        with self.assertRaises(ValueError):self.call()
    def test_reject_unbound_scope_and_plan(self):
        for k,v in [('plan_sha256','d'*64),('scope',{**self.scope,'challenge_sha256':'d'*64})]:
            orig=self.receipt[k];self.receipt[k]=v
            with self.assertRaises(ValueError):self.call()
            self.receipt[k]=orig
    def test_no_secret_or_duplicate_fields(self):
        self.receipt['challenge']='a'*64
        with self.assertRaises(ValueError):self.call()
        del self.receipt['challenge']
        raw=json.dumps(self.receipt).encode().replace(b'{',b'{"role":"issuer",',1)
        with self.assertRaises(ValueError):self.call(self.archive(raw))
    def test_extra_archive_member(self):
        with self.assertRaises(ValueError):self.call(self.archive(json.dumps(self.receipt).encode(),extra=True))
    def test_wrong_artifact_provenance(self):
        self.artifact['workflow_run']['head_sha']='d'*40
        with self.assertRaises(ValueError):self.call()
    def test_scope_duration_and_pin(self):
        for k,v in [('expires',self.now+1000),('public_pin','f'*64)]:
            prior=self.scope[k];self.scope[k]=v
            with self.assertRaises(ValueError):self.call()
            self.scope[k]=prior
if __name__=='__main__':unittest.main()
