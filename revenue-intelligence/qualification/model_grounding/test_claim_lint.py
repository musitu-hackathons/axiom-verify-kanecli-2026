import unittest
from claim_lint import inspect_claims
class Claims(unittest.TestCase):
    def test_observed_exact_date_and_relative_date(self):
        self.assertEqual(inspect_claims('Deadline Jan 20 2027; registration tomorrow', 'January 20, 2027; registration 2026-12-05', '2026-12-04T12:00:00Z'), [])
    def test_missing_year_is_not_exact_evidence(self):
        self.assertEqual(inspect_claims('Project starts Jan 10; grant ends Feb 1 2027', 'Project starts January 10, 2026', '2026-12-04T12:00:00Z'), [{'kind':'YEAR_UNSTATED','claim':'2026-01-10'}])
    def test_contradiction_and_url(self):
        self.assertEqual(inspect_claims('Deadline 2027-02-01. Source https://example.invalid/a', 'January 20, 2027; https://example.invalid/b', '2026-12-04T12:00:00Z'), [{'kind':'DATE_NOT_OBSERVED','claim':'2027-01-20'},{'kind':'URL_NOT_OBSERVED','claim':'https://example.invalid/b'}])
    def test_as_of_and_same_url_punctuation(self):
        self.assertEqual(inspect_claims('Source https://example.invalid/a', 'As of December 4, 2026, see https://example.invalid/a.', '2026-12-04T12:00:00Z'), [])
if __name__=='__main__': unittest.main(verbosity=2)
