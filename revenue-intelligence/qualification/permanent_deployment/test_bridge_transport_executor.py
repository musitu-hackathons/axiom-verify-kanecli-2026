import io,json,unittest
from bridge_transport_executor import Provider
ACCOUNT='a'*32;TOKEN='b'*32;VID='12345678-1234-4123-8123-123456789abc'
class Response(io.BytesIO):
    status=200
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Opener:
    def __init__(self):self.calls=[];self.fail=False;self.response={'success':True,'errors':[],'result':{'id':VID},'result_info':{}}
    def __call__(self,req,timeout):
        self.calls.append(req)
        if self.fail:raise TimeoutError()
        return Response(json.dumps(self.response).encode())
class Tests(unittest.TestCase):
    def setUp(self):self.op=Opener();self.p=Provider(ACCOUNT,TOKEN,'origin','issuer',self.op)
    def test_fixed_get_endpoints(self):
        for kind,kwargs,suffix in [('ingress',{},'/scripts/musitu-revenue-v2-issuer-origin/subdomain'),('deployments',{},'/scripts/musitu-revenue-v2-issuer-origin/deployments'),('history',{'page':1},'/workers/musitu-revenue-v2-issuer-origin/versions?page=1&per_page=100'),('detail',{'vid':VID},'/workers/musitu-revenue-v2-issuer-origin/versions/'+VID+'?include=modules')]:
            self.p.call(kind,**kwargs)
            r=self.op.calls[-1];self.assertEqual(r.get_method(),'GET');self.assertEqual(r.full_url,'https://api.cloudflare.com/client/v4/accounts/'+ACCOUNT+'/workers'+suffix);self.assertIsNone(r.data)
    def test_arbitrary_and_malformed_operations_denied(self):
        for kind,kwargs in [('deploy',{}),('delete',{}),('history',{'page':3}),('detail',{'vid':'../other'}),('ingress',{'plan':{}}),('open',{}),('create',{'plan':{}})]:
            with self.assertRaises(ValueError):self.p.call(kind,**kwargs)
        self.assertEqual(self.op.calls,[])
    def test_bad_provider_envelope_denied(self):
        self.op.response={'success':False,'errors':[{'code':1}],'result':{}}
        with self.assertRaises(ValueError):self.p.call('ingress')
    def test_provider_ambiguity_never_retried(self):
        self.op.fail=True
        with self.assertRaises(TimeoutError):self.p.call('ingress')
        self.assertEqual(len(self.op.calls),1)
    def test_fixed_edge_identity(self):
        p=Provider(ACCOUNT,TOKEN,'edge','resource',self.op);p.call('ingress')
        self.assertTrue(self.op.calls[-1].full_url.endswith('/scripts/musitu-revenue-v2-resource-edge/subdomain'))
    def test_wrong_role_or_account_denied(self):
        for account,side,role in [('invalid','origin','issuer'),(ACCOUNT,'origin','backend'),(ACCOUNT,'edge','../issuer')]:
            with self.assertRaises(ValueError):Provider(account,TOKEN,side,role,self.op)
if __name__=='__main__':unittest.main()
