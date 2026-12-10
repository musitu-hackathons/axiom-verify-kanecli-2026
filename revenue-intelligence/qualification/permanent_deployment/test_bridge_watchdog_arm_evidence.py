import hashlib,io,json,unittest,zipfile
from bridge_watchdog_arm_evidence import verify_arm
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000;self.head='a'*40;self.rid=202;self.aid=303
        self.lease={'action':'WATCH_CLOSURE_ONLY','side':'origin','role':'issuer','active_version':'12345678-1234-4123-8123-123456789abc','candidate_version':'abcdef01-1234-4123-8123-123456789abc','deployment_id':'87654321-1234-4123-8123-123456789abc','history':['12345678-1234-4123-8123-123456789abc','abcdef01-1234-4123-8123-123456789abc'],'primary_run_id':201,'watchdog_run_id':202,'scope_sha256':'c'*64,'not_before':self.now+120,'expires':self.now+240}
        self.expected={'head':self.head,'artifact_id':self.aid,'lease':self.lease}
        self.run={'id':202,'head_sha':self.head,'head_branch':'engineering/revenue-intelligence-v2','event':'push','run_attempt':1,'status':'in_progress','conclusion':None,'repository':{'id':1464287806},'head_repository':{'id':1464287806},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':'.github/workflows/revenue-origin-preview-watchdog-live.yml'}
        self.jobs={'total_count':1,'jobs':[{'id':404,'name':'owner-watchdog','run_id':202,'head_sha':self.head,'status':'in_progress','conclusion':None,'steps':[{'name':'Authenticate reviewed closure lease and staged candidate','status':'completed','conclusion':'success'},{'name':'Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','status':'completed','conclusion':'success'},{'name':'Watch expiry and close preview only','status':'in_progress','conclusion':None}]}]}
        self.doc={'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':self.head,'lease':self.lease,'ingress_closed':True,'provider_mutations':False}
        self.meta={'id':303,'name':'revenue-watchdog-armed-202-origin-issuer','expired':False,'workflow_run':{'id':202,'repository_id':1464287806,'head_repository_id':1464287806,'head_sha':self.head,'head_branch':'engineering/revenue-intelligence-v2'}}
        self.raw=None
    def archive(self):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('watchdog-armed.json',json.dumps(self.doc))
        return out.getvalue()
    def read(self,path,binary=False):
        if path=='actions/runs/202':return self.run
        if path=='actions/runs/202/jobs?per_page=100':return self.jobs
        if path=='actions/artifacts/303':return self.meta
        if path=='actions/artifacts/303/zip' and binary:return self.raw
        raise AssertionError(path)
    def go(self,rehash=True):
        if rehash:
            self.raw=self.archive();self.meta.update(size_in_bytes=len(self.raw),digest='sha256:'+hashlib.sha256(self.raw).hexdigest())
        return verify_arm(self.read,self.expected,self.now)
    def test_authenticate_actual_running_watchdog_contract(self):
        self.assertEqual(self.go(),{'side':'origin','role':'issuer','watchdog_run_id':202,'artifact_id':303,'scope_sha256':'c'*64,'expires':self.lease['expires'],'authority':'NONE'})
    def test_edge_protected_dispatch_uses_distinct_repo_and_path(self):
        self.lease['side']='edge'
        self.run.update(head_branch='main',event='workflow_dispatch',path='.github/workflows/revenue-v2-edge-preview-watchdog-live.yml',repository={'id':1356837528},head_repository={'id':1356837528})
        self.meta['name']='revenue-watchdog-armed-202-edge-issuer'
        self.meta['workflow_run'].update(repository_id=1356837528,head_repository_id=1356837528,head_branch='main')
        self.assertEqual(self.go()['side'],'edge')
        self.run['event']='push'
        with self.assertRaises(ValueError):self.go()
    def test_probe_reauthentication_during_window_not_open_authority(self):
        self.now=self.lease['not_before']+1
        with self.assertRaises(ValueError):self.go()
        self.raw=self.archive();self.meta.update(size_in_bytes=len(self.raw),digest='sha256:'+hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(verify_arm(self.read,self.expected,self.now,during_window=True)['authority'],'NONE')
        self.now=self.lease['expires']
        with self.assertRaises(ValueError):verify_arm(self.read,self.expected,self.now,during_window=True)
    def test_wrong_run_actor_or_path(self):
        for k,v in [('run_attempt',2),('triggering_actor',{'id':362307020}),('path','.github/workflows/revenue-watchdog-fixture-secondary.yml'),('status','completed')]:
            old=self.run[k];self.run[k]=v
            with self.assertRaises(ValueError):self.go()
            self.run[k]=old
    def test_reject_unarmed_or_stopped_job(self):
        for idx,k,v in [(0,'conclusion','failure'),(1,'conclusion','skipped'),(2,'status','completed')]:
            s=self.jobs['jobs'][0]['steps'][idx];old=s[k];s[k]=v
            with self.assertRaises(ValueError):self.go()
            s[k]=old
    def test_wrong_artifact_or_digest(self):
        self.go();self.raw=b'invalid'
        with self.assertRaises(ValueError):self.go(False)
        self.meta['workflow_run']['repository_id']=1356837528
        with self.assertRaises(ValueError):self.go()
    def test_reject_synthetic_or_open_or_admission(self):
        for k,v in [('classification','SYNTHETIC_WATCHDOG_ARMED'),('ingress_closed',False),('production_admission',True),('provider_mutations',True)]:
            old=self.doc[k];self.doc[k]=v
            with self.assertRaises(ValueError):self.go()
            self.doc[k]=old
    def test_reject_expired_or_wrong_lease(self):
        self.now=self.lease['not_before']
        with self.assertRaises(ValueError):self.go()
        self.now-=120;self.doc['lease']={**self.lease,'candidate_version':'aaaaaaaa-1234-4123-8123-123456789abc'}
        with self.assertRaises(ValueError):self.go()
    def test_reject_completed_between_reads(self):
        base=self.read;calls=0
        def read(path,binary=False):
            nonlocal calls
            value=base(path,binary)
            if path=='actions/runs/202':
                calls+=1
                if calls>1:return {**value,'status':'completed','conclusion':'cancelled'}
            return value
        self.read=read
        with self.assertRaises(ValueError):self.go()
if __name__=='__main__':unittest.main()
