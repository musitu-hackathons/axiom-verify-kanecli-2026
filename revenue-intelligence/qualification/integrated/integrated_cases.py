"""Actual local workerd gateway test, synthetic issuer and witness transport only."""
import base64,hashlib,http.client,json,os,re,ssl,sqlite3,subprocess,tempfile,unittest
from urllib.parse import urlencode,urlsplit,parse_qs
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone,timedelta
from trust_boundary import canonical,initialize_state
from cloudflare_port import export_state
from test_runtime_cli import fixture,shifted,NOW,stamp

def req(path,body=None,token=None,method='POST'):
    c=http.client.HTTPSConnection('127.0.0.1',8787,timeout=30,context=ssl._create_unverified_context())
    h={'Content-Type':'application/json','Host':'127.0.0.1','Connection':'close'}
    if token:h['Authorization']='Bearer '+token
    try:
        c.request(method,path,canonical(body) if body is not None else None,h)
        r=c.getresponse();return r.status,r.read(),dict(r.getheaders())
    finally:c.close()

def rpc(method,params=None):return {'jsonrpc':'2.0','id':1,'method':method,'params':params or {}}

ISSUER='https://revenue-v2-auth.mftintelligence.com'
RESOURCE='https://revenue-v2-stage.mftintelligence.com/mcp'
CALLBACK='https://chatgpt.com/connector/oauth/revenue-qualification'
CLIENT='qual_integrated'
VERIFIER='v'*64
CHALLENGE=base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip('=')
def issuer(path,fields=None,headers=None,raw=None):
    c=http.client.HTTPConnection('127.0.0.1',8788,timeout=20)
    try:
        b=urlencode(fields).encode() if fields is not None else raw
        h={'Content-Type':'application/x-www-form-urlencoded',**(headers or {})}
        c.request('POST' if b is not None else 'GET',path,b,h)
        r=c.getresponse();return r.status,r.read(),{k.lower():v for k,v in r.getheaders()}
    finally:c.close()
