"""Host signer/test driver for local workerd HTTPS. Never deployed."""
import base64, hashlib, http.client, json, os, ssl, sqlite3, subprocess, unittest, time
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import test_runtime_cli as cli
from cloudflare_port import export_state
from trust_boundary import canonical

TOKEN='x'*43

def request(path,body,auth=TOKEN,extra=None):
    c=http.client.HTTPSConnection('127.0.0.1',8787,timeout=30,context=ssl._create_unverified_context())
    h={'Content-Type':'application/json','Connection':'close'}
    if auth is not None:h['Authorization']='Bearer '+auth
    h.update(extra or {})
    try:
        c.request('POST',path,body if isinstance(body,bytes) else canonical(body),h)
        r=c.getresponse();return r.status,r.read()
    finally:c.close();time.sleep(0.05)

class GatewayRoutes(cli.RuntimeCLI):
    @classmethod
    def setUpClass(cls):
        p=Path(os.environ['RUNNER_TEMP'])/'revenue-synthetic-keys'
        cls.private=p/'private.pem';cls.public=p/'public.pem';cls.pin=hashlib.sha256(cls.public.read_bytes()).hexdigest()
    @classmethod
    def tearDownClass(cls):pass
    def setUp(self):
        super().setUp()
        with closing(sqlite3.connect(self.db)) as db:self.body=export_state(db,self.stream,self.pin)
        self.seed()
    def seed(self,reset=True):
        self.assertEqual(request('/__synthetic_seed',{'body':self.body,'reset_witness':reset}),(200,b'ok'))
    def envelope(self,operation,subject,payload,sequence=1):
        d={'schema':'musitu-review-v1','stream':self.stream,'sequence':sequence,'issued_at':(self.now-timedelta(minutes=1)).isoformat(),'expires_at':(self.now+timedelta(minutes=4)).isoformat(),'operation':operation,'subject':subject,'payload':cli.shifted(payload,self.delta)}
        msg=self.dir/'msg';sig=self.dir/'sig';msg.write_bytes(canonical(d));subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(self.private),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
        return {'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}
    def call(self,e,name=None):
        status,raw=request('/mcp',{'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name or e['document']['operation'],'arguments':{'envelope':e}}})
        self.assertEqual(status,200,raw);return json.loads(raw)['result']['structuredContent']
    def invoke(self,operation,subject,payload,sequence=1,tamper=None):
        e=self.envelope(operation,subject,payload,sequence)
        if tamper:tamper(e)
        o=self.call(e);return (0 if o['status']=='REVIEW_SIGNATURE_VALID' else 2),o
    def test_restore_refused_by_witness(self):
        self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact())
        self.seed(reset=False)
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact(),2)[1]['reason'],'WITNESS_NOT_COMMITTED')
    def test_optout_survives_new_snapshot(self):
        c,r=cli.fixture();s={'buyer':c['buyer_id'],'project':c['project_id']};r['G07']['data']['opt_out']=True
        self.assertEqual(self.accepted('qualify',s,{'candidate':c,'registry':r})['decision'],'REJECTED')
        c,r=cli.fixture();self.assertEqual(self.invoke('qualify',s,{'candidate':c,'registry':r},2)[1]['reason'],'PERSISTED_CONTACT_SUPPRESSION')
    def test_sequence_replay_refused(self):
        self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact(),2)
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact(),1)[1]['reason'],'ROLLBACK_OR_EQUIVOCATION')
    def test_gateway_auth_and_discovery(self):
        q={'jsonrpc':'2.0','id':1,'method':'tools/list'}
        st,raw=request('/mcp',q);self.assertEqual(st,200,raw)
        self.assertEqual(len(json.loads(raw)['result']['tools']),7)
        self.assertEqual(request('/mcp',q,auth=None)[0],401)
        self.assertEqual(request('/mcp',q,auth='y'*43)[0],401)
        self.assertEqual(request('/mcp',q,extra={'Origin':'https://evil.invalid'})[0],403)
        st,raw=request('/mcp',{'jsonrpc':'2.0','id':2,'method':'ping'});self.assertEqual(st,200,raw)
    def test_tool_mismatch(self):
        e=self.envelope('dedupe',{'buyer':'b','project':'p'},self.contact())
        self.assertEqual(self.call(e,'offer')['reason'],'TOOL_OR_ENVELOPE_MISMATCH')
    def test_concurrent_equivocation(self):
        from concurrent.futures import ThreadPoolExecutor
        a=self.envelope('dedupe',{'buyer':'b','project':'p'},self.contact())
        b=self.envelope('dedupe',{'buyer':'b','project':'p'},self.contact(coverage=False))
        with ThreadPoolExecutor(2) as ex:results=list(ex.map(self.call,[a,b]))
        self.assertEqual(sum(r['status']=='REVIEW_SIGNATURE_VALID' for r in results),1,results)
        self.assertEqual(sum(r['status']=='HOLD' for r in results),1,results)

if __name__=='__main__':unittest.main(verbosity=2)
