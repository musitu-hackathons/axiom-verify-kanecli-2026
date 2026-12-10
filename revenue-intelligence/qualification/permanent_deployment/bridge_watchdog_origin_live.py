"""Origin-account closure-only execution, separately owned and one-shot.

No activation record exists in source. No credentials are read by guard.
The matching primary and both staging runs must be genuine before arming.
"""
import hashlib,json,os,pathlib,sys,time
from bridge_live_watchdog import stage_pair,lease_for,arm_local,resume_local,write_new,need,pin
from bridge_origin_activation import event,approved_merge,git,ancestor
from bridge_origin_stage_activation import ACT as STAGE_ACT
from bridge_version_plan import edge_plan,BASE,canonical
from bridge_origin_stage import plan_digest
from bridge_preview_watchdog import CloseOnly
from live_inputs import reader
from probe_receipt import unique

ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-WATCHDOG-ACTIVATE-ONCE.json'
RECOVERY='revenue-intelligence/RECOVERY.md'
CANON='6b03a489042f8f27795b2a1e3454404f407e1f3c'
RESUMPTION='99810bb0e698af5cdc0eb427c30518eb41c59824'
PRIMARY='.github/workflows/revenue-v2-private-bridge-coordinator-live.yml'
REVIEW='review/revenue-live-watchdog-integration-20261210'
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-watchdog-private'
def read_record():
    head,before=event()
    need(git('diff','--name-status',before,head)=='A\t'+ACT and not git('log','--format=%H',before,'--',ACT))
    raw=pathlib.Path(ACT).read_bytes();need(len(raw)<=8192)
    r=json.loads(raw,object_pairs_hook=unique)
    need(set(r)=={'action','executor_pr','executor_head','executor_merge','primary_run_id','refs'} and r['action']=='ARM_ORIGIN_CLOSURE_ONLY' and type(r['executor_pr']) is int and r['executor_pr']>=63 and pin(r['executor_head'],40) and pin(r['executor_merge'],40) and type(r['primary_run_id']) is int and r['primary_run_id']>0)
    return head,before,r,hashlib.sha256(raw).hexdigest()
def load_canonical():
    base=pathlib.Path.cwd()/'reviewed-canonical'
    import subprocess
    need(subprocess.check_output(['git','-C',str(base),'rev-parse','HEAD']).decode().strip()==CANON)
    sys.path.append(str(base/'qualification'))
    import revenue_v2_edge_readiness as readiness
    import revenue_v2_fifth_key_proof as fifth
    import revenue_v2_bridge_edge_preflight as preflight
    from revenue_v2_origin_activation_provenance import authenticate
    from revenue_v2_edge_stage_activation import reviewed_executor,BRANCH
    read=readiness.reader()
    sources={n:(pathlib.Path(__file__).resolve().parent.parent/'cross_account'/n).read_bytes() for n in ('bridge.mjs','entrypoints.mjs','scoped_preview_probe.mjs')}
    def reviewed(n,h):
        p=read('pulls/'+str(n))
        return reviewed_executor(p,read('pulls/'+str(n)+'/reviews?per_page=100'),n,h,BRANCH)
    def baseline(role):
        return {**fifth.ACTIVE[role],'history':sorted(fifth.expected_history(role)|{preflight.NEW[role]})}
    return read,authenticate,lambda o:plan_digest(edge_plan(o['role'],BASE[o['role']],o['scope'],o['preview_url'],sources)),reviewed,baseline
def guard():
    head,before,r,rawhash=read_record();read=reader()
    m=r['executor_merge'];n=r['executor_pr']
    p=read('pulls/'+str(n));branch=p['head']['ref']
    need(branch in (REVIEW,'review/revenue-origin-stage-activation-20261210'))
    approved_merge(p,read('pulls/'+str(n)+'/reviews?per_page=100'),n,r['executor_head'],m,branch,owner_activation=True)
    need(ancestor(m,before))
    # After final reviewed integration only the two activation records and
    # recovery prose may change, never executable source or workflows.
    diff=set(git('diff','--name-status',m,head).splitlines())
    need(diff in ({'A\t'+STAGE_ACT,'A\t'+ACT},{'A\t'+STAGE_ACT,'A\t'+ACT,'M\t'+RECOVERY}))
    q=read('pulls/61');qm=q['merge_commit_sha']
    approved_merge(q,read('pulls/61/reviews?per_page=100'),61,RESUMPTION,qm,'review/revenue-watchdog-armed-resumption-20261210',owner_activation=True)
    need(ancestor(qm,m))
    er,auth,digest,reviewed,baseline=load_canonical()
    pair=stage_pair(read,er,r['refs'],int(time.time()),auth,digest,reviewed,baseline)
    need(ancestor(r['refs']['origin_head'],before))
    pr=er('actions/runs/'+str(r['primary_run_id']))
    need(pr['id']==r['primary_run_id'] and pr['head_sha']==r['refs']['edge_head'] and pr['head_branch']=='main' and pr['event']=='workflow_dispatch' and pr['run_attempt']==1 and pr['status']=='in_progress' and pr['conclusion'] is None and pr['repository']['id']==pr['head_repository']['id']==1356837528 and pr['actor']['id']==pr['triggering_actor']['id']==285482095 and pr['path'].split('@',1)[0]==PRIMARY)
    rid=int(os.environ['GITHUB_RUN_ID']);lease=lease_for(pair,'origin',r['primary_run_id'],rid)
    d=root();d.mkdir(mode=0o700)
    write_new(d/'guard.json',{'head':head,'record_sha256':rawhash,'lease':lease,'authority':'NONE'})
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:out.write('role='+lease['role']+'\n')
    print('EXACT_REVIEWED_ORIGIN_CLOSURE_LEASE_AND_STAGED_PAIR_AUTHENTICATED',flush=True)
def local():
    head,_,_,rawhash=read_record()
    d=root();g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g['head']==head and g['record_sha256']==rawhash and g['authority']=='NONE' and g['lease']['watchdog_run_id']==int(os.environ['GITHUB_RUN_ID']))
    return head,g['lease'],d
def arm():
    head,l,d=local()
    api=CloseOnly(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],'origin',l['role'])
    arm_local(api,l,head,lambda:int(time.time()),d)
    print('ORIGIN_WATCHDOG_ARMED_CLOSED',flush=True)
def close():
    from bridge_preview_watchdog import watch_armed
    head,l,d=local()
    api=CloseOnly(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],'origin',l['role'])
    resume_local(api,l,head,lambda:int(time.time()),time.sleep,d,watch_armed)
    print('ORIGIN_WATCHDOG_CLOSURE_VERIFIED',flush=True)
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('guard','arm','close'))
        {'guard':guard,'arm':arm,'close':close}[sys.argv[1]]()
    except BaseException as e:
        print('ORIGIN_WATCHDOG_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
