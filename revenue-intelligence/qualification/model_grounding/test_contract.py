import unittest,json
from structured_contract import validate
class ContractTests(unittest.TestCase):
    def run_case(self, decision='PASS', quote='Budget approved', reason='SUPPORTED', **extra):
        return validate(json.dumps(dict(decision=decision,evidence=quote,reason=reason,**extra)), 'Budget approved but start year unspecified')
    def test_no_model_admission(self):
        self.assertEqual(self.run_case()['effective_disposition'],'HOLD')
    def test_exact_quote(self):
        self.assertFalse(self.run_case(quote='Budget paid')['valid'])
    def test_reason_consistency(self):
        self.assertFalse(self.run_case(decision='REJECT',reason='MISSING')['valid'])
    def test_reject_is_ungraded(self):
        r=self.run_case(decision='REJECT',reason='CONTRADICTION');self.assertTrue(r['valid']);self.assertEqual(r['effective_disposition'],'HOLD')
    def test_extra_assertion(self):
        self.assertFalse(self.run_case(assertion='Renewal never occurred')['valid'])
    def test_duplicate_keys(self):
        self.assertFalse(validate('{"decision":"HOLD","decision":"PASS","evidence":"Budget approved","reason":"SUPPORTED"}','Budget approved')['valid'])
    def test_empty_and_malformed(self):
        for raw in ['', '{}', '[]', '{"decision":"HOLD","evidence":"","reason":"MISSING"}']:
            self.assertFalse(validate(raw,'Budget approved')['valid'])
    def test_hold_valid(self):
        r=self.run_case(decision='HOLD',reason='MISSING');self.assertTrue(r['valid']);self.assertEqual(r['authority'],'NONE')
if __name__=='__main__':unittest.main()
