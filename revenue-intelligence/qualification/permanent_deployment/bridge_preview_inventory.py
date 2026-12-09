"""Origin version history qualification, no mutations."""
from rollback_baseline import need,uuid
def verify_inventory(api,role,expected,record):
    need(role in ('issuer','resource','backend') and isinstance(expected,set) and len(expected)==1 and all(uuid(v) for v in expected))
    ids=[];pages=[];total=None;total_pages=None
    for page in (1,2):
        rows,info=api.history_page(role,page)
        need(isinstance(rows,list) and len(rows)<=100 and isinstance(info,dict) and all(isinstance(x,dict) and uuid(x.get('id')) for x in rows))
        values=[x['id'] for x in rows]
        meta={k:info[k] for k in ('page','per_page','count','total_count','total_pages') if k in info}
        need(all(type(v) is int and 0<=v<=1000000 for v in meta.values()))
        ids.extend(values);pages.append({'ids':values,'metadata':meta})
        record({'pages':list(pages),'exact':False})
        need(len(ids)==len(set(ids)) and set(ids)<=expected and meta.get('page',page)==page and meta.get('count',len(rows))==len(rows) and meta.get('per_page',100)==100)
        if 'total_count' in meta:
            need(total in (None,meta['total_count']));total=meta['total_count']
        if 'total_pages' in meta:
            need(total_pages in (None,meta['total_pages']));total_pages=meta['total_pages']
        need(total in (None,1) and total_pages in (None,1))
        if page==1:
            need(set(ids)==expected)
            if total==1 or total_pages==1:break
        else:
            need(not rows)
            break
    need(set(ids)==expected)
    record({'pages':pages,'exact':True})
    return set(ids)

