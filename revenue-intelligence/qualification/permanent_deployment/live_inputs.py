"""Authenticate the actual successful probe and preserved permanent bytes. No provider credentials."""
import datetime,io,json,os,pathlib,subprocess,sys,urllib.error,urllib.request,zipfile
from urllib.parse import urlsplit
from prepare import archive,parse_form,sha,NoRedirect,NAMES
from probe_receipt import verify,unique
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'intended_probe'))
from activation_guard import reviewed,verify_skipped_attempt
REPO=1464287806
BRANCH='engineering/revenue-intelligence-v2'
PROBE_HEAD='9ff148ae2fb68af15d3b424c8d402f92e02db9ed'
REPAIR=(35,'9c6acf26254179061cf62355b83ef0507b81bab8','b1cf29ec78d822b247567e1aa7dce9afbb7fc027')
PROBE={'run_id':48081314989,'job_id':147529938801,'artifact_id':16176477270,'activation_sha':PROBE_HEAD,'archive_sha256':'76404a7895e9f82f56e26ad9a5f556bacc713602252a994d801af9b63453620c','receipt_sha256':'399f15523be18d85d40bc7b97ce97a791874269f9a234ef2391816ad257a9aa1','probe_name':'musitu-revenue-v2-create-probe-b1cf29ec78d822b247567e1a'}
MARKER='9723d8b8b4b40742b1de0ad57e502ea414d71b9757171e64865e0dea0bf44663'
ACT='revenue-intelligence/qualification/intended_probe/ACTIVATE-RECOVERY-ONCE.json'
UPLOAD_ID=16164167552
UPLOAD_RUN=48054074671
UPLOAD_HEAD='093a0b2f50798151acd46a67ae33e945be1f8ee7'
UPLOAD_SHA='57089e8f2c35a92cf5146b4b08dbc886428944795c65220ef2957ec8ee96265e'
MANIFEST_SHA='661ece9e2c603ddabaafd9f926d17346facaa5be6c39d059f292f4b0a0e6ecde'
FORMS={'backend':(204344,'496d41aeda2de04d1f125c78d3d30b15a3af8baeecb1a1ae571cea3e90036d1b',42),'issuer':(23718,'d1c3a27aba2e988e5147e1de39f81c334c9b63c3bf35d9f4c2df034decd4297f',5),'resource':(10383,'d35ab803ea2c7df2a9077fc7e0a2c2a8e13f12a7ff1a1052e1f2398559490b93',4)}
def need(ok):
    if not ok:raise ValueError('LIVE_PERMANENT_INPUT_UNVERIFIED')
def git(*args):return subprocess.check_output(['git',*args],stderr=subprocess.DEVNULL)
def reader():
    token=os.environ['GH_TOKEN'];need(bool(token))
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    base='https://api.github.com/repos/musitu-hackathons/axiom-verify-kanecli-2026/'
    def read(path,binary=False):
        req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
        try:
            with op.open(req,timeout=20) as res:
                need(res.status==200);data=res.read(1000001)
        except urllib.error.HTTPError as e:
            try:
                need(binary and e.code==302)
                loc=e.headers.get('Location','');u=urlsplit(loc)
                need(u.scheme=='https' and u.hostname and not u.username and not u.password and not u.port and any(u.hostname.endswith(s) for s in ('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com')))
            finally:e.close()
            with op.open(urllib.request.Request(loc),timeout=30) as res:
                need(res.status==200);data=res.read(1000001)
        need(len(data)<=1000000)
        return data if binary else json.loads(data,object_pairs_hook=unique)
    return read
def bundle(a,raw):
    need(a['id']==UPLOAD_ID and a['name']=='permanent-three-upload-forms-'+UPLOAD_HEAD and a['expired'] is False and a['size_in_bytes']==68802 and a['digest']=='sha256:'+UPLOAD_SHA)
    w=a['workflow_run'];need(w['id']==UPLOAD_RUN and w['repository_id']==REPO and w['head_repository_id']==REPO and w['head_sha']==UPLOAD_HEAD and w['head_branch']==BRANCH)
    need(isinstance(raw,bytes) and len(raw)==68802 and sha(raw)==UPLOAD_SHA)
    z=archive(raw);need(set(z)=={'receipt.json','backend.bin','issuer.bin','resource.bin'} and sha(z['receipt.json'])==MANIFEST_SHA)
    m=json.loads(z['receipt.json'],object_pairs_hook=unique)
    need(m['classification']=='EXACT_THREE_PERMANENT_FIRST_CREATE_FORMS_NONDEPLOYABLE' and m['authority']=='NONE' and m['deployable'] is False and m['production_admission'] is False and m['provider_mutations'] is False and m['order']==['backend','issuer','resource'] and set(m['workers'])==set(FORMS))
    forms={}
    for role,(size,digest,count) in FORMS.items():
        body=z[role+'.bin'];w=m['workers'][role];ct=w['content_type']
        need(w['worker']==NAMES[role] and w['bytes']==size and w['sha256']==digest and w['parts']==count and w['required_ingress']=={'enabled':False,'previews_enabled':False} and len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count)
        forms[role]=(body,ct)
    return m,forms
def inputs(read,now):
    number,head,merge=REPAIR
    need(reviewed(read('pulls/'+str(number)),read('pulls/'+str(number)+'/reviews?per_page=100'),number,head,merge,'review/revenue-probe-actions-event-repair-20261208'))
    verify_skipped_attempt(read)
    need(subprocess.run(['git','merge-base','--is-ancestor',merge,PROBE_HEAD],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    need(subprocess.run(['git','merge-base','--is-ancestor',PROBE_HEAD,'HEAD'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    need(git('diff','--name-status',PROBE_HEAD+'^',PROBE_HEAD).decode().strip()=='A\t'+ACT)
    activation=json.loads(git('show',PROBE_HEAD+':'+ACT),object_pairs_hook=unique)
    rid=PROBE['run_id'];aid=PROBE['artifact_id']
    verified=verify(read('actions/runs/'+str(rid)),read('actions/runs/'+str(rid)+'/jobs?per_page=100'),read('actions/artifacts/'+str(aid)),read('actions/artifacts/'+str(aid)+'/zip',True),activation,PROBE,now=now,reviewed_executor=REPAIR)
    need(verified['marker_sha256']==MARKER and verified['authority']=='NONE')
    run=read('actions/runs/'+str(UPLOAD_RUN))
    need(run['id']==UPLOAD_RUN and run['head_sha']==UPLOAD_HEAD and run['head_branch']==BRANCH and run['status']=='completed' and run['conclusion']=='success' and run['repository']['id']==REPO and run['head_repository']['id']==REPO)
    m,forms=bundle(read('actions/artifacts/'+str(UPLOAD_ID)),read('actions/artifacts/'+str(UPLOAD_ID)+'/zip',True))
    return verified,m,forms
if __name__=='__main__':
    try:
        result,m,forms=inputs(reader(),datetime.datetime.now(datetime.timezone.utc))
        print('ACTUAL_PROBE_AND_EXACT_IMMUTABLE_PERMANENT_INPUTS_VERIFIED_NO_WRITE',flush=True)
        for role,(body,_) in forms.items():print(role+' '+str(len(body))+' '+sha(body),flush=True)
    except Exception as e:
        print('PERMANENT_INPUT_STOP='+type(e).__name__,flush=True)
        raise SystemExit(1)
