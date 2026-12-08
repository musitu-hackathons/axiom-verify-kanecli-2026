"""Owner-authorized continuation; never recreate or mutate existing backend."""
import datetime,json,os,pathlib,re,sys,urllib.request
from prepare import NAMES,sha,parse_form,NoRedirect,archive
from disabled_deploy import Provider
from backend_recovery import RecoveryProvider,verify_partial,owner_merged,git,ancestor,need,PARTIAL_HEAD,PARTIAL_ART,OWNER,REPO,BRANCH
from live_inputs import inputs,reader,MANIFEST_SHA,FORMS,UPLOAD_ID,PROBE,MARKER,UPLOAD_HEAD
from probe_receipt import unique
from activation_guard import stamp
from live_activation import write_receipt
REC_HEAD='44e7d4f069afbcadf1218137dfde10c993a8b44a'
REC_PR_HEAD='67fbf5656488bdec8fa73cb8b6679cb0b5f10fb7'
REC_RUN=48093686925
REC_JOB=147574043647
REC_ART=16183600494
REC_SHA='7b5a73e4ad78827ff49785f0ea502b519b0aea62c964c48f3b32aaef96be2bd2'
REC_JSON='ac18206f40d3fd766c34efdbb0a81189a1208e3371ec6a2a64a1c54e0dcf5548'
ETAG='045ab7a3092d906da5f030df21a37dc770cc941b43544b44b25159f707cb40f4'
REVIEW_BRANCH='review/revenue-permanent-remaining-two-20261208'
ACT='revenue-intelligence/qualification/permanent_deployment/REMAINING-TWO-ACTIVATE-ONCE.json'
EXPIRY='2026-12-09T10:09:36Z'
ORDER=('backend','issuer','resource')
def complete(api,manifest,forms,expected_etag,record):
    need(manifest['classification']=='EXACT_THREE_PERMANENT_FIRST_CREATE_FORMS_NONDEPLOYABLE' and manifest['authority']=='NONE' and manifest['production_admission'] is False and manifest['deployable'] is False and manifest['provider_mutations'] is False)
    need(manifest['order']==list(ORDER) and set(forms)==set(manifest['workers'])==set(ORDER))
    for role in ORDER:
        body,ct=forms[role];m=manifest['workers'][role]
        need(m['worker']==NAMES[role] and m['bytes']==len(body) and m['sha256']==sha(body) and m['content_type']==ct and m['required_ingress']=={'enabled':False,'previews_enabled':False});parse_form(body,ct)
    api.preflight()
    receipts={}
    r=api.verify_backend(expected_etag,*forms['backend'])
    need(r['verified'] is True and r['ingress_closed'] is True and r['sqlite_verified'] is True and r['worker']==NAMES['backend'] and r['payload_sha256']==sha(forms['backend'][0]))
    receipts['backend']=r;record('backend',r)
    for role in ('issuer','resource'):api.absent(role)
    for role in ('issuer','resource'):
        body,ct=forms[role];api.absent(role)
        created=api.create(role,body,ct)
        api.close(role,created)
        r=api.verify(role,created,body,ct)
        if r.get('verified') is not True or r.get('ingress_closed') is not True:raise RuntimeError('REMAINING_READBACK_UNVERIFIED')
        receipts[role]=r;record(role,r)
    return {'classification':'PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED','authority':'NONE','production_admission':False,'deployable':False,'workers':receipts}
