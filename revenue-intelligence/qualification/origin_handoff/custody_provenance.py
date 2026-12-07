"""Bind a reviewed public handoff to exact GitHub custody evidence.

verify_receipt checks structure and identity, not the authenticity of caller
supplied metadata or independent approval. Callers must obtain metadata through
the authenticated GitHub API and independently establish the approved pins.
The output has no deployment or customer-admission authority.
"""
import datetime
import hashlib
import io
import re
import stat
import zipfile
from handoff import validate, pin

REPOSITORY=1356837528
OWNER=285482095
APPROVED_HEAD='858b274c4a7dc668512b558ceaefa8d0494533f5'
WORKFLOW='.github/workflows/revenue-v2-edge-key-custody.yml'
MEMBER='PUBLIC-KEY-HANDOFF.json'
MAX_ARCHIVE=32768
MAX_MEMBER=8192
APPROVAL_FIELDS={'run_id','artifact_id','head_sha','archive_sha256','manifest_sha256','role_pins'}

def require(ok):
    if not ok:raise ValueError('CUSTODY_PROVENANCE_UNVERIFIED')

def identifier(value):
    return type(value) is int and 0<value<10**20

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def verify_receipt(run,jobs,artifact,archive,approval):
    try:
        require(isinstance(approval,dict) and set(approval)==APPROVAL_FIELDS)
        rid,aid,head=approval['run_id'],approval['artifact_id'],approval['head_sha']
        require(identifier(rid) and identifier(aid) and head==APPROVED_HEAD)
        require(pin(approval['archive_sha256']) and pin(approval['manifest_sha256']))
        require(isinstance(archive,bytes) and 0<len(archive)<=MAX_ARCHIVE)
        require(sha(archive)==approval['archive_sha256'])
        require(type(run['id']) is int and run['id']==rid and run['head_sha']==head)
        require(run['head_branch']=='main' and run['event']=='workflow_dispatch')
        require(run['repository']['id']==REPOSITORY and run['head_repository']['id']==REPOSITORY)
        require(run['actor']['id']==OWNER and run['triggering_actor']['id']==OWNER)
        require(type(run['run_attempt']) is int and run['run_attempt']==1)
        require(run['status']=='completed' and run['conclusion']=='success')
        require(isinstance(run['path'],str) and run['path'].split('@',1)[0]==WORKFLOW)
        require(jobs['total_count']==1 and isinstance(jobs['jobs'],list) and len(jobs['jobs'])==1)
        job=jobs['jobs'][0]
        require(identifier(job['id']) and job['run_id']==rid and job['head_sha']==head)
        require(job['name']=='provision' and job['status']=='completed' and job['conclusion']=='success')
        require(type(artifact['id']) is int and artifact['id']==aid)
        require(artifact['name']==f'revenue-edge-public-key-handoff-{rid}-1')
        require(artifact['expired'] is False and artifact['size_in_bytes']==len(archive))
        require(artifact['digest']=='sha256:'+approval['archive_sha256'])
        expires=artifact['expires_at']
        require(isinstance(expires,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',expires) is not None)
        require(datetime.datetime.fromisoformat(expires.replace('Z','+00:00'))>datetime.datetime.now(datetime.timezone.utc))
        ar=artifact['workflow_run']
        require(ar['id']==rid and ar['repository_id']==REPOSITORY and ar['head_repository_id']==REPOSITORY)
        require(ar['head_branch']=='main' and ar['head_sha']==head)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            members=z.infolist()
            require(len(members)==1)
            member=members[0]
            require(member.filename==MEMBER and not member.is_dir())
            require(stat.S_IFMT(member.external_attr>>16) in (0,stat.S_IFREG))
            require(not member.flag_bits&1 and 0<member.file_size<=MAX_MEMBER)
            with z.open(member) as stream:raw=stream.read(MAX_MEMBER+1)
            require(len(raw)==member.file_size and sha(raw)==approval['manifest_sha256'])
        public=validate(raw,approval['manifest_sha256'],approval['role_pins'])
        return {'authority':'NONE','deployable':False,'production_admission':False,
                'run_id':rid,'artifact_id':aid,'head_sha':head,'public_vars':public,
                'archive_sha256':approval['archive_sha256'],
                'manifest_sha256':approval['manifest_sha256'],
                'metadata_authenticity_requires_authenticated_read':True}
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError,zipfile.BadZipFile,RuntimeError,OSError,NotImplementedError):
        raise ValueError('CUSTODY_PROVENANCE_UNVERIFIED') from None
