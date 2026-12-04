import asyncio, copy, unittest
from oauth_resource import ResourcePolicy

NOW=1796385600
ISS='https://issuer.example'
RESOURCE='https://mcp.example/mcp'
BASE={'active':True,'iss':ISS,'aud':RESOURCE,'sub':'alice','client_id':'chat-client','token_type':'Bearer','scope':'revenue.review','exp':NOW+60,'iat':NOW-10}
POLICY={'issuer':ISS,'resource':RESOURCE,'clients':['chat-client'],'subjects':{'alice':'tenant-a','bob':'tenant-b'},'tenants':{'tenant-a':'stream-a','tenant-b':'stream-b'}}

class OAuthResourceTests(unittest.TestCase):
    def setUp(self):
        self.policy=ResourcePolicy(POLICY)
        self.claim=copy.deepcopy(BASE)
        self.calls=[]
    async def inspect(self,token):self.calls.append(token);return copy.deepcopy(self.claim)
    def auth(self,header='Bearer '+('x'*48)):
        return asyncio.run(self.policy.authorize(header,self.inspect,NOW))
    def test_authenticated_tenant_is_server_mapped(self):
        self.claim['tenant']='tenant-b';self.claim['stream']='stream-b'
        p=self.auth();self.assertIsNotNone(p);self.assertEqual((p.tenant,p.stream),('tenant-a','stream-a'))
        self.assertTrue(self.policy.permits(p,{'document':{'stream':'stream-a'}}))
        self.assertFalse(self.policy.permits(p,{'document':{'stream':'stream-b'}}))
    def test_second_tenant_is_distinct(self):
        self.claim['sub']='bob';p=self.auth();self.assertEqual((p.tenant,p.stream),('tenant-b','stream-b'))
        self.assertFalse(self.policy.permits(p,{'document':{'stream':'stream-a'}}))
    def test_bad_claims_denied(self):
        for k,v in [('active',False),('active',1),('iss','https://evil.example'),('aud','https://other.example/mcp'),('aud',[RESOURCE,'https://other.example/mcp']),('sub','mallory'),('client_id','other'),('scope','revenue.read'),('exp',NOW),('exp',True),('iat',NOW+1),('nbf',NOW+1),('token_type','refresh_token')]:
            with self.subTest(key=k,value=v):
                self.claim={**BASE,k:v};self.assertIsNone(self.auth())
    def test_missing_claims_denied(self):
        for k in BASE:
            with self.subTest(key=k):
                self.claim={**BASE};self.claim.pop(k);self.assertIsNone(self.auth())
    def test_no_cache_revocation_checked_each_request(self):
        self.assertIsNotNone(self.auth());self.claim['active']=False;self.assertIsNone(self.auth());self.assertEqual(len(self.calls),2)
    def test_invalid_headers_not_introspected(self):
        for h in (None,'Basic abc','Bearer a,b','Bearer a b','Bearer '+('x'*8193),'Bearer \r\nfoo'):
            self.assertIsNone(self.auth(h))
        self.assertEqual(self.calls,[])
    def test_provider_outage_denied(self):
        async def unavailable(_):raise RuntimeError('offline')
        self.assertIsNone(asyncio.run(self.policy.authorize('Bearer '+('x'*48),unavailable,NOW)))
    def test_duplicate_stream_config_rejected(self):
        p=copy.deepcopy(POLICY);p['tenants']['tenant-b']='stream-a'
        with self.assertRaises(ValueError):ResourcePolicy(p)
    def test_unknown_membership_config_rejected(self):
        p=copy.deepcopy(POLICY);p['subjects']['alice']='absent'
        with self.assertRaises(ValueError):ResourcePolicy(p)
    def test_route_never_dispatches_cross_tenant(self):
        sent=[]
        async def review(tenant,stream,envelope):sent.append((tenant,stream));return {'status':'TEST_OK'}
        p=self.auth()
        denied=asyncio.run(self.policy.route(p,{'document':{'stream':'stream-b'}},review))
        self.assertEqual(denied,{'status':'HOLD','reason':'TENANT_STREAM_MISMATCH','authority':'NONE'})
        self.assertEqual(sent,[])
        allowed=asyncio.run(self.policy.route(p,{'document':{'stream':'stream-a'}},review))
        self.assertEqual(allowed,{'status':'TEST_OK'});self.assertEqual(sent,[('tenant-a','stream-a')])
    def test_metadata_is_pinned(self):
        self.assertEqual(self.policy.metadata(),{'resource':RESOURCE,'authorization_servers':[ISS],'scopes_supported':['revenue.review'],'bearer_methods_supported':['header']})

if __name__=='__main__':unittest.main()
