"""Fresh owner staging activation, no preview opening or admission."""
import json,os,pathlib,re,sys,time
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

def verify_primary_plan(get,record,now):
    return None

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
    baseline,manifest,forms=historical(read)
    need(plan_digest(qualification_plan(r['role'],forms,r['scope'],sources()))==r['plan_sha256'])
    d=root();d.mkdir(mode=0o700)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA);(d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'record_sha256':sha(pathlib.Path(ACT).read_bytes()),'baseline':baseline,'authority':'NONE'})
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
    validate_record(r,int(time.time()))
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
