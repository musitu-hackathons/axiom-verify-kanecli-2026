"""Narrow owner-attested intended-account probe activation. No production or spending authority."""
import datetime,hashlib,io,json,os,pathlib,re,secrets,subprocess,sys,urllib.error,urllib.request,zipfile
from urllib.parse import urlsplit
ACTIVATION_PATH='revenue-intelligence/qualification/intended_probe/ACTIVATE-RECOVERY-ONCE.json'
OLD_ACTIVATION_PATH='revenue-intelligence/qualification/intended_probe/ACTIVATE-ONCE.json'
OLD_ACTIVATION_SHA='589f4de5738f0098e3d103ef87da0f8b9373ef80'
OLD_RUN=48078743985
OLD_JOB=147520819345
RECOVERY_BRANCH='review/revenue-probe-actions-event-repair-20261208'
REPO=1464287806
OWNER=285482095
REVIEWER=362307020
BRANCH='engineering/revenue-intelligence-v2'
MANUAL='OWNER_ATTESTED_FREE_MANUAL_PROBE_ONLY'
RECEIPT_RUN=48036717076
RECEIPT_JOB=147375369126
RECEIPT_ARTIFACT=16154869567
RECEIPT_HEAD='c363aaad1d2a64f3bb95f116d811a25344857388'
RECEIPT_ARCHIVE='4206498475b5728d21566b33fe5c1fbcea70df0e3effafb8f9f439fe9e99b216'
RECEIPT_JSON='50725d2fbc7101a9b7d96c4283071f8171570a195e86228ba6846a4337590ba5'
ATTEST_HEAD='700edf50da6f216b4a37bbca9442c1b8ccf93cb6'
ATTEST_MERGE='9bfa8f2957ac41a52e25f2bbf8bbfc0b4d5ae444'
PROBE_HEAD='73ea1e44eb8bdfccf46cc18ca1ae1c8ce0011030'
ACCEPT='ACCEPT_OWNER_ATTESTED_FREE_FOR_INTENDED_PROBE'
RECEIPT_EXPIRY='2026-12-09T10:09:36Z'
EXECUTOR_BRANCH='review/revenue-intended-probe-activation-20261208'
EVIDENCE={'all_origin_names_absent':True,'authority':'NONE','capacity_conservative':True,'deployable':False,'durable_namespace_count':2,'exact_d1_identity':True,'exact_subdomain':True,'plan':'UNKNOWN','production_admission':False,'provider_mutations':False,'replay_schema_exact':True,'witness_inputs_present':False,'worker_count':3,'zero_admission_and_nonces':True}
def require(ok):
    if not ok:raise ValueError('INTENDED_PROBE_AUTHORIZATION_UNVERIFIED')
