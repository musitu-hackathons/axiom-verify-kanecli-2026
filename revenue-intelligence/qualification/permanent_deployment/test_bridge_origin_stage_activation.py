import copy,unittest,io,json,zipfile,hashlib
from bridge_origin_stage_activation import validate_record,validate_authority,verify_primary_plan
from prepare import PINS
from bridge_origin_preflight import POINTERS
ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-STAGE-ACTIVATE-ONCE.json'
REVIEW='review/revenue-origin-stage-activation-20261210'
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000;self.head='a'*40;self.before='b'*40;self.merge='c'*40;self.review_head='d'*40
        self.r={'action':'STAGE_ONE_CLOSED_ORIGIN_VERSION','pr':57,'head':self.review_head,'merge':self.merge,'role':'issuer','scope':{'role':'issuer','public_pin':PINS['issuer'],'challenge_sha256':'e'*64,'not_before':self.now+600,'expires':self.now+900},'plan_sha256':'f'*64,'expires_at':self.now+900,'inventory_artifact':16332478872}
        self.pr={'number':57,'merged':True,'merge_commit_sha':self.merge,'merged_by':{'id':285482095},'head':{'sha':self.review_head,'ref':REVIEW,'repo':{'id':1464287806}},'base':{'ref':'engineering/revenue-intelligence-v2','repo':{'id':1464287806}}}
        self.reviews=[{'user':{'id':362307020},'commit_id':self.review_head,'state':'APPROVED'}]
    def auth(self,**kw):
        args=dict(record=self.r,head=self.head,before=self.before,pr=self.pr,reviews=self.reviews,diff='A\t'+ACT,prior='',ancestor=lambda a,b:(a,b)==(self.merge,self.before),changed=ACT);args.update(kw)
        return validate_authority(**args)
    def test_valid_exact_record(self):
        self.assertEqual(validate_record(self.r,self.now),self.r)
    def test_reject_scope_and_record_mutations(self):
        for key,value in [('action','OPEN_PREVIEW'),('role','resource'),('plan_sha256','invalid'),('expires_at',self.now+1801),('inventory_artifact',1),('pr',56),('head','bad')]:
            d={**self.r,key:value}
            with self.assertRaises(ValueError):validate_record(d,self.now)
        for key,value in [('public_pin','0'*64),('expires',self.now+901),('not_before',self.now-1),('challenge_sha256','invalid')]:
            d=copy.deepcopy(self.r);d['scope'][key]=value
            with self.assertRaises(ValueError):validate_record(d,self.now)
    def test_reject_expired_and_unknown_fields(self):
        with self.assertRaises(ValueError):validate_record(self.r,self.r['expires_at'])
        with self.assertRaises(ValueError):validate_record({**self.r,'raw_challenge':'abc'},self.now)
    def test_authority_exact_owner_activation(self):
        self.assertEqual(self.auth(),True)
    def test_no_replay_or_other_changed_files(self):
        for args in ({'prior':'previous activation'},{'diff':'M\t'+ACT},{'diff':'A\t'+ACT+'\nM\tother.py'},{'changed':ACT+'\nother.py'},{'ancestor':lambda a,b:False}):
            with self.assertRaises(ValueError):self.auth(**args)
    def test_reject_missing_stale_or_negative_review(self):
        for reviews in ([],[{**self.reviews[0],'commit_id':'0'*40}],[*self.reviews,{**self.reviews[0],'state':'CHANGES_REQUESTED'}],[{**self.reviews[0],'user':{'id':285482095}}]):
            with self.assertRaises(ValueError):self.auth(reviews=reviews)
    def test_reject_wrong_repo_or_merge(self):
        for pr in ({**self.pr,'merged':False},{**self.pr,'merge_commit_sha':'0'*40},{**self.pr,'head':{**self.pr['head'],'repo':{'id':1356837528}}}):
            with self.assertRaises(ValueError):self.auth(pr=pr)
