import unittest,copy
from procurement import extract
NOW='2026-12-03T11:00:00Z'; SOURCE='https://procurement.example/ocds'
BASE={'ocid':'ocds-test-001','id':'compiled-001','date':'2026-12-03T10:00:00Z','tag':['compiled'],'buyer':{'id':'buyer-1','name':'Synthetic buyer'},'tender':{'id':'tender-1','title':'Synthetic software contract','status':'active','tenderPeriod':{'startDate':'2026-12-01T00:00:00Z','endDate':'2026-12-04T13:00:00+02:00'},'documents':[{'documentType':'tenderNotice','url':'https://procurement.example/notice'}],'value':{'amount':'5000','currency':'USD'}}}
class Procurement(unittest.TestCase):
    def setUp(self):self.r=copy.deepcopy(BASE)
    def out(self,source=SOURCE,now=NOW):return extract(self.r,source,now)
    def reason(self,r,status='HOLD'):self.assertEqual(self.out()['status'],status);self.assertIn(r,self.out()['reason'])
    def test_positive_discovery_not_qualification(self):
        result=self.out();self.assertEqual(result['status'],'DISCOVERED');self.assertEqual(result['candidate']['funding'],'UNKNOWN');self.assertEqual(result['candidate']['estimate']['classification'],'ESTIMATE_NOT_FUNDING')
    def test_no_estimate(self):self.r['tender'].pop('value');self.assertIsNone(self.out()['candidate']['estimate'])
    def test_invalid_source(self):self.assertEqual(self.out('file:///secret')['reason'],['INVALID_SOURCE'])
    def test_naive_clock(self):self.assertEqual(self.out(now='2026-12-03T11:00')['status'],'HOLD')
    def test_raw_release(self):self.r['tag']=['tender'];self.reason('COMPILED_RELEASE_REQUIRED')
    def test_future_release(self):self.r['date']='2026-12-04T00:00Z';self.reason('FUTURE_RELEASE')
    def test_unknown_status(self):self.r['tender']['status']='unknown';self.reason('UNKNOWN_TENDER_STATUS')
    def test_deadline_missing(self):self.r['tender']['tenderPeriod'].pop('endDate');self.reason('DEADLINE_UNKNOWN')
    def test_exact_deadline(self):self.r['tender']['tenderPeriod']['endDate']='2026-12-03T13:00+02:00';self.reason('DEADLINE_PASSED','REJECTED')
    def test_start_future(self):self.r['tender']['tenderPeriod']['startDate']='2026-12-03T11:00:01Z';self.reason('NOT_YET_OPEN','REJECTED')
    def test_award_active(self):self.r['awards']=[{'id':'award','status':'active'}];self.reason('AWARD_ALREADY_ACTIVE')
    def test_award_malformed(self):self.r['awards']=[None];self.reason('MALFORMED_AWARDS')
    def test_contract_active(self):self.r['contracts']=[{'id':'contract','status':'active'}];self.reason('CONTRACT_HISTORY_REVIEW_REQUIRED')
    def test_contract_malformed(self):self.r['contracts']={};self.reason('MALFORMED_CONTRACTS')
    def test_docs_malformed(self):self.r['tender']['documents']=[1];self.reason('MALFORMED_DOCUMENTS')
    def test_title_missing(self):self.r['tender']['title']='';self.reason('TITLE_UNKNOWN')
    def test_no_original_notice(self):self.r['tender']['documents']=[{'documentType':'awardNotice','url':'https://procurement.example/award'}];self.reason('ORIGINAL_NOTICE_REQUIRED')
    def test_no_credentialed_url(self):self.r['tender']['documents'][0]['url']='https://user:pw@procurement.example/notice';self.reason('ORIGINAL_NOTICE_REQUIRED')
    def test_invalid_currency(self):self.r['tender']['value']['currency']='US';self.reason('MALFORMED_TENDER_VALUE')
    def test_negative_estimate(self):self.r['tender']['value']['amount']='-50';self.reason('INVALID_OR_INCOMPLETE_RELEASE')
    def test_duplicate_notice(self):self.r['tender']['documents']*=2;self.assertEqual(len(self.out()['candidate']['notice_urls']),1)
for val in ('cancelled','complete','unsuccessful','withdrawn','planning','planned'):
    def case(self,val=val):self.r['tender']['status']=val;self.reason('NOT_OPEN','REJECTED')
    setattr(Procurement,'test_closed_'+val,case)
for k in ('ocid','id'):
    def case(self,k=k):self.r.pop(k);self.reason('MISSING_RELEASE_ID')
    setattr(Procurement,'test_id_missing_'+k,case)
for k in ('id','name'):
    def case(self,k=k):self.r['buyer'].pop(k);self.reason('MISSING_BUYER_TENDER_IDENTITY')
    setattr(Procurement,'test_buyer_missing_'+k,case)
