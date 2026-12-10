"""Exact consumed issuer candidate reconciliation, GET only, never admission."""
import hashlib,json,os,pathlib,sys
from bridge_origin_stage import exact_history,qualification_plan,plan_digest
from bridge_origin_preflight import POINTERS
from bridge_preview_provider import version_matches,preview_url
from bridge_transport_executor import Provider
from bridge_preview_inventory import OriginReadOnly
from bridge_origin_stage_activation import historical,sources,ACT
from bridge_origin_activation import event,approved_merge,git,ancestor,REPO,OWNER,BRANCH
from prepare import NAMES,sha,archive
from live_inputs import reader
from probe_receipt import unique
from live_activation import write_receipt

C='7159dc28-4ae2-43de-832a-3d43c7828853'
SOURCE_HEAD='abd9285c6f3e28044c99798f45fd3d0e8b1566d5'
SOURCE_MERGE='05146b0a3737545f38e5257d29b2e9125121035d'
SOURCE_REVIEW='41fb487312384cd92909cd829d2836877ed924d7'
RUN=48545395189
JOB=149148247280
ART=16405158419
DIGEST='bb9d81e668474873e983613274864fe6829f19a3de80de0d8abf1f37f1ba0e57'
PLAN='bdbbe392e3edcd77287c429a31963794fb7a5a9f2b5f54a8e9b8e8ccfb8eaf61'
REC='revenue-intelligence/qualification/permanent_deployment/BRIDGE-PARTIAL-ORIGIN-RECONCILE-ONCE.json'
REVIEW='review/revenue-partial-origin-reconcile-20261210'

def need(ok):
    if not ok:raise ValueError('PARTIAL_ORIGIN_RECONCILE_UNVERIFIED')

class HistoryRead:
    def __init__(self,base,role):self.base=base;self.role=role
    def call(self,kind,*,page):
        need(kind=='history')
        return self.base.history_page(self.role,page)

def audit(base,candidate,plan,record):
    result={'classification':'PARTIAL_ORIGIN_READBACK_UNVERIFIED','authority':'NONE','provider_mutations':False,'production_admission':False,'gate2':'HOLD','candidate_version':C,'roles':{},'candidate':{}}
    def check(row,key,fn):
        try:
            need(fn() is True)
            row[key]='PASS'
        except Exception:
            row[key]='UNVERIFIED'
        record(result)
    def ingress(role):
        v=base._request(role,'ingress')
        return isinstance(v,dict) and v.get('enabled') is False and v.get('previews_enabled') is False
    for role in NAMES:
        row=result['roles'][role]={}
        check(row,'ingress',lambda:ingress(role))
        check(row,'pointer',lambda:base.pointer(role)==POINTERS[role])
        expected={POINTERS[role]['version_id']}|({C} if role=='issuer' else set())
        def history():
            exact_history(HistoryRead(base,role),expected)
            return True
        check(row,'history',history)
    row=result['candidate'];detail={}
    def fetch():
        d,_=candidate.call('detail',vid=C)
        need(isinstance(d,dict) and d.get('id')==C)
        detail.update(d)
        return True
    check(row,'detail',fetch)
    check(row,'version_matches',lambda:version_matches(detail,plan,C))
    check(row,'preview_url',lambda:bool(preview_url(detail,'issuer','origin',C)))
    # Recheck the safety-critical observations after the candidate read.
    for role in NAMES:
        rr=result['roles'][role]
        check(rr,'ingress_final',lambda:ingress(role))
        check(rr,'pointer_final',lambda:base.pointer(role)==POINTERS[role])
    if all(v=='PASS' for rr in result['roles'].values() for v in rr.values()) and all(v=='PASS' for v in row.values()):
        result['classification']='PARTIAL_ORIGIN_READBACK_OBSERVED_EXACT_CLOSED'
    record(result)
    return result

