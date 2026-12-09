import unittest
from bridge_preview_inventory import verify_inventory
ID='b058fbb7-39c7-45cc-85d8-214e889a8b88'
OTHER='12acd139-e5aa-47f9-b39d-865b5157e33e'
class Fake:
    def __init__(self,pages):self.pages=pages;self.calls=[]
    def history_page(self,role,page):self.calls.append(page);return self.pages[page-1]
class Tests(unittest.TestCase):
    def run_case(self,pages):
        a=Fake(pages);saved=[]
        self.assertEqual(verify_inventory(a,'issuer',{ID},saved.append),{ID})
        self.assertTrue(saved[-1]['exact']);return a
    def test_complete_single(self):
        a=self.run_case([([{'id':ID}],{'count':1,'total_count':1,'page':1,'per_page':100})]);self.assertEqual(a.calls,[1])
    def test_metadata_absent_requires_empty_next_page(self):
        a=self.run_case([([{'id':ID}],{}),([],{'page':2,'count':0})]);self.assertEqual(a.calls,[1,2])
    def test_duplicate_denied(self):
        with self.assertRaises(ValueError):self.run_case([([{'id':ID},{'id':ID}],{'total_count':2})])
    def test_incomplete_denied(self):
        with self.assertRaises(ValueError):self.run_case([([{'id':ID}],{'total_count':2,'total_pages':2})])
    def test_wrong_page_denied(self):
        with self.assertRaises(ValueError):self.run_case([([{'id':ID}],{'page':2,'total_count':1})])
    def test_unknown_version_saved_and_denied(self):
        saved=[];a=Fake([([{'id':ID},{'id':OTHER}],{'total_count':2})])
        with self.assertRaises(ValueError):verify_inventory(a,'issuer',{ID},saved.append)
        self.assertEqual(saved[-1]['pages'][0]['ids'],[ID,OTHER])
        self.assertFalse(saved[-1]['exact'])
    def test_malformed_metadata_denied(self):
        with self.assertRaises(ValueError):self.run_case([([{'id':ID}],{'total_count':True})])
if __name__=='__main__':unittest.main()
