import unittest
from bridge_origin_activation import *
H='a'*40;M='b'*40;B='review/test'
def pr(actor):
    return {'number':46,'merged':True,'merge_commit_sha':M,'merged_by':{'id':actor},'head':{'sha':H,'ref':B,'repo':{'id':REPO}},'base':{'ref':BRANCH,'repo':{'id':REPO}}}
def reviews(commit=H,state='APPROVED'):
    return [{'user':{'id':REVIEWER},'state':state,'commit_id':commit}]
class Tests(unittest.TestCase):
    def test_owner_merge_approved(self):approved_merge(pr(OWNER),reviews(),46,H,M,B)
    def test_reviewer_merge_with_separate_owner_activation(self):approved_merge(pr(REVIEWER),reviews(),46,H,M,B,owner_activation=True)
    def test_reviewer_merge_alone_denied(self):
        with self.assertRaises(ValueError):approved_merge(pr(REVIEWER),reviews(),46,H,M,B)
    def test_wrong_review_head_denied(self):
        with self.assertRaises(ValueError):approved_merge(pr(OWNER),reviews('c'*40),46,H,M,B)
    def test_dismissed_approval_denied(self):
        with self.assertRaises(ValueError):approved_merge(pr(OWNER),reviews()+reviews(state='DISMISSED'),46,H,M,B)
    def test_unknown_merge_actor_denied(self):
        with self.assertRaises(ValueError):approved_merge(pr(999),reviews(),46,H,M,B,owner_activation=True)
if __name__=='__main__':unittest.main()
