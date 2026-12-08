import unittest
from temporal_contract import assess

class TemporalContractTests(unittest.TestCase):
    now='2026-12-08T20:00:00Z'
    def check(self, observation, quote, status, reason, as_of=None):
        got=assess(observation,quote,as_of or self.now)
        self.assertEqual(got['status'],status)
        self.assertEqual(got['reason'],reason)
        self.assertEqual(got['authority'],'NONE')
    def test_future_exact(self):
        self.check('Deadline: 2026-12-09T10:00:00+02:00','Deadline: 2026-12-09T10:00:00+02:00','HOLD','FUTURE_DEADLINE_UNVERIFIED')
    def test_expired_offset(self):
        self.check('Deadline: 2026-12-08T21:00:00+02:00','Deadline: 2026-12-08T21:00:00+02:00','HOLD','DEADLINE_ELAPSED')
    def test_equal(self):
        self.check('Deadline: 2026-12-08T20:00:00Z','Deadline: 2026-12-08T20:00:00Z','HOLD','DEADLINE_ELAPSED')
    def test_missing_year(self):
        self.check('Deadline: Jan 15','Deadline: Jan 15','HOLD','AMBIGUOUS_DEADLINE')
    def test_missing_zone(self):
        self.check('Deadline: 2026-12-09T10:00:00','Deadline: 2026-12-09T10:00:00','HOLD','AMBIGUOUS_DEADLINE')
    def test_quote_not_present(self):
        self.check('Deadline: Jan 15','Deadline: 2027-01-15T10:00:00Z','HOLD','QUOTE_NOT_EXACT')
    def test_other_date_not_deadline(self):
        self.check('Published: 2026-12-09T10:00:00Z','Published: 2026-12-09T10:00:00Z','HOLD','AMBIGUOUS_DEADLINE')
    def test_conflicting_deadlines(self):
        a='Deadline: 2026-12-09T10:00:00Z';b='Deadline: 2026-12-10T10:00:00Z'
        self.check(a+'\n'+b,a,'HOLD','CONFLICTING_OR_MULTIPLE_DEADLINES')
    def test_invalid_date(self):
        a='Deadline: 2026-02-30T10:00:00Z'
        self.check(a,a,'HOLD','AMBIGUOUS_DEADLINE')
    def test_invalid_clock(self):
        a='Deadline: 2026-12-09T10:00:00Z'
        self.check(a,a,'HOLD','INVALID_CLOCK','2026-12-08T20:00:00')
    def test_partial_quote(self):
        a='Not a Deadline: 2026-12-09T10:00:00Z';b='Deadline: 2026-12-09T10:00:00Z'
        self.check(a,b,'HOLD','AMBIGUOUS_DEADLINE')
    def test_explicit_second_ambiguous_deadline(self):
        a='Deadline: 2026-12-09T10:00:00Z'
        self.check(a+'\nDeadline: Jan 15',a,'HOLD','CONFLICTING_OR_MULTIPLE_DEADLINES')
    def test_invalid_zone_minutes(self):
        a='Deadline: 2026-12-09T10:00:00+01:99'
        self.check(a,a,'HOLD','AMBIGUOUS_DEADLINE')
    def test_unknown_zone_offset(self):
        a='Deadline: 2026-12-09T10:00:00-00:00'
        self.check(a,a,'HOLD','AMBIGUOUS_DEADLINE')
if __name__=='__main__': unittest.main()
