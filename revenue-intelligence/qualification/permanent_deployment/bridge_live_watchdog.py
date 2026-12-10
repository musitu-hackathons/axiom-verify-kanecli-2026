"""Live watchdog integration: exact two-repository receipts and durable local arm.
No preview opening or active deployment authority.
"""
import hashlib,io,json,os,pathlib,re,zipfile
from bridge_version_plan import canonical
from bridge_origin_preflight import POINTERS
from bridge_preview_watchdog import validate_lease
from probe_receipt import unique
from rollback_baseline import uuid

def need(ok):
    if not ok:raise ValueError('LIVE_WATCHDOG_UNVERIFIED')
def pin(v,n):return isinstance(v,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',v) is not None
def sha(v):return hashlib.sha256(v).hexdigest()
def stage_pair(read_origin,read_edge,refs,now,authenticate_origin,edge_plan_digest,reviewed_edge,edge_baseline):
    need(isinstance(refs,dict) and set(refs)=={'origin_head','origin_run_id','origin_artifact_id','edge_head','edge_executor_pr','edge_run_id','edge_artifact_id'})
    need(all(pin(refs[k],40) for k in ('origin_head','edge_head')) and all(type(refs[k]) is int and refs[k]>0 for k in ('origin_run_id','origin_artifact_id','edge_executor_pr','edge_run_id','edge_artifact_id')))
    need(reviewed_edge(refs['edge_executor_pr'],refs['edge_head']))
    o=authenticate_origin(read_origin,refs['origin_head'],refs['origin_run_id'],refs['origin_artifact_id'],now)
    role=o['role'];s=o['scope'];need(role in ('issuer','resource') and o['authority']=='NONE' and o['origin_active_version']==POINTERS[role]['version_id'] and now<s['not_before'])
    need(o['origin_activation_head']==refs['origin_head'] and o['origin_run_id']==refs['origin_run_id'] and o['origin_artifact_id']==refs['origin_artifact_id'])
    base=edge_baseline(role);need(uuid(base['version_id']) and uuid(base['deployment_id']) and isinstance(base['history'],list) and len(base['history'])==len(set(base['history'])) and base['version_id'] in base['history'] and all(uuid(v) for v in base['history']))
    h,rid,aid=refs['edge_head'],refs['edge_run_id'],refs['edge_artifact_id']
    r=read_edge('actions/runs/'+str(rid))
    need(r['id']==rid and r['head_sha']==h and r['head_branch']=='main' and r['event']=='workflow_dispatch' and type(r['run_attempt']) is int and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==r['head_repository']['id']==1356837528 and r['actor']['id']==r['triggering_actor']['id']==285482095 and r['path'].split('@',1)[0]=='.github/workflows/revenue-v2-edge-stage-live.yml')
    j=read_edge('actions/runs/'+str(rid)+'/jobs?per_page=100');need(j['total_count']==1 and len(j['jobs'])==1)
    v=j['jobs'][0];need(v['name']=='owner-stage' and v['run_id']==rid and v['head_sha']==h and v['status']=='completed' and v['conclusion']=='success')
    for name in ('Authenticate protected owner first dispatch and exact origin artifact','Stage one exact closed edge candidate without deployment','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        rows=[x for x in v['steps'] if x['name']==name];need(len(rows)==1 and rows[0]['conclusion']=='success')
    a=read_edge('actions/artifacts/'+str(aid));w=a['workflow_run']
    need(a['id']==aid and a['name']=='revenue-edge-stage-'+str(rid) and a['expired'] is False and w['id']==rid and w['repository_id']==w['head_repository_id']==1356837528 and w['head_sha']==h and w['head_branch']=='main')
    raw=read_edge('actions/artifacts/'+str(aid)+'/zip',True)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536 and len(raw)==a['size_in_bytes'] and a['digest']=='sha256:'+sha(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==['edge-stage-result.json'] and 0<z.getinfo('edge-stage-result.json').file_size<=16384 and not z.getinfo('edge-stage-result.json').flag_bits&1 and z.testzip() is None)
        e=json.loads(z.read('edge-stage-result.json'),object_pairs_hook=unique)
    need(isinstance(e,dict) and set(e)=={'classification','authority','production_admission','role','scope','active_version','origin_candidate_version','candidate_version','plan_sha256','preview_url','ingress_closed','head','run_id','origin_artifact_id','origin_activation_head'})
    cv=e['candidate_version'];need(uuid(cv) and cv not in base['history'])
    need(e=={'classification':'EDGE_CANDIDATE_STAGED_CLOSED','authority':'NONE','production_admission':False,'role':role,'scope':s,'active_version':base['version_id'],'origin_candidate_version':o['candidate_version'],'candidate_version':cv,'plan_sha256':edge_plan_digest(o),'preview_url':'https://'+cv[:8]+'-musitu-revenue-v2-'+role+'-edge.mft-education-nexus-93f395f5.workers.dev','ingress_closed':True,'head':h,'run_id':rid,'origin_artifact_id':refs['origin_artifact_id'],'origin_activation_head':refs['origin_head']} and e['production_admission'] is False and e['ingress_closed'] is True)
    return {'origin':o,'edge':e,'edge_baseline':base}
def lease_for(pair,side,primary_run,watchdog_run):
    need(side in ('origin','edge'))
    o,e=pair['origin'],pair['edge'];s=o['scope'];role=o['role']
    need(s==e['scope'] and role==e['role'])
    if side=='origin':
        base=POINTERS[role];cv=o['candidate_version'];history=[base['version_id'],cv]
    else:
        base=pair['edge_baseline'];cv=e['candidate_version'];history=base['history']+[cv]
    l={'action':'WATCH_CLOSURE_ONLY','side':side,'role':role,'active_version':base['version_id'],'candidate_version':cv,'deployment_id':base['deployment_id'],'history':sorted(history),'primary_run_id':primary_run,'watchdog_run_id':watchdog_run,'scope_sha256':sha(canonical(s).encode()),'not_before':s['not_before'],'expires':s['expires']}
    validate_lease(l,s['not_before']-1,watchdog_run);return l
def write_new(path,d):
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW
    try:
        fd=os.open(path,flags,0o600)
        with os.fdopen(fd,'w') as f:
            f.write(canonical(d)+'\n');f.flush();os.fsync(f.fileno())
    except OSError:raise ValueError('WATCHDOG_LOCAL_STATE_UNVERIFIED') from None
def arm_local(api,lease,head,clock,root):
    need(pin(head,40) and api.side==lease['side'] and api.role==lease['role'])
    rid=lease['watchdog_run_id'];validate_lease(lease,clock(),rid)
    need(not (root/'armed-local.json').exists() and not (root/'watchdog-armed.json').exists())
    api.verify_staged(lease)
    now=clock();validate_lease(lease,now,rid)
    doc={'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':head,'lease':lease,'ingress_closed':True,'provider_mutations':False}
    write_new(root/'armed-local.json',{'head':head,'lease':lease,'armed_at':now,'document_sha256':sha(canonical(doc).encode())})
    write_new(root/'watchdog-armed.json',doc);return doc
def resume_local(api,lease,head,clock,sleep,root,watch_armed):
    local=root/'armed-local.json';public=root/'watchdog-armed.json'
    need(local.is_file() and not local.is_symlink() and public.is_file() and not public.is_symlink())
    need(local.stat().st_mode&0o777==0o600 and public.stat().st_mode&0o777==0o600)
    a=json.loads(local.read_text(),object_pairs_hook=unique);d=json.loads(public.read_text(),object_pairs_hook=unique)
    need(set(a)=={'head','lease','armed_at','document_sha256'} and a['head']==head and a['lease']==lease and a['document_sha256']==sha(canonical(d).encode()))
    need(d=={'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':head,'lease':lease,'ingress_closed':True,'provider_mutations':False})
    rid=lease['watchdog_run_id'];validate_lease(lease,a['armed_at'],rid)
    # Consume before close: ambiguous mutation is reconciled by exact readback,
    # never a second automatic POST.
    write_new(root/'close-consumed.json',{'head':head,'run_id':rid,'arm_sha256':a['document_sha256']})
    observations=[]
    def record(row):observations.append(row)
    result=watch_armed(api,lease,rid,a['armed_at'],clock,sleep,record)
    write_new(root/'watchdog-result.json',{**result,'head':head,'lease':lease,'observations':observations})
    return result
