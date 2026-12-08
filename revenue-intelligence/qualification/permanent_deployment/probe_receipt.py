"""Nonexecuting verifier for an actual successful intended-account probe.
The caller must obtain authenticated GitHub records and the exact activation file
at the activation commit, and independently establish its reviewed ancestry.
For a new scoped executor, the caller must authenticate the exact merged PR,
independent approval, policy bytes and unchanged executor before supplying the
reviewed_executor tuple. The tuple must never be derived from activation alone.
This module cannot authorize a provider write.
"""
import datetime,hashlib,io,json,re,stat,zipfile
REPO=1464287806
OWNER=285482095
BRANCH='engineering/revenue-intelligence-v2'
WORKFLOW='.github/workflows/revenue-intended-probe-activation.yml'
HEAD='e8a66e6c081fb474df3133b7ac6606d4836d5cdc'
MERGE='35cd2c9b98201bc4cce4abc18064557b0ba6a70f'
CAPACITY=16154869567
MANUAL='OWNER_ATTESTED_FREE_MANUAL_PROBE_ONLY'
FIELDS={'classification','authority','deployable','production_admission','ingress_closed','probe_name','marker_sha256','activation_sha','capacity_artifact','billing_evidence'}
STEPS=('Authenticate exact owner activation, reviews, pinned receipt and source','Fresh intended-account read and isolated create-only collision qualification','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f')
def need(ok):
    if not ok:raise ValueError('ACTUAL_PROBE_RECEIPT_UNVERIFIED')
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(v,n):return isinstance(v,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',v) is not None
def ident(v):return type(v) is int and 0<v<10**20
def stamp(v):
    need(isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',v))
    return datetime.datetime.fromisoformat(v.replace('Z','+00:00'))
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d);d[k]=v
    return d
def verify(run,jobs,artifact,archive,activation,expected,*,now,reviewed_executor=None):
    try:
        need(now.tzinfo is not None)
        need(set(expected)=={'run_id','job_id','artifact_id','activation_sha','archive_sha256','receipt_sha256','probe_name'})
        rid,jid,aid,head,name=(expected[k] for k in ('run_id','job_id','artifact_id','activation_sha','probe_name'))
        need(all(ident(x) for x in (rid,jid,aid)) and pin(head,40) and pin(expected['archive_sha256'],64) and pin(expected['receipt_sha256'],64))
        need(isinstance(name,str) and re.fullmatch(r'musitu-revenue-v2-create-probe-[a-f0-9]{24}',name))
        need(set(activation)=={'action','executor_pr','executor_head','executor_merge','probe_name','receipt_artifact','expires_at'})
        identity=(30,HEAD,MERGE)
        if reviewed_executor is not None:
            need(isinstance(reviewed_executor,tuple) and len(reviewed_executor)==3)
            number,executor_head,executor_merge=reviewed_executor
            need(type(number) is int and number>=34 and pin(executor_head,40) and pin(executor_merge,40))
            identity=reviewed_executor
        need(activation['action']=='QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY' and type(activation['executor_pr']) is int and (activation['executor_pr'],activation['executor_head'],activation['executor_merge'])==identity and activation['probe_name']==name and activation['receipt_artifact']==CAPACITY)
        created=stamp(run['created_at'])
        need(stamp('2026-12-08T10:09:36Z')<=created<stamp(activation['expires_at'])<=stamp('2026-12-09T10:09:36Z') and datetime.timedelta(0)<=now-created<=datetime.timedelta(hours=24))
        need(run['id']==rid and run['head_sha']==head and run['head_branch']==BRANCH and run['event']=='push' and type(run['run_attempt']) is int and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='success')
        need(run['repository']['id']==REPO and run['head_repository']['id']==REPO and run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER and run['path'].split('@',1)[0]==WORKFLOW)
        need(jobs['total_count']==2 and isinstance(jobs['jobs'],list) and len(jobs['jobs'])==2)
        by={j['name']:j for j in jobs['jobs']};need(set(by)=={'contract','owner-one-shot'})
        for j in by.values():need(ident(j['id']) and j['run_id']==rid and j['head_sha']==head and j['status']=='completed' and j['conclusion']=='success')
        live=by['owner-one-shot'];need(live['id']==jid and by['contract']['id']!=jid)
        for n in STEPS:
            ss=[s for s in live['steps'] if s['name']==n];need(len(ss)==1 and ss[0]['status']=='completed' and ss[0]['conclusion']=='success')
        need(isinstance(archive,bytes) and 0<len(archive)<=32768 and sha(archive)==expected['archive_sha256'])
        need(artifact['id']==aid and artifact['name']=='intended-create-only-result-'+head and artifact['expired'] is False and artifact['size_in_bytes']==len(archive) and artifact['digest']=='sha256:'+expected['archive_sha256'] and stamp(artifact['expires_at'])>now)
        wr=artifact['workflow_run'];need(wr['id']==rid and wr['repository_id']==REPO and wr['head_repository_id']==REPO and wr['head_branch']==BRANCH and wr['head_sha']==head)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            members=z.infolist();need(len(members)==1)
            m=members[0];need(m.filename=='intended-probe-result.json' and not m.is_dir() and not m.flag_bits&1 and stat.S_IFMT(m.external_attr>>16) in (0,stat.S_IFREG) and 0<m.file_size<=8192)
            with z.open(m) as stream:raw=stream.read(8193)
            need(len(raw)==m.file_size and sha(raw)==expected['receipt_sha256'])
        data=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
        need(isinstance(data,dict) and set(data)==FIELDS and data['classification']=='CREATE_ONLY_PRECONDITION_VERIFIED' and data['authority']=='NONE' and data['deployable'] is False and data['production_admission'] is False and data['ingress_closed'] is True)
        need(data['probe_name']==name and data['activation_sha']==head and pin(data['marker_sha256'],64) and data['capacity_artifact']==CAPACITY and data['billing_evidence']==MANUAL)
        return {'classification':'AUTHENTICATED_INTENDED_PROBE_RECEIPT_NONEXECUTING','authority':'NONE','deployable':False,'production_admission':False,'probe_name':name,'marker_sha256':data['marker_sha256'],'activation_sha':head,'receipt':dict(expected),'requires_fresh_provider_readback':True,'requires_separate_reviewed_activation':True}
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError,UnicodeError,zipfile.BadZipFile,RuntimeError,OSError,NotImplementedError,RecursionError):
        raise ValueError('ACTUAL_PROBE_RECEIPT_UNVERIFIED') from None
