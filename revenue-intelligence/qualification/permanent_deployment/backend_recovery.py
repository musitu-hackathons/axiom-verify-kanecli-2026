"""Recover the existing backend through an exact GET-only provider boundary.

The original one-shot remains consumed. No create, close, delete, routing,
credential or admission operation is permitted by this module.
"""
import datetime,hashlib,json,os,pathlib,re,subprocess,sys,urllib.request
from urllib.parse import urlsplit
from prepare import NAMES,sha,parse_form,NoRedirect,archive
from disabled_deploy import Provider,sqlite_match
from live_inputs import inputs,reader,MANIFEST_SHA,FORMS,UPLOAD_ID,PROBE
from activation_guard import reviewed
from probe_receipt import unique
REPO=1464287806
OWNER=285482095
BRANCH='engineering/revenue-intelligence-v2'
REVIEW_BRANCH='review/revenue-backend-sqlite-evidence-20261208'
PARTIAL_HEAD='932194a8fba76d6846dc0566c36e1cc05e3134e0'
PARTIAL_RUN=48087306902
PARTIAL_JOB=147551333695
PARTIAL_ART=16179307423
PARTIAL_SHA='e41aed2e18e5a5ec6ebe60703e27d0ddc18765a649b744395f6d4cfe848b8cdc'
PARTIAL_JSON='f402f0afa895070d14b53023fe36e0cf9f3ca24889ab783e019187730c7a601a'
OLD_HEAD='f997eee763de024d4a119389ab31261f4c789cfa'
OLD_MERGE='9491c338b2597343bc4b4b4ec23186c6d5176c64'
OLD_ACT='revenue-intelligence/qualification/permanent_deployment/PERMANENT-ACTIVATE-ONCE.json'
WORKFLOW='.github/workflows/revenue-permanent-backend-recovery.yml'
def need(ok):
    if not ok:raise ValueError('BACKEND_RECOVERY_UNVERIFIED')
def namespace_inventory(fetch):
    rows,info=fetch(1)
    need(isinstance(rows,list) and len(rows)<=99 and isinstance(info,dict))
    need(all(k not in info or info[k] is None or (type(info[k]) is int and info[k]>=0) for k in ('page','per_page','count','total_count','total_pages')))
    need(info.get('page',1) in (1,None) and info.get('per_page',100) in (100,None) and info.get('count',len(rows)) in (len(rows),None))
    ids=[r.get('id') for r in rows if isinstance(r,dict)]
    need(len(ids)==len(rows) and all(isinstance(i,str) and i for i in ids) and len(set(ids))==len(ids))
    total=info.get('total_count');pages=info.get('total_pages')
    if total is not None:need(total==len(rows) and pages in (None,1,0 if not rows else 1))
    elif pages is not None:need(pages==1 or (pages==0 and not rows))
    else:
        need(info.get('page')==1 and info.get('per_page')==100 and info.get('count')==len(rows))
        if rows:
            next_rows,next_info=fetch(2)
            need(next_rows==[] and isinstance(next_info,dict) and next_info.get('page')==2 and next_info.get('per_page')==100 and next_info.get('count')==0 and next_info.get('total_count') in (None,len(rows)) and next_info.get('total_pages') in (None,1))
    return rows
def read_only_request(req):
    try:
        u=urlsplit(req.full_url)
        if req.get_method()!='GET' or req.data is not None or u.scheme!='https' or u.netloc!='api.cloudflare.com' or u.fragment:return False
        m=re.fullmatch(r'/client/v4/accounts/[a-fA-F0-9]{32}/workers(/.*)',u.path)
        if not m:return False
        p=m[1]
        if p=='/durable_objects/namespaces':return u.query in ('page=1&per_page=100','page=2&per_page=100')
        if u.query:return False
        return p=='/scripts' or p in ('/scripts/'+NAMES['backend']+'/settings','/scripts/'+NAMES['backend']+'/subdomain','/scripts/'+NAMES['backend']+'/content/v2','/scripts/'+NAMES['issuer']+'/settings','/scripts/'+NAMES['resource']+'/settings')
    except (ValueError,TypeError,AttributeError):return False
