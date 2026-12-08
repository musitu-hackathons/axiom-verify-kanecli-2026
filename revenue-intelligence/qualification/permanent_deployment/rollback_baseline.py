"""GET-only actual version baseline. No deployment, rollback, or admission mutation."""
import datetime,json,os,pathlib,re,sys,urllib.request
from urllib.parse import urlsplit
from prepare import NAMES,sha,parse_form,NoRedirect,archive
from disabled_deploy import Provider
from backend_recovery import RecoveryProvider,namespace_inventory,owner_merged,ancestor,git,need,REPO,OWNER,BRANCH
from remaining_two import verify_recovery,REC_ART
from live_inputs import inputs,reader,MANIFEST_SHA,FORMS,UPLOAD_ID
from probe_receipt import unique
from live_activation import write_receipt
HEAD='2178132b5c1a18df18caffc583db2655cf90a51f'
MERGE='1cbaed7905fc73f1d556210ab335cd25a17826f2'
PR_HEAD='660dcb923f26927d9a1d6ec17a6719c23a863a86'
RUN=48094909907
JOB=147578428635
ART=16184106150
ART_SHA='e9afdb0d5afbd68f47e5fe923aa65e7b70794d7a55c4924d565c01eda6a1b64d'
DOC_SHA='56d2be3f29c44127aa2ab2f127b87265f2f6cb9722e63b05c543effa6c369e58'
ACT='revenue-intelligence/qualification/permanent_deployment/REMAINING-TWO-ACTIVATE-ONCE.json'
REVIEW_BRANCH='review/revenue-permanent-rollback-baseline-20261208'
UUID=r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
def uuid(v):return isinstance(v,str) and re.fullmatch(UUID,v) is not None
def deployment_pointer(result):
    need(isinstance(result,dict) and isinstance(result.get('deployments'),list) and result['deployments'])
    row=result['deployments'][0]
    need(isinstance(row,dict) and uuid(row.get('id')) and row.get('strategy')=='percentage')
    vs=row.get('versions')
    need(isinstance(vs,list) and len(vs)==1 and isinstance(vs[0],dict) and uuid(vs[0].get('version_id')) and type(vs[0].get('percentage')) in (int,float) and vs[0]['percentage']==100)
    return {'deployment_id':row['id'],'version_id':vs[0]['version_id']}
def allowed_request(req):
    try:
        u=urlsplit(req.full_url)
        if u.scheme!='https' or u.netloc!='api.cloudflare.com' or u.fragment or req.get_method()!='GET' or req.data is not None:return False
        m=re.fullmatch(r'/client/v4/accounts/[a-fA-F0-9]{32}/workers(/.*)',u.path)
        if not m:return False
        p=m[1]
        if p=='/durable_objects/namespaces':return u.query in ('page=1&per_page=100','page=2&per_page=100')
        if u.query:return False
        if p=='/scripts':return True
        for name in NAMES.values():
            root='/scripts/'+name
            if p in (root+'/settings',root+'/subdomain',root+'/content/v2',root+'/deployments'):return True
            if re.fullmatch(re.escape(root)+r'/versions/'+UUID,p):return True
        return False
    except (AttributeError,TypeError,ValueError):return False
class GETOnly:
    def __init__(self):self._op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def open(self,req,timeout):
        need(allowed_request(req))
        return self._op.open(req,timeout=timeout)
class Baseline(Provider):
    def __init__(self,account,token,forms):super().__init__(account,token,forms,lambda:None,opener=GETOnly())
    _page=RecoveryProvider._page
    def _request(self,role,kind,body=None,ctype='application/json'):
        need(body is None and ((role is None and kind=='inventory') or (role=='backend' and kind=='namespaces') or (role in NAMES and kind in ('settings','ingress','content'))))
        if kind=='namespaces':return namespace_inventory(self._page)
        return super()._request(role,kind,body,ctype)
    def extra(self,role,suffix):
        need(role in NAMES and (suffix=='/deployments' or re.fullmatch(r'/versions/'+UUID,suffix)))
        req=urllib.request.Request(self._base+'/scripts/'+NAMES[role]+suffix,headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'},method='GET')
        with self._op.open(req,timeout=30) as r:need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);need(d.get('success') is True and d.get('errors') in (None,[]) and isinstance(d.get('result'),dict))
        return d['result']
    def pointer(self,role):
        ptr=deployment_pointer(self.extra(role,'/deployments'))
        ver=self.extra(role,'/versions/'+ptr['version_id'])
        need(ver.get('id')==ptr['version_id'])
        return ptr
