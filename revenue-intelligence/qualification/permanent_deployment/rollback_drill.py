"""One isolated, closed-ingress canary: actual provider version rollback, not production rollback."""
import base64,datetime,json,os,pathlib,re,sys,urllib.request,urllib.error
from prepare import NAMES,sha,parse_form,NoRedirect,archive,multipart
from backend_recovery import owner_merged,ancestor,git,need,REPO,OWNER,BRANCH
from live_inputs import inputs,reader,MANIFEST_SHA,FORMS
from live_activation import write_receipt
from probe_receipt import unique
from activation_guard import stamp
from rollback_baseline import Baseline,capture,verify_deployment,deployment_pointer,uuid
BASE_RUN=48099444129
BASE_HEAD='12521bb450e2ff7256c3ad1eb1cb86865b5e7404'
BASE_PR_HEAD='db782864d8193a57649ae0469ec183af808e93dd'
BASE_ART=16185072615
BASE_SHA='0beb69512aeffe64c4eb2850d36f6e72b9818d5ca729fd6e3218c69432389110'
BASE_DOC='be922a755839725db21586cdff1092d9fa1826e104d06a009295d0bf3f118f1a'
REVIEW_BRANCH='review/revenue-isolated-rollback-drill-20261208'
ACT='revenue-intelligence/qualification/permanent_deployment/ROLLBACK-DRILL-ONCE.json'
EXPIRY='2026-12-09T10:09:36Z'
DB='93133f63-804d-4749-9a5a-684b2d9a19f8'
MODULE='canary.mjs'
SOURCES={'a':b'export default {fetch(){return new Response(null,{status:403,headers:{"cache-control":"no-store","x-musitu-rollback-drill":"a"}})}};\n','b':b'export default {fetch(){return new Response(null,{status:403,headers:{"cache-control":"no-store","x-musitu-rollback-drill":"b"}})}};\n'}
def drill(api,save):
    api.preflight()
    state={'classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','authority':'NONE','production_admission':False,'rollback_verified':False,'runtime_http_tested':False}
    save(state);api.create();api.close()
    a=api.original();state['original_version']=a;save(state)
    b=api.candidate(a);state['candidate_version']=b;save(state)
    api.check(a);state['candidate_shift_attempted']=True;save(state)
    api.shift(b);api.check(b);state['candidate_active_verified']=True;save(state)
    state['rollback_attempted']=True;save(state);api.shift(a);api.check(a);api.postflight()
    state.update(classification='ISOLATED_CONTROL_PLANE_ROLLBACK_VERIFIED',rollback_verified=True,ingress_closed=True,permanent_workers_unchanged=True)
    save(state);return state
