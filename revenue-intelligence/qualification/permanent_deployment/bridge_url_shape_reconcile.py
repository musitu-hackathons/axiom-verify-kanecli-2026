"""Sanitized GET-only URL metadata classification for the retained candidate."""
import json,os,pathlib,sys
from bridge_partial_origin_reconcile import audit,retained,C,ART,HistoryRead
from bridge_preview_provider import expected_version_locator
from bridge_origin_activation import event,approved_merge,git,ancestor,REPO,OWNER,BRANCH
from bridge_preview_inventory import OriginReadOnly
from bridge_transport_executor import Provider
from live_inputs import reader
from live_activation import write_receipt
from probe_receipt import unique
from prepare import archive,sha,NAMES

PREVIOUS_HEAD='47628de60fcf6ad1c069cad8aeb7e8d9f92e51f1'
PREVIOUS_MERGE='f3a4dc2a35091eb2f24a4519113f21e99b9e61b0'
PREVIOUS_REVIEW='4d81e41e7e91642866d75c9b9856ea5c74b85484'
PREVIOUS_RUN=48548108523
PREVIOUS_JOB=149157549985
PREVIOUS_ART=16406351589
PREVIOUS_DIGEST='976a422e40e740472f02991714bc6ba2e1a4c2d7e4f7effbc3e28b24aeaa49e3'
PREVIOUS_REC='revenue-intelligence/qualification/permanent_deployment/BRIDGE-PARTIAL-ORIGIN-RECONCILE-ONCE.json'
REC='revenue-intelligence/qualification/permanent_deployment/BRIDGE-URL-SHAPE-RECONCILE-ONCE.json'
REVIEW='review/revenue-url-shape-reconcile-20261210'

def need(ok):
    if not ok:raise ValueError('URL_SHAPE_RECONCILE_UNVERIFIED')

def shape(detail):
    expected=expected_version_locator(detail,'issuer','origin',C)
    if 'urls' not in detail:return 'MISSING'
    urls=detail['urls']
    if urls is None:return 'NULL'
    if not isinstance(urls,list):return 'NOT_LIST'
    if not urls:return 'EMPTY_LIST'
    if not all(isinstance(v,str) for v in urls):return 'NON_STRING_ELEMENTS'
    if len(urls)>1:return 'MULTIPLE_STRINGS'
    return 'EXACT_SINGLETON' if urls==[expected] else 'UNEXPECTED_SINGLETON'

def diagnose(base,target,plan,record):
    observed='UNOBSERVED'
    class Capture:
        def call(self,kind,**kw):
            nonlocal observed
            need(kind=='detail' and kw=={'vid':C})
            d,meta=target.call(kind,**kw)
            observed=shape(d)
            return d,meta
    d=audit(base,Capture(),plan,lambda _:None)
    role_keys={'history','pointer','ingress','pointer_final','ingress_final'}
    complete=(set(d['roles'])==set(NAMES) and all(set(row)==role_keys and all(v=='PASS' for v in row.values()) for row in d['roles'].values()) and d['candidate'].get('detail')=='PASS' and d['candidate'].get('version_matches')=='PASS' and observed!='UNOBSERVED')
    result={'classification':'URL_SHAPE_OBSERVED_EXACT_CLOSED' if complete else 'URL_SHAPE_OR_CLOSED_STATE_UNVERIFIED','authority':'NONE','gate2':'HOLD','production_admission':False,'provider_mutations':False,'candidate_version':C,'url_shape':observed,'readback_complete':complete,'closed_locator_compatible':complete and observed in ('EMPTY_LIST','EXACT_SINGLETON'),'route_open_verified':False,'roles':d['roles'],'candidate':d['candidate']}
    record(result);return result

