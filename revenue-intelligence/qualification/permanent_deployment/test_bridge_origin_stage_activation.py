import copy,unittest
from bridge_origin_stage_activation import validate_record,validate_authority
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
if __name__=='__main__':unittest.main()
