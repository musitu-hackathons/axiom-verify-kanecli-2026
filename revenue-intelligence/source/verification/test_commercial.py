import unittest,copy
from commercial import offer,rank as rank_at
def rank(items):return rank_at(items,NOW)
from evidence import COST_KEYS
NOW='2026-12-03T11:00:00Z'; FUTURE='2026-12-04T11:00:00Z'
REQUIREMENTS=[{'id':'r1','mandatory':True,'status':'covered','proof':'test evidence','acceptance_test':'buyer approves delivery'},{'id':'r2','mandatory':False,'status':'excluded'}]
QUOTE={'currency':'USD','expires_at':FUTURE,'price':'600','deposit':'200','budget':'800','costs':dict.fromkeys(COST_KEYS,'50'),'pre_delivery_cash':'100','terms_verified':True,'payment_rail_verified':True,'milestones':[{'id':'m1','due_at':'2026-12-05T11:00:00Z','amount':'400','acceptance':'verified test'}]}
class OfferTests(unittest.TestCase):
    def setUp(self):self.r=copy.deepcopy(REQUIREMENTS);self.q=copy.deepcopy(QUOTE)
    def out(self):return offer(self.r,self.q,NOW)
    def block(self,expected):self.assertEqual(self.out()['status'],'HOLD');self.assertIn(expected,self.out()['blockers'])
    def test_ready(self):self.assertEqual(self.out()['status'],'DRAFT_READY');self.assertEqual(self.out()['margin'],'300');self.assertEqual(self.out()['excluded'],['r2'])
    def test_no_scope(self):self.r=[];self.block('MISSING_SCOPE')
    def test_expired_quote(self):self.q['expires_at']=NOW;self.block('EXPIRED_OR_CURRENCY_UNKNOWN')
    def test_bad_currency(self):self.q['currency']='usd';self.block('EXPIRED_OR_CURRENCY_UNKNOWN')
    def test_incomplete_costs(self):self.q['costs'].pop('tax');self.block('COSTS_INCOMPLETE')
    def test_quote_below_cost(self):self.q['price']='299';self.block('PRICE_OUTSIDE_FEASIBLE_RANGE')
    def test_quote_at_cost(self):self.q['price']='300';self.block('PRICE_OUTSIDE_FEASIBLE_RANGE')
    def test_quote_over_budget(self):self.q['price']='801';self.block('PRICE_OUTSIDE_FEASIBLE_RANGE')
    def test_deposit_over_price(self):self.q['deposit']='601';self.block('DEPOSIT_CASHFLOW_MISMATCH')
    def test_deposit_below_cash_need(self):self.q['deposit']='99';self.block('DEPOSIT_CASHFLOW_MISMATCH')
    def test_terms_unverified(self):self.q['terms_verified']=False;self.block('TERMS_OR_PAYMENT_UNKNOWN')
    def test_rail_unverified(self):self.q['payment_rail_verified']=False;self.block('TERMS_OR_PAYMENT_UNKNOWN')
    def test_requirement_duplicate(self):self.r.append(self.r[0]);self.block('REQUIREMENT_ID_CONFLICT')
    def test_priority_unknown(self):self.r[0]['mandatory']='true';self.block('REQUIREMENT_PRIORITY_UNKNOWN')
    def test_mandatory_unproven(self):self.r[0]['status']='planned';self.block('MANDATORY_REQUIREMENT_UNPROVEN:r1')
    def test_mandatory_missing_proof(self):self.r[0]['proof']='';self.block('MANDATORY_REQUIREMENT_UNPROVEN:r1')
    def test_mandatory_missing_acceptance(self):self.r[0]['acceptance_test']='';self.block('MANDATORY_REQUIREMENT_UNPROVEN:r1')
    def test_milestones_missing(self):self.q['milestones']=[];self.block('MILESTONES_MISSING')
    def test_milestone_duplicate(self):self.q['milestones'].append(self.q['milestones'][0]);self.block('MILESTONE_INVALID')
    def test_milestone_acceptance_missing(self):self.q['milestones'][0]['acceptance']='';self.block('MILESTONE_INVALID')
    def test_milestone_before_now(self):self.q['milestones'][0]['due_at']=NOW;self.block('MILESTONE_ORDER_INVALID')
    def test_milestone_underpayment(self):self.q['milestones'][0]['amount']='399';self.block('MILESTONE_TOTAL_MISMATCH')
    def test_milestone_overpayment(self):self.q['milestones'][0]['amount']='401';self.block('MILESTONE_TOTAL_MISMATCH')
    def test_negative_price(self):self.q['price']='-10';self.block('MALFORMED_COMMERCIAL_INPUT')
    def test_nan_price(self):self.q['price']='NaN';self.block('MALFORMED_COMMERCIAL_INPUT')
class RankTests(unittest.TestCase):
    def item(self,id='a',margin='300',hours='10',currency='USD',deposit='200',deadline=FUTURE,decision='VERIFIED_OPPORTUNITY',status='DRAFT_READY'):
        return {'id':id,'assessment':{'decision':decision},'offer':{'status':status,'margin':margin,'currency':currency,'deposit':deposit,'expires_at':FUTURE},'delivery_hours':hours,'deadline':deadline}
    def test_excludes_unverified(self):self.assertEqual(rank([self.item(decision='HOLD')]),{})
    def test_excludes_unready(self):self.assertEqual(rank([self.item(status='HOLD')]),{})
    def test_margin_per_hour(self):self.assertEqual(rank([self.item()])['USD'][0]['margin_per_hour'],'30')
    def test_more_profitable_first(self):self.assertEqual([x['id'] for x in rank([self.item(),self.item('b',margin='400')])['USD']],['b','a'])
    def test_deposit_tiebreak(self):self.assertEqual([x['id'] for x in rank([self.item(),self.item('b',deposit='300')])['USD']],['b','a'])
    def test_deadline_tiebreak(self):self.assertEqual([x['id'] for x in rank([self.item(),self.item('b',deadline='2026-12-04T10:00Z')])['USD']],['b','a'])
    def test_currency_separation(self):self.assertEqual(set(rank([self.item(),self.item('b',currency='EUR')])),{'USD','EUR'})
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):rank([self.item(),self.item()])
    def test_zero_hours_rejected(self):
        with self.assertRaises(ValueError):rank([self.item(hours='0')])
    def test_zero_margin_rejected(self):
        with self.assertRaises(ValueError):rank([self.item(margin='0')])
