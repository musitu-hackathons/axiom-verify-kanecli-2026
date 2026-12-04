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
    def test_new_signed_optout_omission_denied_after_restart(self):
        event={'action':'a1','project':'old','channel':'email','kind':'opt_out','ts':'2026-12-03T10:00:00Z','evidence':'opt-out-record'}
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact([event]))[1]['result']['decision'],'OPT_OUT')
        self.stop();self.start()
        p=self.contact();p['project']='new'
        code,r=self.invoke('dedupe',{'buyer':'b','project':'new'},p,sequence=2)
        self.assertEqual((code,r.get('reason')),(2,'HISTORY_CONTINUITY_CONFLICT'))
    def test_new_signed_refund_omission_denied(self):
        i={'id':'i','merchant_id':'m','currency':'USD','amount':'100'};p={'id':'p','invoice_id':'i','merchant_id':'m','currency':'USD','amount':'100','status':'settled'};r={'p':p,'r':{**p,'id':'r','status':'refunded','amount':'25','original_id':'p'}}
        subject={'invoice':'i','merchant':'m'}
        self.assertEqual(self.invoke('settlement',subject,{'invoice':i,'receipt_ids':list(r),'registry':r})[1]['result']['net'],'75')
        code,result=self.invoke('settlement',subject,{'invoice':i,'receipt_ids':['p'],'registry':{'p':p}},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'HISTORY_CONTINUITY_CONFLICT'))
    def test_deal_history_rewrite_denied(self):
        r=rt.records(rt.SEQUENCE[:2]);s={'buyer':'b','project':'p'}
        self.assertEqual(self.invoke('replay',s,{**s,'event_ids':list(r),'registry':r})[0],0)
        r['e0']['proof_ref']='replacement-proof'
        code,result=self.invoke('replay',s,{**s,'event_ids':list(r),'registry':r},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'HISTORY_CONTINUITY_CONFLICT'))
    def test_deal_history_can_append(self):
        r=rt.records(rt.SEQUENCE[:2]);s={'buyer':'b','project':'p'}
        self.assertEqual(self.invoke('replay',s,{**s,'event_ids':list(r),'registry':r})[0],0)
        r=rt.records(rt.SEQUENCE[:3]);code,result=self.invoke('replay',s,{**s,'event_ids':list(r),'registry':r},sequence=2)
        self.assertEqual((code,result['result']['stage']),(0,'SUBMITTED'))
    def test_alias_reassignment_denied(self):
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact())[0],0)
        p=self.contact();p['buyer']='different'
        code,result=self.invoke('dedupe',{'buyer':'different','project':'p'},p,sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'HISTORY_CONTINUITY_CONFLICT'))
    def test_legacy_state_requires_operator_migration(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.db)) as c:
            c.execute('PRAGMA user_version=0');c.commit()
        code,result=self.invoke('dedupe',{'buyer':'b','project':'p'},self.contact())
        self.assertEqual((code,result.get('reason')),(2,'STATE_SCHEMA_UNQUALIFIED'))
    def test_persisted_optout_blocks_qualification_and_preview(self):
        c,r=rt.fixture();buyer=c['buyer_id'];project=c['project_id'];subject={'buyer':buyer,'project':project}
        event={'action':'a1','project':'old','channel':'email','kind':'opt_out','ts':'2026-12-03T10:00:00Z','evidence':'opt-out-record'}
        p={**self.contact([event]),**subject}
        self.assertEqual(self.invoke('dedupe',subject,p)[1]['result']['decision'],'OPT_OUT')
        code,result=self.invoke('qualify',subject,{'candidate':c,'registry':r},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'PERSISTED_CONTACT_SUPPRESSION'))
        code,result=self.invoke('authorization_preview',subject,self.authorization_payload(),sequence=3)
        self.assertEqual((code,result.get('reason')),(2,'PERSISTED_CONTACT_SUPPRESSION'))
    def test_receipt_cannot_be_reassigned_to_another_invoice(self):
        i={'id':'i','merchant_id':'m','currency':'USD','amount':'100'};p={'id':'p','invoice_id':'i','merchant_id':'m','currency':'USD','amount':'100','status':'settled'}
        self.assertEqual(self.invoke('settlement',{'invoice':'i','merchant':'m'},{'invoice':i,'receipt_ids':['p'],'registry':{'p':p}})[0],0)
        i['id']='other';p['invoice_id']='other'
        code,result=self.invoke('settlement',{'invoice':'other','merchant':'m'},{'invoice':i,'receipt_ids':['p'],'registry':{'p':p}},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'HISTORY_CONTINUITY_CONFLICT'))
    def test_known_alias_cannot_bypass_optout(self):
        c,r=rt.fixture();alias=c['buyer_id'];project=c['project_id']
        event={'action':'a1','project':'old','channel':'email','kind':'opt_out','ts':'2026-12-03T10:00:00Z','evidence':'opt-out-record'}
        p={**self.contact([event]),'alias':alias,'aliases':[alias]}
        self.assertEqual(self.invoke('dedupe',{'buyer':'b','project':'p'},p)[1]['result']['decision'],'OPT_OUT')
        code,result=self.invoke('qualify',{'buyer':alias,'project':project},{'candidate':c,'registry':r},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'PERSISTED_CONTACT_SUPPRESSION'))
    def test_qualification_optout_survives_later_clean_snapshot(self):
        c,r=rt.fixture();subject={'buyer':c['buyer_id'],'project':c['project_id']}
        r['G07']['data']['opt_out']=True
        self.assertEqual(self.invoke('qualify',subject,{'candidate':c,'registry':r})[1]['result']['decision'],'REJECTED')
        self.stop();self.start()
        c,r=rt.fixture()
        code,result=self.invoke('qualify',subject,{'candidate':c,'registry':r},sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'PERSISTED_CONTACT_SUPPRESSION'))
    def test_authorization_optout_survives_later_clean_snapshot(self):
        p=self.authorization_payload();subject={'buyer':p['candidate']['buyer_id'],'project':p['candidate']['project_id']}
        p['registry']['G07']['data']['contacted']=True
        self.assertEqual(self.invoke('authorization_preview',subject,p)[1]['result']['decision'],'DENY')
        code,result=self.invoke('authorization_preview',subject,self.authorization_payload(),sequence=2)
        self.assertEqual((code,result.get('reason')),(2,'PERSISTED_CONTACT_SUPPRESSION'))
