"""Fresh owner staging activation, no preview opening or admission."""
import json,os,pathlib,re,sys,time,io,zipfile
from prepare import PINS,NAMES,sha,archive,parse_form
from probe_receipt import unique
from bridge_origin_activation import event,approved_merge,REPO,OWNER,BRANCH,git,ancestor
from bridge_origin_stage import qualification_plan,plan_digest,stage_closed,StageProvider
from bridge_origin_preflight import POINTERS,inspect
from bridge_preview_inventory import evidence,OriginReadOnly,verify_inventory
from live_inputs import reader,FORMS,MANIFEST_SHA
from live_activation import write_receipt

ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-STAGE-ACTIVATE-ONCE.json'
REVIEW='review/revenue-origin-stage-activation-20261210'
INVENTORY=16332478872
INVENTORY_RUN=48401908168
INVENTORY_JOB=148653832605
INVENTORY_HEAD='a6f67fb558fbebfada39b9e364c3419bacd256a2'
INVENTORY_SHA='41456c941277c0998fd08df48d8d136617f906d532ad46af3818bf64b447e6c3'
INVENTORY_DOC='157cd9d794ba85aac893282a60a85e9428fbecd64c634d53b845ffd3cd130ca1'

def need(ok):
    if not ok:raise ValueError('ORIGIN_STAGE_ACTIVATION_UNVERIFIED')

def pin(v,n):
    return isinstance(v,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',v) is not None

def validate_record(r,now):
    need(isinstance(r,dict) and set(r)=={'action','pr','head','merge','role','scope','plan_sha256','expires_at','inventory_artifact'})
    need(r['action']=='STAGE_ONE_CLOSED_ORIGIN_VERSION' and type(r['pr']) is int and r['pr']>=57 and pin(r['head'],40) and pin(r['merge'],40) and pin(r['plan_sha256'],64) and r['inventory_artifact']==INVENTORY)
    role,s=r['role'],r['scope']
    need(role in ('issuer','resource') and isinstance(s,dict) and set(s)=={'role','public_pin','challenge_sha256','not_before','expires'})
    need(s['role']==role and s['public_pin']==PINS[role] and pin(s['challenge_sha256'],64))
    start,end=s['not_before'],s['expires']
    need(all(type(v) is int for v in (now,start,end,r['expires_at'])) and 1000000000<=now<start<end<=now+1800 and end-start<=300 and r['expires_at']==end)
    return r

def validate_authority(record,head,before,pr,reviews,diff,prior,ancestor,changed):
    need(pin(head,40) and pin(before,40) and head!=before and diff=='A\t'+ACT and not prior and changed==ACT)
    approved_merge(pr,reviews,record['pr'],record['head'],record['merge'],REVIEW,owner_activation=True)
    need(ancestor(record['merge'],before))
    return True

CANONICAL_HEAD='b14ce2bc82094768d00e5e95e14cd4f5d831b261'
CANONICAL_REVIEW_HEAD='c4a65e7c9392b70cb86ed75199b676449330b541'
PRIMARY_WORKFLOW='.github/workflows/revenue-v2-private-bridge-coordinator-live.yml'

def verify_primary_plan(get,record,now):
    try:return _verify_primary_plan(get,record,now)
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError,OSError,zipfile.BadZipFile):raise ValueError('ORIGIN_PRIMARY_PLAN_UNVERIFIED') from None

