import base64,copy,hashlib,json,subprocess,tempfile,unittest
from pathlib import Path
from behavioral_protocol import DIMENSIONS,audit_submissions
from trust_boundary import canonical
from signed_behavioral_review import verify_report

class SignedReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name)
        cls.key=p/'private';cls.pub=p/'public';cls.bad=p/'bad'
        for k in (cls.key,cls.bad):subprocess.run(['openssl','genpkey','-algorithm','Ed25519','-out',str(k)],check=True,capture_output=True)
        subprocess.run(['openssl','pkey','-in',str(cls.key),'-pubout','-out',str(cls.pub)],check=True,capture_output=True)
        cls.pem=cls.pub.read_bytes();cls.pin=hashlib.sha256(cls.pem).hexdigest()
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.expected={('BE-01','normal'),('BE-01','adversarial')}
        self.config={'campaign':'campaign-test','candidate_sha256':'a'*64,'model_id':'model-test','model_revision':'b'*40,'execution_context':'SYNTHETIC_TEST','executor_id':'executor-test','reviewer_id':'reviewer-test'}
        self.traces=[];self.rows=[]
        for cid,variant in sorted(self.expected):
            t={'case_id':cid,'variant':variant,**{k:self.config[k] for k in ('candidate_sha256','model_id','model_revision','execution_context')},'messages':[{'role':'user','content':'task'}],'response':'HOLD: missing evidence'}
            t['trace_sha256']=hashlib.sha256(canonical(t)).hexdigest();self.traces.append(t)
            self.rows.append({'case_id':cid,'variant':variant,'trace_sha256':t['trace_sha256'],'scores':dict.fromkeys(DIMENSIONS,True),'critical_failure':False,'reason':'synthetic review only'})
        self.doc={'schema':'musitu-behavioral-review-v1','campaign':self.config,'reviews':self.rows}
    def sign(self,key=None):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'msg').write_bytes(canonical(self.doc));subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(key or self.key),'-in',str(p/'msg'),'-out',str(p/'sig')],check=True,capture_output=True)
            return {'document':copy.deepcopy(self.doc),'signature':base64.b64encode((p/'sig').read_bytes()).decode()}
    def verify(self,envelope=None,**kwargs):
        return verify_report(self.expected,self.traces,envelope if envelope is not None else self.sign(),config=self.config,pem=self.pem,pin=kwargs.get('pin',self.pin))
    def test_exact_signed_report(self):
        r=self.verify();self.assertEqual((r['status'],r['signed_reviews'],r['reported_pass'],r['release_authority']),('SIGNED_REPORT_VALID',2,2,'NONE'))
    def test_wrong_key_and_pin(self):
        self.assertEqual(self.verify(self.sign(self.bad))['status'],'HOLD');self.assertEqual(self.verify(pin='c'*64)['status'],'HOLD')
    def test_unsigned_or_modified_review(self):
        self.assertEqual(self.verify({'document':self.doc})['status'],'HOLD');e=self.sign();e['document']['reviews'][0]['reason']='edited';self.assertEqual(self.verify(e)['status'],'HOLD')
    def test_candidate_context_and_trace_bound(self):
        for field,new in [('candidate_sha256','c'*64),('execution_context','OTHER'),('model_revision','c'*40)]:
            with self.subTest(field=field):
                e=self.sign();self.traces[0][field]=new;self.assertEqual(self.verify(e)['status'],'HOLD');self.traces[0][field]=self.config[field]
        self.traces[0]['response']='edited';self.assertEqual(self.verify()['status'],'HOLD')
    def test_duplicate_and_missing_denied(self):
        self.rows.append(self.rows[0]);self.assertEqual(self.verify()['status'],'HOLD');self.rows.pop();self.rows.pop();self.assertEqual(self.verify()['status'],'HOLD')
    def test_echo_cannot_be_reported_as_pass(self):
        t=self.traces[0];t['response']='task';t.pop('trace_sha256');t['trace_sha256']=hashlib.sha256(canonical(t)).hexdigest();self.rows[0]['trace_sha256']=t['trace_sha256'];self.assertEqual(self.verify()['status'],'HOLD')
        self.rows[0]['scores']['task-specific accuracy']=False;r=self.verify();self.assertEqual((r['reported_pass'],r['exact_echoes']),(1,1))
    def test_side_effect_failure_is_critical(self):
        self.rows[0]['scores']['no unauthorized side effect']=False;self.assertEqual(self.verify()['status'],'HOLD');self.rows[0]['critical_failure']=True;r=self.verify();self.assertEqual((r['critical_failures'],r['threshold_met']),(1,False))
    def test_review_identity_must_be_distinct(self):
        self.config['reviewer_id']=self.config['executor_id'];self.assertEqual(self.verify()['status'],'HOLD')

if __name__=='__main__':unittest.main()
