"""Synthetic cross-runner arm/primary termination/recovery evidence only.
No Cloudflare credentials, calls, or real provider state.
"""
import hashlib,io,json,os,pathlib,sys,time,zipfile
from live_inputs import reader
from probe_receipt import unique
BRANCH='review/revenue-watchdog-runner-fixture-20261210'
REPO=1464287806
OWNER=285482095
PRIMARY='.github/workflows/revenue-watchdog-fixture-primary.yml'
SECONDARY='.github/workflows/revenue-watchdog-fixture-secondary.yml'
def need(ok):
    if not ok:raise ValueError('SYNTHETIC_RUNNER_FIXTURE_UNVERIFIED')
def write(name,d):
    path=pathlib.Path(os.environ['RUNNER_TEMP'])/name
    path.write_text(json.dumps(d,sort_keys=True)+'\n')
def scope():
    need(os.environ['GITHUB_REPOSITORY']=='musitu-hackathons/axiom-verify-kanecli-2026' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_RUN_ATTEMPT']=='1' and int(os.environ['GITHUB_ACTOR_ID'])==OWNER)
    return os.environ['GITHUB_SHA'],int(os.environ['GITHUB_RUN_ID'])
def check_run(r,head,path):
    need(r['head_sha']==head and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]==path)
def discover(read,head,path,deadline):
    while time.time()<deadline:
        data=read('actions/runs?head_sha='+head+'&event=push&per_page=100')
        rows=[r for r in data['workflow_runs'] if r['path'].split('@',1)[0]==path and r['head_sha']==head and r['head_branch']==BRANCH]
        need(len(rows)<=1)
        if rows:
            r=read('actions/runs/'+str(rows[0]['id']));check_run(r,head,path);return r
        time.sleep(2)
    raise TimeoutError('counterpart run unavailable')
def artifact(read,head,rid,name,member,deadline):
    while time.time()<deadline:
        rows=read('actions/runs/'+str(rid)+'/artifacts?per_page=100')['artifacts']
        a=[x for x in rows if x['name']==name]
        need(len(a)<=1)
        if a:
            x=read('actions/artifacts/'+str(a[0]['id']));w=x['workflow_run']
            need(x['expired'] is False and x['name']==name and w['id']==rid and w['repository_id']==w['head_repository_id']==REPO and w['head_sha']==head and w['head_branch']==BRANCH)
            raw=read('actions/artifacts/'+str(x['id'])+'/zip',True)
            need(0<len(raw)<=65536 and len(raw)==x['size_in_bytes'] and 'sha256:'+hashlib.sha256(raw).hexdigest()==x['digest'])
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                need(z.namelist()==[member] and 0<z.getinfo(member).file_size<=8192 and z.testzip() is None)
                d=json.loads(z.read(member),object_pairs_hook=unique)
            return d,{'artifact_id':x['id'],'archive_sha256':hashlib.sha256(raw).hexdigest()}
        time.sleep(2)
    raise TimeoutError('counterpart artifact unavailable')
def arm():
    head,rid=scope();read=reader();own=read('actions/runs/'+str(rid));check_run(own,head,SECONDARY)
    primary=discover(read,head,PRIMARY,time.time()+75);need(primary['id']!=rid)
    d={'classification':'SYNTHETIC_WATCHDOG_ARMED','authority':'NONE','provider_mutations':False,'production_admission':False,'head':head,'primary_run_id':primary['id'],'watchdog_run_id':rid,'expires':int(time.time())+120}
    write('watchdog-armed.json',d);print('SYNTHETIC_WATCHDOG_ARMED_RUN='+str(rid),flush=True)
def primary():
    head,rid=scope();read=reader();own=read('actions/runs/'+str(rid));check_run(own,head,PRIMARY)
    secondary=discover(read,head,SECONDARY,time.time()+75);wid=secondary['id'];need(wid!=rid)
    a,ref=artifact(read,head,wid,'watchdog-armed-'+str(wid),'watchdog-armed.json',time.time()+75)
    need(a=={'classification':'SYNTHETIC_WATCHDOG_ARMED','authority':'NONE','provider_mutations':False,'production_admission':False,'head':head,'primary_run_id':rid,'watchdog_run_id':wid,'expires':a['expires']} and type(a['expires']) is int and time.time()<a['expires']<=time.time()+120)
    current=read('actions/runs/'+str(wid));check_run(current,head,SECONDARY);need(current['status']=='in_progress')
    d={**a,'classification':'SYNTHETIC_PRIMARY_OPEN_MARKER','arm':ref}
    write('primary-opened.json',d);print('ACTUAL_ARM_ARTIFACT_READ_WHILE_SEPARATE_WATCHDOG_RUN_ACTIVE',flush=True)
def observe():
    head,rid=scope();read=reader()
    a=json.loads((pathlib.Path(os.environ['RUNNER_TEMP'])/'watchdog-armed.json').read_text(),object_pairs_hook=unique)
    need(a['head']==head and a['watchdog_run_id']==rid and a['classification']=='SYNTHETIC_WATCHDOG_ARMED')
    p=a['primary_run_id'];opened,ref=artifact(read,head,p,'primary-opened-'+str(p),'primary-opened.json',a['expires'])
    arm,armref=artifact(read,head,rid,'watchdog-armed-'+str(rid),'watchdog-armed.json',a['expires'])
    need(arm==a and opened=={**a,'classification':'SYNTHETIC_PRIMARY_OPEN_MARKER','arm':armref})
    while time.time()<a['expires']:
        run=read('actions/runs/'+str(p));check_run(run,head,PRIMARY)
        if run['status']=='completed':break
        time.sleep(2)
    need(run['status']=='completed' and run['conclusion']=='failure')
    jobs=read('actions/runs/'+str(p)+'/jobs?per_page=100');need(jobs['total_count']==1 and len(jobs['jobs'])==1)
    j=jobs['jobs'][0];need(j['run_id']==p and j['head_sha']==head and j['conclusion']=='failure')
    for name,outcome in [('Authenticate separate watchdog arm while it is active','success'),('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','success'),('Intentionally terminate primary shell by SIGKILL','failure')]:
        s=[x for x in j['steps'] if x['name']==name];need(len(s)==1 and s[0]['conclusion']==outcome)
    # This is only a runner coordination test. No shared Cloudflare state exists.
    remaining=a['expires']-time.time()
    if remaining>0:time.sleep(remaining)
    need(time.time()>=a['expires'])
    write('watchdog-result.json',{'classification':'SYNTHETIC_SEPARATE_GITHUB_RUN_SURVIVED_PRIMARY_FAILURE','authority':'NONE','provider_mutations':False,'production_admission':False,'provider_closure_verified':False,'head':head,'primary_run_id':p,'watchdog_run_id':rid,'primary_job_id':j['id'],'arm':armref,'primary_marker':ref,'deadline':a['expires']})
    print('ACTUAL_SEPARATE_GITHUB_RUN_ARM_HANDOFF_AND_PRIMARY_FAILURE_OBSERVED_NO_PROVIDER_ACTION',flush=True)
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('arm','primary','observe'))
        {'arm':arm,'primary':primary,'observe':observe}[sys.argv[1]]()
    except BaseException as e:
        print('WATCHDOG_RUNNER_FIXTURE_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