class PrimaryPlanTests(unittest.TestCase):
    def setUp(self):
        f=Tests('test_valid_exact_record');f.setUp();self.now=f.now;self.record=f.r
        self.head='b14ce2bc82094768d00e5e95e14cd4f5d831b261';self.rid=300;self.aid=301
        self.run={'id':300,'head_sha':self.head,'head_branch':'main','event':'workflow_dispatch','run_attempt':1,'status':'in_progress','conclusion':None,'repository':{'id':1356837528},'head_repository':{'id':1356837528},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':'.github/workflows/revenue-v2-private-bridge-coordinator-live.yml'}
        self.job={'id':400,'name':'owner-coordinator','run_id':300,'head_sha':self.head,'status':'in_progress','conclusion':None,'steps':[{'name':'Prepare exact public plan and private one-use challenge','status':'completed','conclusion':'success'},{'name':'Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','status':'completed','conclusion':'success'},{'name':'Authenticate actual closed origin staging and compute edge plan','status':'in_progress','conclusion':None}]}
        self.pr={'number':319,'merged':True,'merge_commit_sha':self.head,'merged_by':{'id':285482095},'head':{'sha':'c4a65e7c9392b70cb86ed75199b676449330b541','ref':'review/revenue-v2-edge-stage-activation-20261210','repo':{'id':1356837528}},'base':{'ref':'main','repo':{'id':1356837528}}}
        self.reviews=[{'user':{'id':362307020},'state':'APPROVED','commit_id':self.pr['head']['sha']}]
        self.doc={'classification':'PRIVATE_COORDINATOR_SCOPE_PUBLISHED_NO_ADMISSION','authority':'NONE','production_admission':False,'head':self.head,'primary_run_id':300,'executor_pr':319,'scope':self.record['scope'],'origin_plan_sha256':self.record['plan_sha256']}
        self.meta={'id':301,'name':'coordinator-origin-plan-300','expired':False,'workflow_run':{'id':300,'head_sha':self.head,'head_branch':'main','repository_id':1356837528,'head_repository_id':1356837528}}
        self.raw=b'';self.rehash=True;self.calls=0;self.stop=False
    def get(self,path,binary=False):
        if path=='actions/workflows/revenue-v2-private-bridge-coordinator-live.yml/runs?event=workflow_dispatch&per_page=100':return {'total_count':1,'workflow_runs':[self.run]}
        if path=='actions/runs/300':
            self.calls+=1
            return {**self.run,'status':'completed','conclusion':'failure'} if self.stop and self.calls>1 else self.run
        if path=='actions/runs/300/jobs?per_page=100':return {'total_count':1,'jobs':[self.job]}
        if path=='pulls/319':return self.pr
        if path=='pulls/319/reviews?per_page=100':return self.reviews
        if path=='actions/runs/300/artifacts?per_page=100':return {'total_count':1,'artifacts':[self.meta]}
        if path=='actions/artifacts/301':return self.meta
        if path=='actions/artifacts/301/zip' and binary:return self.raw
        raise AssertionError(path)
    def go(self):
        if self.rehash:
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('coordinator-origin-plan.json',json.dumps(self.doc))
            self.raw=out.getvalue();self.meta.update(size_in_bytes=len(self.raw),digest='sha256:'+hashlib.sha256(self.raw).hexdigest())
        self.calls=0
        return verify_primary_plan(self.get,self.record,self.now)
    def test_exact_active_coordinator_and_plan(self):
        self.assertEqual(self.go(),{'primary_run_id':300,'plan_artifact_id':301,'canonical_head':self.head,'authority':'NONE'})
    def test_wrong_scope_or_plan_or_raw_challenge_rejected(self):
        for key,val in [('origin_plan_sha256','1'*64),('scope',{**self.record['scope'],'challenge_sha256':'1'*64}),('production_admission',True),('raw_challenge','secret')]:
            old=dict(self.doc);self.doc[key]=val
            with self.assertRaises(ValueError):self.go()
            self.doc=old
    def test_stopped_or_wrong_actor_or_replayed_primary_rejected(self):
        for key,val in [('status','completed'),('actor',{'id':362307020}),('run_attempt',2)]:
            old=self.run[key];self.run[key]=val
            with self.assertRaises(ValueError):self.go()
            self.run[key]=old
        self.stop=True
        with self.assertRaises(ValueError):self.go()
    def test_stale_review_or_wrong_step_or_late_window_rejected(self):
        self.reviews[0]['commit_id']='0'*40
        with self.assertRaises(ValueError):self.go()
        self.reviews[0]['commit_id']=self.pr['head']['sha']
        self.job['steps'][2]['status']='completed'
        with self.assertRaises(ValueError):self.go()
        self.job['steps'][2]['status']='in_progress'
        self.now=self.record['scope']['not_before']-420
        with self.assertRaises(ValueError):self.go()
    def test_pending_later_uploads_do_not_hide_completed_plan_upload(self):
        self.job['steps'].append({'name':'Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','status':'queued','conclusion':None})
        self.assertEqual(self.go()['primary_run_id'],300)
        self.job['steps'][-1].update(status='completed',conclusion='success')
        with self.assertRaises(ValueError):self.go()
    def test_tampered_archive_rejected(self):
        self.go();self.raw=b'tampered';self.rehash=False
        with self.assertRaises(ValueError):self.go()
if __name__=='__main__':unittest.main()