def _verify_primary_plan(get,record,now):
    validate_record(record,now)
    need(now<record['scope']['not_before']-420)
    h=CANONICAL_HEAD;n=319
    p=get('pulls/319')
    need(p['number']==n and p['merged'] is True and p['merge_commit_sha']==h and p['merged_by']['id']==OWNER and p['head']['sha']==CANONICAL_REVIEW_HEAD and p['head']['ref']=='review/revenue-v2-edge-stage-activation-20261210' and p['head']['repo']['id']==p['base']['repo']['id']==1356837528 and p['base']['ref']=='main')
    reviews=get('pulls/319/reviews?per_page=100');need(isinstance(reviews,list) and len(reviews)<100)
    rs=[v for v in reviews if v['user']['id']==362307020 and v['state']!='COMMENTED']
    need(rs and rs[-1]['state']=='APPROVED' and rs[-1]['commit_id']==CANONICAL_REVIEW_HEAD)
    runs=get('actions/workflows/revenue-v2-private-bridge-coordinator-live.yml/runs?event=workflow_dispatch&per_page=100')
    need(runs['total_count']==1 and len(runs['workflow_runs'])==1)
    rid=runs['workflow_runs'][0]['id'];need(type(rid) is int and rid>0)
    def active():
        r=get('actions/runs/'+str(rid))
        need(r['id']==rid and r['head_sha']==h and r['head_branch']=='main' and r['event']=='workflow_dispatch' and type(r['run_attempt']) is int and r['run_attempt']==1 and r['status']=='in_progress' and r['conclusion'] is None and r['repository']['id']==r['head_repository']['id']==1356837528 and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]==PRIMARY_WORKFLOW)
        j=get('actions/runs/'+str(rid)+'/jobs?per_page=100')
        need(j['total_count']==1 and len(j['jobs'])==1)
        v=j['jobs'][0];need(type(v['id']) is int and v['id']>0 and v['name']=='owner-coordinator' and v['run_id']==rid and v['head_sha']==h and v['status']=='in_progress' and v['conclusion'] is None)
        for name,status,outcome in (('Prepare exact public plan and private one-use challenge','completed','success'),('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','completed','success'),('Authenticate actual closed origin staging and compute edge plan','in_progress',None)):
            rows=[row for row in v['steps'] if row['name']==name]
            if name.startswith('Run actions/upload-artifact@'):
                need(all(row['status']=='completed' and row['conclusion']=='success' or row['status'] in ('queued','pending') and row['conclusion'] is None for row in rows))
                rows=[row for row in rows if row['status']=='completed']
            need(len(rows)==1 and rows[0]['status']==status and rows[0]['conclusion']==outcome)
        return v['id']
    job=active()
    rows=get('actions/runs/'+str(rid)+'/artifacts?per_page=100')
    need(rows['total_count']==1 and len(rows['artifacts'])==1)
    aid=rows['artifacts'][0]['id'];need(type(aid) is int and aid>0)
    a=get('actions/artifacts/'+str(aid));w=a['workflow_run']
    need(a['id']==aid and a['name']=='coordinator-origin-plan-'+str(rid) and a['expired'] is False and w['id']==rid and w['head_sha']==h and w['head_branch']=='main' and w['repository_id']==w['head_repository_id']==1356837528)
    raw=get('actions/artifacts/'+str(aid)+'/zip',True)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536 and len(raw)==a['size_in_bytes'] and a['digest']=='sha256:'+sha(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==['coordinator-origin-plan.json'] and 0<z.getinfo('coordinator-origin-plan.json').file_size<=8192 and not z.getinfo('coordinator-origin-plan.json').flag_bits&1 and z.testzip() is None)
        d=json.loads(z.read('coordinator-origin-plan.json'),object_pairs_hook=unique)
    need(d=={'classification':'PRIVATE_COORDINATOR_SCOPE_PUBLISHED_NO_ADMISSION','authority':'NONE','production_admission':False,'head':h,'primary_run_id':rid,'executor_pr':n,'scope':record['scope'],'origin_plan_sha256':record['plan_sha256']} and d['production_admission'] is False)
    need(active()==job)
    return {'primary_run_id':rid,'plan_artifact_id':aid,'canonical_head':h,'authority':'NONE'}

