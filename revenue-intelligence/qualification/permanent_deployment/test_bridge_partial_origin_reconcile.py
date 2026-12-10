import copy,unittest
from bridge_partial_origin_reconcile import audit
from bridge_origin_preflight import POINTERS
from bridge_preview_provider import modules
from prepare import NAMES
C='7159dc28-4ae2-43de-832a-3d43c7828853'
class Base:
    def __init__(self):self.open=False;self.drift=False;self.calls=[]
    def _request(self,role,kind):
        self.calls.append((role,kind));assert kind=='ingress'
        return {'enabled':False,'previews_enabled':role=='issuer' and self.open}
    def pointer(self,role):
        self.calls.append((role,'pointer'))
        return {**POINTERS[role],'version_id':C} if role=='issuer' and self.drift else POINTERS[role]
    def history_page(self,role,page):
        self.calls.append((role,'history'));ids=[POINTERS[role]['version_id']]+([C] if role=='issuer' else [])
        return [{'id':i} for i in ids],{'page':page,'count':len(ids),'per_page':100,'total_count':len(ids),'total_pages':1}
class Candidate:
    role='issuer'
    def __init__(self,plan):self.plan=plan;self.url=True;self.secret_marker='NEVER_PUBLISH_THIS_VALUE'
    def call(self,kind,**kw):
        assert kind=='detail'
        d=copy.deepcopy(self.plan);d['id']=C
        d['urls']=['https://7159dc28-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev'] if self.url else []
        d['unrelated']=self.secret_marker
        return d,{}
class Tests(unittest.TestCase):
    def setUp(self):
        self.plan={'main_module':'m.mjs','compatibility_date':'2026-09-04','modules':[{'name':'m.mjs','content_type':'application/javascript+module','content_base64':'YQ=='}],'bindings':[{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'inherit','version_id':POINTERS['issuer']['version_id']}]}
        self.b=Base();self.c=Candidate(self.plan)
        self.c.plan={**self.plan,'bindings':[{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'secret_text'}]}
    def go(self):
        rows=[]
        d=audit(self.b,self.c,self.plan,rows.append)
        self.assertTrue(rows)
        self.assertNotIn(self.c.secret_marker,str(d)+str(rows))
        self.assertIs(d['provider_mutations'],False);self.assertEqual(d['gate2'],'HOLD')
        return d
    def test_preserved_three_pointers_and_histories_candidate_exact(self):
        d=self.go()
        self.assertEqual(d['classification'],'PARTIAL_ORIGIN_READBACK_OBSERVED_EXACT_CLOSED')
        self.assertEqual(set(d['roles']),set(NAMES))
        self.assertTrue(all(all(v=='PASS' for v in x.values()) for x in d['roles'].values()))
        self.assertEqual(d['candidate']['version_matches'],'PASS')
    def test_missing_preview_url_not_misrepresented_as_open_or_verified(self):
        self.c.url=False
        d=self.go()
        self.assertEqual(d['classification'],'PARTIAL_ORIGIN_READBACK_UNVERIFIED')
        self.assertEqual(d['candidate']['preview_url'],'UNVERIFIED')
        self.assertEqual(d['roles']['issuer']['ingress'],'PASS')
        self.assertEqual(d['candidate']['version_matches'],'PASS')
    def test_open_or_pointer_drift_reported_without_mutation(self):
        self.b.open=True;self.b.drift=True
        d=self.go()
        self.assertEqual(d['classification'],'PARTIAL_ORIGIN_READBACK_UNVERIFIED')
        self.assertEqual(d['roles']['issuer']['ingress'],'UNVERIFIED')
        self.assertEqual(d['roles']['issuer']['pointer'],'UNVERIFIED')
        self.assertEqual(d['roles']['resource']['pointer'],'PASS')
if __name__=='__main__':unittest.main()
