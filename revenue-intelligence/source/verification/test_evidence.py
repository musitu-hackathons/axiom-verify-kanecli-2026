import copy, unittest
from evidence import assess, reconcile, POLICY, COST_KEYS
NOW='2026-12-03T11:00:00Z'
CHECKED='2026-12-03T10:00:00Z'
DATA={
 'G01':{'request_type':'paid_service_request','explicit':True},
 'G02':{'status':'open','deadline':'2026-12-04T12:00:00+02:00'},
 'G03':{'funding_type':'approved_budget','currency':'USD','amount':'800'},
 'G04':{'identity_verified':True,'independent_corroboration':True,'not_fraudulent':True},
 'G05':{'scope_covered':True,'production_ready':True,'eligible':True,'dependencies_available':True,'lawful':True},
 'G06':{'currency':'USD','mandatory_upfront':'0','all_fees_checked':True,'free_submission_available':True},
 'G07':{'contacted':False,'opt_out':False,'relevant_coverage_complete':True},
 'G08':{'submission_url':'https://buyer.example/submit','working':True,'permitted':True,'accessible':True},
 'G09':{'currency':'USD','rail':'bank','buyer_accepts':True,'seller_eligible':True,'withdrawal_available':True,'lawful':True},
 'G10':{'currency':'USD','quote':'600','costs':{k:'50' for k in COST_KEYS},'scope_complete':True,'capacity_available':True}}
KINDS=['original_notice','original_notice','approved_budget','business_registry','capability_review','fee_schedule','outreach_audit','submission_route','payment_terms','cost_model']
def fixture():
    c={'buyer_id':'synthetic-buyer','project_id':'synthetic-project','refs':{g:[g] for g in DATA}}
    reg={g:{'gate':g,'buyer_id':c['buyer_id'],'project_id':c['project_id'],'kind':kind,'source':'https://buyer.example/evidence/'+g,'excerpt':'Synthetic test evidence; not real.', 'reviewer':'test-reviewer','checked_at':CHECKED,'data':copy.deepcopy(d)} for (g,d),kind in zip(DATA.items(),KINDS)}
    return c,reg
class GateTests(unittest.TestCase):
    def setUp(self): self.c,self.r=fixture()
    def out(self): return assess(self.c,self.r,NOW)
    def gate(self,g,expected): self.assertEqual(self.out()['gates'][g],expected)
    def test_verified_positive_control(self): self.assertEqual(self.out()['decision'],'VERIFIED_OPPORTUNITY')
    def test_quote_exceeds_budget(self): self.r['G10']['data']['quote']='801'; self.gate('G10','FAIL')
    def test_currency_conflict(self): self.r['G09']['data']['currency']='EUR'; self.gate('G10','UNKNOWN')
    def test_cancellation_not_cherrypicked(self):
        self.r['amendment']=copy.deepcopy(self.r['G02']); self.r['amendment']['kind']='official_amendment';self.r['amendment']['data']['status']='cancelled'; self.gate('G02','FAIL')
    def test_wrong_project_evidence(self): self.r['G03']['project_id']='other';self.gate('G03','UNKNOWN')
    def test_wrong_buyer_evidence(self): self.r['G04']['buyer_id']='other';self.gate('G04','UNKNOWN')
    def test_forged_candidate_evidence(self): self.c['observations']=self.r;self.r={};self.assertEqual(self.out()['decision'],'HOLD')
    def test_duplicate_references(self): self.c['refs']['G03']=['G03','G03'];self.assertEqual(self.out()['decision'],'INVALID_RECORD')
    def test_wrong_gate_reference(self): self.c['refs']['G01']=['G03'];self.gate('G01','UNKNOWN')
    def test_unknown_gate(self): self.c['refs']['G11']=[];self.assertEqual(self.out()['decision'],'INVALID_RECORD')
    def test_malformed_record(self): self.c=[];self.assertEqual(self.out()['decision'],'INVALID_RECORD')
    def test_naive_clock(self): self.assertEqual(assess(self.c,self.r,'2026-12-03T11:00:00')['decision'],'INVALID_RECORD')
    def test_timezone_equivalence(self): self.assertEqual(assess(self.c,self.r,'2026-12-03T13:00:00+02:00')['decision'],'VERIFIED_OPPORTUNITY')
    def test_exact_deadline(self): self.r['G02']['data']['deadline']=NOW;self.gate('G02','FAIL')
    def test_future_start(self): self.r['G02']['data']['start']='2026-12-03T11:00:01Z';self.gate('G02','FAIL')
    def test_negative_net_margin(self): self.r['G10']['data']['quote']='299';self.gate('G10','FAIL')
    def test_zero_net_margin(self): self.r['G10']['data']['quote']='300';self.gate('G10','FAIL')
    def test_positive_fractional_margin(self): self.r['G10']['data']['quote']='300.01';self.gate('G10','PASS')
    def test_unknown_fee_not_zero(self): self.r['G06']['data'].pop('mandatory_upfront');self.gate('G06','UNKNOWN')
    def test_conflicting_unselected_malformed_evidence(self):
        self.r['bad']=copy.deepcopy(self.r['G02']);self.r['bad']['data']={'status':'open','deadline':'invalid'};self.gate('G02','UNKNOWN')
