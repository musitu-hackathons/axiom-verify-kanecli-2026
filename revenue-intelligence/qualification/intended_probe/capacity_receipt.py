"""Validate a read-only capacity receipt. Caller must authenticate metadata and independent review.
This module performs no provider operation and confers no write or spending authority.
"""
import datetime,hashlib,io,json,re,stat,zipfile
REPO=1464287806
OWNER=285482095
BRANCH='engineering/revenue-intelligence-v2'
WORKFLOW='.github/workflows/revenue-origin-capacity.yml'
STEPS=('Verify exact associated merged PR and independent approval before reading provider','Read exact intended-account capacity and budget posture only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f')
TRUE_FIELDS={'capacity_conservative','exact_d1_identity','exact_subdomain','all_origin_names_absent','replay_schema_exact','zero_admission_and_nonces'}
FALSE_FIELDS={'deployable','production_admission','provider_mutations'}
FIELDS=TRUE_FIELDS|FALSE_FIELDS|{'worker_count','durable_namespace_count','plan','witness_inputs_present','authority'}
def need(value):
    if not value:raise ValueError('CAPACITY_RECEIPT_UNVERIFIED')
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(v,n):return isinstance(v,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',v) is not None
def ident(v):return type(v) is int and 0<v<10**20
def stamp(v):
    need(isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',v) is not None)
    return datetime.datetime.fromisoformat(v.replace('Z','+00:00'))
def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out);out[k]=v
    return out
def verify(run,jobs,artifact,archive,expected,*,now=None):
    try:
        now=now if now is not None else datetime.datetime.now(datetime.timezone.utc)
        need(now.tzinfo is not None)
        need(isinstance(expected,dict) and set(expected)=={'run_id','job_id','artifact_id','head_sha','archive_sha256','receipt_sha256'})
        rid,jid,aid,head=(expected[k] for k in ('run_id','job_id','artifact_id','head_sha'))
        need(all(ident(v) for v in (rid,jid,aid)) and pin(head,40) and pin(expected['archive_sha256'],64) and pin(expected['receipt_sha256'],64))
        need(isinstance(archive,bytes) and 0<len(archive)<=32768 and sha(archive)==expected['archive_sha256'])
        need(type(run['id']) is int and run['id']==rid and run['head_sha']==head and run['head_branch']==BRANCH and run['event']=='push' and type(run['run_attempt']) is int and run['run_attempt']==1)
        need(run['status']=='completed' and run['conclusion']=='success' and run['repository']['id']==REPO and run['head_repository']['id']==REPO and run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER)
        need(run['path'].split('@',1)[0]==WORKFLOW and datetime.timedelta(0)<=now-stamp(run['created_at'])<=datetime.timedelta(hours=24))
        need(jobs['total_count']==2 and isinstance(jobs['jobs'],list) and len(jobs['jobs'])==2)
        by={j['name']:j for j in jobs['jobs']}
        need(set(by)=={'contract','live-readonly'})
        for j in by.values():
            need(ident(j['id']) and j['run_id']==rid and j['head_sha']==head and j['status']=='completed' and j['conclusion']=='success')
        live=by['live-readonly']
        need(live['id']==jid and by['contract']['id']!=jid and isinstance(live['steps'],list))
        for name in STEPS:
            rows=[s for s in live['steps'] if s.get('name')==name]
            need(len(rows)==1 and rows[0]['status']=='completed' and rows[0]['conclusion']=='success')
        need(type(artifact['id']) is int and artifact['id']==aid and artifact['name']=='intended-origin-capacity-'+head and artifact['expired'] is False and artifact['size_in_bytes']==len(archive) and artifact['digest']=='sha256:'+expected['archive_sha256'] and stamp(artifact['expires_at'])>now)
        ar=artifact['workflow_run']
        need(ar['id']==rid and ar['repository_id']==REPO and ar['head_repository_id']==REPO and ar['head_branch']==BRANCH and ar['head_sha']==head)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            members=z.infolist();need(len(members)==1)
            m=members[0]
            need(m.filename=='origin-capacity.json' and not m.is_dir() and not m.flag_bits&1 and stat.S_IFMT(m.external_attr>>16) in (0,stat.S_IFREG) and 0<m.file_size<=8192)
            with z.open(m) as s:raw=s.read(8193)
            need(len(raw)==m.file_size and sha(raw)==expected['receipt_sha256'])
        data=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
        need(isinstance(data,dict) and set(data)==FIELDS and data['plan']=='FREE' and data['authority']=='NONE')
        need(all(data[k] is True for k in TRUE_FIELDS) and all(data[k] is False for k in FALSE_FIELDS))
        need(type(data['witness_inputs_present']) is bool and type(data['worker_count']) is int and 0<=data['worker_count']<=96 and type(data['durable_namespace_count']) is int and 0<=data['durable_namespace_count']<=99)
        return {'classification':'FREE_CAPACITY_RECEIPT_VERIFIED_NONEXECUTING','authority':'NONE','deployable':False,'production_admission':False,'requires_fresh_read_before_provider_write':True,'remaining_worker_slots_after_probe_and_origins':100-data['worker_count']-4,'receipt':expected,'authenticated_metadata_and_independent_approval_required':True}
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError,UnicodeError,zipfile.BadZipFile,RuntimeError,OSError,NotImplementedError,RecursionError):
        raise ValueError('CAPACITY_RECEIPT_UNVERIFIED') from None
