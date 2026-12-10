"""Authenticate live watchdog arm evidence before allowing a primary to proceed.

Expected head and full lease must be independently authenticated by the caller.
The reader is GET-only and bound to the repository for the selected side.
Neither a synthetic fixture nor a completed/cancelled watchdog is accepted.
This verifier cannot open or close ingress.
"""
import hashlib,io,json,re,zipfile
from rollback_baseline import uuid
from probe_receipt import unique

OWNER=285482095
SIDES={
    'origin':(1464287806,'engineering/revenue-intelligence-v2','push','.github/workflows/revenue-origin-preview-watchdog-live.yml'),
    'edge':(1356837528,'main','workflow_dispatch','.github/workflows/revenue-v2-edge-preview-watchdog-live.yml'),
}
def need(ok):
    if not ok:raise ValueError('WATCHDOG_ARM_UNVERIFIED')
def pin(v,n):return isinstance(v,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',v) is not None

def verify_arm(read,expected,now,*,during_window=False):
    try:return _verify(read,expected,now,during_window)
    except (KeyError,TypeError,AttributeError,OverflowError,OSError,RuntimeError,zipfile.BadZipFile):
        raise ValueError('WATCHDOG_ARM_UNVERIFIED') from None

def _verify(read,e,now,during_window):
    need(isinstance(e,dict) and set(e)=={'head','artifact_id','lease'} and pin(e['head'],40) and type(e['artifact_id']) is int and e['artifact_id']>0)
    l=e['lease']
    need(isinstance(l,dict) and set(l)=={'action','side','role','active_version','candidate_version','deployment_id','history','primary_run_id','watchdog_run_id','scope_sha256','not_before','expires'})
    side,role=l['side'],l['role']
    need(l['action']=='WATCH_CLOSURE_ONLY' and side in SIDES and role in ('issuer','resource'))
    need(all(uuid(l[k]) for k in ('active_version','candidate_version','deployment_id')) and l['active_version']!=l['candidate_version'])
    history=l['history'];need(isinstance(history,list) and 2<=len(history)<=8 and all(uuid(v) for v in history) and len(history)==len(set(history)) and {l['active_version'],l['candidate_version']}<=set(history))
    if side=='origin':need(len(history)==2)
    p,rid=l['primary_run_id'],l['watchdog_run_id']
    need(all(type(v) is int and v>0 for v in (p,rid)) and p!=rid and pin(l['scope_sha256'],64))
    start,end=l['not_before'],l['expires']
    need(type(during_window) is bool and all(type(v) is int for v in (now,start,end)) and 1000000000<=start<end and 1000000000<=now<end<=now+1800 and end-start<=300)
    need(start<=now if during_window else now<start)
    repo,branch,event,path=SIDES[side];head,aid=e['head'],e['artifact_id']
    def active():
        r=read('actions/runs/'+str(rid))
        need(r['id']==rid and r['head_sha']==head and r['head_branch']==branch and r['event']==event and type(r['run_attempt']) is int and r['run_attempt']==1 and r['status']=='in_progress' and r['conclusion'] is None and r['repository']['id']==r['head_repository']['id']==repo and r['actor']['id']==r['triggering_actor']['id']==OWNER and r['path'].split('@',1)[0]==path)
        js=read('actions/runs/'+str(rid)+'/jobs?per_page=100')
        need(js['total_count']==1 and len(js['jobs'])==1)
        j=js['jobs'][0];need(j['name']=='owner-watchdog' and j['run_id']==rid and j['head_sha']==head and j['status']=='in_progress' and j['conclusion'] is None)
        for name,status,conclusion in (
            ('Authenticate reviewed closure lease and staged candidate','completed','success'),
            ('Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f','completed','success'),
            ('Watch expiry and close preview only','in_progress',None)):
            s=[v for v in j['steps'] if v['name']==name]
            need(len(s)==1 and s[0]['status']==status and s[0]['conclusion']==conclusion)
        return j['id']
    job=active()
    a=read('actions/artifacts/'+str(aid));w=a['workflow_run']
    need(a['id']==aid and a['name']=='revenue-watchdog-armed-'+str(rid)+'-'+side+'-'+role and a['expired'] is False and w['id']==rid and w['repository_id']==w['head_repository_id']==repo and w['head_sha']==head and w['head_branch']==branch)
    raw=read('actions/artifacts/'+str(aid)+'/zip',True)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536 and len(raw)==a['size_in_bytes'] and a['digest']=='sha256:'+hashlib.sha256(raw).hexdigest())
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==['watchdog-armed.json'] and 0<z.getinfo('watchdog-armed.json').file_size<=16384 and not z.getinfo('watchdog-armed.json').flag_bits&1 and z.testzip() is None)
        d=json.loads(z.read('watchdog-armed.json'),object_pairs_hook=unique)
    need(d=={'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':head,'lease':l,'ingress_closed':True,'provider_mutations':False} and d['production_admission'] is False and d['ingress_closed'] is True and d['provider_mutations'] is False)
    need(active()==job)
    return {'side':side,'role':role,'watchdog_run_id':rid,'artifact_id':aid,'scope_sha256':l['scope_sha256'],'expires':end,'authority':'NONE'}
