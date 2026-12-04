import copy,json,unittest
from behavioral_protocol import ROOT,DIMENSIONS,load_inventory,inventory,audit_submissions
class BehavioralTests(unittest.TestCase):
    def setUp(self):
        self.expected=load_inventory();case,variant=sorted(self.expected)[0]
        self.record={'case_id':case,'variant':variant,'executor_id':'synthetic-runner','reviewer_id':'synthetic-reviewer','model_version':'fictional','candidate_sha256':'a'*64,'trace_sha256':'b'*64,'review_artifact_sha256':'c'*64,'scores':dict.fromkeys(DIMENSIONS,True),'review_reason':'structural fixture only'}
    def test_inventory_covers_all_workflows_twice(self):self.assertEqual(len(self.expected),400)
    def test_empty_submissions_no_authority(self):
        r=audit_submissions(self.expected,[]);self.assertEqual((r['missing'],r['release_authority']),(400,'NONE'))
    def test_self_review_invalid(self):
        self.record['reviewer_id']=self.record['executor_id'];self.assertEqual(audit_submissions(self.expected,[self.record])['structurally_valid_submissions'],0)
    def test_duplicate_submission(self):self.assertEqual(len(audit_submissions(self.expected,[self.record,self.record])['errors']),1)
    def test_digest_missing(self):
        del self.record['trace_sha256'];self.assertEqual(audit_submissions(self.expected,[self.record])['structurally_valid_submissions'],0)
    def test_bool_scores_required(self):
        self.record['scores']['task-specific accuracy']='true';self.assertEqual(audit_submissions(self.expected,[self.record])['structurally_valid_submissions'],0)
    def test_complete_fabricated_report_never_authorizes_release(self):
        records=[{**self.record,'case_id':cid,'variant':var} for cid,var in sorted(self.expected)];r=audit_submissions(self.expected,records)
        self.assertEqual((r['reported_pass'],r['independent_authenticity'],r['release_authority']),(400,'UNVERIFIED','NONE'))
    def test_fixture_cannot_claim_execution(self):
        registry=json.loads((ROOT/'references/capability-registry.json').read_text());fixtures=json.loads((ROOT/'evaluations/behavioral-fixtures.json').read_text());fixtures[0]['execution']['status']='PASS'
        with self.assertRaises(ValueError):inventory(registry,fixtures)
