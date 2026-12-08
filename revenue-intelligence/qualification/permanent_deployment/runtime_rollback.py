"""HTTP routing proof on the retained binding-free deny-all canary only.
No new Worker, new version, DNS, customer, secret, or permanent Worker mutation.
Close ingress between each phase; no claim of uninterrupted production traffic.
"""
import datetime,json,os,pathlib,re,signal,statistics,sys,time,urllib.request,urllib.error
from prepare import NAMES,sha,parse_form,archive
from backend_recovery import owner_merged,ancestor,git,need,REPO,OWNER,BRANCH
from live_inputs import inputs,reader,MANIFEST_SHA,FORMS
from live_activation import write_receipt
from probe_receipt import unique
from activation_guard import stamp
from rollback_drill import Provider as DrillProvider,verify_baseline
OLD_HEAD='dbd4ef2dfdb3258d27fff4397b0bd2434d2fb494'
OLD_MERGE='ddcedf6e7211ad5cbd4ac912c52c246ae2bd971c'
OLD_PR_HEAD='a33bbaa19bf61e99900a32e4706654b0e9153a79'
RUN=48125150174
ART=16198005774
ART_SHA='d45e06bc6e07a2db0c19bffd7d6ff1da6519202f4080432639e69055f8f296d0'
DOC_SHA='af189b76435e1944ab4a978bd41bd7d57012e57e879176075a65212ad8222c08'
CANARY='musitu-revenue-v2-rollback-drill-'+OLD_HEAD[:24]
A='abe3bbe8-faed-4796-8f28-1b224e22c05d'
B='2ebf46b7-91fe-4b63-aaaf-5947c14f0b9b'
POINTER={'deployment_id':'569123ed-f620-4fd3-8725-3a29be2707c9','version_id':A}
HOST='https://'+CANARY+'.musitu-revenue-intelligence.workers.dev'
REVIEW_BRANCH='review/revenue-runtime-rollback-20261208'
ACT='revenue-intelligence/qualification/permanent_deployment/RUNTIME-ROLLBACK-ONCE.json'
EXPIRY='2026-12-09T10:09:36Z'
def cycle(api,save):
    a,b=api.preflight()
    state={'classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','authority':'NONE','production_admission':False,'rollback_verified':False,'runtime_http_tested':False,'phases':[]}
    save(state)
    for i,v in enumerate((a,b,a)):
        if i:
            state['shift_attempted']=v;save(state);api.shift(v)
        state['open_attempted']=True;state['ingress_closed']=False;save(state)
        try:
            api.open()
            result=api.sample(v);need(result.get('matched')==3)
        finally:
            api.close();state['ingress_closed']=True;save(state)
        state['phases'].append({'version':v,**result});save(state)
    api.postflight()
    state.update(classification='ISOLATED_RUNTIME_HTTP_ROLLBACK_VERIFIED',rollback_verified=True,runtime_http_tested=True,permanent_workers_unchanged=True,ingress_closed=True)
    save(state);return state
