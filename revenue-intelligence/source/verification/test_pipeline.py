import unittest,copy
from pipeline import replay,authorization,PROOF,EXPECTED
NOW='2026-12-03T11:00:00Z'; T='2026-12-03T10:00:00Z'
SEQUENCE=['qualify','draft','submit','buyer_reply','negotiate','contract_signed','invoice_issued','partial_payment','settlement','delivery_accepted','renewal_signed','invoice_issued']
STAGES=['VERIFIED_OPPORTUNITY','DRAFT_READY','SUBMITTED','RESPONDED','NEGOTIATING','CONTRACTED','INVOICED','PARTIALLY_PAID','PAID','DELIVERED','RENEWAL_CONTRACTED','INVOICED']
def records(seq):
    return {f'e{i}':{'id':f'e{i}','buyer':'b','project':'p','event':event,'occurred_at':T,'proof_ref':'synthetic-proof','reviewer':'reviewer','proof_kind':PROOF[event],'proof_result':EXPECTED.get(event)} for i,event in enumerate(seq)}
class ReplayTests(unittest.TestCase):
    def run_seq(self,seq):r=records(seq);return replay('b','p',list(r),r,NOW)
    def test_initial(self):self.assertEqual(self.run_seq([])['stage'],'DISCOVERED')
    def test_no_payment_jump(self):self.assertEqual(self.run_seq(['settlement'])['status'],'HOLD')
    def test_no_contract_jump(self):self.assertEqual(self.run_seq(['qualify','contract_signed'])['status'],'HOLD')
    def test_no_paid_from_reply(self):self.assertEqual(self.run_seq(SEQUENCE[:4]+['settlement'])['status'],'HOLD')
    def test_hold_path(self):self.assertEqual(self.run_seq(['hold','qualify'])['stage'],'VERIFIED_OPPORTUNITY')
    def test_reject_terminal(self):self.assertEqual(self.run_seq(['reject','qualify'])['status'],'HOLD')
    def test_opt_out_terminal(self):self.assertEqual(self.run_seq(['opt_out','qualify'])['status'],'HOLD')
    def test_lost(self):self.assertEqual(self.run_seq(SEQUENCE[:3]+['decline'])['stage'],'LOST')
    def test_unknown_sent_readback(self):self.assertEqual(self.run_seq(SEQUENCE[:2]+['submission_unknown','readback_sent'])['stage'],'SUBMITTED')
    def test_unknown_not_sent_readback(self):self.assertEqual(self.run_seq(SEQUENCE[:2]+['submission_unknown','readback_not_sent'])['stage'],'DRAFT_READY')
    def test_unknown_no_retry(self):self.assertEqual(self.run_seq(SEQUENCE[:2]+['submission_unknown','submit'])['status'],'HOLD')
    def test_reversal_reopens(self):self.assertEqual(self.run_seq(SEQUENCE[:9]+['reversal'])['stage'],'PAYMENT_REVIEW')
    def test_reversal_unpaid(self):self.assertEqual(self.run_seq(SEQUENCE[:9]+['reversal','readback_unpaid'])['stage'],'INVOICED')
    def test_reversal_resettled(self):self.assertEqual(self.run_seq(SEQUENCE[:9]+['reversal','settlement'])['stage'],'PAID')
    def test_termination(self):self.assertEqual(self.run_seq(SEQUENCE[:6]+['terminate'])['stage'],'TERMINATED')
    def test_churn(self):self.assertEqual(self.run_seq(SEQUENCE[:10]+['churn'])['stage'],'CHURNED')
    def test_omitted_event(self):r=records(SEQUENCE[:3]);self.assertEqual(replay('b','p',['e0','e1'],r,NOW)['reason'],'incomplete or foreign history')
    def test_foreign_event(self):r=records(SEQUENCE[:1]);r['e0']['project']='other';self.assertEqual(replay('b','p',['e0'],r,NOW)['status'],'HOLD')
    def test_duplicate_event(self):r=records(SEQUENCE[:1]);self.assertEqual(replay('b','p',['e0','e0'],r,NOW)['status'],'HOLD')
    def test_future_event(self):r=records(SEQUENCE[:1]);r['e0']['occurred_at']='2026-12-04T00:00:00Z';self.assertEqual(replay('b','p',['e0'],r,NOW)['status'],'HOLD')
    def test_no_proof(self):r=records(SEQUENCE[:1]);r['e0']['proof_ref']='';self.assertEqual(replay('b','p',['e0'],r,NOW)['status'],'HOLD')
    def test_false_assessment(self):r=records(SEQUENCE[:1]);r['e0']['proof_result']='HOLD';self.assertEqual(replay('b','p',['e0'],r,NOW)['status'],'HOLD')
    def test_wrong_payment_provenance(self):r=records(SEQUENCE[:9]);r['e8']['proof_kind']='email_screenshot';self.assertEqual(replay('b','p',list(r),r,NOW)['status'],'HOLD')
    def test_out_of_order(self):r=records(SEQUENCE[:2]);r['e1']['occurred_at']='2026-12-03T09:00:00Z';self.assertEqual(replay('b','p',list(r),r,NOW)['status'],'HOLD')
