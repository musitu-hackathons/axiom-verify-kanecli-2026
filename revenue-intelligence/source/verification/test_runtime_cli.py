"""Process-level tests of local candidate CLI; not ChatGPT skill runtime tests."""
import base64,copy,hashlib,json,subprocess,sys,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from trust_boundary import canonical,initialize_state
from evidence import stamp
from test_evidence import fixture,NOW
from test_procurement import BASE,SOURCE
from test_commercial import REQUIREMENTS,QUOTE
from test_pipeline import ACTION,GRANT,records,SEQUENCE

SCRIPT=Path(__file__).with_name('review_cli.py')

def shifted(value,delta):
    if isinstance(value,dict):return {k:shifted(v,delta) for k,v in value.items()}
    if isinstance(value,list):return [shifted(v,delta) for v in value]
    if isinstance(value,str) and value.startswith('2026-12-') and 'T' in value:
        return (stamp(value)+delta).isoformat()
    return value

class RuntimeCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key_dir=tempfile.TemporaryDirectory();p=Path(cls.key_dir.name);cls.private=p/'private.pem';cls.public=p/'public.pem'
        subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(cls.private)],check=True,capture_output=True)
        subprocess.run(['openssl','pkey','-in',str(cls.private),'-pubout','-out',str(cls.public)],check=True,capture_output=True)
        cls.pin=hashlib.sha256(cls.public.read_bytes()).hexdigest()
    @classmethod
    def tearDownClass(cls):cls.key_dir.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.dir=Path(self.temp.name);self.db=self.dir/'state.db';self.stream='runtime-test';self.now=datetime.now(timezone.utc);self.delta=self.now-stamp(NOW)
        initialize_state(self.db,stream=self.stream,expected_key_sha256=self.pin,minimum_sequence=1)
        self.args=[sys.executable,str(SCRIPT),'--public-key',str(self.public),'--state',str(self.db),'--stream',self.stream,'--expected-key-sha256',self.pin,'--minimum-sequence','1']
    def invoke(self,operation,subject,payload,sequence=1,tamper=None):
        d={'schema':'musitu-review-v1','stream':self.stream,'sequence':sequence,'issued_at':(self.now-timedelta(minutes=1)).isoformat(),'expires_at':(self.now+timedelta(minutes=4)).isoformat(),'operation':operation,'subject':subject,'payload':shifted(payload,self.delta)}
        msg=self.dir/'msg';sig=self.dir/'sig';msg.write_bytes(canonical(d));subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(self.private),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
        e={'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}
        if tamper:tamper(e)
        p=subprocess.run(self.args,input=canonical(e),capture_output=True,timeout=10);return p.returncode,json.loads(p.stdout)
    def accepted(self,*a,**k):
        code,o=self.invoke(*a,**k);self.assertEqual((code,o['status'],o['authority']),(0,'REVIEW_SIGNATURE_VALID','READ_ONLY'));return o['result']
    def test_qualification(self):
        c,r=fixture();o=self.accepted('qualify',{'buyer':c['buyer_id'],'project':c['project_id']},{'candidate':c,'registry':r});self.assertEqual(o['decision'],'VERIFIED_OPPORTUNITY')
    def test_procurement(self):
        o=self.accepted('procurement',{'buyer':'buyer-1','project':'ocds-test-001'},{'release':BASE,'source':SOURCE});self.assertEqual((o['status'],o['candidate']['funding']),('DISCOVERED','UNKNOWN'))
    def test_procurement_closed(self):
        r=copy.deepcopy(BASE);r['tender']['status']='complete';o=self.accepted('procurement',{'buyer':'buyer-1','project':'ocds-test-001'},{'release':r,'source':SOURCE});self.assertEqual(o['status'],'REJECTED')
    def test_procurement_wrong_subject(self):
        code,o=self.invoke('procurement',{'buyer':'other','project':'ocds-test-001'},{'release':BASE,'source':SOURCE});self.assertEqual((code,o['status']),(2,'HOLD'))
    def contact(self,events=None,coverage=True):
        return {'buyer':'b','project':'p','alias':'alias-b','aliases':['alias-b'],'coverage_complete':coverage,'events':events or []}
    def test_duplicate_clear_only_snapshot(self):
        o=self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact());self.assertEqual(o['decision'],'CLEAR_LOCAL_ONLY')
    def test_duplicate_across_project(self):
        event={'action':'a1','project':'previous','channel':'email','kind':'sent','ts':'2026-12-03T10:00:00Z','evidence':'provider-receipt'}
        o=self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact([event]));self.assertEqual(o['decision'],'ALREADY_CONTACTED_OR_UNCERTAIN')
    def test_optout_any_project(self):
        event={'action':'a1','project':'previous','channel':'email','kind':'opt_out','ts':'2026-12-03T10:00:00Z','evidence':'opt-out-record'}
        o=self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact([event],False));self.assertEqual(o['decision'],'OPT_OUT')
    def test_incomplete_contact_coverage(self):
        o=self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact(coverage=False));self.assertEqual(o['decision'],'COVERAGE_UNKNOWN')
    def test_missing_alias(self):
        p=self.contact();p['alias']='not-known';o=self.accepted('dedupe',{'buyer':'b','project':'p'},p);self.assertEqual(o['decision'],'IDENTITY_UNKNOWN')
    def test_invalid_contact_history(self):
        event={'action':'a1','project':'previous','channel':'email','kind':'cancelled','ts':'2026-12-03T10:00:00Z','evidence':'not-reserved'}
        o=self.accepted('dedupe',{'buyer':'b','project':'p'},self.contact([event]));self.assertEqual(o['decision'],'HISTORY_INVALID')
    def test_offer(self):
        o=self.accepted('offer',{'buyer':'b','project':'p'},{'buyer':'b','project':'p','requirements':REQUIREMENTS,'quote':QUOTE});self.assertEqual(o['status'],'DRAFT_READY')
    def authorization_payload(self):
        c,r=fixture();buyer=c['buyer_id'];project=c['project_id'];a={**ACTION,'buyer':buyer,'project':project};g={**GRANT,'buyer':buyer,'project':project};return {'action':a,'grant':g,'candidate':c,'registry':r,'ledger_status':'RESERVED'}
    def test_authorization_never_dispatch_grant(self):
        p=self.authorization_payload();o=self.accepted('authorization_preview',{'buyer':p['action']['buyer'],'project':p['action']['project']},p);self.assertEqual((o['decision'],o['execution_authority']),('ELIGIBLE_FOR_OWNER_REVIEW_ONLY','NONE'))
    def test_authorization_cost_denied(self):
        p=self.authorization_payload();p['action']['mandatory_cost']='1';o=self.accepted('authorization_preview',{'buyer':p['action']['buyer'],'project':p['action']['project']},p);self.assertEqual((o['decision'],o['execution_authority']),('DENY','NONE'))
    def test_authorization_unqualified_denied(self):
        p=self.authorization_payload();p['registry']['G03']['data']['amount']='0';o=self.accepted('authorization_preview',{'buyer':p['action']['buyer'],'project':p['action']['project']},p);self.assertEqual(o['decision'],'DENY')
    def test_replay(self):
        r=records(SEQUENCE[:2]);o=self.accepted('replay',{'buyer':'b','project':'p'},{'buyer':'b','project':'p','event_ids':list(r),'registry':r});self.assertEqual(o['stage'],'DRAFT_READY')
    def test_settlement_refund(self):
        i={'id':'i','merchant_id':'m','currency':'USD','amount':'100'};p={'id':'p','invoice_id':'i','merchant_id':'m','currency':'USD','amount':'100','status':'settled'};r={'p':p,'r':{**p,'id':'r','status':'refunded','amount':'25','original_id':'p'}}
        o=self.accepted('settlement',{'invoice':'i','merchant':'m'},{'invoice':i,'receipt_ids':list(r),'registry':r});self.assertEqual(o['net'],'75')
    def test_tampered_output_claim(self):
        c,r=fixture();code,o=self.invoke('qualify',{'buyer':c['buyer_id'],'project':c['project_id']},{'candidate':c,'registry':r},tamper=lambda e:e['document']['payload']['registry']['G03']['data'].update(amount='99999'));self.assertEqual((code,o['authority']),(2,'NONE'))
