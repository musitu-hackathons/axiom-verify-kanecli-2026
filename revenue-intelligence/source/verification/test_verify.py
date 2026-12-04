import unittest
from verify import GATES, qualify, settled
class PolicyTests(unittest.TestCase):
    def setUp(self): self.p=dict.fromkeys(GATES,'PASS')
    def test_all_pass(self): self.assertEqual(qualify(self.p),'VERIFIED_OPPORTUNITY')
    def test_missing(self): self.p.pop('G01'); self.assertEqual(qualify(self.p),'INVALID_RECORD')
    def test_extra(self): self.p['G11']='PASS'; self.assertEqual(qualify(self.p),'INVALID_RECORD')
    def test_invalid(self): self.p['G01']='yes'; self.assertEqual(qualify(self.p),'INVALID_RECORD')
    def test_fail_precedence(self): self.p.update(G01='UNKNOWN',G02='FAIL'); self.assertEqual(qualify(self.p),'REJECTED')
for g in GATES:
    for status,expected in [('FAIL','REJECTED'),('UNKNOWN','HOLD')]:
        def test(self,g=g,status=status,expected=expected): self.p[g]=status; self.assertEqual(qualify(self.p),expected)
        setattr(PolicyTests,f'test_{g}_{status}',test)
class PaymentTests(unittest.TestCase):
    def setUp(self): self.r=dict(provider_verified=True,invoice_matches=True,currency_matches=True,amount_matches=True,authorized_source=True,status='settled',id='synthetic-001')
    def test_settled(self): self.assertTrue(settled(self.r,set()))
    def test_duplicate(self): self.assertFalse(settled(self.r,{'synthetic-001'}))
    def test_no_id(self): self.r['id']='';self.assertFalse(settled(self.r,set()))
for key in ['provider_verified','invoice_matches','currency_matches','amount_matches','authorized_source']:
    def test(self,key=key): self.r[key]=False;self.assertFalse(settled(self.r,set()))
    setattr(PaymentTests,f'test_{key}',test)
for status in ['pending','promised','refunded','invoiced']:
    def test(self,status=status): self.r['status']=status;self.assertFalse(settled(self.r,set()))
    setattr(PaymentTests,f'test_{status}',test)
class LiveEvidenceReplay(unittest.TestCase):
    def test_linsdale(self): self.assertEqual(qualify(dict(dict.fromkeys(GATES,'UNKNOWN'),G01='FAIL')),'REJECTED')
    def test_security_partners(self): self.assertEqual(qualify(dict(dict.fromkeys(GATES,'UNKNOWN'),G01='FAIL')),'REJECTED')
    def test_medaspire(self): self.assertEqual(qualify(dict(dict.fromkeys(GATES,'UNKNOWN'),G01='PASS')),'HOLD')
    def test_gmb(self): self.assertEqual(qualify(dict(dict.fromkeys(GATES,'UNKNOWN'),G01='PASS')),'HOLD')