for n,want in enumerate(STAGES):
    def test(self,n=n,want=want):x=self.run_seq(SEQUENCE[:n+1]);self.assertEqual(x['status'],'REPLAYED');self.assertEqual(x['stage'],want)
    setattr(ReplayTests,f'test_stage_{n:02}_{want}',test)
ACTION={'buyer':'b','project':'p','channel':'marketplace','recipient':'public-proposal-route','action_type':'submit_proposal','content_sha256':'a'*64,'currency':'USD','mandatory_cost':'0','terms_confirmed':True,'permitted_route':True}
GRANT={**ACTION,'owner_approved':True,'grant_id':'g','issued_at':T,'expires_at':'2026-12-03T12:00:00Z','revoked':False,'used':False}
ASSESS={'decision':'VERIFIED_OPPORTUNITY','buyer':'b','project':'p','checked_at':'2026-12-03T10:45:00Z'}
class AuthorizationTests(unittest.TestCase):
    def setUp(self):self.a=copy.deepcopy(ACTION);self.g=copy.deepcopy(GRANT);self.q=copy.deepcopy(ASSESS);self.l='RESERVED'
    def out(self):return authorization(self.a,self.g,self.q,self.l,NOW)
    def deny(self,w):self.assertEqual(self.out()['decision'],'DENY');self.assertEqual(self.out()['reason'],w)
    def test_allow_scoped(self):self.assertEqual(self.out()['decision'],'ALLOW_ONE')
    def test_paid_application_denied(self):self.a['mandatory_cost']='0.01';self.deny('COST_NOT_ZERO')
    def test_unknown_fee_denied(self):self.a.pop('mandatory_cost');self.deny('INVALID_INPUT')
    def test_no_reservation(self):self.l='CLEAR_LOCAL_ONLY';self.deny('DUPLICATE_OR_UNRESERVED')
    def test_optout(self):self.l='OPT_OUT';self.deny('DUPLICATE_OR_UNRESERVED')
    def test_unknown_delivery(self):self.l='ALREADY_CONTACTED_OR_UNCERTAIN';self.deny('DUPLICATE_OR_UNRESERVED')
    def test_invalid_digest(self):self.a['content_sha256']=self.g['content_sha256']='z'*64;self.deny('INVALID_CONTENT_DIGEST')
    def test_unsupported_action(self):self.a['action_type']=self.g['action_type']='sign_contract';self.deny('ACTION_NOT_SUPPORTED')
for k in ('buyer','project','channel','recipient','action_type','content_sha256'):
    def test(self,k=k):self.a[k]='changed';self.deny('SCOPE_MISMATCH')
    setattr(AuthorizationTests,'test_scope_'+k,test)
for k,v,w in [('owner_approved',False,'NO_OWNER_APPROVAL'),('grant_id','','NO_OWNER_APPROVAL'),('expires_at',NOW,'GRANT_EXPIRED_OR_INVALID'),('issued_at','2026-12-04T00:00Z','GRANT_EXPIRED_OR_INVALID'),('expires_at','2026-12-06T00:00Z','GRANT_EXPIRED_OR_INVALID'),('revoked',True,'GRANT_NOT_FRESH'),('used',True,'GRANT_NOT_FRESH'),('used',None,'GRANT_NOT_FRESH')]:
    def test(self,k=k,v=v,w=w):self.g[k]=v;self.deny(w)
    setattr(AuthorizationTests,'test_grant_'+k+'_'+str(v).replace(':','_'),test)
for k,v,w in [('decision','HOLD','NOT_QUALIFIED'),('buyer','other','NOT_QUALIFIED'),('project','other','NOT_QUALIFIED'),('checked_at','2026-12-03T09:00Z','ASSESSMENT_STALE'),('checked_at','2026-12-03T12:00Z','ASSESSMENT_STALE')]:
    def test(self,k=k,v=v,w=w):self.q[k]=v;self.deny(w)
    setattr(AuthorizationTests,'test_assessment_'+k+'_'+str(v).replace(':','_'),test)
for k,v in [('terms_confirmed',False),('permitted_route',False),('terms_confirmed','true')]:
    def test(self,k=k,v=v):self.a[k]=v;self.deny('ROUTE_OR_TERMS_UNKNOWN')
    setattr(AuthorizationTests,'test_route_'+k+'_'+str(v),test)
