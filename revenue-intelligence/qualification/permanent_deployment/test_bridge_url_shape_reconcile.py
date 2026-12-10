import unittest,copy
from bridge_url_shape_reconcile import diagnose
from test_bridge_partial_origin_reconcile import Tests as Fixture,C
URL='https://7159dc28-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev'
class Tests(unittest.TestCase):
    def setUp(self):
        f=Fixture('test_preserved_three_pointers_and_histories_candidate_exact');f.setUp()
        self.base,self.candidate,self.plan=f.b,f.c,f.plan
    def run_shape(self,shape):
        parent=self.candidate
        class Target:
            def call(self,kind,**kw):
                d,info=parent.call(kind,**kw)
                d.pop('urls')
                if shape!='MISSING':d['urls']=shape
                return d,info
        rows=[]
        d=diagnose(self.base,Target(),self.plan,lambda row:rows.append(copy.deepcopy(row)))
        self.assertTrue(rows)
        self.assertNotIn('NEVER_PUBLISH_THIS_VALUE',str(rows))
        self.assertIs(d['provider_mutations'],False)
        self.assertEqual(d['gate2'],'HOLD')
        return d
    def test_classifies_empty_and_exact_without_claiming_route_open(self):
        for shape,category in (([],'EMPTY_LIST'),([URL],'EXACT_SINGLETON')):
            d=self.run_shape(shape)
            self.assertEqual(d.get('url_shape'),category)
            self.assertIs(d.get('closed_locator_compatible'),True)
            self.assertIs(d.get('route_open_verified'),False)
    def test_missing_null_unexpected_and_malformed_are_not_compatible(self):
        for shape,category in (('MISSING','MISSING'),(None,'NULL'),(['https://NEVER_PUBLISH_THIS_VALUE.invalid'],'UNEXPECTED_SINGLETON'),([URL,URL],'MULTIPLE_STRINGS'),([1],'NON_STRING_ELEMENTS'),('NEVER_PUBLISH_THIS_VALUE','NOT_LIST')):
            d=self.run_shape(shape)
            self.assertEqual(d.get('url_shape'),category)
            self.assertIs(d.get('closed_locator_compatible'),False)
            self.assertNotIn('NEVER_PUBLISH_THIS_VALUE',str(d))
    def test_drift_cannot_be_classified_as_verified_closed_locator(self):
        self.base.drift=True
        d=self.run_shape([])
        self.assertEqual(d.get('url_shape'),'EMPTY_LIST')
        self.assertIs(d.get('closed_locator_compatible'),False)
if __name__=='__main__':unittest.main()
