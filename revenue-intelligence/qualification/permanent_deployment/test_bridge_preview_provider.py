import copy,unittest,base64
from bridge_preview_provider import version_matches,preview_url
V='12345678-1234-4123-8123-123456789abc'
B='38043b17-545e-4cc9-821e-0e121b74e019'
MOD={'name':'front_worker.mjs','content_type':'application/javascript+module','content_base64':base64.b64encode(b'export default {};').decode()}
PLAN={'main_module':'front_worker.mjs','compatibility_date':'2026-09-04','bindings':[{'name':'BRIDGE_ENABLED','type':'plain_text','text':'false'},{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'inherit','version_id':B}],'modules':[MOD]}
URL='https://12345678-musitu-revenue-v2-issuer-edge.mft-education-nexus-93f395f5.workers.dev'
def actual():
    d=copy.deepcopy(PLAN);d['id']=V;d['bindings'][1]={'name':'BRIDGE_SIGNING_PKCS8_B64','type':'secret_text'};d['urls']=[URL];return d
class Tests(unittest.TestCase):
    def test_exact_readback(self):self.assertTrue(version_matches(actual(),PLAN,V))
    def test_unknown_binding_and_secret_disclosure_rejected(self):
        for row in ({'name':'extra','type':'plain_text','text':'x'},{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'secret_text','text':'not-allowed'}):
            d=actual();d['bindings'].append(row) if row['name']=='extra' else d['bindings'].__setitem__(1,row)
            with self.assertRaises(ValueError):version_matches(d,PLAN,V)
    def test_altered_module_and_compatibility_rejected(self):
        for field,value in (('modules',[{**MOD,'content_base64':'YQ=='}]),('compatibility_date','2026-01-01'),('compatibility_flags',['nodejs_compat']),('id',B)):
            d=actual();d[field]=value
            with self.assertRaises(ValueError):version_matches(d,PLAN,V)
    def test_duplicate_binding_and_module_rejected(self):
        for field in ('modules','bindings'):
            d=actual();d[field].append(d[field][0])
            with self.assertRaises(ValueError):version_matches(d,PLAN,V)
    def test_exact_version_url(self):self.assertEqual(preview_url(actual(),'issuer','edge',V),URL)
    def test_wrong_role_account_prefix_and_ambiguous_urls_rejected(self):
        for urls in ([URL.replace('12345678','87654321')],[URL.replace('issuer','resource')],[URL.replace('mft-education-nexus-93f395f5','other')],[URL+'/mcp'],[URL,URL],[]):
            d=actual();d['urls']=urls
            with self.assertRaises(ValueError):preview_url(d,'issuer','edge',V)
    def test_origin_d1_service_readback(self):
        p=copy.deepcopy(PLAN);p['bindings']=[{'name':'DB','type':'d1','id':V},{'name':'MCP_BACKEND','type':'service','service':'musitu-revenue-v2-resource-backend'}]
        d=copy.deepcopy(p);d['id']=V;d['bindings'][0]={'name':'DB','type':'d1','database_id':V};d['bindings'][1]['environment']='production'
        self.assertTrue(version_matches(d,p,V));d['bindings'][1]['service']='other'
        with self.assertRaises(ValueError):version_matches(d,p,V)
if __name__=='__main__':unittest.main()
