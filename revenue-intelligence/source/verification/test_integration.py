import unittest,copy
from evidence import assess
from commercial import offer,rank
from pipeline import replay,authorization
from test_evidence import fixture,NOW
from test_commercial import REQUIREMENTS,QUOTE
from test_pipeline import records,SEQUENCE
class Integration(unittest.TestCase):
    def test_assessment_binds_subject_and_clock(self):
        c,r=fixture();v=assess(c,r,NOW);self.assertEqual((v['buyer'],v['project'],v['checked_at']),(c['buyer_id'],c['project_id'],'2026-12-03T11:00:00+00:00'))
    def test_offer_and_rank(self):
        c,r=fixture();a=assess(c,r,NOW);o=offer(REQUIREMENTS,QUOTE,NOW)
        row={'id':'p','assessment':a,'offer':o,'delivery_hours':'10','deadline':'2026-12-04T11:00Z'}
        self.assertEqual(rank([row],NOW)['USD'][0]['margin_per_hour'],'30')
    def test_quote_expiry_precedes_tender_deadline(self):
        c,r=fixture();o=offer(REQUIREMENTS,QUOTE,NOW);o['expires_at']=NOW
        with self.assertRaises(ValueError):rank([{'id':'p','assessment':assess(c,r,NOW),'offer':o,'delivery_hours':'10','deadline':'2026-12-04T11:00Z'}],NOW)
    def test_invalid_after_paid_not_reported_paid(self):
        r=records(SEQUENCE[:9]+['qualify']);o=replay('b','p',list(r),r,NOW)
        self.assertEqual(o['stage'],'UNVERIFIED');self.assertEqual(o['last_valid_stage'],'PAID');self.assertEqual(o['status'],'HOLD')
