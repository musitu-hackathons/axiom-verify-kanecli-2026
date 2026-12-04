import unittest
from datetime import datetime, timezone
import verify
from evidence import assess

class EvidenceBoundaryTests(unittest.TestCase):
    def test_bare_labels_are_not_evidence(self):
        # v1's oracle labels bare assertions VERIFIED; this is not production qualification.
        labels=dict.fromkeys(verify.GATES,'PASS')
        self.assertEqual(assess(labels,{},'2026-12-03T11:00:00Z')['decision'],'INVALID_RECORD')
    def test_unhashable_gate_input_fails_closed(self):
        labels=dict.fromkeys(verify.GATES,'PASS'); labels['G01']=['PASS']
        try: outcome=verify.qualify(labels)
        except Exception as exc: self.fail(f'Malformed input escaped as {type(exc).__name__}')
        self.assertEqual(outcome,'INVALID_RECORD')

if __name__=='__main__': unittest.main()