def verify_drill(read):
    r=read('actions/runs/'+str(RUN))
    need(r['id']==RUN and r['head_sha']==OLD_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-isolated-rollback-drill.yml')
    j=read('actions/runs/'+str(RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    by={x['name']:x for x in j['jobs']};need(set(by)=={'contract','owner-isolated-rollback'})
    for x in by.values():need(x['run_id']==RUN and x['head_sha']==OLD_HEAD and x['status']=='completed' and x['conclusion']=='success')
    live=by['owner-isolated-rollback'];need(live['id']==147686178010)
    for name in ('Authenticate exact owner activation and permanent baseline','Execute isolated deny-all version rollout and rollback','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        rows=[s for s in live['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['conclusion']=='success')
    a=read('actions/artifacts/'+str(ART));need(a['id']==ART and a['name']=='rollback-drill-'+OLD_HEAD and a['expired'] is False and a['size_in_bytes']==604 and a['digest']=='sha256:'+ART_SHA)
    w=a['workflow_run'];need(w['id']==RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==OLD_HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(ART)+'/zip',True);need(len(raw)==604 and sha(raw)==ART_SHA);z=archive(raw)
    need(set(z)=={'rollback-drill-result.json'} and sha(z['rollback-drill-result.json'])==DOC_SHA)
    d=json.loads(z['rollback-drill-result.json'],object_pairs_hook=unique)
    need(d=={'authority':'NONE','baseline_artifact':16185072615,'canary':CANARY,'candidate_active_verified':True,'candidate_shift_attempted':True,'candidate_version':B,'classification':'ISOLATED_CONTROL_PLANE_ROLLBACK_VERIFIED','head':OLD_HEAD,'ingress_closed':True,'last_pointer':POINTER,'original_version':A,'permanent_workers_unchanged':True,'production_admission':False,'rollback_attempted':True,'rollback_verified':True,'runtime_http_tested':False})
    need(owner_merged(read('pulls/42'),42,OLD_PR_HEAD,OLD_MERGE,'review/revenue-isolated-rollback-drill-20261208') and ancestor(OLD_MERGE,OLD_HEAD) and ancestor(OLD_HEAD,'HEAD'))
    need(git('diff','--name-status',OLD_HEAD+'^',OLD_HEAD)=='A\trevenue-intelligence/qualification/permanent_deployment/ROLLBACK-DRILL-ONCE.json')
    baseline=verify_baseline(read);print('ACTUAL_ISOLATED_CONTROL_PLANE_ROLLBACK_AUTHENTICATED',flush=True);return baseline
def record(now):
    head=os.environ['GITHUB_SHA'];e=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text(),object_pairs_hook=unique);r=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
    valid=lambda x:isinstance(x,str) and re.fullmatch('[a-f0-9]{40}',x)
    need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and valid(head))
    need(e['repository']['id']==REPO and e['sender']['id']==OWNER and e['ref']=='refs/heads/'+BRANCH and e['after']==head and valid(e['before']) and e['forced'] is False and e['deleted'] is False)
    need(len(e['commits'])==1 and e['commits'][0]['id']==head and e['head_commit']['id']==head and git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==e['before'] and git('diff','--name-status',e['before'],head)=='A\t'+ACT and not git('log','--format=%H',e['before'],'--',ACT))
    need(set(r)=={'action','executor_pr','executor_head','executor_merge','control_artifact','expires_at'} and r['action']=='QUALIFY_RETAINED_DENY_ALL_CANARY_RUNTIME' and type(r['executor_pr']) is int and r['executor_pr']>=43 and valid(r['executor_head']) and valid(r['executor_merge']) and r['control_artifact']==ART and now<stamp(r['expires_at'])<=stamp(EXPIRY))
    return r
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'runtime-rollback'
def guard():
    now=datetime.datetime.now(datetime.timezone.utc);r=record(now);read=reader();head=os.environ['GITHUB_SHA'];n=r['executor_pr'];h=r['executor_head'];m=r['executor_merge']
    need(owner_merged(read('pulls/'+str(n)),n,h,m,REVIEW_BRANCH) and ancestor(OLD_HEAD,m) and ancestor(m,head))
    need(not git('diff','--name-only',m,head,'--','revenue-intelligence/qualification','.github/workflows').replace(ACT,'').strip())
    baseline=verify_drill(read);_,manifest,forms=inputs(read,now)
    d=root();d.mkdir(mode=0o700);raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'activation_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'baseline':baseline})
    print('EXACT_OWNER_RETAINED_CANARY_RUNTIME_SCOPE_VERIFIED',flush=True)
class Provider(DrillProvider):
    def __init__(self,account,token,forms,baseline):
        super().__init__(account,token,forms,baseline,OLD_HEAD)
        need(self.name==CANARY)
    def http(self,path,method='GET',body=None,ct='application/json',absent=False):
        need(self.name==CANARY and self.script=='/workers/scripts/'+CANARY)
        # Do not permit any new source/version uploads or deletions.
        need(method in ('GET','POST') and not absent and not (method=='POST' and path==self.version+'?deploy=false'))
        return super().http(path,method,body,ct,absent)
    def preflight(self):
        self.closed();need(self.pointer()==POINTER and self.history()=={A,B})
        self.version_bytes(A,'a');self.version_bytes(B,'b')
        s,_=self.http(self.script+'/settings');need(s['bindings']==[])
        self.versions={A:'a',B:'b'};self.last=dict(POINTER);self.owned=True
        super().postflight()
        bill,i=self.http('/subscriptions');need(bill==[] and i.get('total_count') in (None,0))
        return A,B
    def open(self):
        self.closed();need(self.owned and self.pointer()==self.last and self.history()=={A,B})
        for v,k in self.versions.items():self.version_bytes(v,k)
        req=urllib.request.Request(self.base+self.script+'/subdomain',method='POST',headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/json','Accept':'application/json'},data=b'{"enabled":true,"previews_enabled":false}')
        with self.op.open(req,timeout=15) as r:need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);need(d['success'] is True and d.get('errors') in ([],None))
        s,_=self.http(self.script+'/subdomain');need(s['enabled'] is True and s['previews_enabled'] is False)
    def sample(self,v):
        need(v in self.versions and self.pointer()==self.last and self.last['version_id']==v)
        marker=self.versions[v];deadline=time.monotonic()+45;latencies=[];attempts=0
        while time.monotonic()<deadline:
            attempts+=1;start=time.monotonic();ok=False
            req=urllib.request.Request(HOST+'/_musitu/runtime-rollback?sample='+str(attempts)+'-'+str(time.monotonic_ns()),headers={'User-Agent':'MUSITU-Revenue-Isolated-Rollback-Qualification/2.0','Cache-Control':'no-cache'},method='GET')
            try:
                with self.op.open(req,timeout=5) as resp:status=resp.status;h=resp.headers;raw=resp.read(4097)
            except urllib.error.HTTPError as e:
                try:status=e.code;h=e.headers;raw=e.read(4097)
                finally:e.close()
            except OSError:status=0;h={};raw=b''
            ok=status==403 and h.get('x-musitu-rollback-drill')==marker and h.get('cache-control')=='no-store' and raw==b''
            print('RUNTIME_CANARY_HTTP='+str(status)+' MATCH='+str(ok),flush=True)
            if ok:latencies.append(round((time.monotonic()-start)*1000,1))
            else:latencies=[]
            if len(latencies)==3:break
            time.sleep(2)
        need(len(latencies)==3 and self.pointer()==self.last)
        return {'matched':3,'attempts':attempts,'median_ms':statistics.median(latencies),'latency_ms':latencies,'marker':marker}
    def shift(self,v):
        need(v in (A,B));super().shift(v);self.check(v)
    def postflight(self):
        super().postflight();need(self.last['version_id']==A and self.pointer()==self.last and self.history()=={A,B})
def live():
    record(datetime.datetime.now(datetime.timezone.utc));d=root();head=os.environ['GITHUB_SHA'];g=json.loads((d/'guard.json').read_text())
    need(g['head']==head and g['activation_sha256']==sha(pathlib.Path(ACT).read_bytes()) and g['manifest_sha256']==MANIFEST_SHA)
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    api=Provider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms,g['baseline']);out=pathlib.Path(os.environ['RUNNER_TEMP'])/'runtime-rollback-result.json'
    def save(row):write_receipt(out,{'head':head,'canary':CANARY,'control_artifact':ART,**row,'last_pointer':api.last})
    save({'classification':'PRECHECK_OR_UNVERIFIED_NO_RETRY','authority':'NONE','production_admission':False,'rollback_verified':False})
    cycle(api,save);print('ACTUAL_ISOLATED_RUNTIME_ROLLBACK_VERIFIED',flush=True)
if __name__=='__main__':
    import traceback
    def interrupted(*_):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:verify_drill(reader()),'guard':guard,'live':live}[sys.argv[1]]()
    except BaseException as e:
        print('RUNTIME_ROLLBACK_STOP='+type(e).__name__,flush=True)
        print('RUNTIME_ROLLBACK_FRAME='+','.join(x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).name=='runtime_rollback.py'),flush=True);raise SystemExit(1)
