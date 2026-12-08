"""One owner-authorized, independently reviewed disabled-first permanent creation.

Owner-authorized policy: the designated independent reviewer's exact-head APPROVED
review of this source is the decision accepting the fixed public pins and the
three immutable disabled-first deployment artifacts, without mandatory wording.
This records scope acceptance, not proof of a separate historical inspection.
No public ingress, paid upgrade, credential provisioning or customer admission
is authorized. Never retry an ambiguous write.
"""
import contextlib,datetime,hashlib,io,json,os,pathlib,re,subprocess,sys
from live_inputs import inputs,reader,PROBE,MARKER,UPLOAD_ID,UPLOAD_HEAD,MANIFEST_SHA,FORMS,PROBE_HEAD
from prepare import NAMES,parse_form,sha
from probe_receipt import unique
from disabled_deploy import Provider,deploy
from activation_guard import EVIDENCE,reviewed,pin,stamp,exact
REPO=1464287806
OWNER=285482095
REVIEWER=362307020
BRANCH='engineering/revenue-intelligence-v2'
REVIEW_BRANCH='review/revenue-permanent-live-activation-20261208'
ACT='revenue-intelligence/qualification/permanent_deployment/PERMANENT-ACTIVATE-ONCE.json'
EXPIRY='2026-12-09T10:09:36Z'
# Review scope includes custody artifact 16109584375, archive
# 894751f74ea11bf6a53af8ca2943a494f791b2b4e9d654e5c3e7c5db6b6a0914,
# manifest 4bb64fdfa180367a8ffaca8108304259c5794a5395e44876e8041d6750c33467,
# issuer bd457aa6f051259faa6091f7b0d7db7e2cf4a041be1092179f05425314599733,
# resource 08d8b7e68ed2cebd26739ea661eb7e3145a18127464fbd3bece111f488b95d53.
# These pins are bound to the existing immutable deployment bodies.
def need(ok):
    if not ok:raise ValueError('PERMANENT_ACTIVATION_UNVERIFIED')
def pin_decision(rows,head):
    try:
        need(isinstance(rows,list) and len(rows)<100 and pin(head,40))
        relevant=[r for r in rows if r['user']['id']==REVIEWER and r['commit_id']==head and r['state'] in ('APPROVED','CHANGES_REQUESTED','DISMISSED')]
        return bool(relevant and relevant[-1]['state']=='APPROVED')
    except (ValueError,KeyError,TypeError,AttributeError):return False
def inventory_matches(receipt,billing):
    expected=dict(EVIDENCE,worker_count=4)
    return exact(receipt,expected) and isinstance(billing,dict) and billing.get('result_type')=='list' and type(billing.get('row_count')) is int and billing['row_count']==0 and billing.get('rows')==[]
