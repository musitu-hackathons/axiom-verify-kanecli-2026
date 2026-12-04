"""Actual loopback HTTP process tests; synthetic reviewer keys and evidence only."""
import base64,hashlib,http.client,json,secrets,select,subprocess,sys
from datetime import timedelta
from pathlib import Path
import test_runtime_cli as rt
from trust_boundary import canonical

GATEWAY=Path(__file__).with_name('mcp_gateway.py')

class GatewayTests(rt.RuntimeCLI):
    def setUp(self):
        super().setUp()
        self.token=secrets.token_urlsafe(32)
        self.start()
        self.addCleanup(self.stop)
    def start(self):
        self.server=subprocess.Popen([sys.executable,str(GATEWAY),'--port','0',*self.args[2:],'--token-sha256',hashlib.sha256(self.token.encode()).hexdigest()],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        if not select.select([self.server.stdout],[],[],5)[0]:
            self.stop();self.fail('gateway did not become ready')
        self.port=int(self.server.stdout.readline())
    def stop(self):
        if self.server.poll() is None:self.server.terminate()
        try:self.server.wait(timeout=5)
        except subprocess.TimeoutExpired:self.server.kill();self.server.wait()
        self.server.stdout.close()
    def rpc(self,method,params=None,token=None,headers=None,raw=None):
        h={'Authorization':'Bearer '+(self.token if token is None else token),'Content-Type':'application/json','Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'}
        h.update(headers or {})
        q={'jsonrpc':'2.0','id':1,'method':method,'params':params or {}}
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=12)
        try:
            c.request('POST','/mcp',body=canonical(q) if raw is None else raw,headers=h)
            r=c.getresponse();body=r.read();return r.status,json.loads(body) if body else None
        finally:c.close()
    def envelope(self,operation,subject,payload,sequence=1):
        d={'schema':'musitu-review-v1','stream':self.stream,'sequence':sequence,'issued_at':(self.now-timedelta(minutes=1)).isoformat(),'expires_at':(self.now+timedelta(minutes=4)).isoformat(),'operation':operation,'subject':subject,'payload':rt.shifted(payload,self.delta)}
        msg=self.dir/'msg';sig=self.dir/'sig';msg.write_bytes(canonical(d));subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(self.private),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
        return {'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}
    def invoke(self,operation,subject,payload,sequence=1,tamper=None):
        e=self.envelope(operation,subject,payload,sequence)
        if tamper:tamper(e)
        status,response=self.rpc('tools/call',{'name':operation,'arguments':{'envelope':e}})
        self.assertEqual(status,200);self.assertIn('result',response)
        result=response['result'];return (2 if result['isError'] else 0),result['structuredContent']
    def test_initialize_and_inventory(self):
        status,r=self.rpc('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'test','version':'1'}})
        self.assertEqual(status,200);self.assertEqual(r['result']['protocolVersion'],'2025-11-25')
        status,r=self.rpc('tools/list');self.assertEqual(status,200)
        self.assertEqual({t['name'] for t in r['result']['tools']},{'qualify','procurement','dedupe','offer','authorization_preview','replay','settlement'})
        self.assertTrue(all(t['annotations']['readOnlyHint'] for t in r['result']['tools']))
    def test_unauthorized_inventory_and_call(self):
        self.assertEqual(self.rpc('tools/list',token='wrong')[0],401)
        self.assertEqual(self.rpc('tools/call',token='wrong')[0],401)
    def test_cross_operation_denied(self):
        e=self.envelope('dedupe',{'buyer':'b','project':'p'},self.contact())
        status,r=self.rpc('tools/call',{'name':'offer','arguments':{'envelope':e}})
        self.assertEqual(status,200);self.assertTrue(r['result']['isError'])
        self.assertEqual(r['result']['structuredContent']['authority'],'NONE')
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact())[0],0)
    def test_configuration_cannot_be_overridden(self):
        e=self.envelope('dedupe',{'buyer':'b','project':'p'},self.contact())
        status,r=self.rpc('tools/call',{'name':'dedupe','arguments':{'envelope':e,'state':'/tmp/other.db'}})
        self.assertEqual(status,200);self.assertTrue(r['result']['isError'])
    def test_origin_and_host_denied(self):
        self.assertEqual(self.rpc('tools/list',headers={'Origin':'https://untrusted.example'})[0],403)
        self.assertEqual(self.rpc('tools/list',headers={'Host':'attacker.example'})[0],403)
    def test_duplicate_json_rejected(self):
        self.assertEqual(self.rpc('tools/list',raw=b'{"jsonrpc":"2.0","id":1,"method":"tools/list","method":"tools/call"}')[0],400)
    def test_restart_and_replay(self):
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact(),sequence=2)[0],0)
        self.stop();self.start()
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact(),sequence=1)[0],2)
    def test_unsupported_dispatch(self):
        status,r=self.rpc('tools/call',{'name':'dispatch','arguments':{}})
        self.assertEqual(status,200);self.assertIn('error',r)