def verify_baseline(read):
    r=read('actions/runs/'+str(BASE_RUN))
    need(r['id']==BASE_RUN and r['head_sha']==BASE_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-permanent-rollback-baseline.yml')
    j=read('actions/runs/'+str(BASE_RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    by={x['name']:x for x in j['jobs']};need(set(by)=={'contract','live-read-only'})
    for x in by.values():need(x['run_id']==BASE_RUN and x['head_sha']==BASE_HEAD and x['status']=='completed' and x['conclusion']=='success')
    need(by['live-read-only']['id']==147594618585)
    a=read('actions/artifacts/'+str(BASE_ART));need(a['id']==BASE_ART and a['name']=='rollback-baseline-'+BASE_HEAD and a['expired'] is False and a['size_in_bytes']==887 and a['digest']=='sha256:'+BASE_SHA)
    w=a['workflow_run'];need(w['id']==BASE_RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==BASE_HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(BASE_ART)+'/zip',True);need(len(raw)==887 and sha(raw)==BASE_SHA)
    z=archive(raw);need(set(z)=={'rollback-baseline-result.json'} and sha(z['rollback-baseline-result.json'])==BASE_DOC)
    d=json.loads(z['rollback-baseline-result.json'],object_pairs_hook=unique)
    need(d['classification']=='EXACT_DISABLED_ROLLBACK_POINTERS_VERIFIED' and d['authority']=='NONE' and d['production_admission'] is False and d['provider_mutations'] is False and d['rollback_executed'] is False and set(d['roles'])==set(NAMES))
    for role,row in d['roles'].items():need(uuid(row['version_id']) and uuid(row['deployment_id']) and row['ingress_closed'] is True and row['payload_sha256']==FORMS[role][1] and row['module_count']==FORMS[role][2]-1 and re.fullmatch('[a-f0-9]{64}',row['etag_sha256']))
    need(owner_merged(read('pulls/40'),40,BASE_PR_HEAD,BASE_HEAD,'review/revenue-permanent-rollback-baseline-20261208') and ancestor(BASE_HEAD,'HEAD'))
    verify_deployment(read);print('ACTUAL_PERMANENT_ROLLBACK_BASELINE_AUTHENTICATED',flush=True);return d['roles']
def record(now):
    head=os.environ['GITHUB_SHA'];e=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text(),object_pairs_hook=unique);r=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
    valid=lambda x:isinstance(x,str) and re.fullmatch('[a-f0-9]{40}',x)
    need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and valid(head))
    need(e['repository']['id']==REPO and e['sender']['id']==OWNER and e['ref']=='refs/heads/'+BRANCH and e['after']==head and valid(e['before']) and e['forced'] is False and e['deleted'] is False)
    need(len(e['commits'])==1 and e['commits'][0]['id']==head and e['head_commit']['id']==head and git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==e['before'] and git('diff','--name-status',e['before'],head)=='A\t'+ACT and not git('log','--format=%H',e['before'],'--',ACT))
    need(set(r)=={'action','executor_pr','executor_head','executor_merge','baseline_artifact','expires_at'} and r['action']=='ISOLATED_CLOSED_ROLLBACK_DRILL' and type(r['executor_pr']) is int and r['executor_pr']>=42 and valid(r['executor_head']) and valid(r['executor_merge']) and r['baseline_artifact']==BASE_ART and now<stamp(r['expires_at'])<=stamp(EXPIRY))
    return r
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'rollback-drill'
def guard():
    now=datetime.datetime.now(datetime.timezone.utc);r=record(now);read=reader();head=os.environ['GITHUB_SHA'];n=r['executor_pr'];h=r['executor_head'];m=r['executor_merge']
    need(owner_merged(read('pulls/'+str(n)),n,h,m,REVIEW_BRANCH) and ancestor(BASE_HEAD,m) and ancestor(m,head))
    need(not git('diff','--name-only',m,head,'--','revenue-intelligence/qualification','.github/workflows').replace(ACT,'').strip())
    baseline=verify_baseline(read);_,manifest,forms=inputs(read,now)
    d=root();d.mkdir(mode=0o700);raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'activation_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'baseline':baseline})
    print('EXACT_OWNER_ISOLATED_ROLLBACK_SCOPE_VERIFIED',flush=True)
class Provider:
    def __init__(self,account,token,forms,baseline,head):
        need(re.fullmatch('[a-fA-F0-9]{32}',account) and re.fullmatch('[A-Za-z0-9_-]{20,256}',token) and re.fullmatch('[a-f0-9]{40}',head))
        self.account=account;self.token=token;self.base='https://api.cloudflare.com/client/v4/accounts/'+account
        self.name='musitu-revenue-v2-rollback-drill-'+head[:24];self.script='/workers/scripts/'+self.name;self.version='/workers/workers/'+self.name+'/versions'
        self.op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect());self.permanent=Baseline(account,token,forms);self.forms=forms;self.expected=baseline;self.versions={};self.last=None;self.owned=False
    def http(self,path,method='GET',body=None,ct='application/json',absent=False):
        fixed_get={self.script+'/settings',self.script+'/subdomain',self.script+'/deployments',self.version+'?page=1&per_page=100',self.version+'?page=2&per_page=100','/subscriptions','/d1/database/'+DB,'/workers/subdomain'}
        qpath='/d1/database/'+DB+'/query'
        readsql={'SELECT count(*) AS n FROM revenue_members WHERE enabled=1','SELECT count(*) AS n FROM revenue_clients WHERE enabled=1','SELECT count(*) AS n FROM revenue_tokens WHERE revoked=0','SELECT count(*) AS n FROM revenue_bridge_nonces'}
        if method=='GET':need(body is None and (path in fixed_get or (path.startswith(self.version+'/') and path.endswith('?include=modules') and uuid(path[len(self.version)+1:-len('?include=modules')]))))
        elif method=='PUT':need(path==self.script and body==multipart({'main_module':MODULE,'compatibility_date':'2026-09-04','bindings':[]},{MODULE:SOURCES['a']})[0] and not self.owned)
        elif method=='POST':
            if path==qpath:need(isinstance(body,dict) and set(body)=={'sql'} and body['sql'] in readsql)
            elif path==self.script+'/subdomain':need(self.owned and body=={'enabled':False,'previews_enabled':False})
            elif path==self.version+'?deploy=false':need(self.owned and body==self.candidate_payload())
            elif path==self.script+'/deployments':need(self.owned and isinstance(body,dict) and set(body)=={'strategy','versions'} and body['strategy']=='percentage' and len(body['versions'])==1 and body['versions'][0] in [{'version_id':v,'percentage':100} for v in self.versions])
            else:need(False)
        else:need(False)
        headers={'Authorization':'Bearer '+self.token,'Accept':'application/json','Content-Type':ct}
        if method=='PUT':headers['If-None-Match']='*'
        req=urllib.request.Request(self.base+path,method=method,headers=headers,data=json.dumps(body,separators=(',',':')).encode() if isinstance(body,dict) else body)
        try:
            with self.op.open(req,timeout=25) as r:status,raw=r.status,r.read(2000001)
        except urllib.error.HTTPError as e:
            try:status,raw=e.code,e.read(2000001)
            finally:e.close()
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);errors=d.get('errors') or [];codes=[x.get('code') for x in errors]
        print('ROLLBACK_DRILL_HTTP='+str(status)+' CODES='+str(codes),flush=True)
        if absent:need(status==404 and d['success'] is False and codes==[10007] and d.get('result') is None);return None,{}
        need(status in ((200,201) if method in ('PUT','POST') else (200,)) and d['success'] is True and not errors)
        return d['result'],d.get('result_info') or {}
    def no_admission(self):
        x,_=self.http('/d1/database/'+DB);need(x['uuid']==DB and x['name']=='musitu-revenue-v2-oauth-dedicated')
        s,_=self.http('/workers/subdomain');need(s['subdomain']=='musitu-revenue-intelligence')
        for sql in ('SELECT count(*) AS n FROM revenue_members WHERE enabled=1','SELECT count(*) AS n FROM revenue_clients WHERE enabled=1','SELECT count(*) AS n FROM revenue_tokens WHERE revoked=0','SELECT count(*) AS n FROM revenue_bridge_nonces'):
            r,_=self.http('/d1/database/'+DB+'/query','POST',{'sql':sql});need(len(r)==1 and r[0]['success'] is True and r[0]['results']==[{'n':0}])
    def preflight(self):
        need(capture(self.permanent,self.forms)==self.expected)
        self.no_admission();b,i=self.http('/subscriptions');need(b==[] and i.get('total_count') in (None,0))
        self.http(self.script+'/settings',absent=True);print('PERMANENT_BASELINE_UNCHANGED_AND_CANARY_ABSENT',flush=True)
    def create(self):
        self.http(self.script+'/settings',absent=True)
        body,ct=multipart({'main_module':MODULE,'compatibility_date':'2026-09-04','bindings':[]},{MODULE:SOURCES['a']})
        r,_=self.http(self.script,'PUT',body,ct);need(r['id']==self.name and isinstance(r['etag'],str) and re.fullmatch('[A-Za-z0-9_-]{16,256}',r['etag']))
        rows=self.permanent._request(None,'inventory');own=[x for x in rows if x.get('id')==self.name];need(len(own)==1 and own[0].get('etag')==r['etag']);self.owned=True
        return r['etag']
    def closed(self):
        r,_=self.http(self.script+'/subdomain');need(r['enabled'] is False and r['previews_enabled'] is False)
    def close(self):
        self.http(self.script+'/subdomain','POST',{'enabled':False,'previews_enabled':False});self.closed()
    def pointer(self):
        r,_=self.http(self.script+'/deployments');return deployment_pointer(r)
    def history(self):
        rows,i=self.http(self.version+'?page=1&per_page=100');need(isinstance(rows,list) and 0<len(rows)<=2 and all(uuid(x.get('id')) for x in rows))
        ids={x['id'] for x in rows};need(len(ids)==len(rows) and i.get('page',1)==1 and i.get('per_page',100)==100 and i.get('count',len(rows))==len(rows))
        if i.get('total_count') is not None:need(type(i['total_count']) is int and i['total_count']==len(rows) and i.get('total_pages',1)==1)
        else:
            more,j=self.http(self.version+'?page=2&per_page=100');need(more==[] and j.get('page',2)==2 and j.get('count',0)==0)
        return ids
    def version_bytes(self,vid,role):
        r,_=self.http(self.version+'/'+vid+'?include=modules');need(r['id']==vid and r['main_module']==MODULE and r['compatibility_date']=='2026-09-04' and r.get('compatibility_flags',[])==[] and r.get('bindings',[])==[])
        mods=r['modules'];need(len(mods)==1 and mods[0]['name']==MODULE and mods[0]['content_type']=='application/javascript+module' and base64.b64decode(mods[0]['content_base64'],validate=True)==SOURCES[role])
    def original(self):
        self.closed();p=self.pointer();a=p['version_id'];need(self.history()=={a});self.version_bytes(a,'a');self.versions[a]='a';self.last=p;return a
    def candidate_payload(self):
        return {'annotations':{'workers/message':'Isolated deny-all rollback drill B'},'compatibility_date':'2026-09-04','main_module':MODULE,'bindings':[],'modules':[{'name':MODULE,'content_type':'application/javascript+module','content_base64':base64.b64encode(SOURCES['b']).decode()}]}
    def candidate(self,a):
        self.closed();need(self.pointer()==self.last and self.history()=={a})
        r,_=self.http(self.version+'?deploy=false','POST',self.candidate_payload());b=r['id'];need(uuid(b) and b!=a)
        need(self.pointer()==self.last and self.history()=={a,b});self.version_bytes(b,'b');self.versions[b]='b';return b
    def shift(self,vid):
        self.closed();need(vid in self.versions and self.pointer()==self.last and self.last['version_id']!=vid and self.history()==set(self.versions))
        r,_=self.http(self.script+'/deployments','POST',{'strategy':'percentage','versions':[{'version_id':vid,'percentage':100}]});need(uuid(r['id']) and r['id']!=self.last['deployment_id'])
        self.last={'deployment_id':r['id'],'version_id':vid}
    def check(self,vid):
        self.closed();need(self.pointer()==self.last and self.last['version_id']==vid)
        self.version_bytes(vid,self.versions[vid]);print('ISOLATED_ACTIVE_VERSION_READBACK='+self.versions[vid],flush=True)
    def postflight(self):
        self.closed();rows=self.permanent._request(None,'inventory');need(len(rows)==8 and len({x['id'] for x in rows})==8 and self.name in {x['id'] for x in rows})
        for role,name in NAMES.items():
            own=[x for x in rows if x['id']==name];need(len(own)==1);tag=own[0]['etag'];e=self.expected[role]
            need(sha(tag.encode())==e['etag_sha256'] and self.permanent.pointer(role)=={k:e[k] for k in ('version_id','deployment_id')})
            rec=self.permanent.verify(role,{'name':name,'etag':tag},*self.forms[role]);need(rec['verified'] is True and rec['ingress_closed'] is True and rec['payload_sha256']==e['payload_sha256'])
        self.no_admission();print('THREE_PERMANENT_WORKERS_UNCHANGED_NO_ADMISSION',flush=True)
def live():
    record(datetime.datetime.now(datetime.timezone.utc));d=root();head=os.environ['GITHUB_SHA'];g=json.loads((d/'guard.json').read_text())
    need(g['head']==head and g['activation_sha256']==sha(pathlib.Path(ACT).read_bytes()) and g['manifest_sha256']==MANIFEST_SHA)
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    api=Provider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms,g['baseline'],head)
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'rollback-drill-result.json'
    def save(row):write_receipt(out,{'head':head,'canary':api.name,'baseline_artifact':BASE_ART,**row,'last_pointer':api.last})
    save({'classification':'PRECHECK_OR_UNVERIFIED_NO_RETRY','authority':'NONE','production_admission':False,'rollback_verified':False})
    drill(api,save);print('ACTUAL_ISOLATED_PROVIDER_ROLLBACK_VERIFIED',flush=True)
if __name__=='__main__':
    import traceback
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:verify_baseline(reader()),'guard':guard,'live':live}[sys.argv[1]]()
    except BaseException as e:
        print('ROLLBACK_DRILL_STOP='+type(e).__name__,flush=True)
        print('ROLLBACK_DRILL_FRAME='+','.join(x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).name=='rollback_drill.py'),flush=True);raise SystemExit(1)