def prior_receipt(read):
    r=read('actions/runs/'+str(PREVIOUS_RUN))
    need(r['id']==PREVIOUS_RUN and r['head_sha']==PREVIOUS_HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='failure' and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-partial-origin-reconcile-live.yml')
    j=read('actions/runs/'+str(PREVIOUS_RUN)+'/jobs?per_page=100');need(j['total_count']==1 and len(j['jobs'])==1)
    v=j['jobs'][0];need(v['id']==PREVIOUS_JOB and v['name']=='owner-read-only' and v['head_sha']==PREVIOUS_HEAD and v['run_id']==PREVIOUS_RUN and v['status']=='completed' and v['conclusion']=='failure')
    for name,outcome in (('Authenticate independent review and exact consumed partial receipt','success'),('Observe exact retained origin candidate and original pointers GET only','failure'),('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','success')):
        rows=[s for s in v['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['conclusion']==outcome)
    a=read('actions/artifacts/'+str(PREVIOUS_ART));w=a['workflow_run']
    need(a['id']==PREVIOUS_ART and a['name']=='partial-origin-reconcile-'+str(PREVIOUS_RUN) and a['expired'] is False and a['size_in_bytes']==519 and a['digest']=='sha256:'+PREVIOUS_DIGEST and w['id']==PREVIOUS_RUN and w['head_sha']==PREVIOUS_HEAD and w['head_branch']==BRANCH and w['repository_id']==w['head_repository_id']==REPO)
    raw=read('actions/artifacts/'+str(PREVIOUS_ART)+'/zip',True);need(len(raw)==519 and sha(raw)==PREVIOUS_DIGEST)
    z=archive(raw);need(set(z)=={'partial-origin-reconcile.json'})
    d=json.loads(z['partial-origin-reconcile.json'],object_pairs_hook=unique)
    roles={role:{k:'PASS' for k in ('history','pointer','ingress','pointer_final','ingress_final')} for role in NAMES}
    need(d=={'classification':'PARTIAL_ORIGIN_READBACK_UNVERIFIED','authority':'NONE','candidate_version':C,'candidate':{'detail':'PASS','version_matches':'PASS','preview_url':'UNVERIFIED'},'roles':roles,'gate2':'HOLD','head':PREVIOUS_HEAD,'production_admission':False,'provider_mutations':False,'source_artifact':ART} and d['production_admission'] is False and d['provider_mutations'] is False)
    approved_merge(read('pulls/68'),read('pulls/68/reviews?per_page=100'),68,PREVIOUS_REVIEW,PREVIOUS_MERGE,'review/revenue-partial-origin-reconcile-20261210',owner_activation=True)
    need(ancestor(PREVIOUS_HEAD,'HEAD') and git('rev-parse',PREVIOUS_HEAD+'^')==PREVIOUS_MERGE and git('diff','--name-status',PREVIOUS_MERGE,PREVIOUS_HEAD)=='A\t'+PREVIOUS_REC)
    print('EXACT_PREVIOUS_GET_ONLY_MISMATCH_RECEIPT_AUTHENTICATED',flush=True)

def evidence(read):
    prior_receipt(read)
    return retained(read)

def authorize():
    head,before=event();read=reader()
    rec=json.loads(pathlib.Path(REC).read_text(),object_pairs_hook=unique)
    need(set(rec)=={'action','pr','head','merge','previous_artifact'} and rec['action']=='CLASSIFY_EXACT_RETAINED_URL_RESPONSE_GET_ONLY' and rec['previous_artifact']==PREVIOUS_ART and rec['merge']==before and git('diff','--name-status',before,head)=='A\t'+REC and not git('log','--format=%H',before,'--',REC))
    approved_merge(read('pulls/'+str(rec['pr'])),read('pulls/'+str(rec['pr'])+'/reviews?per_page=100'),rec['pr'],rec['head'],rec['merge'],REVIEW,owner_activation=True)
    return evidence(read)

def live():
    forms,plan=authorize()
    account,token=os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN']
    base=OriginReadOnly(account,token,forms);target=Provider(account,token,'origin','issuer')
    path=pathlib.Path(os.environ['RUNNER_TEMP'])/'url-shape-result.json'
    def save(row):write_receipt(path,{**row,'head':os.environ['GITHUB_SHA'],'previous_artifact':PREVIOUS_ART})
    d=diagnose(base,target,plan,save)
    print(d['classification'],flush=True)
    need(d['readback_complete'] is True)
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:evidence(reader()),'guard':authorize,'live':live}[sys.argv[1]]()
    except BaseException as e:
        print('URL_SHAPE_RECONCILE_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
