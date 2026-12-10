import datetime,hashlib,io,json,unittest,zipfile
from bridge_post_interruption_evidence import qualify
from bridge_version_plan import canonical
from prepare import PINS
from bridge_origin_preflight import POINTERS
from bridge_live_watchdog import lease_for
def iso(n):return datetime.datetime.fromtimestamp(n,datetime.timezone.utc).isoformat().replace('+00:00','Z')
class Tests(unittest.TestCase):
    def setUp(self):
        self.start=1800000120;self.end=self.start+240;self.now=self.end+45;self.head='a'*40;self.oh='b'*40
        self.scope={'role':'issuer','public_pin':PINS['issuer'],'challenge_sha256':'c'*64,'not_before':self.start,'expires':self.end}
        self.refs={'origin_head':'d'*40,'origin_run_id':101,'origin_artifact_id':102,'edge_head':self.head,'edge_executor_pr':319,'edge_run_id':201,'edge_artifact_id':202}
        ov='abcdef01-1234-4123-8123-123456789abc';ev='abcdef02-1234-4123-8123-123456789abc';v='abcdef03-1234-4123-8123-123456789abc'
        self.pair={'origin':{'role':'issuer','scope':self.scope,'candidate_version':ov,'preview_url':'https://abcdef01-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev','origin_active_version':POINTERS['issuer']['version_id']},'edge':{'role':'issuer','scope':self.scope,'candidate_version':ev,'preview_url':'https://abcdef02-musitu-revenue-v2-issuer-edge.mft-education-nexus-93f395f5.workers.dev'},'edge_baseline':{'version_id':v,'deployment_id':'abcdef04-1234-4123-8123-123456789abc','history':[v]}}
        self.arm_refs=[{'side':'origin','head':self.oh,'run_id':401,'artifact_id':501},{'side':'edge','head':self.head,'run_id':402,'artifact_id':502}]
        self.openref={'head':'e'*40,'run_id':403,'artifact_id':503}
        self.expected={'head':self.head,'primary_run_id':300,'signed_artifact_id':600,'edge_open_artifact_id':601,'refs':self.refs,'scope':self.scope,'pair':self.pair,'arm_refs':self.arm_refs,'origin_open':self.openref,'closures':[{'side':'origin','artifact_id':701},{'side':'edge','artifact_id':702}]}
        self.db={};self.docs={}
        def run(rid,head,side,path,conclusion):
            repo=1464287806 if side=='origin' else 1356837528
            branch='engineering/revenue-intelligence-v2' if side=='origin' else 'main'
            self.db[side,'actions/runs/'+str(rid)]={'id':rid,'head_sha':head,'head_branch':branch,'event':'push' if side=='origin' else 'workflow_dispatch','run_attempt':1,'status':'completed','conclusion':conclusion,'repository':{'id':repo},'head_repository':{'id':repo},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':path}
        def job(rid,head,side,name,conclusion,steps):
            self.db[side,'actions/runs/'+str(rid)+'/jobs?per_page=100']={'total_count':1,'jobs':[{'name':name,'id':rid+1000,'run_id':rid,'head_sha':head,'status':'completed','conclusion':conclusion,'steps':[{'name':n,'status':'completed','conclusion':c,'started_at':iso(a),'completed_at':iso(b)} for n,c,a,b in steps]}]}
        upload='Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'
        run(300,self.head,'edge','.github/workflows/revenue-v2-private-bridge-coordinator-live.yml','failure')
        job(300,self.head,'edge','owner-coordinator','failure',[
            ('Authenticate both separate active watchdog arm receipts','success',self.start-120,self.start-100),
            ('Open exact scoped edge preview only after both watchdog arms','success',self.start-40,self.start-20),
            ('Execute exact one-use signed cross-account HTTPS probe','success',self.start,self.start+3),
            (upload,'success',self.start+4,self.start+6),
            ('Intentionally terminate primary shell by SIGKILL after signed proof','failure',self.start+7,self.start+8)])
        self.db['edge','actions/jobs/1300/logs']=b'2026-12-10T06:42:48.5848605Z ##[group]Run kill -KILL $$\n2026-12-10T06:42:48.5946885Z ##[error]Process completed with exit code 137.\n'
        self.arms=[]
        for ar in self.arm_refs:
            side,rid,head=ar['side'],ar['run_id'],ar['head'];l=lease_for(self.pair,side,300,rid)
            self.arms.append({'side':side,'role':'issuer','watchdog_run_id':rid,'artifact_id':ar['artifact_id'],'scope_sha256':l['scope_sha256'],'expires':self.end,'authority':'NONE'})
            path='.github/workflows/revenue-origin-preview-watchdog-live.yml' if side=='origin' else '.github/workflows/revenue-v2-edge-preview-watchdog-live.yml'
            run(rid,head,side,path,'success')
            job(rid,head,side,'owner-watchdog','success',[
                ('Authenticate reviewed closure lease and staged candidate','success',self.start-220,self.start-210),(upload,'success',self.start-209,self.start-200),('Watch expiry and close preview only','success',self.start-199,self.end+8),('Upload exact closure result','success',self.end+9,self.end+12)])
            self.docs[side,ar['artifact_id']]=(rid,head,'revenue-watchdog-armed-'+str(rid)+'-'+side+'-issuer','watchdog-armed.json',{'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':head,'lease':l,'ingress_closed':True,'provider_mutations':False})
            self.docs[side,701 if side=='origin' else 702]=(rid,head,'revenue-watchdog-result-'+str(rid)+'-'+side+'-issuer','watchdog-result.json',{'classification':'WATCHDOG_CLOSURE_VERIFIED','authority':'NONE','production_admission':False,'side':side,'role':'issuer','watchdog_run_id':rid,'primary_run_id':300,'scope_sha256':l['scope_sha256'],'ingress_closed':True,'head':head,'lease':l,'observations':[{'stage':'closure_attempt','side':side,'role':'issuer','watchdog_run_id':rid},{'stage':'closed_verified','side':side,'role':'issuer','watchdog_run_id':rid,'ambiguous_response':False}]})
        self.arms.sort(key=lambda a:a['side'])
        l=lease_for(self.pair,'edge',300,402)
        self.edgeopen={'classification':'SCOPED_PREVIEW_OPENED','authority':'NONE','production_admission':False,'side':'edge','role':'issuer','scope_sha256':l['scope_sha256'],'primary_run_id':300,'watchdog_run_id':402,'candidate_version':l['candidate_version'],'active_version':l['active_version'],'preview_url':self.pair['edge']['preview_url'],'worker_ingress_enabled':False,'preview_ingress_enabled':True,'arms':self.arms,'head':self.head,'run_id':300}
        self.docs['edge',601]=(300,self.head,'coordinator-edge-open-300','edge-open-result.json',self.edgeopen)
        self.probe={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','role':'issuer','first':200,'second':200,'replay':403,'tamper':403,'unsigned':403,'production_admission':False}
        self.signed={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','authority':'NONE','production_admission':False,'head':self.head,'primary_run_id':300,'refs':self.refs,'scope':self.scope,'arm_refs':self.arm_refs,'origin_open':self.openref,'edge_open_result_sha256':hashlib.sha256((canonical(self.edgeopen)+'\n').encode()).hexdigest(),'probe':self.probe}
        self.docs['edge',600]=(300,self.head,'coordinator-signed-transport-300','signed-transport-result.json',self.signed)
    def read(self,side,path,binary=False):
        if (side,path) in self.db:return self.db[side,path]
        a=path.split('/');aid=int(a[2]);rid,h,name,member,doc=self.docs[side,aid];raw=(canonical(doc)+'\n').encode();out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr(member,raw)
        data=out.getvalue();repo=1464287806 if side=='origin' else 1356837528;branch='engineering/revenue-intelligence-v2' if side=='origin' else 'main'
        if binary:return data
        return {'id':aid,'name':name,'expired':False,'size_in_bytes':len(data),'digest':'sha256:'+hashlib.sha256(data).hexdigest(),'workflow_run':{'id':rid,'repository_id':repo,'head_repository_id':repo,'head_sha':h,'head_branch':branch}}
    def go(self):
        return qualify(lambda p,b=False:self.read('origin',p,b),lambda p,b=False:self.read('edge',p,b),self.expected,self.now)
    def test_exact_archives_and_genuine_interruption_contract_only(self):
        d=self.go();self.assertEqual(d['classification'],'SIGNED_AND_INTERRUPTED_CLOSURE_RECEIPTS_AUTHENTICATED')
        self.assertIs(d['fresh_provider_readback_verified'],False);self.assertEqual(d['gate2'],'HOLD');self.assertEqual(d['authority'],'NONE')
    def test_ordinary_failure_or_missing_signal_refused(self):
        self.db['edge','actions/jobs/1300/logs']=b'##[group]Run kill -KILL $\n##[error]Process completed with exit code 1.\n'
        with self.assertRaises(ValueError):self.go()
    def test_wrong_signed_result_refused(self):
        self.probe['replay']=200
        with self.assertRaises(ValueError):self.go()
    def test_wrong_candidate_or_failed_closure_refused(self):
        self.docs['origin',701][-1]['lease']['candidate_version']='abcdef09-1234-4123-8123-123456789abc'
        with self.assertRaises(ValueError):self.go()
    def test_closure_before_interruption_refused(self):
        self.db['origin','actions/runs/401/jobs?per_page=100']['jobs'][0]['steps'][2]['completed_at']=iso(self.start+1)
        with self.assertRaises(ValueError):self.go()
    def test_probe_step_can_wait_until_window(self):
        probe=self.db['edge','actions/runs/300/jobs?per_page=100']['jobs'][0]['steps'][2]
        probe['started_at']=iso(self.start-10)
        self.assertEqual(self.go()['gate2'],'HOLD')
        probe['completed_at']=iso(self.start-1)
        with self.assertRaises(ValueError):self.go()
    def test_no_grade_before_deadline(self):
        self.now=self.end-1
        with self.assertRaises(ValueError):self.go()
if __name__=='__main__':unittest.main()
