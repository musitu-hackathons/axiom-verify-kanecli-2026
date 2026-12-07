"""Pinned workerd supports manual redirects; never follow a credential-bearing redirect."""
import asyncio,importlib.util,json,sys,types,unittest
from pathlib import Path
from unittest.mock import patch

class RedirectTests(unittest.TestCase):
    def setUp(self):
        self.calls=[];self.reads=0;self.status=302;self.body='{"committed":true}'
        async def fetch(url,opts):
            self.calls.append((url,opts));owner=self
            class Response:
                status=owner.status
                async def text(self):owner.reads+=1;return owner.body
            return Response()
        self.fetch=fetch
        workers=types.SimpleNamespace(WorkerEntrypoint=object,DurableObject=object,Response=None)
        js=types.SimpleNamespace(crypto=None,Uint8Array=None,fetch=fetch,Object=types.SimpleNamespace(fromEntries=None),AbortSignal=types.SimpleNamespace(timeout=lambda _:None))
        ffi=types.SimpleNamespace(to_js=lambda v,**_:v)
        self.patcher=patch.dict(sys.modules,{'workers':workers,'js':js,'pyodide.ffi':ffi})
        self.patcher.start();self.addCleanup(self.patcher.stop)
        def load(name,filename):
            spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
            m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
        self.bearer=load('redirect_bearer','cloudflare_entry.py')
        with patch.dict(sys.modules,{'cloudflare_entry':self.bearer}):self.oauth=load('redirect_oauth','cloudflare_oauth_gateway.py')
    def assert_manual(self):
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0][1]['redirect'],'manual')
        self.assertEqual(self.calls[0][1]['method'],'POST')
    def test_introspection_denies_redirect_without_reading_body(self):
        a=self.oauth.Default();a.env=types.SimpleNamespace(OAUTH_INTROSPECTION_URL='https://issuer.example/introspect',OAUTH_RESOURCE_CLIENT_ID='test-client',OAUTH_RESOURCE_CLIENT_SECRET='test-secret')
        self.assertIsNone(asyncio.run(a.introspect('t'*48)))
        self.assert_manual();self.assertEqual(self.reads,0)
    def test_introspection_accepts_exact_200_json(self):
        self.status=200;self.body='{"active":false}'
        a=self.oauth.Default();a.env=types.SimpleNamespace(OAUTH_INTROSPECTION_URL='https://issuer.example/introspect',OAUTH_RESOURCE_CLIENT_ID='test-client',OAUTH_RESOURCE_CLIENT_SECRET='test-secret')
        self.assertEqual(asyncio.run(a.introspect('t'*48)),{'active':False})
        self.assert_manual();self.assertEqual(self.reads,1)
    def witness_case(self,tenant,status):
        self.status=status;self.calls.clear();self.reads=0
        class Boundary:
            def __init__(self,*_,**__):pass
            async def review(self,envelope,verify,witness,commit):
                return {'accepted':await witness(['a',1],['b',2])}
        sql=types.SimpleNamespace(exec=lambda *_:types.SimpleNamespace(one=lambda:types.SimpleNamespace(body='fixture')))
        ctx=types.SimpleNamespace(id='tenant-a',storage=types.SimpleNamespace(sql=sql))
        if tenant:
            m=self.oauth;a=m.TenantReviewState();a.ctx=ctx;a.env=types.SimpleNamespace(REVIEW_STATE=types.SimpleNamespace(idFromName=lambda x:x))
            cfg={'pem':'fixture','stream':'stream-a','pin':'f'*64,'minimum_sequence':1,'witness_url':'https://witness.example/advance','witness_token':'w'*48}
            with patch.object(m,'PortableBoundary',Boundary),patch.object(m,'policy',return_value=types.SimpleNamespace(tenants={'tenant-a':'stream-a'})),patch.object(m,'tenant_config',return_value=cfg):
                result=asyncio.run(a.review_for('tenant-a','stream-a','{"document":{"stream":"stream-a"}}'))
        else:
            m=self.bearer;a=m.ReviewState();a.ctx=ctx;a.env=types.SimpleNamespace(REVIEWER_PEM='fixture',REVIEWER_PIN='f'*64,REVIEW_STREAM='stream-a',MIN_SEQUENCE='1',WITNESS_URL='https://witness.example/advance',WITNESS_TOKEN='w'*48)
            with patch.object(m,'PortableBoundary',Boundary):result=asyncio.run(a.review('{}'))
        self.assertEqual(json.loads(result),{'accepted':status==200})
        self.assert_manual();self.assertEqual(self.reads,int(status==200))
    def test_bearer_witness_never_follows_redirect(self):
        for status in (302,307,308,200):
            with self.subTest(status=status):self.witness_case(False,status)
    def test_oauth_witness_never_follows_redirect(self):
        for status in (302,307,308,200):
            with self.subTest(status=status):self.witness_case(True,status)
if __name__=='__main__':unittest.main(verbosity=2)