def verify_deployment(read):
    r=read('actions/runs/'+str(RUN))
    need(r['id']==RUN and r['head_sha']==HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-permanent-remaining-two.yml')
    j=read('actions/runs/'+str(RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    by={x['name']:x for x in j['jobs']};need(set(by)=={'contract','owner-remaining-two'})
    for x in by.values():need(x['run_id']==RUN and x['head_sha']==HEAD and x['status']=='completed' and x['conclusion']=='success')
    live=by['owner-remaining-two'];need(live['id']==JOB)
    for name in ('Authenticate exact owner merge, activation and retained backend receipt','Reverify existing backend and create only issuer and resource','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        s=[x for x in live['steps'] if x['name']==name];need(len(s)==1 and s[0]['conclusion']=='success')
    a=read('actions/artifacts/'+str(ART));need(a['id']==ART and a['name']=='remaining-two-result-'+HEAD and a['expired'] is False and a['size_in_bytes']==662 and a['digest']=='sha256:'+ART_SHA)
    w=a['workflow_run'];need(w['id']==RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(ART)+'/zip',True);need(len(raw)==662 and sha(raw)==ART_SHA);z=archive(raw)
    need(set(z)=={'remaining-two-result.json'} and sha(z['remaining-two-result.json'])==DOC_SHA)
    d=json.loads(z['remaining-two-result.json'],object_pairs_hook=unique)
    expected={role:{'ingress_closed':True,'module_count':count-1,'payload_sha256':digest,'sqlite_verified':role=='backend','verified':True,'worker':NAMES[role]} for role,(_,digest,count) in FORMS.items()}
    need(d=={'activation_sha':HEAD,'authority':'NONE','backend_artifact':REC_ART,'classification':'PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED','deployable':False,'production_admission':False,'upload_artifact':UPLOAD_ID,'verified_workers':expected})
    need(owner_merged(read('pulls/39'),39,PR_HEAD,MERGE,'review/revenue-permanent-remaining-two-20261208') and ancestor(MERGE,HEAD) and ancestor(HEAD,'HEAD') and git('diff','--name-status',HEAD+'^',HEAD)=='A\t'+ACT)
    verify_recovery(read)
    print('ALL_THREE_DEPLOYED_RECEIPT_AUTHENTICATED',flush=True)
    return d
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'rollback-baseline'
def guard():
    head=os.environ['GITHUB_SHA'];need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and git('rev-parse','HEAD')==head)
    read=reader();p=[x for x in read('commits/'+head+'/pulls') if x.get('head',{}).get('ref')==REVIEW_BRANCH and x.get('base',{}).get('ref')==BRANCH];need(len(p)==1)
    pr=read('pulls/'+str(p[0]['number']));need(owner_merged(pr,pr['number'],pr['head']['sha'],head,REVIEW_BRANCH))
    verify_deployment(read);_,manifest,forms=inputs(read,datetime.datetime.now(datetime.timezone.utc))
    d=root();d.mkdir(mode=0o700);raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'deployment_artifact':ART,'manifest_sha256':MANIFEST_SHA})
    print('OWNER_ROLLBACK_BASELINE_SCOPE_VERIFIED',flush=True)
def capture(api,forms):
    rows=api._request(None,'inventory')
    need(len(rows)==7 and len({r['id'] for r in rows})==7)
    result={}
    for role in NAMES:
        own=[x for x in rows if x['id']==NAMES[role]];need(len(own)==1);tag=own[0]['etag'];need(isinstance(tag,str) and re.fullmatch('[A-Za-z0-9_-]{16,256}',tag))
        before=api.pointer(role)
        receipt=api.verify(role,{'name':NAMES[role],'etag':tag},*forms[role])
        need(receipt['verified'] is True and receipt['ingress_closed'] is True and receipt['payload_sha256']==sha(forms[role][0]))
        need(api.pointer(role)==before)
        result[role]={**before,'etag_sha256':sha(tag.encode()),'payload_sha256':receipt['payload_sha256'],'module_count':receipt['module_count'],'ingress_closed':True}
        print('EXACT_DISABLED_ROLLBACK_POINTER='+role,flush=True)
    for role,row in result.items():need(api.pointer(role)=={k:row[k] for k in ('deployment_id','version_id')})
    return result
def live():
    d=root();head=os.environ['GITHUB_SHA'];need(json.loads((d/'guard.json').read_text())=={'head':head,'deployment_artifact':ART,'manifest_sha256':MANIFEST_SHA})
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw,object_pairs_hook=unique);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    result=capture(Baseline(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms),forms)
    write_receipt(pathlib.Path(os.environ['RUNNER_TEMP'])/'rollback-baseline-result.json',{'classification':'EXACT_DISABLED_ROLLBACK_POINTERS_VERIFIED','head':head,'deployment_artifact':ART,'authority':'NONE','provider_mutations':False,'production_admission':False,'rollback_executed':False,'roles':result})
    print('THREE_ACTUAL_DISABLED_ROLLBACK_POINTERS_VERIFIED_NO_WRITES',flush=True)
if __name__=='__main__':
    import traceback
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:verify_deployment(reader()),'guard':guard,'live':live}[sys.argv[1]]()
    except BaseException as e:
        print('ROLLBACK_BASELINE_STOP='+type(e).__name__,flush=True)
        print('ROLLBACK_BASELINE_FRAME='+','.join(x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).name=='rollback_baseline.py'),flush=True)
        raise SystemExit(1)
