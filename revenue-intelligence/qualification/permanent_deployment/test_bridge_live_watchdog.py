import hashlib,io,json,pathlib,tempfile,unittest,zipfile
from bridge_live_watchdog import stage_pair,lease_for,arm_local,resume_local
from bridge_version_plan import canonical
from prepare import PINS
from bridge_origin_preflight import POINTERS
class Fake:
    side='origin';role='issuer'
    def __init__(self):self.checked=0
    def verify_staged(self,lease):self.checked+=1
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000;self.h='a'*40;self.eh='b'*40
        self.ov='12345678-1234-4123-8123-123456789abc';self.ev='abcdef01-1234-4123-8123-123456789abc'
        self.scope={'role':'issuer','public_pin':PINS['issuer'],'challenge_sha256':'c'*64,'not_before':self.now+120,'expires':self.now+240}
        self.origin={'role':'issuer','candidate_version':self.ov,'preview_url':'https://12345678-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev','scope':self.scope,'authority':'NONE','origin_run_id':100,'origin_artifact_id':101,'origin_activation_head':self.h,'origin_plan_sha256':'d'*64,'origin_active_version':POINTERS['issuer']['version_id']}
        self.base={'version_id':'38043b17-545e-4cc9-821e-0e121b74e019','deployment_id':'87654321-1234-4123-8123-123456789abc','history':['38043b17-545e-4cc9-821e-0e121b74e019']}
        self.refs={'origin_head':self.h,'origin_run_id':100,'origin_artifact_id':101,'edge_head':self.eh,'edge_executor_pr':318,'edge_run_id':200,'edge_artifact_id':201}
        self.run={'id':200,'head_sha':self.eh,'head_branch':'main','event':'workflow_dispatch','run_attempt':1,'status':'completed','conclusion':'success','repository':{'id':1356837528},'head_repository':{'id':1356837528},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':'.github/workflows/revenue-v2-edge-stage-live.yml'}
        self.jobs={'total_count':1,'jobs':[{'name':'owner-stage','id':300,'run_id':200,'head_sha':self.eh,'status':'completed','conclusion':'success','steps':[{'name':n,'conclusion':'success'} for n in ('Authenticate protected owner first dispatch and exact origin artifact','Stage one exact closed edge candidate without deployment','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f')]}]}
        self.edge={'classification':'EDGE_CANDIDATE_STAGED_CLOSED','authority':'NONE','production_admission':False,'role':'issuer','scope':self.scope,'active_version':self.base['version_id'],'origin_candidate_version':self.ov,'candidate_version':self.ev,'plan_sha256':'e'*64,'preview_url':'https://abcdef01-musitu-revenue-v2-issuer-edge.mft-education-nexus-93f395f5.workers.dev','ingress_closed':True,'head':self.eh,'run_id':200,'origin_artifact_id':101,'origin_activation_head':self.h}
        self.art={'id':201,'name':'revenue-edge-stage-200','expired':False,'workflow_run':{'id':200,'repository_id':1356837528,'head_repository_id':1356837528,'head_sha':self.eh,'head_branch':'main'}}
        self.review=True;self.raw=b''
    def read(self,path,binary=False):
        if path=='actions/runs/200':return self.run
        if path=='actions/runs/200/jobs?per_page=100':return self.jobs
        if path=='actions/artifacts/201':return self.art
        if path=='actions/artifacts/201/zip' and binary:return self.raw
        raise AssertionError(path)
    def auth(self,read,head,rid,aid,now):
        self.assertEqual((head,rid,aid),(self.h,100,101));return self.origin
    def go(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('edge-stage-result.json',canonical(self.edge))
        self.raw=out.getvalue();self.art.update(size_in_bytes=len(self.raw),digest='sha256:'+hashlib.sha256(self.raw).hexdigest())
        return stage_pair(None,self.read,self.refs,self.now,self.auth,lambda o:'e'*64,lambda n,h:self.review,lambda r:self.base)
    def test_pair_and_lease_bind_exact_candidates_and_history(self):
        pair=self.go()
        self.assertEqual(pair['origin']['candidate_version'],self.ov)
        self.assertEqual(pair['edge']['candidate_version'],self.ev)
        l=lease_for(pair,'origin',400,401)
        self.assertEqual(l['history'],sorted([self.origin['origin_active_version'],self.ov]))
        self.assertEqual(l['candidate_version'],self.ov)
        self.assertEqual(l['scope_sha256'],hashlib.sha256(canonical(self.scope).encode()).hexdigest())
        self.assertEqual(l['primary_run_id'],400);self.assertEqual(l['watchdog_run_id'],401)
        e=lease_for(pair,'edge',400,402)
        self.assertEqual(e['candidate_version'],self.ev)
        self.assertEqual(e['history'],sorted(self.base['history']+[self.ev]))
    def test_pair_rejects_wrong_origin_or_plan_or_scope(self):
        for k,v in [('origin_candidate_version',self.ev),('origin_artifact_id',999),('plan_sha256','f'*64),('scope',{**self.scope,'challenge_sha256':'f'*64}),('ingress_closed',False),('production_admission',True)]:
            old=self.edge[k];self.edge[k]=v
            with self.assertRaises(ValueError):self.go()
            self.edge[k]=old
    def test_pair_rejects_unreviewed_or_failed_or_wrong_run(self):
        self.review=False
        with self.assertRaises(ValueError):self.go()
        self.review=True
        self.run['run_attempt']=2
        with self.assertRaises(ValueError):self.go()
        self.run['run_attempt']=1
        self.jobs['jobs'][0]['conclusion']='failure'
        with self.assertRaises(ValueError):self.go()
    def test_arm_and_resume_use_original_arm_time_even_after_expiry(self):
        l=lease_for(self.go(),'origin',400,401);api=Fake()
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);doc=arm_local(api,l,self.h,lambda:self.now,root)
            self.assertEqual(api.checked,1);self.assertEqual(doc['classification'],'PROVIDER_WATCHDOG_ARMED_CLOSED')
            self.assertEqual(doc['lease'],l)
            self.assertEqual((root/'armed-local.json').stat().st_mode&0o777,0o600)
            self.assertEqual(json.loads((root/'watchdog-armed.json').read_text()),doc)
            now=self.now
            def watch(a,lease,rid,armed,clock,sleep,record):
                self.assertEqual((lease,rid,armed),(l,401,now))
                self.assertGreaterEqual(clock(),l['expires'])
                record({'stage':'closed_verified'})
                return {'classification':'WATCHDOG_CLOSURE_VERIFIED','authority':'NONE'}
            self.now=l['expires']+1
            self.assertEqual(resume_local(api,l,self.h,lambda:self.now,lambda _:None,root,watch)['classification'],'WATCHDOG_CLOSURE_VERIFIED')
            self.assertEqual(api.checked,1)
            with self.assertRaises(ValueError):resume_local(api,l,self.h,lambda:self.now,lambda _:None,root,watch)
    def test_tampered_arm_refuses_without_close(self):
        l=lease_for(self.go(),'origin',400,401);api=Fake()
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);arm_local(api,l,self.h,lambda:self.now,root)
            local=root/'armed-local.json';doc=json.loads(local.read_text());doc['lease']['candidate_version']=self.ev;local.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):resume_local(api,l,self.h,lambda:self.now,lambda _:None,root,lambda *args:self.fail('must not call close'))
if __name__=='__main__':unittest.main()
