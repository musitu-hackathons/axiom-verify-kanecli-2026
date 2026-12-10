"""Credential-free recovery evidence, fresh scope and retained history binding.

This module does not construct a provider, upload a version or authorize routing.
The next reviewed recovery executor must authenticate the actual receipt and
re-read all expected history/pointers before any separate owner action.
"""
import json,re,sys
from bridge_partial_origin_reconcile import C,PLAN,SOURCE_HEAD
from bridge_url_shape_reconcile import evidence,PREVIOUS_ART,REC,REVIEW
from bridge_origin_activation import approved_merge,git,ancestor,REPO,OWNER,BRANCH
from bridge_origin_stage_activation import ACT,sources
from bridge_origin_stage import qualification_plan,plan_digest
from bridge_origin_preflight import POINTERS
from live_inputs import reader
from probe_receipt import unique
from prepare import PINS,NAMES,archive,sha

HEAD='3874f1cf1d72be853e996c4df8d9df445a86c8a2'
MERGE='2b180afad8da5d317ac83502dcc97f6899115071'
REVIEW_HEAD='d01735f1f5cd43679b7a62aedfff03db80dbe899'
RUN=48553151383
JOB=149175213334
ART=16409820722
DIGEST='5763d737aec855665c3c838fca9b7c102d60d7bed1d0b8edfa6a6c5439d2a2c2'
OLD={'role':'issuer','challenge_sha256':'9b8a417c5c7edac8cabedcd531e9198a1a94b4b13a144947f6e4ef402931015f','public_pin':PINS['issuer'],'not_before':1796906921,'expires':1796907161}

def need(ok):
    if not ok:raise ValueError('RECOVERY_EVIDENCE_UNVERIFIED')

def recovery_contract(old,scope,now):
    need(isinstance(old,dict) and old==OLD and type(old['expires']) is int and type(old['not_before']) is int)
    need(type(now) is int and now>=old['expires'])
    need(isinstance(scope,dict) and set(scope)==set(OLD) and scope['role']=='issuer' and scope['public_pin']==PINS['issuer'])
    v=scope['challenge_sha256'];need(isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) and v!=OLD['challenge_sha256'])
    start,end=scope['not_before'],scope['expires']
    need(type(start) is int and type(end) is int and now<start<end<=now+1800 and end-start<=300)
    return {'classification':'RECOVERY_SCOPE_AND_RETAINED_HISTORY_BOUND','authority':'NONE','production_admission':False,'provider_mutations':False,'route_open_authorized':False,'gate2':'HOLD','retained_candidate':C,'scope':dict(scope),'origin_history':{role:sorted({row['version_id']}|({C} if role=='issuer' else set())) for role,row in POINTERS.items()}}

def authenticate(read):
    r=read('actions/runs/'+str(RUN))
    need(r['id']==RUN and r['head_sha']==HEAD and r['head_branch']==BRANCH and r['event']=='push' and type(r['run_attempt']) is int and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-url-shape-live.yml')
    j=read('actions/runs/'+str(RUN)+'/jobs?per_page=100');need(j['total_count']==1 and len(j['jobs'])==1)
    v=j['jobs'][0];need(v['id']==JOB and v['name']=='owner-read-only' and v['head_sha']==HEAD and v['run_id']==RUN and v['status']=='completed' and v['conclusion']=='success')
    for name in ('Authenticate exact independent review and retained receipts','Classify retained provider URL metadata GET only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        rows=[s for s in v['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['status']=='completed' and rows[0]['conclusion']=='success')
    a=read('actions/artifacts/'+str(ART));w=a['workflow_run']
    need(a['id']==ART and a['name']=='url-shape-reconcile-'+str(RUN) and a['expired'] is False and a['size_in_bytes']==578 and a['digest']=='sha256:'+DIGEST and w['id']==RUN and w['head_sha']==HEAD and w['head_branch']==BRANCH and w['repository_id']==w['head_repository_id']==REPO)
    raw=read('actions/artifacts/'+str(ART)+'/zip',True);need(isinstance(raw,bytes) and len(raw)==578 and sha(raw)==DIGEST)
    z=archive(raw);need(set(z)=={'url-shape-result.json'})
    d=json.loads(z['url-shape-result.json'],object_pairs_hook=unique)
    roles={role:{k:'PASS' for k in ('history','pointer','ingress','pointer_final','ingress_final')} for role in NAMES}
    need(d=={'classification':'URL_SHAPE_OBSERVED_EXACT_CLOSED','authority':'NONE','gate2':'HOLD','production_admission':False,'provider_mutations':False,'candidate_version':C,'url_shape':'EMPTY_LIST','readback_complete':True,'closed_locator_compatible':True,'route_open_verified':False,'roles':roles,'candidate':{'detail':'PASS','version_matches':'PASS','preview_url':'UNVERIFIED'},'head':HEAD,'previous_artifact':PREVIOUS_ART})
    for k in ('production_admission','provider_mutations','route_open_verified'):need(d[k] is False)
    for k in ('readback_complete','closed_locator_compatible'):need(d[k] is True)
    approved_merge(read('pulls/70'),read('pulls/70/reviews?per_page=100'),70,REVIEW_HEAD,MERGE,REVIEW,owner_activation=True)
    need(ancestor(HEAD,'HEAD') and git('rev-parse',HEAD+'^')==MERGE and git('diff','--name-status',MERGE,HEAD)=='A\t'+REC)
    original=json.loads(git('show',SOURCE_HEAD+':'+ACT),object_pairs_hook=unique)
    need(original['scope']==OLD and original['plan_sha256']==PLAN)
    forms,old_plan=evidence(read)
    need(plan_digest(old_plan)==PLAN and old_plan==qualification_plan('issuer',forms,OLD,sources()))
    print('EXACT_SUCCESSFUL_URL_SHAPE_AND_RETAINED_PLAN_AUTHENTICATED',flush=True)
    return forms

def prepare(read,scope,now):
    d=recovery_contract(OLD,scope,now)
    forms=authenticate(read)
    digest=plan_digest(qualification_plan('issuer',forms,scope,sources()))
    need(digest!=PLAN)
    return {**d,'source_artifact':ART,'origin_plan_sha256':digest}

if __name__=='__main__':
    try:
        need(sys.argv[1:]==['receipt'])
        authenticate(reader())
    except BaseException as e:
        print('RECOVERY_EVIDENCE_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