# Every test has a distinct invalid input, not a repeated assert on an abstract label.
MUTATIONS=[
('G01','request_type','employment','FAIL'),('G01','request_type','inferred_need','FAIL'),('G01','request_type','vendor_ad','FAIL'),('G01','request_type','complaint','FAIL'),('G01','explicit',False,'FAIL'),('G01','explicit','true','UNKNOWN'),
('G02','status','cancelled','FAIL'),('G02','status','awarded','FAIL'),('G02','status','planning','FAIL'),('G02','status','suspended','FAIL'),('G02','status','withdrawn','FAIL'),('G02','status','closed','FAIL'),('G02','deadline','2026-12-03T10:59:59Z','FAIL'),('G02','deadline','2026-12-04','UNKNOWN'),('G02','deadline','tomorrow','UNKNOWN'),
('G03','funding_type','estimated_tender_value','UNKNOWN'),('G03','funding_type','seller_guess','UNKNOWN'),('G03','amount','0','FAIL'),('G03','amount','NaN','UNKNOWN'),('G03','amount','Infinity','UNKNOWN'),('G03','amount','-5','UNKNOWN'),('G03','amount',True,'UNKNOWN'),('G03','currency','usd','UNKNOWN'),('G03','currency','US','UNKNOWN'),
('G04','identity_verified',False,'FAIL'),('G04','independent_corroboration',False,'FAIL'),('G04','not_fraudulent',False,'FAIL'),
('G05','scope_covered',False,'FAIL'),('G05','production_ready',False,'FAIL'),('G05','eligible',False,'FAIL'),('G05','dependencies_available',False,'FAIL'),('G05','lawful',False,'FAIL'),
('G06','mandatory_upfront','0.01','FAIL'),('G06','mandatory_upfront','-1','UNKNOWN'),('G06','all_fees_checked',False,'FAIL'),('G06','free_submission_available',False,'FAIL'),
('G07','contacted',True,'FAIL'),('G07','opt_out',True,'FAIL'),('G07','relevant_coverage_complete',False,'UNKNOWN'),('G07','contacted',None,'UNKNOWN'),
('G08','submission_url','https://user:pass@buyer.example/','UNKNOWN'),('G08','submission_url','javascript:alert(1)','UNKNOWN'),('G08','submission_url','http://buyer.example/','UNKNOWN'),('G08','working',False,'FAIL'),('G08','permitted',False,'FAIL'),('G08','accessible',False,'FAIL'),
('G09','rail','','UNKNOWN'),('G09','buyer_accepts',False,'FAIL'),('G09','seller_eligible',False,'FAIL'),('G09','withdrawal_available',False,'FAIL'),('G09','lawful',False,'FAIL'),
('G10','costs',{},'UNKNOWN'),('G10','costs',{**DATA['G10']['costs'],'labor':'-5'},'UNKNOWN'),('G10','costs',{**DATA['G10']['costs'],'tax':'NaN'},'UNKNOWN'),('G10','scope_complete',False,'FAIL'),('G10','capacity_available',False,'FAIL'),('G10','quote','Infinity','UNKNOWN')]
for n,(g,k,v,want) in enumerate(MUTATIONS):
    def test(self,g=g,k=k,v=v,want=want): self.r[g]['data'][k]=copy.deepcopy(v);self.gate(g,want)
    setattr(GateTests,f'test_mutation_{n:02}_{g}_{k}',test)