import json,os,pathlib,re,sys,urllib.request
from prepare import NAMES,NoRedirect,archive,sha,parse_form
from live_inputs import reader,FORMS,UPLOAD_ID,MANIFEST_SHA
from probe_receipt import unique
from bridge_origin_activation import event,approved_merge,verify_skip,REPO,OWNER,BRANCH,REVIEWER,git,ancestor
import bridge_origin_preflight as origin
from rollback_baseline import Baseline
from rollback_drill import BASE_ART
from live_activation import write_receipt
HEAD='1c1d07e474f85573c65ea8d9308d9423b43a7c94'
RUN=48369379204
JOB=148537364653
ART=16317540589
ARCHIVE='2221ea3478af9d95126a0b4aa1a6dbe01c4d5b0e634256fb1918a78c3d7297e9'
DOCUMENT='10fb39957098a10418e0175aaa5ea9e386f1a79afc9054d2461bcf9a078fd386'
REVIEW_BRANCH='review/revenue-origin-preview-inventory-20261209'
WORKFLOW='.github/workflows/revenue-bridge-preview-inventory.yml'
ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-PREVIEW-INVENTORY-ACTIVATE-ONCE.json'
def evidence(read):
    baseline,manifest,forms=origin.evidence(read)
    r=read('actions/runs/'+str(RUN))
    need(r['id']==RUN and r['head_sha']==HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==OWNER and r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-bridge-origin-owner-activation.yml')
    j=read('actions/runs/'+str(RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    jobs={x['name']:x for x in j['jobs']};need(set(jobs)=={'contract','live-read-only'})
    for x in jobs.values():need(x['run_id']==RUN and x['head_sha']==HEAD and x['status']=='completed' and x['conclusion']=='success')
    x=jobs['live-read-only'];need(x['id']==JOB)
    for name in ('Authenticate exact independent review and separate owner activation','Verify three existing permanent Workers using GET only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        rows=[s for s in x['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['conclusion']=='success')
    a=read('actions/artifacts/'+str(ART));need(a['id']==ART and a['name']=='bridge-origin-owner-preflight-'+HEAD and a['expired'] is False and a['size_in_bytes']==914 and a['digest']=='sha256:'+ARCHIVE)
    w=a['workflow_run'];need(w['id']==RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(ART)+'/zip',True);need(len(raw)==914 and sha(raw)==ARCHIVE)
    z=archive(raw);need(set(z)=={'bridge-origin-preflight-result.json'} and sha(z['bridge-origin-preflight-result.json'])==DOCUMENT)
    d=json.loads(z['bridge-origin-preflight-result.json'],object_pairs_hook=unique)
    need(d=={'classification':'THREE_PERMANENT_ORIGINS_CURRENT_EXACT_DISABLED_VERIFIED','authority':'NONE','production_admission':False,'provider_mutations':False,'head':HEAD,'baseline_artifact':BASE_ART,'upload_artifact':UPLOAD_ID,'roles':baseline})
    print('ACTUAL_ORIGIN_PREFLIGHT_RECEIPT_AUTHENTICATED',flush=True)
    return baseline,manifest,forms
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'bridge-preview-inventory'
def authorize(read,head,before):
    import datetime
    diff=git('diff','--name-status',before,head)
    if diff=='A\t'+ACT:
        need(not git('log','--format=%H',before,'--',ACT))
        a=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
        need(set(a)=={'action','pr','head','merge','expires_at'} and a['action']=='VERIFY_ORIGIN_PREVIEW_INVENTORY_GET_ONLY')
        t=a['expires_at'];need(isinstance(t,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',t))
        now=datetime.datetime.now(datetime.timezone.utc);expiry=datetime.datetime.fromisoformat(t.replace('Z','+00:00'));need(now<expiry<=now+datetime.timedelta(minutes=30))
        p=read('pulls/'+str(a['pr']));approved_merge(p,read('pulls/'+str(a['pr'])+'/reviews?per_page=100'),a['pr'],a['head'],a['merge'],REVIEW_BRANCH,owner_activation=True)
        need(p['merged_by']['id']==REVIEWER and ancestor(HEAD,a['merge']) and ancestor(a['merge'],before) and git('diff','--name-only',a['merge'],head,'--','revenue-intelligence/qualification','.github/workflows')==ACT)
        rows=read('actions/workflows/revenue-bridge-preview-inventory.yml/runs?event=push&head_sha='+a['merge']+'&per_page=100');need(rows['total_count']==1 and len(rows['workflow_runs'])==1)
        verify_skip(read,rows['workflow_runs'][0]['id'],a['merge'],WORKFLOW)
    else:
        rows=[x for x in read('commits/'+head+'/pulls') if x.get('head',{}).get('ref')==REVIEW_BRANCH and x.get('base',{}).get('ref')==BRANCH];need(len(rows)==1)
        p=read('pulls/'+str(rows[0]['number']));approved_merge(p,read('pulls/'+str(p['number'])+'/reviews?per_page=100'),p['number'],p['head']['sha'],head,REVIEW_BRANCH)
        need(ancestor(HEAD,head) and not pathlib.Path(ACT).exists() and set(diff.splitlines())=={'A\trevenue-intelligence/qualification/permanent_deployment/bridge_preview_inventory.py','A\trevenue-intelligence/qualification/permanent_deployment/test_bridge_preview_inventory.py','A\t.github/workflows/revenue-bridge-preview-inventory.yml'})
def guard():
    head,before=event();read=reader();authorize(read,head,before)
    baseline,manifest,forms=evidence(read);d=root();d.mkdir(mode=0o700)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'source_artifact':ART,'baseline':baseline})
class OriginReadOnly(Baseline):
    def history_page(self,role,page):
        need(role in NAMES and type(page) is int and page in (1,2))
        # Separate fixed GET-only endpoint, no create, preview or deploy capability.
        path='/workers/'+NAMES[role]+'/versions?page='+str(page)+'&per_page=100'
        req=urllib.request.Request(self._base+path,method='GET',headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'})
        op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with op.open(req,timeout=20) as res:need(res.status==200);raw=res.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique);need(d['success'] is True and d.get('errors') in ([],None))
        return d['result'],d.get('result_info') or {}
def live():
    head=os.environ['GITHUB_SHA'];d=root();g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g['head']==head and g['source_artifact']==ART)
    baseline=g['baseline'];need(set(baseline)==set(NAMES) and all({k:v[k] for k in origin.POINTERS[r]}==origin.POINTERS[r] for r,v in baseline.items()))
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw,object_pairs_hook=unique)
    forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    state={'classification':'PARTIAL_READ_ONLY_UNVERIFIED','authority':'NONE','production_admission':False,'provider_mutations':False,'head':head,'source_artifact':ART,'roles':{}}
    target=pathlib.Path(os.environ['RUNNER_TEMP'])/'bridge-preview-inventory-result.json'
    def save():write_receipt(target,state)
    save();api=OriginReadOnly(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms)
    need(origin.inspect(api,forms,baseline)==baseline)
    for role in NAMES:
        state['roles'][role]={'baseline':baseline[role]};save()
        def record(v):state['roles'][role]['history']=v;save()
        verify_inventory(api,role,{baseline[role]['version_id']},record)
    need(origin.inspect(api,forms,baseline)==baseline)
    for role in NAMES:
        def record(v):state['roles'][role]['history_final']=v;save()
        verify_inventory(api,role,{baseline[role]['version_id']},record)
    state['classification']='THREE_ORIGIN_AND_BACKEND_EXACT_SINGLE_VERSION_HISTORIES_VERIFIED';save();print(state['classification'],flush=True)
if __name__=='__main__':
    import traceback
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:evidence(reader()),'guard':guard,'live':live}[sys.argv[1]]()
    except Exception as e:
        print('PREVIEW_INVENTORY_STOP='+type(e).__name__,flush=True)
        print('PREVIEW_INVENTORY_FRAME='+','.join(pathlib.Path(x.filename).stem+':'+x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).stem.startswith('bridge_')),flush=True)
        raise SystemExit(1)