def retained(read):
    r=read('actions/runs/'+str(RUN))
    need(r['id']==RUN and r['head_sha']==SOURCE_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='failure' and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-origin-bridge-stage.yml')
    j=read('actions/runs/'+str(RUN)+'/jobs?per_page=100');need(j['total_count']==2 and len(j['jobs'])==2)
    rows={v['name']:v for v in j['jobs']};need(set(rows)=={'contract','owner-stage'})
    need(all(v['run_id']==RUN and v['head_sha']==SOURCE_HEAD and v['status']=='completed' for v in rows.values()))
    v=rows['owner-stage'];need(rows['contract']['conclusion']=='success' and v['id']==JOB and v['conclusion']=='failure')
    for name,outcome in (('Authenticate independent review and exact fresh owner activation','success'),('Verify all originals and stage one exact undeployed origin candidate','failure'),('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','success')):
        s=[x for x in v['steps'] if x['name']==name];need(len(s)==1 and s[0]['conclusion']==outcome)
    a=read('actions/artifacts/'+str(ART));w=a['workflow_run']
    need(a['id']==ART and a['name']=='revenue-origin-stage-48545395189-issuer' and a['expired'] is False and a['size_in_bytes']==488 and a['digest']=='sha256:'+DIGEST and w['id']==RUN and w['head_sha']==SOURCE_HEAD and w['head_branch']==BRANCH and w['repository_id']==w['head_repository_id']==REPO)
    raw=read('actions/artifacts/'+str(ART)+'/zip',True);need(len(raw)==488 and sha(raw)==DIGEST)
    z=archive(raw);need(set(z)=={'origin-stage-result.json'})
    d=json.loads(z['origin-stage-result.json'],object_pairs_hook=unique)
    need(d=={'authority':'NONE','classification':'PARTIAL_OR_UNVERIFIED_NO_RETRY','head':SOURCE_HEAD,'observations':[{'plan_sha256':PLAN,'role':'issuer','stage':'create_attempt'},{'candidate_version':C,'role':'issuer','stage':'candidate_observed'}],'production_admission':False,'role':'issuer','run_id':RUN} and d['production_admission'] is False)
    approved_merge(read('pulls/66'),read('pulls/66/reviews?per_page=100'),66,SOURCE_REVIEW,SOURCE_MERGE,'review/revenue-origin-stage-activation-20261210',owner_activation=True)
    need(ancestor(SOURCE_HEAD,'HEAD') and git('rev-parse',SOURCE_HEAD+'^')==SOURCE_MERGE and git('diff','--name-status',SOURCE_MERGE,SOURCE_HEAD)=='A\t'+ACT)
    rec=json.loads(git('show',SOURCE_HEAD+':'+ACT),object_pairs_hook=unique)
    need(rec['role']=='issuer' and rec['plan_sha256']==PLAN and rec['merge']==SOURCE_MERGE)
    _,_,forms=historical(read)
    plan=qualification_plan('issuer',forms,rec['scope'],sources())
    need(plan_digest(plan)==PLAN)
    print('EXACT_CONSUMED_PARTIAL_RECEIPT_AND_PLAN_AUTHENTICATED',flush=True)
    return forms,plan

def authorize():
    h,before=event();read=reader();r=json.loads(pathlib.Path(REC).read_text(),object_pairs_hook=unique)
    need(set(r)=={'action','pr','head','merge','source_artifact'} and r['action']=='RECONCILE_EXACT_PARTIAL_ORIGIN_GET_ONLY' and r['source_artifact']==ART and r['merge']==before and git('diff','--name-status',before,h)=='A\t'+REC and not git('log','--format=%H',before,'--',REC))
    approved_merge(read('pulls/'+str(r['pr'])),read('pulls/'+str(r['pr'])+'/reviews?per_page=100'),r['pr'],r['head'],r['merge'],REVIEW,owner_activation=True)
    return retained(read)

def live():
    forms,plan=authorize()
    account,token=os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN']
    base=OriginReadOnly(account,token,forms);target=Provider(account,token,'origin','issuer')
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'partial-origin-reconcile.json'
    def save(row):write_receipt(out,{**row,'head':os.environ['GITHUB_SHA'],'source_artifact':ART})
    result=audit(base,target,plan,save)
    print(result['classification'],flush=True)
    # An observed mismatch remains an explicit failed run. Receipt is preserved.
    need(result['classification']=='PARTIAL_ORIGIN_READBACK_OBSERVED_EXACT_CLOSED')
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:retained(reader()),'guard':authorize,'live':live}[sys.argv[1]]()
    except BaseException as e:
        print('PARTIAL_ORIGIN_RECONCILE_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