def verify_recovery(read):
    r=read('actions/runs/'+str(REC_RUN))
    need(r['id']==REC_RUN and r['head_sha']==REC_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-permanent-backend-recovery.yml')
    j=read('actions/runs/'+str(REC_RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    by={x['name']:x for x in j['jobs']};need(set(by)=={'contract','recover-read-only'})
    for x in by.values():need(x['run_id']==REC_RUN and x['head_sha']==REC_HEAD and x['status']=='completed' and x['conclusion']=='success')
    live=by['recover-read-only'];need(live['id']==REC_JOB)
    for name in ('Authenticate exact owner-merged recovery scope and immutable inputs','Verify existing backend and absence of remaining Workers using GET only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        s=[x for x in live['steps'] if x['name']==name];need(len(s)==1 and s[0]['conclusion']=='success')
    a=read('actions/artifacts/'+str(REC_ART));need(a['id']==REC_ART and a['name']=='backend-recovery-result-'+REC_HEAD and a['expired'] is False and a['size_in_bytes']==573 and a['digest']=='sha256:'+REC_SHA)
    w=a['workflow_run'];need(w['id']==REC_RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==REC_HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(REC_ART)+'/zip',True);need(len(raw)==573 and sha(raw)==REC_SHA);z=archive(raw)
    need(set(z)=={'backend-recovery-result.json'} and sha(z['backend-recovery-result.json'])==REC_JSON)
    d=json.loads(z['backend-recovery-result.json'],object_pairs_hook=unique)
    need(d=={'authority':'NONE','backend':{'ingress_closed':True,'module_count':41,'payload_sha256':FORMS['backend'][1],'sqlite_verified':True,'verified':True,'worker':NAMES['backend']},'classification':'EXISTING_BACKEND_READ_ONLY_VERIFIED','etag_sha256':ETAG,'head':REC_HEAD,'partial_artifact':PARTIAL_ART,'production_admission':False,'provider_mutations':False,'remaining_names_absent':True})
    need(owner_merged(read('pulls/38'),38,REC_PR_HEAD,REC_HEAD,'review/revenue-backend-sqlite-evidence-20261208') and ancestor(PARTIAL_HEAD,REC_HEAD) and ancestor(REC_HEAD,'HEAD'))
    verify_partial(read)
    print('AUTHENTICATED_EXISTING_BACKEND_RECEIPT_NO_RECREATE',flush=True)
    return d
def record(now):
    head=os.environ['GITHUB_SHA'];e=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text(),object_pairs_hook=unique);r=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
    valid=lambda x:isinstance(x,str) and re.fullmatch('[a-f0-9]{40}',x) is not None
    need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and valid(head))
    need(e['repository']['id']==REPO and e['sender']['id']==OWNER and e['ref']=='refs/heads/'+BRANCH and e['after']==head and valid(e['before']) and e['forced'] is False and e['deleted'] is False)
    need(len(e['commits'])==1 and e['commits'][0]['id']==head and e['head_commit']['id']==head and git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==e['before'] and git('diff','--name-status',e['before'],head)=='A\t'+ACT and not git('log','--format=%H',e['before'],'--',ACT))
    need(set(r)=={'action','executor_pr','executor_head','executor_merge','backend_artifact','probe_artifact','upload_artifact','expires_at'})
    need(r['action']=='CREATE_REMAINING_ISSUER_RESOURCE_DISABLED' and type(r['executor_pr']) is int and r['executor_pr']>=39 and valid(r['executor_head']) and valid(r['executor_merge']))
    need(r['backend_artifact']==REC_ART and r['probe_artifact']==PROBE['artifact_id'] and r['upload_artifact']==UPLOAD_ID and now<stamp(r['expires_at'])<=stamp(EXPIRY))
    return r
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'remaining-two'
def guard():
    now=datetime.datetime.now(datetime.timezone.utc);r=record(now);read=reader();n=r['executor_pr'];h=r['executor_head'];m=r['executor_merge'];head=os.environ['GITHUB_SHA']
    need(owner_merged(read('pulls/'+str(n)),n,h,m,REVIEW_BRANCH) and ancestor(REC_HEAD,m) and ancestor(m,head))
    need(not git('diff','--name-only',m,head,'--','revenue-intelligence/qualification','.github/workflows') .replace(ACT,'').strip())
    verify_recovery(read);_,manifest,forms=inputs(read,now)
    d=root();d.mkdir(mode=0o700);raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'activation_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'backend_artifact':REC_ART})
    print('OWNER_REMAINING_TWO_SCOPE_VERIFIED',flush=True)
def capacity(account,token,api):
    # Exact read-only SQL statements; no arbitrary SQL and no provider mutation.
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'origin_capacity'))
    from read_live import DB,NAME,SUBDOMAIN,QUERIES
    from intended_probe import Provider as ProbeProvider
    base='https://api.cloudflare.com/client/v4/accounts/'+account
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def get(path,query=None):
        need(path in ('/d1/database/'+DB,'/workers/subdomain','/subscriptions','/d1/database/'+DB+'/query'))
        need(query in QUERIES.values() if path.endswith('/query') else query is None)
        req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+token,'Accept':'application/json','Content-Type':'application/json'},data=json.dumps({'sql':query}).encode() if query else None,method='POST' if query else 'GET')
        with op.open(req,timeout=25) as res:need(res.status==200);raw=res.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);need(d['success'] is True and d['errors']==[])
        return d['result'],d.get('result_info') or {}
    d,_=get('/d1/database/'+DB);need(d['uuid']==DB and d['name']==NAME)
    sub,_=get('/workers/subdomain');need(sub['subdomain']==SUBDOMAIN)
    w=api._request(None,'inventory');need(len(w)==5 and len({x['id'] for x in w})==5 and NAMES['backend'] in {x['id'] for x in w} and PROBE['probe_name'] in {x['id'] for x in w})
    ns=api._request('backend','namespaces');need(len(ns)==3)
    for name,sql in QUERIES.items():
        x,_=get('/d1/database/'+DB+'/query',sql);need(isinstance(x,list) and len(x)==1 and x[0]['success'] is True)
        rows=x[0]['results']
        if name!='schema':need(rows==[{'n':0}])
        else:
            compact=lambda s:re.sub(r'\s+','',s).lower().rstrip(';')
            need(len(rows)==2 and {x['name']:compact(x['sql']) for x in rows}=={'revenue_bridge_nonces':'createtablerevenue_bridge_nonces(noncetextprimarykey,expiresintegernotnull)','revenue_bridge_nonce_expiry':'createindexrevenue_bridge_nonce_expiryonrevenue_bridge_nonces(expires)'})
    bill,info=get('/subscriptions');need(bill==[] and info.get('total_count') in (None,0))
    probe=ProbeProvider(account,token,PROBE['probe_name'])
    s=probe._call(PROBE['probe_name'],'/settings','GET');bindings=s['bindings'];need(isinstance(bindings,list) and len(bindings)==1)
    marker=bindings[0].get('text');need(isinstance(marker,str) and re.fullmatch('[a-f0-9]{48}',marker) is not None and sha(marker.encode())==MARKER and bindings==[{'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':marker}])
    i=probe._call(PROBE['probe_name'],'/subdomain','GET');need(i['enabled'] is False and i['previews_enabled'] is False)
    print('FRESH_CAPACITY_D1_ZERO_ADMISSION_AND_PROBE_VERIFIED',flush=True)
