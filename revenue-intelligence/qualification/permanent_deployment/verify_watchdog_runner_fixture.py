"""Read back actual retained synthetic separate-GitHub-runner evidence.
No Cloudflare use; the result can never authorize preview opening.
"""
import hashlib,io,json,zipfile
from live_inputs import reader
from probe_receipt import unique
HEAD='5d397e9dcffdc37c68a9bb5d9042cc99dcb1992b'
BRANCH='review/revenue-watchdog-runner-fixture-20261210'
REPO=1464287806
OWNER=285482095
PRIMARY=48489544540
WATCHDOG=48489544516
def need(ok):
    if not ok:raise ValueError('FIXTURE_EVIDENCE_UNVERIFIED')
def verify(read):
    jobs={}
    for rid,name,jobid,conclusion in ((PRIMARY,'primary',148956768180,'failure'),(WATCHDOG,'secondary',148956767743,'success')):
        r=read('actions/runs/'+str(rid))
        need(r['id']==rid and r['head_sha']==HEAD and r['head_branch']==BRANCH and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']==conclusion and r['repository']['id']==r['head_repository']['id']==REPO and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]=='.github/workflows/revenue-watchdog-fixture-'+name+'.yml')
        js=read('actions/runs/'+str(rid)+'/jobs?per_page=100')
        need(js['total_count']==1 and len(js['jobs'])==1)
        j=js['jobs'][0];need(j['id']==jobid and j['run_id']==rid and j['head_sha']==HEAD and j['status']=='completed' and j['conclusion']==conclusion)
        jobs[rid]=j
    for rid,steps in ((PRIMARY,{'Authenticate separate watchdog arm while it is active':'success','Intentionally terminate primary shell by SIGKILL':'failure'}),(WATCHDOG,{'Prepare separate synthetic watchdog arm':'success','Observe primary failure and survive through deadline':'success'})):
        for name,outcome in steps.items():
            rows=[s for s in jobs[rid]['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['conclusion']==outcome)
    docs={}
    for key,rid,aid,size,digest,name,member in (
        ('arm',WATCHDOG,16373762436,353,'0797766048190e16508dfd6e424963ebb814502edf2ec2e4ed2e8adb351bcc29','watchdog-armed-48489544516','watchdog-armed.json'),
        ('primary',PRIMARY,16374161161,430,'4062bd3a0fa08dde689398aef0b5f57a1dc7e0988512227a486aa1a2ac0b6c47','primary-opened-48489544540','primary-opened.json'),
        ('result',WATCHDOG,16374601153,544,'6e8ae79b6da7bf7ef92e9f71e0354f87ede146a89120f0202f4272134f01c4e3','watchdog-result-48489544516','watchdog-result.json')):
        a=read('actions/artifacts/'+str(aid));w=a['workflow_run'];need(a['id']==aid and a['name']==name and a['expired'] is False and a['size_in_bytes']==size and a['digest']=='sha256:'+digest and w['id']==rid and w['repository_id']==w['head_repository_id']==REPO and w['head_sha']==HEAD and w['head_branch']==BRANCH)
        raw=read('actions/artifacts/'+str(aid)+'/zip',True);need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            need(z.namelist()==[member] and z.getinfo(member).file_size<=8192 and z.testzip() is None)
            docs[key]=json.loads(z.read(member),object_pairs_hook=unique)
    a,p,r=docs['arm'],docs['primary'],docs['result']
    common={'authority':'NONE','provider_mutations':False,'production_admission':False,'head':HEAD,'primary_run_id':PRIMARY,'watchdog_run_id':WATCHDOG}
    armref={'artifact_id':16373762436,'archive_sha256':'0797766048190e16508dfd6e424963ebb814502edf2ec2e4ed2e8adb351bcc29'}
    primref={'artifact_id':16374161161,'archive_sha256':'4062bd3a0fa08dde689398aef0b5f57a1dc7e0988512227a486aa1a2ac0b6c47'}
    need(type(a['expires']) is int and a=={**common,'classification':'SYNTHETIC_WATCHDOG_ARMED','expires':a['expires']})
    need(p=={**a,'classification':'SYNTHETIC_PRIMARY_OPEN_MARKER','arm':armref})
    need(r=={**common,'classification':'SYNTHETIC_SEPARATE_GITHUB_RUN_SURVIVED_PRIMARY_FAILURE','provider_closure_verified':False,'primary_job_id':148956768180,'arm':armref,'primary_marker':primref,'deadline':a['expires']} and r['provider_closure_verified'] is False)
    return r
if __name__=='__main__':
    verify(reader())
    print('THREE_RETAINED_WATCHDOG_FIXTURE_ARCHIVES_AND_RUN_PROVENANCE_AUTHENTICATED_NO_PROVIDER_AUTHORITY',flush=True)
