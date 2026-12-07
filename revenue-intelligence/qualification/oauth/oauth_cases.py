"""Actual local workerd gateway test, synthetic issuer and witness transport only."""
import base64,hashlib,http.client,json,os,ssl,sqlite3,subprocess,tempfile,unittest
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

class OAuthGateway(unittest.TestCase):
    def test_metadata_and_tenant_signed_workflow(self):
        keys=Path(os.environ['RUNNER_TEMP'])/'revenue-synthetic-keys'
        pin=hashlib.sha256((keys/'public.pem').read_bytes()).hexdigest()
        st,raw,_=req('/.well-known/oauth-protected-resource/mcp',method='GET')
        self.assertEqual(st,200,raw);self.assertEqual(json.loads(raw)['resource'],'https://127.0.0.1/mcp')
        st,raw,h=req('/mcp',rpc('tools/list'))
        self.assertEqual(st,401);self.assertIn('resource_metadata',next(v for k,v in h.items() if k.lower()=='www-authenticate'))
        self.assertEqual(req('/mcp',rpc('tools/list'),'x'*48)[0],401)
        st,raw,_=req('/mcp',rpc('tools/list'),'a'*48)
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
            a=invoke(signed('stream-a',1,True),'a'*48)
            self.assertEqual((a['status'],a['result']['decision']),('REVIEW_SIGNATURE_VALID','REJECTED'),a)
            x=invoke(signed('stream-b',1),'a'*48);self.assertEqual(x['reason'],'TENANT_STREAM_MISMATCH')
            b=invoke(signed('stream-b',1),'b'*48)
            self.assertEqual((b['status'],b['result']['decision']),('REVIEW_SIGNATURE_VALID','VERIFIED_OPPORTUNITY'),b)
            self.assertEqual(invoke(signed('stream-a',2),'a'*48)['reason'],'PERSISTED_CONTACT_SUPPRESSION')
            self.assertEqual(invoke(signed('stream-a',2),'b'*48)['reason'],'TENANT_STREAM_MISMATCH')

if __name__=='__main__':unittest.main(verbosity=2)
