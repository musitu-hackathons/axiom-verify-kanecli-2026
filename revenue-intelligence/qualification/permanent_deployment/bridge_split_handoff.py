"""Authenticate a staged origin receipt from the separate engineering repo.
Inputs expected and run/artifact metadata must come from the trusted owner plan
and authenticated GitHub API respectively. No provider access, open, or admission.
"""
import hashlib,io,json,re,zipfile
from prepare import PINS
from rollback_baseline import uuid
from probe_receipt import unique

REPO=1464287806
OWNER=285482095
BRANCH='engineering/revenue-intelligence-v2'
WORKFLOW='.github/workflows/revenue-origin-bridge-stage.yml'
MEMBER='origin-stage-result.json'

def need(ok):
    if not ok:raise ValueError('SPLIT_HANDOFF_UNVERIFIED')

def hex_value(v,n):
    return isinstance(v,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',v) is not None

def verify(raw,artifact,run,expected,now):
    try:
        return _verify(raw,artifact,run,expected,now)
    except (KeyError,TypeError,AttributeError,OverflowError,OSError,RuntimeError,zipfile.BadZipFile):
        raise ValueError('SPLIT_HANDOFF_UNVERIFIED') from None

def _verify(raw,artifact,run,e,now):
    need(isinstance(e,dict) and set(e)=={'head','run_id','artifact_id','role','scope','active_version','plan_sha256'})
    role,scope=e['role'],e['scope']
    need(role in ('issuer','resource') and hex_value(e['head'],40) and hex_value(e['plan_sha256'],64) and uuid(e['active_version']))
    need(all(type(e[k]) is int and e[k]>0 for k in ('run_id','artifact_id')))
    need(isinstance(scope,dict) and set(scope)=={'role','public_pin','challenge_sha256','not_before','expires'})
    need(scope['role']==role and scope['public_pin']==PINS[role] and hex_value(scope['challenge_sha256'],64))
    start,end=scope['not_before'],scope['expires']
    need(all(type(x) is int for x in (start,end,now)) and 1000000000<=start<end<10000000000 and end-start<=300 and now<end and start<=now+1800)
    need(run['id']==e['run_id'] and run['head_sha']==e['head'] and run['head_branch']==BRANCH and run['event']=='push' and type(run['run_attempt']) is int and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='success')
    need(run['repository']['id']==REPO and run['head_repository']['id']==REPO and run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER and run['path'].split('@',1)[0]==WORKFLOW)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536)
    need(artifact['id']==e['artifact_id'] and artifact['name']=='revenue-origin-stage-'+str(e['run_id'])+'-'+role and artifact['expired'] is False and artifact['size_in_bytes']==len(raw) and artifact['digest']=='sha256:'+hashlib.sha256(raw).hexdigest())
    w=artifact['workflow_run']
    need(w['id']==e['run_id'] and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==e['head'] and w['head_branch']==BRANCH)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==[MEMBER])
        info=z.getinfo(MEMBER)
        need(0<info.file_size<=16384 and not info.flag_bits&1)
        need(z.testzip() is None)
        d=json.loads(z.read(MEMBER).decode('utf-8'),object_pairs_hook=unique)
    need(isinstance(d,dict) and set(d)=={'classification','authority','production_admission','head','run_id','role','scope','active_version','candidate_version','plan_sha256','preview_url','ingress_closed'})
    need(d['classification']=='ORIGIN_CANDIDATE_STAGED_CLOSED' and d['authority']=='NONE' and d['production_admission'] is False and d['ingress_closed'] is True)
    for k in ('head','run_id','role','scope','active_version','plan_sha256'):need(d[k]==e[k])
    v=d['candidate_version']
    need(uuid(v) and v!=e['active_version'])
    url='https://'+v[:8]+'-musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev'
    need(d['preview_url']==url)
    return {'role':role,'candidate_version':v,'preview_url':url,'scope':dict(scope),'authority':'NONE'}
