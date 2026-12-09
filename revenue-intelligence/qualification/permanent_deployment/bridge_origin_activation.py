"""Independent approval and owner authorization are distinct; GET-only preflight."""
import re
from backend_recovery import OWNER,REPO,BRANCH
from rollback_baseline import need
REVIEWER=362307020
def approved_merge(pr,reviews,n,head,merge,branch,owner_activation=False):
    need(type(n) is int and n>=45 and all(isinstance(v,str) and re.fullmatch('[a-f0-9]{40}',v) for v in (head,merge)))
    need(pr['number']==n and pr['merged'] is True and pr['merge_commit_sha']==merge and pr['head']['sha']==head and pr['head']['ref']==branch and pr['head']['repo']['id']==REPO and pr['base']['ref']==BRANCH and pr['base']['repo']['id']==REPO)
    need(pr['merged_by']['id']==OWNER or (owner_activation is True and pr['merged_by']['id']==REVIEWER))
    need(isinstance(reviews,list) and len(reviews)<100)
    relevant=[r for r in reviews if r['user']['id']==REVIEWER and r['state']!='COMMENTED']
    need(relevant and relevant[-1]['state']=='APPROVED' and relevant[-1]['commit_id']==head)

import datetime,json,os,pathlib,sys
import bridge_origin_preflight as origin
from backend_recovery import git,ancestor
from live_inputs import reader,MANIFEST_SHA,UPLOAD_ID
from rollback_drill import BASE_ART
from probe_receipt import unique
from live_activation import write_receipt
from prepare import sha
OLD_HEAD='3fab1452a7558f4547d73f20a7649677c6d515bf'
OLD_MERGE='08f42cfb28c4a1db6b7b0591c325e10d1a6a54c3'
OLD_RUN=48361127282
OLD_WORKFLOW='.github/workflows/revenue-bridge-origin-preflight.yml'
WORKFLOW='.github/workflows/revenue-bridge-origin-owner-activation.yml'
REVIEW_BRANCH='review/revenue-origin-preflight-owner-activation-20261209'
ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-PREFLIGHT-ACTIVATE-ONCE.json'
def verify_skip(read,run_id,merge,workflow,contract_id=None,live_id=None):
    r=read('actions/runs/'+str(run_id))
    need(r['id']==run_id and r['head_sha']==merge and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==REPO and r['head_repository']['id']==REPO and r['actor']['id']==REVIEWER and r['triggering_actor']['id']==REVIEWER and r['path'].split('@',1)[0]==workflow)
    j=read('actions/runs/'+str(run_id)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    rows={x['name']:x for x in j['jobs']};need(set(rows)=={'contract','live-read-only'})
    for row in rows.values():need(row['run_id']==run_id and row['head_sha']==merge and row['status']=='completed')
    need(rows['contract']['conclusion']=='success' and rows['live-read-only']['conclusion']=='skipped')
    if contract_id is not None:need(rows['contract']['id']==contract_id and rows['live-read-only']['id']==live_id)
    a=read('actions/runs/'+str(run_id)+'/artifacts?per_page=100');need(a['total_count']==0 and a['artifacts']==[])
def original_skip(read):
    p=read('pulls/45');reviews=read('pulls/45/reviews?per_page=100')
    approved_merge(p,reviews,45,OLD_HEAD,OLD_MERGE,origin.REVIEW_BRANCH,owner_activation=True)
    need(p['merged_by']['id']==REVIEWER and ancestor(OLD_MERGE,'HEAD'))
    verify_skip(read,OLD_RUN,OLD_MERGE,OLD_WORKFLOW,148507645289,148507887385)
    print('ORIGINAL_REVIEWER_MERGE_LIVE_JOB_SKIPPED_NO_ARTIFACT',flush=True)
def executor(read,n,h,m,allow_reviewer=False):
    need(type(n) is int and n>=46)
    p=read('pulls/'+str(n));reviews=read('pulls/'+str(n)+'/reviews?per_page=100')
    approved_merge(p,reviews,n,h,m,REVIEW_BRANCH,owner_activation=allow_reviewer)
    need(ancestor(OLD_MERGE,m) and ancestor(m,'HEAD'))
    return p
def event():
    head=os.environ['GITHUB_SHA']
    e=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text(),object_pairs_hook=unique)
    valid=lambda x:isinstance(x,str) and re.fullmatch('[a-f0-9]{40}',x)
    need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and valid(head))
    need(e['repository']['id']==REPO and e['sender']['id']==OWNER and e['ref']=='refs/heads/'+BRANCH and e['after']==head and valid(e['before']) and e['forced'] is False and e['deleted'] is False)
    need(git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==e['before'])
    return head,e['before']
def authorize(read,head,before):
    diff=git('diff','--name-status',before,head)
    if diff=='A\t'+ACT:
        need(not git('log','--format=%H',before,'--',ACT))
        r=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
        need(set(r)=={'action','executor_pr','executor_head','executor_merge','original_skipped_run','expires_at'} and r['action']=='VERIFY_EXISTING_ORIGINS_GET_ONLY' and r['original_skipped_run']==OLD_RUN)
        v=r['expires_at'];need(isinstance(v,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',v))
        expiry=datetime.datetime.fromisoformat(v.replace('Z','+00:00'));now=datetime.datetime.now(datetime.timezone.utc);need(now<expiry<=now+datetime.timedelta(minutes=30))
        p=executor(read,r['executor_pr'],r['executor_head'],r['executor_merge'],True);need(p['merged_by']['id']==REVIEWER)
        m=r['executor_merge'];need(ancestor(m,before) and git('diff','--name-only',m,head,'--','revenue-intelligence/qualification','.github/workflows')==ACT)
        runs=read('actions/workflows/revenue-bridge-origin-owner-activation.yml/runs?event=push&head_sha='+m+'&per_page=100')
        need(runs['total_count']==1 and len(runs['workflow_runs'])==1)
        verify_skip(read,runs['workflow_runs'][0]['id'],m,WORKFLOW)
    else:
        rows=[x for x in read('commits/'+head+'/pulls') if x.get('head',{}).get('ref')==REVIEW_BRANCH and x.get('base',{}).get('ref')==BRANCH];need(len(rows)==1)
        p=read('pulls/'+str(rows[0]['number']));executor(read,p['number'],p['head']['sha'],head)
        need(not pathlib.Path(ACT).exists())
        need(set(diff.splitlines())=={'A\trevenue-intelligence/qualification/permanent_deployment/bridge_origin_activation.py','A\trevenue-intelligence/qualification/permanent_deployment/test_bridge_origin_activation.py','A\t.github/workflows/revenue-bridge-origin-owner-activation.yml'})
    print('EXACT_OWNER_GET_ONLY_ACTIVATION_VERIFIED',flush=True)
def guard():
    head,before=event();read=reader();original_skip(read);authorize(read,head,before)
    baseline,manifest,forms=origin.evidence(read);d=origin.root();d.mkdir(mode=0o700)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'baseline_artifact':BASE_ART,'upload_artifact':UPLOAD_ID,'baseline':baseline})
if __name__=='__main__':
    import traceback
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:(original_skip(reader()),origin.evidence(reader())),'guard':guard,'live':origin.live}[sys.argv[1]]()
    except Exception as e:
        print('ORIGIN_ACTIVATION_STOP='+type(e).__name__,flush=True)
        print('ORIGIN_ACTIVATION_FRAME='+','.join(pathlib.Path(x.filename).stem+':'+x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).stem.startswith('bridge_origin')),flush=True)
        raise SystemExit(1)