class ReadOnlyOpener:
    def __init__(self):self._inner=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def open(self,req,timeout):
        need(read_only_request(req))
        return self._inner.open(req,timeout=timeout)
def verify_partial(read):
    r=read('actions/runs/'+str(PARTIAL_RUN))
    need(r['id']==PARTIAL_RUN and r['head_sha']==PARTIAL_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='failure' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-permanent-live-inputs.yml')
    j=read('actions/runs/'+str(PARTIAL_RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    by={x['name']:x for x in j['jobs']};need(set(by)=={'verified-inputs','permanent-owner-one-shot'})
    for x in by.values():need(x['run_id']==PARTIAL_RUN and x['head_sha']==PARTIAL_HEAD and x['status']=='completed')
    live=by['permanent-owner-one-shot'];need(live['id']==PARTIAL_JOB and live['conclusion']=='failure' and by['verified-inputs']['conclusion']=='success')
    for name,result in [('Authenticate owner activation, exact reviewed pin decision and immutable inputs','success'),('Fresh inventory and fixed disabled-first permanent creation','failure'),('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','success')]:
        s=[x for x in live['steps'] if x['name']==name];need(len(s)==1 and s[0]['conclusion']==result)
    a=read('actions/artifacts/'+str(PARTIAL_ART))
    need(a['id']==PARTIAL_ART and a['name']=='permanent-disabled-result-'+PARTIAL_HEAD and a['expired'] is False and a['size_in_bytes']==411 and a['digest']=='sha256:'+PARTIAL_SHA)
    w=a['workflow_run'];need(w['id']==PARTIAL_RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==PARTIAL_HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(PARTIAL_ART)+'/zip',True);need(len(raw)==411 and sha(raw)==PARTIAL_SHA)
    z=archive(raw);need(set(z)=={'permanent-deployment-result.json'} and sha(z['permanent-deployment-result.json'])==PARTIAL_JSON)
    d=json.loads(z['permanent-deployment-result.json'],object_pairs_hook=unique)
    need(d=={'activation_sha':PARTIAL_HEAD,'authority':'NONE','classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','deployable':False,'error_type':'RuntimeError','probe_artifact':PROBE['artifact_id'],'production_admission':False,'upload_artifact':UPLOAD_ID,'verified_workers':{}})
    old=read('pulls/36');reviews=read('pulls/36/reviews?per_page=100')
    print('ORIGINAL_REVIEW_PROJECTION='+json.dumps({'number':old.get('number'),'merged':old.get('merged'),'merge_matches':old.get('merge_commit_sha')==OLD_MERGE,'reported_merge':old.get('merge_commit_sha') if isinstance(old.get('merge_commit_sha'),str) and re.fullmatch('[a-f0-9]{40}',old['merge_commit_sha']) else None,'pinned_merge_ancestor':ancestor(OLD_MERGE,PARTIAL_HEAD),'activation_parent':git('rev-parse',PARTIAL_HEAD+'^'),'head_matches':old.get('head',{}).get('sha')==OLD_HEAD,'head_ref_matches':old.get('head',{}).get('ref')=='review/revenue-permanent-live-activation-20261208','base_ref_matches':old.get('base',{}).get('ref')==BRANCH,'head_repo_matches':(old.get('head',{}).get('repo') or {}).get('id')==REPO,'base_repo_matches':(old.get('base',{}).get('repo') or {}).get('id')==REPO,'reviews':[{'reviewer_matches':(x.get('user') or {}).get('id')==362307020,'head_matches':x.get('commit_id')==OLD_HEAD,'state':x.get('state') if x.get('state') in ('APPROVED','CHANGES_REQUESTED','DISMISSED','COMMENTED','PENDING') else 'OTHER'} for x in reviews]},sort_keys=True),flush=True)
    need(reviewed(old,reviews,36,OLD_HEAD,OLD_MERGE,'review/revenue-permanent-live-activation-20261208'))
    need(git('diff','--name-status',PARTIAL_HEAD+'^',PARTIAL_HEAD)=='A\t'+OLD_ACT and ancestor(OLD_MERGE,PARTIAL_HEAD) and ancestor(PARTIAL_HEAD,'HEAD'))
    print('AUTHENTICATED_ORIGINAL_PARTIAL_RECEIPT_NO_RETRY',flush=True)
def git(*args):return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def ancestor(a,b):return subprocess.run(['git','merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
def owner_merged(p,number,head,merge,branch):
    """Prospective V2 engineering policy: authenticated owner merge, not reviewer approval.
    Historical independent approvals are still checked where they established past authority.
    """
    try:
        return (type(number) is int and number>=38 and isinstance(head,str) and re.fullmatch('[a-f0-9]{40}',head) is not None and isinstance(merge,str) and re.fullmatch('[a-f0-9]{40}',merge) is not None and p['number']==number and p['merged'] is True and p['merge_commit_sha']==merge and p['merged_by']['id']==OWNER and p['head']['sha']==head and p['head']['ref']==branch and p['head']['repo']['id']==REPO and p['base']['ref']==BRANCH and p['base']['repo']['id']==REPO)
    except (KeyError,TypeError,AttributeError):return False

def guard():
    head=os.environ['GITHUB_SHA'];need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and git('rev-parse','HEAD')==head)
    read=reader();matches=[p for p in read('commits/'+head+'/pulls') if p.get('head',{}).get('ref')==REVIEW_BRANCH and p.get('base',{}).get('ref')==BRANCH]
    need(len(matches)==1)
    p=read('pulls/'+str(matches[0]['number']));n=p['number'];h=p['head']['sha']
    need(owner_merged(p,n,h,head,REVIEW_BRANCH))
    verify_partial(read)
    _,m,forms=inputs(read,datetime.datetime.now(datetime.timezone.utc))
    root=pathlib.Path(os.environ['RUNNER_TEMP'])/'backend-recovery';root.mkdir(mode=0o700)
    manifest=(json.dumps(m,sort_keys=True,indent=2)+'\n').encode();need(sha(manifest)==MANIFEST_SHA)
    (root/'manifest.json').write_bytes(manifest)
    for role,(body,_) in forms.items():(root/(role+'.bin')).write_bytes(body)
    (root/'guard.json').write_text(json.dumps({'head':head,'partial_artifact':PARTIAL_ART,'manifest_sha256':MANIFEST_SHA},sort_keys=True))
    print('OWNER_MERGED_RECOVERY_READ_ONLY_SCOPE_VERIFIED',flush=True)
class RecoveryProvider(Provider):
    def __init__(self,account,token,forms):super().__init__(account,token,forms,lambda:None,opener=ReadOnlyOpener())
    def _page(self,page):
        req=urllib.request.Request(self._base+'/durable_objects/namespaces?page='+str(page)+'&per_page=100',headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'},method='GET')
        with self._op.open(req,timeout=30) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);need(d.get('success') is True and d.get('errors') in (None,[]))
        info=d.get('result_info');need(isinstance(info,dict) and isinstance(d.get('result'),list))
        print('RECOVERY_NAMESPACE_PAGE='+json.dumps({'rows':len(d['result']),**{k:info.get(k) if type(info.get(k)) is int else None for k in ('page','per_page','count','total_count','total_pages')}},sort_keys=True),flush=True)
        return d['result'],info
    def _request(self,role,kind,body=None,ctype='application/json'):
        need(body is None and (kind in ('inventory','namespaces') or (role=='backend' and kind in ('settings','ingress','content')) or (role in ('issuer','resource') and kind=='absent')))
        if kind=='namespaces':
            rows=namespace_inventory(self._page)
            own=[r for r in rows if r.get('script')==NAMES['backend'] and r.get('class')=='TenantReviewState']
            print('RECOVERY_NAMESPACE_PROJECTION='+json.dumps({'count':len(rows),'matching_class':len(own),'sqlite_field':[r.get('use_sqlite') if type(r.get('use_sqlite')) is bool else None for r in own]},sort_keys=True),flush=True)
            return rows
        result=super()._request(role,kind,body,ctype)
        if kind=='inventory':
            own=[r for r in result if isinstance(r,dict) and r.get('id')==NAMES['backend']]
            entry=own[0] if len(own)==1 else {};ex=entry.get('exports');cl=ex.get('TenantReviewState') if isinstance(ex,dict) else None
            print('RECOVERY_WORKER_PROJECTION='+json.dumps({'count':len(result),'backend_matches':len(own),'migration_v1':entry.get('migration_tag')=='v1','exports_object':isinstance(ex,dict),'class_export_present':isinstance(cl,dict),'export_type_durable':isinstance(cl,dict) and cl.get('type')=='durable-object','export_storage_sqlite':isinstance(cl,dict) and cl.get('storage')=='sqlite'},sort_keys=True),flush=True)
        if kind=='content':
            raw,ct=result;print('RECOVERY_CONTENT_PROJECTION='+json.dumps({'bytes':len(raw),'multipart_form_data':isinstance(ct,str) and ct.startswith('multipart/form-data;')},sort_keys=True),flush=True)
        return result
def recover():
    root=pathlib.Path(os.environ['RUNNER_TEMP'])/'backend-recovery'
    need(json.loads((root/'guard.json').read_text())=={'head':os.environ['GITHUB_SHA'],'partial_artifact':PARTIAL_ART,'manifest_sha256':MANIFEST_SHA})
    m=(root/'manifest.json').read_bytes();need(sha(m)==MANIFEST_SHA);manifest=json.loads(m);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(root/(role+'.bin')).read_bytes();ct=manifest['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'backend-recovery-result.json'
    state={'classification':'BACKEND_READ_ONLY_UNVERIFIED','authority':'NONE','production_admission':False,'provider_mutations':False,'partial_artifact':PARTIAL_ART,'head':os.environ['GITHUB_SHA']}
    try:
        api=RecoveryProvider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms)
        rows=api._request(None,'inventory');need(len(rows)==5)
        own=[r for r in rows if isinstance(r,dict) and r.get('id')==NAMES['backend']];need(len(own)==1)
        tag=own[0].get('etag');need(isinstance(tag,str) and re.fullmatch('[A-Za-z0-9_-]{16,256}',tag))
        for role in ('issuer','resource'):api.absent(role)
        api._closed('backend')
        receipt=api.verify('backend',{'name':NAMES['backend'],'etag':tag},*forms['backend'])
        need(receipt['verified'] is True and receipt['ingress_closed'] is True and receipt['sqlite_verified'] is True)
        state.update({'classification':'EXISTING_BACKEND_READ_ONLY_VERIFIED','backend':receipt,'etag_sha256':sha(tag.encode()),'remaining_names_absent':True})
        print('EXISTING_BACKEND_VERIFIED_NO_PROVIDER_WRITES',flush=True)
    except Exception as e:
        reason=str(e)
        state['failure']=reason if re.fullmatch(r'(PERMANENT|BACKEND_RECOVERY)_[A-Z_]+',reason) else type(e).__name__
        print('BACKEND_RECOVERY_STOP='+state['failure'],flush=True);raise
    finally:out.write_text(json.dumps(state,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('partial','guard','recover'))
        {'partial':lambda:verify_partial(reader()),'guard':guard,'recover':recover}[sys.argv[1]]()
    except Exception as e:
        import traceback
        frames=traceback.extract_tb(e.__traceback__)
        print('RECOVERY_STOP_TYPE='+type(e).__name__,flush=True)
        print('RECOVERY_STOP_FRAME='+','.join(x.name+':'+str(x.lineno) for x in frames if pathlib.Path(x.filename).name in ('backend_recovery.py','live_inputs.py','activation_guard.py','prepare.py')),flush=True)
        raise SystemExit(1)
