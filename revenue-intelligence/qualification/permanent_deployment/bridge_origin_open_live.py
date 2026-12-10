"""One-shot owner origin preview opening; independent watchdog closes it."""
import hashlib,json,os,pathlib,sys,time
from bridge_origin_activation import event,git,ancestor,approved_merge
from bridge_live_watchdog import stage_pair,lease_for,write_new,need
from bridge_preview_open import OPEN_ACT,origin_record,authenticate_arms,open_guarded,OpenOnly
from bridge_watchdog_origin_live import load_canonical,RESUMPTION,PRIMARY
from live_inputs import reader
from live_activation import write_receipt
from probe_receipt import unique

def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-open-private'
def record():
    h,b=event()
    need(git('diff','--name-status',b,h)=='A\t'+OPEN_ACT and not git('log','--format=%H',b,'--',OPEN_ACT))
    raw=pathlib.Path(OPEN_ACT).read_bytes();need(0<len(raw)<=8192)
    return h,json.loads(raw,object_pairs_hook=unique),hashlib.sha256(raw).hexdigest()
def guard():
    h,r,digest=record();read=reader();get,auth,plan,reviewed,baseline=load_canonical()
    d=origin_record(read,h,OPEN_ACT,'OPEN_ORIGIN_SCOPED_PREVIEW_ONLY',r['refs'],r['primary_run_id'],r['arm_refs'])
    need(d==r)
    q=read('pulls/61');m=q['merge_commit_sha']
    approved_merge(q,read('pulls/61/reviews?per_page=100'),61,RESUMPTION,m,'review/revenue-watchdog-armed-resumption-20261210',owner_activation=True)
    need(ancestor(m,r['executor_merge']))
    pr=get('actions/runs/'+str(r['primary_run_id']))
    need(pr['id']==r['primary_run_id'] and pr['head_sha']==r['refs']['edge_head'] and pr['head_branch']=='main' and pr['event']=='workflow_dispatch' and pr['run_attempt']==1 and pr['status']=='in_progress' and pr['conclusion'] is None and pr['repository']['id']==pr['head_repository']['id']==1356837528 and pr['actor']['id']==pr['triggering_actor']['id']==285482095 and pr['path'].split('@',1)[0]==PRIMARY)
    pair=stage_pair(read,get,r['refs'],int(time.time()),auth,plan,reviewed,baseline)
    arms=authenticate_arms(read,get,r['refs'],pair,r['primary_run_id'],r['arm_refs'],int(time.time()))
    own=next(a['watchdog_run_id'] for a in arms if a['side']=='origin')
    l=lease_for(pair,'origin',r['primary_run_id'],own)
    d=root();d.mkdir(mode=0o700)
    write_new(d/'guard.json',{'head':h,'record_sha256':digest,'pair':pair,'lease':l,'arms':arms,'authority':'NONE'})
    print('EXACT_ORIGIN_OPEN_AUTHORITY_AND_TWO_ACTIVE_WATCHDOGS_VERIFIED',flush=True)
def execute():
    h,r,digest=record();d=root();g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g['head']==h and g['record_sha256']==digest and g['authority']=='NONE')
    pair,l=g['pair'],g['lease'];read=reader();get,_,_,_,_=load_canonical()
    target=pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-open-result.json'
    state={'classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','authority':'NONE','production_admission':False,'head':h,'run_id':int(os.environ['GITHUB_RUN_ID']),'observations':[]}
    write_receipt(target,state)
    def note(row):
        state['observations'].append(row);write_receipt(target,state)
    def verify():
        arms=authenticate_arms(read,get,r['refs'],pair,r['primary_run_id'],r['arm_refs'],int(time.time()))
        need(arms==g['arms']);return arms
    wait=l['not_before']-120-int(time.time())
    if wait>0:
        need(wait<=1800);time.sleep(wait)
    api=OpenOnly(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],'origin',l['role'])
    result=open_guarded(api,l,verify,lambda:int(time.time()),note)
    write_receipt(target,{**result,'head':h,'run_id':int(os.environ['GITHUB_RUN_ID'])})
    print('EXACT_SCOPED_ORIGIN_PREVIEW_OPENED_NO_ADMISSION',flush=True)
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('guard','execute'))
        {'guard':guard,'execute':execute}[sys.argv[1]]()
    except BaseException as e:
        print('ORIGIN_OPEN_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
