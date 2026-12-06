"""Cross-repository real issuer -> frozen Python ResourcePolicy contract.
No live D1, Cloudflare, ChatGPT, customer or witness. Fixture keys only.
"""
import asyncio,base64,hashlib,json,os,re,subprocess,time,unittest
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
from oauth_resource import ResourcePolicy
ISSUER='https://revenue-v2-auth.mftintelligence.com'
RESOURCE='https://revenue-v2-stage.mftintelligence.com/mcp'
CALLBACK='https://chatgpt.com/connector/oauth/revenue-contract'
CLIENT='contract_client'
AUTH='Basic '+base64.b64encode(('contract-resource:'+'s'*64).encode()).decode()
VERIFIER='v'*64
CHALLENGE=base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip('=')
POLICY={'issuer':ISSUER,'resource':RESOURCE,'clients':[CLIENT],'subjects':{'subject-a':'tenant-a','subject-b':'tenant-b'},'tenants':{'tenant-a':'stream-a','tenant-b':'stream-b'}}
class Contract(unittest.TestCase):
    def setUp(self):
        self.p=subprocess.Popen(['node','--experimental-sqlite',str(Path(__file__).with_name('issuer_bridge.mjs')),os.environ['CANONICAL_ISSUER_ROOT']],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8')
        self.addCleanup(self.close)
        self.policy=ResourcePolicy(POLICY)
        self.calls=0
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        self.p.stdout.close()
    def rpc(self,x):
        self.p.stdin.write(json.dumps(x)+'\n');self.p.stdin.flush()
        raw=self.p.stdout.readline()
        self.assertTrue(raw,'issuer bridge ended')
        o=json.loads(raw);self.assertFalse(o.get('bridge_error',False))
        return o
    def request(self,path,form=None,headers=None):
        x={'path':path,'method':'GET' if form is None else 'POST','headers':headers or {}}
        if form is not None:
            x['body']=urlencode(form);x['headers']={'Content-Type':'application/x-www-form-urlencoded',**x['headers']}
        return self.rpc(x)
    def start(self,**overrides):
        p={'response_type':'code','client_id':CLIENT,'redirect_uri':CALLBACK,'resource':RESOURCE,'scope':'revenue.review','code_challenge':CHALLENGE,'code_challenge_method':'S256','state':'fixture-state',**overrides}
        return self.request('/oauth/authorize?'+urlencode(p))
    def issue(self,key='a'*64,client=CLIENT):
        a=self.start(client_id=client);self.assertEqual(a['status'],200)
        f=re.search(r'name="flow_id" value="([^"]+)"',a['body']);self.assertIsNotNone(f)
        cookie=a['headers']['set-cookie'].split(';',1)[0]
        b=self.request('/oauth/authorize',{'flow_id':f.group(1),'account_key':key},{'Cookie':cookie})
        self.assertEqual(b['status'],302)
        dest=urlsplit(b['headers']['location']);self.assertEqual(dest.scheme+'://'+dest.netloc+dest.path,CALLBACK)
        q=parse_qs(dest.query);self.assertEqual(q['state'],['fixture-state'])
        fields={'grant_type':'authorization_code','client_id':client,'redirect_uri':CALLBACK,'resource':RESOURCE,'code':q['code'][0],'code_verifier':VERIFIER}
        t=self.request('/oauth/token',fields);self.assertEqual(t['status'],200)
        self.assertEqual(self.request('/oauth/token',fields)['status'],400)
        o=json.loads(t['body']);self.assertEqual(o['scope'],'revenue.review')
        return o['access_token']
    async def inspect(self,token,auth=AUTH):
        self.calls+=1
        r=self.request('/oauth/introspect',{'token':token,'token_type_hint':'access_token'},{'Authorization':auth})
        return json.loads(r['body']) if r['status']==200 else None
    def principal(self,token,auth=AUTH):
        async def query(t):return await self.inspect(t,auth)
        return asyncio.run(self.policy.authorize('Bearer '+token,query,int(time.time())))
    def test_metadata_and_actual_grants(self):
        d=self.request('/.well-known/oauth-authorization-server')
        self.assertEqual(d['status'],200);o=json.loads(d['body'])
        self.assertEqual(o['issuer'],self.policy.metadata()['authorization_servers'][0])
        self.assertEqual(o['scopes_supported'],self.policy.metadata()['scopes_supported'])
        self.assertEqual(o['introspection_endpoint'],ISSUER+'/oauth/introspect')
        for key,tenant,stream in [('a'*64,'tenant-a','stream-a'),('b'*64,'tenant-b','stream-b')]:
            token=self.issue(key);p=self.principal(token)
            self.assertIsNotNone(p);self.assertEqual((p.tenant,p.stream),(tenant,stream))
            self.assertTrue(self.policy.permits(p,{'document':{'stream':stream}}))
            self.assertFalse(self.policy.permits(p,{'document':{'stream':'stream-b' if stream=='stream-a' else 'stream-a'}}))
    def test_revocation_checked_fresh_and_other_tenant_unaffected(self):
        a,b=self.issue(),self.issue('b'*64)
        self.assertIsNotNone(self.principal(a));n=self.calls
        self.assertEqual(self.request('/oauth/revoke',{'token':a,'client_id':CLIENT})['status'],200)
        self.assertIsNone(self.principal(a));self.assertEqual(self.calls,n+1)
        self.assertEqual(self.principal(b).tenant,'tenant-b')
    def test_expiration_and_rotation(self):
        a,b=self.issue(),self.issue('b'*64)
        self.assertTrue(self.rpc({'op':'expire','token':a})['ok'])
        self.assertIsNone(self.principal(a))
        self.assertIsNotNone(self.principal(b))
        self.assertTrue(self.rpc({'op':'rotate','subject':'subject-b'})['ok'])
        self.assertIsNone(self.principal(b))
        self.assertEqual(self.principal(self.issue('b'*64)).tenant,'tenant-b')
    def test_client_generation_and_enrollment(self):
        a=self.issue()
        self.assertIsNotNone(self.principal(a))
        self.rpc({'op':'disable_client'});self.rpc({'op':'enable_client'})
        self.assertIsNone(self.principal(a))
        self.assertIsNone(self.principal(self.issue('c'*64)))
        self.assertIsNone(self.principal(self.issue(client='other_client')))
        self.assertIsNotNone(self.principal(self.issue()))
    def test_other_scope_resource_and_wrong_introspection_auth(self):
        self.assertEqual(self.start(scope='axiom.execute')['status'],400)
        self.assertEqual(self.start(resource='https://mcp.mftintelligence.com/mcp')['status'],400)
        self.assertIsNone(self.principal(self.issue(),auth='Basic '+base64.b64encode(b'contract-resource:bad').decode()))
        self.assertIsNone(self.principal('x'*64))
if __name__=='__main__':unittest.main(verbosity=2)