def git(*args):return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def ancestor(a,b):return subprocess.run(['git','merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
def record(now):
    head=os.environ['GITHUB_SHA'];e=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text(),object_pairs_hook=unique)
    r=json.loads(pathlib.Path(ACT).read_text(),object_pairs_hook=unique)
    need(os.environ['GITHUB_EVENT_NAME']=='push' and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and pin(head,40))
    need(e['repository']['id']==REPO and e['sender']['id']==OWNER and e['ref']=='refs/heads/'+BRANCH and e['after']==head and pin(e['before'],40) and e['forced'] is False and e['deleted'] is False)
    need(isinstance(e['commits'],list) and len(e['commits'])==1 and e['commits'][0]['id']==head and e['head_commit']['id']==head)
    need(git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==e['before'] and git('diff','--name-status',e['before'],head)=='A\t'+ACT and not git('log','--format=%H',e['before'],'--',ACT))
    need(set(r)=={'action','executor_pr','executor_head','executor_merge','probe_artifact','upload_artifact','expires_at'})
    need(r['action']=='CREATE_EXACT_THREE_PERMANENT_DISABLED' and type(r['executor_pr']) is int and r['executor_pr']>=36 and pin(r['executor_head'],40) and pin(r['executor_merge'],40))
    need(r['probe_artifact']==PROBE['artifact_id'] and r['upload_artifact']==UPLOAD_ID and now<stamp(r['expires_at'])<=stamp(EXPIRY))
    return r
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'permanent-live'
def manifest_bytes(m):return (json.dumps(m,sort_keys=True,indent=2)+'\n').encode()
def write_receipt(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n');tmp.replace(path)
def guard():
    now=datetime.datetime.now(datetime.timezone.utc);r=record(now);head=os.environ['GITHUB_SHA'];read=reader()
    n=r['executor_pr'];h=r['executor_head'];m=r['executor_merge'];rows=read('pulls/'+str(n)+'/reviews?per_page=100')
    need(reviewed(read('pulls/'+str(n)),rows,n,h,m,REVIEW_BRANCH) and pin_decision(rows,h))
    need(ancestor(m,head) and ancestor(PROBE_HEAD,m) and ancestor(UPLOAD_HEAD,m))
    base='revenue-intelligence/qualification/'
    paths=['.github/workflows/revenue-permanent-live-inputs.yml',base+'permanent_deployment/live_inputs.py',base+'permanent_deployment/live_activation.py',base+'permanent_deployment/test_live_activation.py']
    need(not git('diff','--name-only',m,head,'--',*paths))
    need(not git('diff','--name-only',UPLOAD_HEAD,head,'--',base+'permanent_deployment/disabled_deploy.py',base+'permanent_deployment/prepare.py'))
    need(not git('diff','--name-only',PROBE_HEAD,head,'--',base+'intended_probe/activation_guard.py',base+'intended_probe/intended_probe.py',base+'origin_capacity/read_live.py',base+'origin_capacity/readiness.py',base+'permanent_deployment/probe_receipt.py'))
    proof,manifest,forms=inputs(read,now)
    need(proof['marker_sha256']==MARKER and proof['authority']=='NONE' and sha(manifest_bytes(manifest))==MANIFEST_SHA)
    d=root();d.mkdir(mode=0o700)
    (d/'manifest.json').write_bytes(manifest_bytes(manifest))
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'activation_sha':head,'record_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'probe_artifact':PROBE['artifact_id'],'upload_artifact':UPLOAD_ID,'authority':'NONE'})
    print('PERMANENT_OWNER_AND_INDEPENDENT_PIN_SCOPE_VERIFIED',flush=True)
def preflight():
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'origin_capacity'))
    import read_live
    from intended_probe import Provider as ProbeProvider
    logs=io.StringIO()
    try:
        with contextlib.redirect_stdout(logs):read_live.main()
    except Exception:
        for line in logs.getvalue().splitlines():
            if line.startswith(('ORIGIN_READ_STAGE=','ORIGIN_READ_HTTP=','NAMESPACE_RESPONSE_PAGE_VERIFIED')):print(line,flush=True)
        raise
    rows=[l for l in logs.getvalue().splitlines() if l.startswith('BILLING_SUBSCRIPTION_SHAPE=')]
    need(len(rows)==1)
    fresh=json.loads((pathlib.Path(os.environ['RUNNER_TEMP'])/'origin-capacity.json').read_text(),object_pairs_hook=unique)
    need(inventory_matches(fresh,json.loads(rows[0].split('=',1)[1],object_pairs_hook=unique)))
    probe=ProbeProvider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],PROBE['probe_name'])
    settings=probe._call(PROBE['probe_name'],'/settings','GET')
    bindings=settings['bindings'];need(isinstance(bindings,list) and len(bindings)==1 and isinstance(bindings[0],dict))
    binding=bindings[0];marker=binding.get('text')
    need(binding=={'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':marker} and isinstance(marker,str) and re.fullmatch('[a-f0-9]{48}',marker) is not None and sha(marker.encode())==MARKER)
    ingress=probe._call(PROBE['probe_name'],'/subdomain','GET')
    need(ingress.get('enabled') is False and ingress.get('previews_enabled') is False)
    print('FRESH_POST_PROBE_INVENTORY_MARKER_AND_CLOSED_INGRESS_VERIFIED',flush=True)
def execute():
    r=record(datetime.datetime.now(datetime.timezone.utc));d=root()
    g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g=={'activation_sha':os.environ['GITHUB_SHA'],'record_sha256':sha(pathlib.Path(ACT).read_bytes()),'manifest_sha256':MANIFEST_SHA,'probe_artifact':PROBE['artifact_id'],'upload_artifact':UPLOAD_ID,'authority':'NONE'})
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA)
    manifest=json.loads(raw,object_pairs_hook=unique);forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=manifest['workers'][role]['content_type']
        need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'permanent-deployment-result.json'
    state={'classification':'IN_PROGRESS_OR_UNVERIFIED','authority':'NONE','production_admission':False,'deployable':False,'activation_sha':os.environ['GITHUB_SHA'],'probe_artifact':PROBE['artifact_id'],'upload_artifact':UPLOAD_ID,'verified_workers':{}}
    write_receipt(out,state)
    class AuditedProvider(Provider):
        def verify(self,role,created,body,ct):
            result=super().verify(role,created,body,ct)
            result['etag']=created['etag'];state['verified_workers'][role]=result
            write_receipt(out,state)
            return result
    try:
        result=deploy(AuditedProvider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms,preflight),manifest,forms)
        need(result['classification']=='PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED' and result['authority']=='NONE' and set(result['workers'])==set(FORMS))
        state['classification']=result['classification'];write_receipt(out,state)
        print('THREE_PERMANENT_DISABLED_WORKERS_PROVIDER_VERIFIED',flush=True)
    except BaseException as e:
        state['classification']='PARTIAL_OR_UNVERIFIED_NO_RETRY';state['error_type']=type(e).__name__;write_receipt(out,state);raise
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('guard','execute'))
        {'guard':guard,'execute':execute}[sys.argv[1]]()
    except BaseException as e:
        print('PERMANENT_ACTIVATION_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
