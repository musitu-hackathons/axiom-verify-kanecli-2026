"""Read-only post-interruption evidence qualification.

The caller independently authenticates the exact reviewed source, expected
staged pair and scope. This is archival evidence, not fresh provider readback
or production authority. No provider requests or writes.
"""
import datetime,hashlib,io,json,re,zipfile
from bridge_live_watchdog import lease_for,pin,need
from bridge_preview_open import bound_arms
from probe_receipt import unique

UPLOAD='Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ts(s):
    need(isinstance(s,str) and s.endswith('Z'))
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
def integer(n):return type(n) is int and n>0
def identity(side):
    return (1464287806,'engineering/revenue-intelligence-v2','push') if side=='origin' else (1356837528,'main','workflow_dispatch')
def job(read,side,rid,h,path,name,outcome):
    repo,branch,event=identity(side)
    r=read('actions/runs/'+str(rid));need(r['id']==rid and r['head_sha']==h and r['head_branch']==branch and r['event']==event and type(r['run_attempt']) is int and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']==outcome and r['repository']['id']==r['head_repository']['id']==repo and r['actor']['id']==r['triggering_actor']['id']==285482095 and r['path'].split('@',1)[0]==path)
    j=read('actions/runs/'+str(rid)+'/jobs?per_page=100');need(j['total_count']==1 and len(j['jobs'])==1)
    v=j['jobs'][0];need(integer(v['id']) and v['name']==name and v['run_id']==rid and v['head_sha']==h and v['status']=='completed' and v['conclusion']==outcome)
    return v
def step(j,name,outcome):
    rows=[x for x in j['steps'] if x['name']==name];need(len(rows)==1)
    v=rows[0];need(v['status']=='completed' and v['conclusion']==outcome)
    a,b=ts(v['started_at']),ts(v['completed_at']);need(a<=b)
    return a,b
def upload_between(j,a,b):
    rows=[s for s in j['steps'] if s['name']==UPLOAD and s['status']=='completed' and s['conclusion']=='success' and a<=ts(s['started_at'])<=ts(s['completed_at'])<=b]
    need(len(rows)==1)
def artifact(read,side,rid,h,aid,name,member):
    repo,branch,_=identity(side)
    a=read('actions/artifacts/'+str(aid));w=a['workflow_run']
    need(a['id']==aid and a['name']==name and a['expired'] is False and w['id']==rid and w['head_sha']==h and w['head_branch']==branch and w['repository_id']==w['head_repository_id']==repo)
    raw=read('actions/artifacts/'+str(aid)+'/zip',True)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536 and len(raw)==a['size_in_bytes'] and a['digest']=='sha256:'+sha(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==[member] and 0<z.getinfo(member).file_size<=16384 and not z.getinfo(member).flag_bits&1 and z.testzip() is None)
        body=z.read(member)
    return json.loads(body,object_pairs_hook=unique),sha(body),sha(raw)
def qualify(read_origin,read_edge,e,now):
    try:return _qualify(read_origin,read_edge,e,now)
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError,OSError,RuntimeError,zipfile.BadZipFile):raise ValueError('POST_INTERRUPTION_EVIDENCE_UNVERIFIED') from None
def _qualify(read_origin,read_edge,e,now):
    need(isinstance(e,dict) and set(e)=={'head','primary_run_id','signed_artifact_id','edge_open_artifact_id','refs','scope','pair','arm_refs','origin_open','closures'})
    h,rid,s,pair=e['head'],e['primary_run_id'],e['scope'],e['pair'];start,end=s['not_before'],s['expires'];role=s['role']
    need(pin(h,40) and all(integer(e[k]) for k in ('primary_run_id','signed_artifact_id','edge_open_artifact_id')) and e['refs']['edge_head']==h and role in ('issuer','resource') and pair['origin']['scope']==pair['edge']['scope']==s and type(now) is int and now>=end and 1000000000<=start<end and end-start<=300)
    ar,cr=e['arm_refs'],e['closures']
    need(isinstance(ar,list) and len(ar)==2 and all(set(a)=={'side','head','run_id','artifact_id'} and pin(a['head'],40) and integer(a['run_id']) and integer(a['artifact_id']) for a in ar) and {a['side'] for a in ar}=={'origin','edge'} and len({a['run_id'] for a in ar}|{rid})==3)
    need(isinstance(cr,list) and len(cr)==2 and all(set(a)=={'side','artifact_id'} and integer(a['artifact_id']) for a in cr) and {a['side'] for a in cr}=={'origin','edge'})
    need(len({a['artifact_id'] for a in ar+cr}|{e['signed_artifact_id'],e['edge_open_artifact_id']})==6)
    j=job(read_edge,'edge',rid,h,'.github/workflows/revenue-v2-private-bridge-coordinator-live.yml','owner-coordinator','failure')
    _,armed=step(j,'Authenticate both separate active watchdog arm receipts','success')
    oa,ob=step(j,'Open exact scoped edge preview only after both watchdog arms','success')
    pa,pb=step(j,'Execute exact one-use signed cross-account HTTPS probe','success')
    ka,kb=step(j,'Intentionally terminate primary shell by SIGKILL after signed proof','failure')
    need(armed<=oa<=ob<=pa<=pb<=ka<=kb<end and start<=pb and oa<start and pa>=start-120)
    upload_between(j,pb,ka)
    log=read_edge('actions/jobs/'+str(j['id'])+'/logs',True);need(isinstance(log,bytes) and 0<len(log)<=1000000)
    # Bound the signal evidence to the exact command group, rather than an
    # arbitrary failure elsewhere in the same job.
    lines=log.decode('utf-8').splitlines()
    matches=[i for i,x in enumerate(lines) if x.endswith('##[group]Run kill -KILL $$')]
    need(len(matches)==1)
    group=lines[matches[0]+1:]
    stop=next((i for i,x in enumerate(group) if '##[group]Run ' in x),len(group))
    errors=[x for x in group[:stop] if '##[error]Process completed with exit code ' in x]
    need(len(errors)==1 and errors[0].endswith('##[error]Process completed with exit code 137.'))
    arms=[];closures=[];leases={}
    for a in sorted(ar,key=lambda v:v['side']):
        side,wid,wh=a['side'],a['run_id'],a['head'];read=read_origin if side=='origin' else read_edge
        if side=='edge':need(wh==h)
        l=lease_for(pair,side,rid,wid);leases[side]=l
        path='.github/workflows/revenue-origin-preview-watchdog-live.yml' if side=='origin' else '.github/workflows/revenue-v2-edge-preview-watchdog-live.yml'
        v=job(read,side,wid,wh,path,'owner-watchdog','success')
        _,ab=step(v,'Authenticate reviewed closure lease and staged candidate','success')
        ca,cb=step(v,'Watch expiry and close preview only','success')
        ua,ub=step(v,'Upload exact closure result','success')
        need(ab<=ca<=armed<=ka<=kb<end<=cb<=ua<=ub<=now)
        upload_between(v,ab,ca)
        ad,_,ah=artifact(read,side,wid,wh,a['artifact_id'],'revenue-watchdog-armed-'+str(wid)+'-'+side+'-'+role,'watchdog-armed.json')
        need(ad=={'classification':'PROVIDER_WATCHDOG_ARMED_CLOSED','authority':'NONE','production_admission':False,'head':wh,'lease':l,'ingress_closed':True,'provider_mutations':False} and ad['production_admission'] is False and ad['ingress_closed'] is True and ad['provider_mutations'] is False)
        arms.append({'side':side,'role':role,'watchdog_run_id':wid,'artifact_id':a['artifact_id'],'scope_sha256':l['scope_sha256'],'expires':end,'authority':'NONE'})
        aid=next(x['artifact_id'] for x in cr if x['side']==side)
        cd,_,ch=artifact(read,side,wid,wh,aid,'revenue-watchdog-result-'+str(wid)+'-'+side+'-'+role,'watchdog-result.json')
        obs=cd['observations'];need(isinstance(obs,list) and len(obs)==2 and type(obs[1]['ambiguous_response']) is bool)
        common={'side':side,'role':role,'watchdog_run_id':wid}
        need(obs==[{'stage':'closure_attempt',**common},{'stage':'closed_verified',**common,'ambiguous_response':obs[1]['ambiguous_response']}])
        need(cd=={'classification':'WATCHDOG_CLOSURE_VERIFIED','authority':'NONE','production_admission':False,**common,'primary_run_id':rid,'scope_sha256':l['scope_sha256'],'ingress_closed':True,'head':wh,'lease':l,'observations':obs} and cd['production_admission'] is False and cd['ingress_closed'] is True)
        closures.append({'side':side,'watchdog_run_id':wid,'arm_artifact_id':a['artifact_id'],'arm_archive_sha256':ah,'closure_artifact_id':aid,'closure_archive_sha256':ch,'ambiguous_response':obs[1]['ambiguous_response']})
    l=leases['edge'];expected_arms=bound_arms(arms,l)
    op,oph,opa=artifact(read_edge,'edge',rid,h,e['edge_open_artifact_id'],'coordinator-edge-open-'+str(rid),'edge-open-result.json')
    need(op=={'classification':'SCOPED_PREVIEW_OPENED','authority':'NONE','production_admission':False,'side':'edge','role':role,'scope_sha256':l['scope_sha256'],'primary_run_id':rid,'watchdog_run_id':l['watchdog_run_id'],'candidate_version':l['candidate_version'],'active_version':l['active_version'],'preview_url':pair['edge']['preview_url'],'worker_ingress_enabled':False,'preview_ingress_enabled':True,'arms':expected_arms,'head':h,'run_id':rid} and op['worker_ingress_enabled'] is False and op['preview_ingress_enabled'] is True and op['production_admission'] is False)
    d,_,dh=artifact(read_edge,'edge',rid,h,e['signed_artifact_id'],'coordinator-signed-transport-'+str(rid),'signed-transport-result.json')
    v=200 if role=='issuer' else 503
    probe={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','role':role,'first':v,'second':v,'replay':403,'tamper':403,'unsigned':403,'production_admission':False}
    need(d=={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','authority':'NONE','production_admission':False,'head':h,'primary_run_id':rid,'refs':e['refs'],'scope':s,'arm_refs':ar,'origin_open':e['origin_open'],'edge_open_result_sha256':oph,'probe':probe} and d['production_admission'] is False and d['probe']['production_admission'] is False and all(type(d['probe'][k]) is int for k in ('first','second','replay','tamper','unsigned')))
    return {'classification':'SIGNED_AND_INTERRUPTED_CLOSURE_RECEIPTS_AUTHENTICATED','authority':'NONE','production_admission':False,'gate2':'HOLD','fresh_provider_readback_verified':False,'role':role,'primary_run_id':rid,'primary_job_id':j['id'],'signed_artifact_id':e['signed_artifact_id'],'signed_archive_sha256':dh,'edge_open_archive_sha256':opa,'closures':closures}