def fixture_op(op):return issuer('/__revenue_qualification',raw=op.encode(),headers={'Authorization':'Bearer '+'q'*64})
class IntegratedGateway(unittest.TestCase):
    def issue(self,key):
        fields={'response_type':'code','client_id':CLIENT,'redirect_uri':CALLBACK,'resource':RESOURCE,'scope':'revenue.review','code_challenge':CHALLENGE,'code_challenge_method':'S256','state':'integrated-fixture'}
        st,raw,h=issuer('/oauth/authorize?'+urlencode(fields));self.assertEqual(st,200)
        flow=re.search(rb'name="flow_id" value="([^"]+)"',raw);self.assertIsNotNone(flow)
        st,_,h=issuer('/oauth/authorize',{'flow_id':flow.group(1).decode(),'account_key':key},{'Cookie':h['set-cookie'].split(';')[0]});self.assertEqual(st,302)
        u=urlsplit(h['location']);self.assertEqual(u.scheme+'://'+u.netloc+u.path,CALLBACK)
        q=parse_qs(u.query);self.assertEqual(q['state'],['integrated-fixture'])
        grant={'grant_type':'authorization_code','client_id':CLIENT,'redirect_uri':CALLBACK,'resource':RESOURCE,'code':q['code'][0],'code_verifier':VERIFIER}
        st,raw,_=issuer('/oauth/token',grant);self.assertEqual(st,200)
        token=json.loads(raw)['access_token'];self.assertEqual(issuer('/oauth/token',grant)[0],400)
        return token
    def test_metadata_and_tenant_signed_workflow(self):
        self.assertEqual(issuer('/.well-known/oauth-authorization-server')[0],503)
        self.assertEqual(fixture_op('enroll')[0],200)
        self.addCleanup(lambda: self.assertEqual(fixture_op('disable_all')[0],200))
        self.assertEqual(fixture_op('enroll')[0],409)
        a_token,b_token=self.issue('a'*64),self.issue('b'*64)
        keys=Path(os.environ['RUNNER_TEMP'])/'revenue-synthetic-keys'
        pin=hashlib.sha256((keys/'public.pem').read_bytes()).hexdigest()
        st,raw,_=req('/.well-known/oauth-protected-resource/mcp',method='GET')
        self.assertEqual(st,200,raw);self.assertEqual(json.loads(raw)['resource'],RESOURCE)
        st,raw,h=req('/mcp',rpc('tools/list'))
        self.assertEqual(st,401);self.assertIn('resource_metadata',next(v for k,v in h.items() if k.lower()=='www-authenticate'))
        self.assertEqual(req('/mcp',rpc('tools/list'),'x'*48)[0],401)
        st,raw,_=req('/mcp',rpc('tools/list'),a_token)
        self.assertEqual(st,200,raw)
        tools=json.loads(raw)['result']['tools']
        self.assertEqual(len(tools),7)
        for tool in tools:
            self.assertEqual(tool['annotations'],{'readOnlyHint':False,'destructiveHint':True,'openWorldHint':False})
        print('ACTUAL_WORKERD_MUTATION_ANNOTATIONS_VERIFIED',flush=True)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for tenant,stream in [('tenant-a','stream-a'),('tenant-b','stream-b')]:
                db=root/(tenant+'.db');initialize_state(db,stream=stream,expected_key_sha256=pin,minimum_sequence=1)
                with closing(sqlite3.connect(db)) as conn:body=export_state(conn,stream,pin)
                self.assertEqual(req('/__synthetic_seed',{'tenant':tenant,'body':body})[:2],(200,b'ok'))
            now=datetime.now(timezone.utc)
            def signed(stream,sequence,optout=False):
                c,r=fixture()
                if optout:r['G07']['data']['opt_out']=True
                d={'schema':'musitu-review-v1','stream':stream,'sequence':sequence,'issued_at':(now-timedelta(minutes=1)).isoformat(),'expires_at':(now+timedelta(minutes=4)).isoformat(),'operation':'qualify','subject':{'buyer':c['buyer_id'],'project':c['project_id']},'payload':shifted({'candidate':c,'registry':r},now-stamp(NOW))}
                msg=root/'msg';sig=root/'sig';msg.write_bytes(canonical(d))
                subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(keys/'private.pem'),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
                return rpc('tools/call',{'name':'qualify','arguments':{'envelope':{'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}}})
            def invoke(q,token):
                st,raw,_=req('/mcp',q,token);self.assertEqual(st,200,raw)
                return json.loads(raw)['result']['structuredContent']
            a=invoke(signed('stream-a',1,True),a_token)
            self.assertEqual((a['status'],a['result']['decision']),('REVIEW_SIGNATURE_VALID','REJECTED'),a)
            x=invoke(signed('stream-b',1),a_token);self.assertEqual(x['reason'],'TENANT_STREAM_MISMATCH')
            b=invoke(signed('stream-b',1),b_token)
            self.assertEqual((b['status'],b['result']['decision']),('REVIEW_SIGNATURE_VALID','VERIFIED_OPPORTUNITY'),b)
            self.assertEqual(invoke(signed('stream-a',2),a_token)['reason'],'PERSISTED_CONTACT_SUPPRESSION')
            self.assertEqual(invoke(signed('stream-a',2),b_token)['reason'],'TENANT_STREAM_MISMATCH')
            self.assertEqual(issuer('/oauth/revoke',{'token':a_token,'client_id':CLIENT})[0],200)
            self.assertEqual(req('/mcp',rpc('tools/list'),a_token)[0],401)
            self.assertEqual(req('/mcp',rpc('tools/list'),b_token)[0],200)
            self.assertEqual(fixture_op('rotate_client')[0],200)
            self.assertEqual(req('/mcp',rpc('tools/list'),b_token)[0],401)
            fresh=self.issue('b'*64)
            self.assertEqual(req('/mcp',rpc('tools/list'),fresh)[0],200)
            self.assertEqual(fixture_op('disable_all')[0],200)
            self.assertEqual(req('/mcp',rpc('tools/list'),fresh)[0],401)
            print('ACTUAL_LOCAL_ISSUER_RESOURCE_REVOCATION_AND_ISOLATION_PASS',flush=True)

if __name__=='__main__':unittest.main(verbosity=2)