def pin(v,n):return isinstance(v,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',v) is not None
def stamp(s):
    require(isinstance(s,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',s) is not None)
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def utc():return datetime.datetime.now(datetime.timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(a,b):return json.dumps(a,sort_keys=True,separators=(',',':'))==json.dumps(b,sort_keys=True,separators=(',',':'))
def activation(e,r,head,actor,attempt,now):
    try:
        require(type(actor) is int and actor==OWNER and type(attempt) is int and attempt==1 and pin(head,40))
        require(e['sender']['id']==OWNER and e['repository']['id']==REPO and e['ref']=='refs/heads/'+BRANCH and e['after']==head and pin(e['before'],40) and e['before']!='0'*40 and e['forced'] is False and e['deleted'] is False)
        commits=e['commits'];require(isinstance(commits,list) and len(commits)==1)
        for c in (commits[0],e['head_commit']):
            require(c['id']==head)
            # Actions intentionally omits file lists. When provided, require exact values.
            if any(k in c for k in ('added','modified','removed')):
                require(c['added']==[ACTIVATION_PATH] and c['modified']==[] and c['removed']==[])
        require(set(r)=={'action','executor_pr','executor_head','executor_merge','probe_name','receipt_artifact','expires_at'})
        require(r['action']=='QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY' and type(r['executor_pr']) is int and r['executor_pr']>=30 and pin(r['executor_head'],40) and pin(r['executor_merge'],40))
        require(isinstance(r['probe_name'],str) and re.fullmatch(r'musitu-revenue-v2-create-probe-[a-f0-9]{24}',r['probe_name']) and r['receipt_artifact']==RECEIPT_ARTIFACT)
        require(now.tzinfo is not None and stamp('2026-12-08T10:09:36Z')<=now<stamp(r['expires_at'])<=stamp(RECEIPT_EXPIRY))
        return r
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError):raise ValueError('INTENDED_PROBE_AUTHORIZATION_UNVERIFIED') from None
def reviewed(p,reviews,number,head,merge,branch):
    try:
        require(pin(head,40) and pin(merge,40) and p['number']==number and p['merged'] is True and p['merge_commit_sha']==merge)
        require(p['base']['ref']==BRANCH and p['base']['repo']['id']==REPO and p['head']['ref']==branch and p['head']['repo']['id']==REPO and p['head']['sha']==head)
        require(isinstance(reviews,list) and len(reviews)<100)
        relevant=[r for r in reviews if r['user']['id']==REVIEWER and r['commit_id']==head and r['state'] in ('APPROVED','CHANGES_REQUESTED','DISMISSED')]
        require(relevant and relevant[-1]['state']=='APPROVED')
        return True
    except (KeyError,TypeError,AttributeError,ValueError):raise ValueError('INTENDED_PROBE_REVIEW_UNVERIFIED') from None
POLICY_BRANCH='review/revenue-single-scope-policy-20261208'
POLICY_PATH='revenue-intelligence/qualification/intended_probe/SINGLE-SCOPE-POLICY.md'
POLICY_SHA='66f0f0e662d79b0fb40c99ba8799e7f3df3db345a69f11d71e27f809ac385d81'
def scoped_policy_accepted(pr,reviews,record,body):
    require(type(record['executor_pr']) is int and record['executor_pr']>=34 and record['receipt_artifact']==RECEIPT_ARTIFACT and isinstance(body,bytes) and sha(body)==POLICY_SHA)
    return reviewed(pr,reviews,record['executor_pr'],record['executor_head'],record['executor_merge'],POLICY_BRANCH)
def fresh(receipt,billing):
    require(exact(receipt,EVIDENCE))
    require(isinstance(billing,dict) and billing.get('result_type')=='list' and type(billing.get('row_count')) is int and billing['row_count']==0 and billing.get('rows')==[])
    return {'classification':MANUAL,'machine_plan':'UNKNOWN','authority':'NONE','deployable':False,'production_admission':False}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def github_reader():
    token=os.environ['GH_TOKEN'];require(bool(token))
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    base='https://api.github.com/repos/musitu-hackathons/axiom-verify-kanecli-2026/'
    def read(path,archive=False):
        req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
        try:
            with op.open(req,timeout=20) as r:
                require(r.status==200);raw=r.read(1000001)
        except urllib.error.HTTPError as e:
            try:
                require(archive and e.code==302)
                loc=e.headers.get('Location','');u=urlsplit(loc)
                require(u.scheme=='https' and u.hostname and not u.username and not u.password and not u.port and any(u.hostname.endswith(s) for s in ('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com')))
            finally:e.close()
            with op.open(urllib.request.Request(loc),timeout=30) as r:
                require(r.status==200);raw=r.read(32769)
        require(len(raw)<=1000000)
        return raw if archive else json.loads(raw)
    return read
def git(*args):return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL).decode().strip()
def verify_pinned_receipt(read,now):
    run=read('actions/runs/'+str(RECEIPT_RUN))
    require(run['id']==RECEIPT_RUN and run['head_sha']==RECEIPT_HEAD and run['head_branch']==BRANCH and run['event']=='push' and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='success' and run['repository']['id']==REPO and run['head_repository']['id']==REPO and run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER)
    require(run['path'].split('@',1)[0]=='.github/workflows/revenue-origin-capacity.yml' and datetime.timedelta(0)<=now-stamp(run['created_at'])<=datetime.timedelta(hours=24))
    jobs=read('actions/runs/'+str(RECEIPT_RUN)+'/jobs?per_page=100');require(jobs['total_count']==2 and len(jobs['jobs'])==2)
    by={j['name']:j for j in jobs['jobs']};require(set(by)=={'contract','live-readonly'})
    for j in by.values():require(j['run_id']==RECEIPT_RUN and j['head_sha']==RECEIPT_HEAD and j['status']=='completed' and j['conclusion']=='success')
    live=by['live-readonly'];require(live['id']==RECEIPT_JOB)
    for n in ('Verify exact associated merged PR and independent approval before reading provider','Read exact intended-account capacity and budget posture only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        steps=[s for s in live['steps'] if s['name']==n];require(len(steps)==1 and steps[0]['conclusion']=='success')
    artifact=read('actions/artifacts/'+str(RECEIPT_ARTIFACT))
    require(artifact['id']==RECEIPT_ARTIFACT and artifact['name']=='intended-origin-capacity-'+RECEIPT_HEAD and artifact['expired'] is False and artifact['size_in_bytes']==380 and artifact['digest']=='sha256:'+RECEIPT_ARCHIVE)
    wr=artifact['workflow_run'];require(wr['id']==RECEIPT_RUN and wr['repository_id']==REPO and wr['head_repository_id']==REPO and wr['head_sha']==RECEIPT_HEAD and wr['head_branch']==BRANCH)
    raw=read('actions/artifacts/'+str(RECEIPT_ARTIFACT)+'/zip',archive=True);require(len(raw)==380 and sha(raw)==RECEIPT_ARCHIVE)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.namelist()==['origin-capacity.json'] and z.testzip() is None)
        body=z.read('origin-capacity.json');require(sha(body)==RECEIPT_JSON and exact(json.loads(body),EVIDENCE))
    print('AUTHENTICATED_PINNED_CAPACITY_RECEIPT_VERIFIED_MACHINE_UNKNOWN',flush=True)
    return True
def verify_skipped_attempt(read):
    run=read('actions/runs/'+str(OLD_RUN))
    require(run['id']==OLD_RUN and run['head_sha']==OLD_ACTIVATION_SHA and run['head_branch']==BRANCH and run['event']=='push' and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='success' and run['repository']['id']==REPO and run['head_repository']['id']==REPO and run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER and run['path'].split('@',1)[0]=='.github/workflows/revenue-intended-probe-activation.yml')
    jobs=read('actions/runs/'+str(OLD_RUN)+'/jobs?per_page=100')
    require(jobs['total_count']==2 and len(jobs['jobs'])==2)
    by={j['name']:j for j in jobs['jobs']}
    require(set(by)=={'contract','owner-one-shot'})
    for j in by.values():
        require(j['run_id']==OLD_RUN and j['head_sha']==OLD_ACTIVATION_SHA and j['status']=='completed')
    require(by['contract']['conclusion']=='success' and by['owner-one-shot']['id']==OLD_JOB and by['owner-one-shot']['conclusion']=='skipped' and by['owner-one-shot'].get('steps',[])==[])
    arts=read('actions/runs/'+str(OLD_RUN)+'/artifacts?per_page=100')
    require(arts['total_count']==0 and arts['artifacts']==[])
    print('ORIGINAL_ACTIVATION_SKIPPED_NO_PROVIDER_JOB_OR_ARTIFACT',flush=True)
def guard():
    now=utc();head=os.environ['GITHUB_SHA']
    event=json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    record=activation(event,json.loads(pathlib.Path(ACTIVATION_PATH).read_text()),head,int(os.environ['GITHUB_ACTOR_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),now)
    require(os.environ['GITHUB_EVENT_NAME']=='push' and git('rev-parse','HEAD')==head and git('rev-parse','HEAD^')==event['before'])
    require(git('diff','--name-status',event['before'],head)=='A\t'+ACTIVATION_PATH and not git('log','--format=%H',event['before'],'--',ACTIVATION_PATH))
    read=github_reader()
    def check(number,h,m,b):
        p=read('pulls/'+str(number));reviews=read('pulls/'+str(number)+'/reviews?per_page=100')
        require(reviewed(p,reviews,number,h,m,b));return reviews
    er=record['executor_pr'];require(er>=35)
    check(34,'df081af9b77e5ff2b1b34bd3595d013326f528fc','97af7d60359d5c8fe142d992f51aa14a99c33292',POLICY_BRANCH)
    check(er,record['executor_head'],record['executor_merge'],RECOVERY_BRANCH)
    require(sha(pathlib.Path(POLICY_PATH).read_bytes())==POLICY_SHA)
    check(27,ATTEST_HEAD,ATTEST_MERGE,'review/revenue-owner-free-attestation-20261208')
    p=read('pulls/28');check(28,PROBE_HEAD,p['merge_commit_sha'],'review/revenue-intended-account-probe-20261208')
    verify_skipped_attempt(read)
    for m in (record['executor_merge'],p['merge_commit_sha'],ATTEST_MERGE,RECEIPT_HEAD,OLD_ACTIVATION_SHA,'97af7d60359d5c8fe142d992f51aa14a99c33292'):
        require(subprocess.run(['git','merge-base','--is-ancestor',m,head],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    require(git('diff','--name-only',OLD_ACTIVATION_SHA,head,'--',OLD_ACTIVATION_PATH)=='')
    paths=['.github/workflows/revenue-intended-probe-activation.yml','revenue-intelligence/qualification/intended_probe/activation_guard.py','revenue-intelligence/qualification/intended_probe/test_activation_guard.py',POLICY_PATH]
    require(not git('diff','--name-only',record['executor_merge'],head,'--',*paths))
    require(git('hash-object','revenue-intelligence/qualification/intended_probe/intended_probe.py')=='f575ea792f51c4cd1fb4a09127d39148abf86167')
    require(git('hash-object','revenue-intelligence/qualification/origin_capacity/read_live.py')=='c20d5828667c0e534f5e50b385317de3a1bc4ac2')
    require(git('hash-object','revenue-intelligence/qualification/origin_capacity/readiness.py')=='dcc02a7336b44063b498c9a2c27e36d504fa07ab')
    verify_pinned_receipt(read,now)
    receipt={'activation_sha':head,'record_sha256':sha(pathlib.Path(ACTIVATION_PATH).read_bytes()),'classification':MANUAL,'authority':'NONE','deployable':False,'production_admission':False}
    (pathlib.Path(os.environ['RUNNER_TEMP'])/'intended-probe-guard.json').write_text(json.dumps(receipt,sort_keys=True)+'\n')
    print('ONE_SHOT_OWNER_AND_INDEPENDENT_SCOPE_VERIFIED',flush=True)
def execute():
    import contextlib
    root=pathlib.Path(os.environ['RUNNER_TEMP'])
    g=json.loads((root/'intended-probe-guard.json').read_text())
    record=activation(json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text()),json.loads(pathlib.Path(ACTIVATION_PATH).read_text()),os.environ['GITHUB_SHA'],int(os.environ['GITHUB_ACTOR_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),utc())
    require(g=={'activation_sha':os.environ['GITHUB_SHA'],'record_sha256':sha(pathlib.Path(ACTIVATION_PATH).read_bytes()),'classification':MANUAL,'authority':'NONE','deployable':False,'production_admission':False})
    sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'origin_capacity'))
    import read_live
    from intended_probe import Provider,qualify
    logs=io.StringIO()
    with contextlib.redirect_stdout(logs):read_live.main()
    lines=[l for l in logs.getvalue().splitlines() if l.startswith('BILLING_SUBSCRIPTION_SHAPE=')];require(len(lines)==1)
    current=json.loads((root/'origin-capacity.json').read_text())
    require(fresh(current,json.loads(lines[0].split('=',1)[1]))['classification']==MANUAL)
    print('FRESH_INTENDED_ACCOUNT_CLOSED_ADMISSION_AND_INVENTORY_VERIFIED',flush=True)
    # Explicit one-shot owner activation plus independent scope approval is the execution authority, not the receipt.
    marker=secrets.token_hex(24);name=record['probe_name']
    print('INTENDED_PROBE_NAME='+name,flush=True)
    result=qualify(Provider(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],name),name,marker)
    require(result['classification']=='CREATE_ONLY_PRECONDITION_VERIFIED' and result['ingress_closed'] is True and result['authority']=='NONE')
    result.update({'probe_name':name,'marker_sha256':sha(marker.encode()),'activation_sha':os.environ['GITHUB_SHA'],'capacity_artifact':RECEIPT_ARTIFACT,'billing_evidence':MANUAL})
    (root/'intended-probe-result.json').write_text(json.dumps(result,sort_keys=True)+'\n')
    print('INTENDED_ACCOUNT_CREATE_ONLY_PRECONDITION_PASS_INGRESS_CLOSED',flush=True)
if __name__=='__main__':
    try:
        require(len(sys.argv)==2 and sys.argv[1] in ('guard','execute','verify-receipt','verify-skipped'))
        if sys.argv[1]=='verify-receipt':verify_pinned_receipt(github_reader(),utc())
        elif sys.argv[1]=='verify-skipped':verify_skipped_attempt(github_reader())
        else:{'guard':guard,'execute':execute}[sys.argv[1]]()
    except BaseException as e:
        print('INTENDED_PROBE_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