for g in POLICY:
    def missing(self,g=g): self.c['refs'].pop(g);self.gate(g,'UNKNOWN')
    setattr(GateTests,'test_missing_'+g,missing)
    def stale(self,g=g): self.r[g]['checked_at']='2026-10-01T00:00:00Z';self.gate(g,'UNKNOWN')
    setattr(GateTests,'test_stale_'+g,stale)
    def future(self,g=g): self.r[g]['checked_at']='2026-12-04T00:00:00Z';self.gate(g,'UNKNOWN')
    setattr(GateTests,'test_future_'+g,future)
    def wrong_kind(self,g=g): self.r[g]['kind']='search_snippet';self.gate(g,'UNKNOWN')
    setattr(GateTests,'test_snippet_'+g,wrong_kind)
class SettlementTests(unittest.TestCase):
    def setUp(self):
        self.i={'id':'invoice-1','merchant_id':'merchant-1','currency':'USD','amount':'100'}
        self.p={'id':'receipt-1','invoice_id':'invoice-1','merchant_id':'merchant-1','currency':'USD','amount':'100','status':'settled'}
        self.trusted={self.p['id']:copy.deepcopy(self.p)}
    def out(self,ids=None): return reconcile(self.i,[self.p['id']] if ids is None else ids,self.trusted)
    def test_exact_payment(self): self.assertEqual(self.out()['status'],'SETTLED')
    def test_untrusted_id(self): self.assertEqual(self.out(['fake'])['status'],'UNVERIFIED')
    def test_partial(self): self.trusted['receipt-1']['amount']='30';self.assertEqual(self.out()['status'],'PARTIAL')
    def test_no_receipts(self):
        self.trusted={};self.assertEqual(self.out([])['status'],'UNPAID')
    def test_omitted_payment(self): self.assertEqual(self.out([])['status'],'UNVERIFIED')
    def test_duplicate(self): self.assertEqual(self.out(['receipt-1','receipt-1'])['status'],'UNVERIFIED')
    def test_forged_payload(self): self.assertEqual(self.out([self.p])['status'],'UNVERIFIED')
    def test_refund(self):
        self.trusted['refund-1']={**self.p,'id':'refund-1','status':'refunded','amount':'40','original_id':'receipt-1'}
        self.assertEqual(self.out(['receipt-1','refund-1'])['net'],'60')
    def test_unlinked_refund(self):
        self.trusted['refund-1']={**self.p,'id':'refund-1','status':'refunded','amount':'40'}
        self.assertEqual(self.out(['receipt-1','refund-1'])['status'],'UNVERIFIED')
    def test_overrefund(self):
        self.trusted['refund-1']={**self.p,'id':'refund-1','status':'refunded','amount':'110','original_id':'receipt-1'}
        self.assertEqual(self.out(['receipt-1','refund-1'])['status'],'UNVERIFIED')
    def test_omitted_refund_detected(self):
        self.trusted['refund-1']={**self.p,'id':'refund-1','status':'refunded','amount':'100','original_id':'receipt-1'}
        self.assertEqual(self.out(['receipt-1'])['status'],'UNVERIFIED')
for n,(k,v) in enumerate([('currency','EUR'),('merchant_id','wrong'),('invoice_id','wrong'),('amount','101'),('amount','NaN'),('amount','0'),('status','pending'),('status','promised'),('status','invoiced'),('id','other')]):
    def test(self,k=k,v=v): self.trusted['receipt-1'][k]=v;self.assertEqual(self.out()['status'],'UNVERIFIED')
    setattr(SettlementTests,f'test_receipt_{n:02}_{k}',test)