class RemainingProvider(Provider):
    def __init__(self,account,token,forms):
        super().__init__(account,token,forms,lambda:None)
        self._read=RecoveryProvider(account,token,forms)
        self._account=account
    def preflight(self):capacity(self._account,self._token,self._read)
    def verify_backend(self,expected,body,ct):
        rows=self._read._request(None,'inventory');own=[r for r in rows if r.get('id')==NAMES['backend']];need(len(own)==1)
        tag=own[0]['etag'];need(isinstance(tag,str) and sha(tag.encode())==expected)
        return self._read.verify('backend',{'name':NAMES['backend'],'etag':tag},body,ct)
    def _request(self,role,kind,body=None,ctype='application/json'):
        need((role is None and kind=='inventory' and body is None) or (role in ('issuer','resource') and kind in ('absent','settings','create','close','ingress','content')))
        return super()._request(role,kind,body,ctype)
def execute():
    r=record(datetime.datetime.now(datetime.timezone.utc));d=root();head=os.environ['GITHUB_SHA']
    need(json.loads((d/'guard.json').read_text())=={'head':head,'activation_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'backend_artifact':REC_ART})
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw,object_pairs_hook=unique);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'remaining-two-result.json'
    state={'classification':'IN_PROGRESS_OR_UNVERIFIED','authority':'NONE','production_admission':False,'deployable':False,'activation_sha':head,'backend_artifact':REC_ART,'upload_artifact':UPLOAD_ID,'verified_workers':{}}
    write_receipt(out,state)
    def saved(role,receipt):
        state['verified_workers'][role]=receipt;write_receipt(out,state)
    try:
        result=complete(RemainingProvider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms),m,forms,ETAG,saved)
        need(result['classification']=='PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED' and set(result['workers'])==set(ORDER))
        state['classification']=result['classification'];write_receipt(out,state)
        print('ALL_THREE_PERMANENT_DISABLED_WORKERS_VERIFIED',flush=True)
    except BaseException as e:
        state['classification']='PARTIAL_OR_UNVERIFIED_NO_RETRY';reason=str(e);state['error']=reason if re.fullmatch('[A-Z_]{1,100}',reason) else type(e).__name__;write_receipt(out,state);raise
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','execute'))
        {'receipt':lambda:verify_recovery(reader()),'guard':guard,'execute':execute}[sys.argv[1]]()
    except BaseException as e:
        import traceback
        print('REMAINING_TWO_STOP='+type(e).__name__,flush=True)
        print('REMAINING_TWO_FRAME='+','.join(x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).name=='remaining_two.py'),flush=True)
        raise SystemExit(1)