def canonical_reader():
    import subprocess
    root=pathlib.Path.cwd()/'reviewed-canonical'
    need(subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD']).decode().strip()==CANONICAL_HEAD)
    sys.path.append(str(root/'qualification'))
    from revenue_v2_edge_readiness import reader as canonical_get
    return canonical_get()

def verify_required_merges(read,merge):
    for n,h,b in ((61,'99810bb0e698af5cdc0eb427c30518eb41c59824','review/revenue-watchdog-armed-resumption-20261210'),(63,'2c086610c7a72fb9b652ec930242530cb0eb9824','review/revenue-live-watchdog-integration-20261210'),(64,'5e857a254775f0967ccd13a9e93b5f2ef6a8188d','review/revenue-post-interruption-evidence-20261210'),(65,'4a29b3e17147a6d2edc5af45f973dc878424b96a','review/revenue-post-expiry-readback-20261210')):
        p=read('pulls/'+str(n));m=p['merge_commit_sha']
        approved_merge(p,read('pulls/'+str(n)+'/reviews?per_page=100'),n,h,m,b,owner_activation=True)
        need(ancestor(m,merge))


def historical(read):
    baseline,manifest,forms=evidence(read)
    r=read('actions/runs/'+str(INVENTORY_RUN))
    need(r['id']==INVENTORY_RUN and r['head_sha']==INVENTORY_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-bridge-preview-inventory.yml')
    j=read('actions/runs/'+str(INVENTORY_RUN)+'/jobs?per_page=100')
    need(j['total_count']==2 and len(j['jobs'])==2)
    jobs={x['name']:x for x in j['jobs']};need(set(jobs)=={'contract','live-read-only'})
    need(all(x['run_id']==INVENTORY_RUN and x['head_sha']==INVENTORY_HEAD and x['status']=='completed' and x['conclusion']=='success' for x in jobs.values()) and jobs['live-read-only']['id']==INVENTORY_JOB)
    a=read('actions/artifacts/'+str(INVENTORY));w=a['workflow_run']
    need(a['id']==INVENTORY and a['name']=='bridge-preview-inventory-'+INVENTORY_HEAD and a['expired'] is False and a['size_in_bytes']==1066 and a['digest']=='sha256:'+INVENTORY_SHA and w['id']==INVENTORY_RUN and w['repository_id']==w['head_repository_id']==REPO and w['head_sha']==INVENTORY_HEAD and w['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(INVENTORY)+'/zip',True);need(len(raw)==1066 and sha(raw)==INVENTORY_SHA)
    z=archive(raw);need(set(z)=={'bridge-preview-inventory-result.json'} and sha(z['bridge-preview-inventory-result.json'])==INVENTORY_DOC)
    d=json.loads(z['bridge-preview-inventory-result.json'],object_pairs_hook=unique)
    need(d['classification']=='THREE_ORIGIN_AND_BACKEND_EXACT_SINGLE_VERSION_HISTORIES_VERIFIED' and d['authority']=='NONE' and d['production_admission'] is False and d['provider_mutations'] is False and d['head']==INVENTORY_HEAD and set(d['roles'])==set(NAMES))
    for role,row in d['roles'].items():
        need(row['baseline']==baseline[role] and row['history']['exact'] is True and row['history_final']['exact'] is True)
        for kind in ('history','history_final'):
            need([v for page in row[kind]['pages'] for v in page['ids']]==[baseline[role]['version_id']])
    print('RETAINED_THREE_WORKER_EXACT_INVENTORY_AUTHENTICATED',flush=True)
    return baseline,manifest,forms

def record():
    head,before=event()
    r=validate_record(json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique),int(time.time()))
    need(git('diff','--name-status',before,head)=='A\t'+ACT and not git('log','--format=%H',before,'--',ACT))
    return head,before,r

def sources():
    root=pathlib.Path(__file__).resolve().parent.parent/'cross_account'
    return {n:(root/n).read_bytes() for n in ('bridge.mjs','entrypoints.mjs','scoped_preview_probe.mjs')}

def root():
    return pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-bridge-stage'

def guard():
    head,before,r=record();read=reader();m=r['merge'];n=r['pr']
    need(validate_authority(r,head,before,read('pulls/'+str(n)),read('pulls/'+str(n)+'/reviews?per_page=100'),git('diff','--name-status',before,head),git('log','--format=%H',before,'--',ACT),ancestor,git('diff','--name-only',m,head)))
    need(ancestor('191551252ea36480007c2b1f2e1cf48c81187b15',m) and ancestor('2a51465ecd3c232a66b584b9b9d655a79179f317',m))
    need(before==m)
    verify_required_merges(read,m)
    primary=verify_primary_plan(canonical_reader(),r,int(time.time()))
    baseline,manifest,forms=historical(read)
    need(plan_digest(qualification_plan(r['role'],forms,r['scope'],sources()))==r['plan_sha256'])
    d=root();d.mkdir(mode=0o700)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA);(d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'record_sha256':sha(pathlib.Path(ACT).read_bytes()),'baseline':baseline,'primary':primary,'authority':'NONE'})
    print('EXACT_FRESH_OWNER_STAGE_ACTIVATION_VERIFIED',flush=True)

def execute():
    head,_,r=record();d=root();g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g['head']==head and g['record_sha256']==sha(pathlib.Path(ACT).read_bytes()) and g['authority']=='NONE')
    baseline=g['baseline'];need(set(baseline)==set(NAMES) and all({k:baseline[role][k] for k in POINTERS[role]}==POINTERS[role] for role in NAMES))
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);manifest=json.loads(raw,object_pairs_hook=unique)
    forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=manifest['workers'][role]['content_type']
        need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    role=r['role'];run=int(os.environ['GITHUB_RUN_ID'])
    target=pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-stage-result.json'
    state={'classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','head':head,'run_id':run,'role':role,'authority':'NONE','production_admission':False,'observations':[]}
    def save():write_receipt(target,state)
    def note(row):state['observations'].append(row);save()
    save()
    account,token=os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN']
    baseline_api=OriginReadOnly(account,token,forms)
    need(inspect(baseline_api,forms,baseline)==baseline)
    for rr in NAMES:verify_inventory(baseline_api,rr,{baseline[rr]['version_id']},lambda _:None)
    # Never create after the qualification window starts. No retries or preview enabling.
    need(verify_primary_plan(canonical_reader(),r,int(time.time()))==g['primary'])
    api=StageProvider(account,token,role,r['plan_sha256'])
    result=stage_closed(api,role,forms,r['scope'],sources(),r['plan_sha256'],lambda:int(time.time()),note)
    # Preserve all three original active deployments. An ambiguous script view
    # after staging fails closed and leaves a partial receipt for reconciliation.
    need(inspect(baseline_api,forms,baseline)==baseline)
    for rr in NAMES:
        if rr!=role:verify_inventory(baseline_api,rr,{baseline[rr]['version_id']},lambda _:None)
    need(int(time.time())<r['scope']['expires'])
    write_receipt(target,{**result,'head':head,'run_id':run})
    print('ORIGIN_CANDIDATE_STAGED_CLOSED',flush=True)

if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','execute'))
        {'receipt':lambda:historical(reader()),'guard':guard,'execute':execute}[sys.argv[1]]()
    except BaseException as e:
        print('ORIGIN_STAGE_ACTIVATION_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
