"""GET-only fresh permanent origin/backend baseline; no bridge activation."""
import re
from prepare import NAMES,sha
from rollback_baseline import need

def inspect(api,forms,expected):
    need(set(forms)==set(expected)==set(NAMES))
    rows=api._request(None,'inventory')
    need(isinstance(rows,list) and all(isinstance(r,dict) and isinstance(r.get('id'),str) for r in rows))
    need(len({r['id'] for r in rows})==len(rows))
    result={}
    for role in NAMES:
        own=[x for x in rows if x['id']==NAMES[role]];need(len(own)==1)
        tag=own[0]['etag'];need(isinstance(tag,str) and re.fullmatch('[A-Za-z0-9_-]{16,256}',tag))
        old=expected[role]
        pointer={k:old[k] for k in ('deployment_id','version_id')}
        need(api.pointer(role)==pointer and sha(tag.encode())==old['etag_sha256'])
        r=api.verify(role,{'name':NAMES[role],'etag':tag},*forms[role])
        need(r['verified'] is True and r['ingress_closed'] is True and r['payload_sha256']==sha(forms[role][0])==old['payload_sha256'])
        need(r['module_count']==old['module_count'] and r['sqlite_verified'] is (role=='backend'))
        need(api.pointer(role)==pointer)
        result[role]={**pointer,'etag_sha256':sha(tag.encode()),'payload_sha256':r['payload_sha256'],'module_count':r['module_count'],'ingress_closed':True}
    for role,row in result.items():need(api.pointer(role)=={k:row[k] for k in ('deployment_id','version_id')})
    need(result==expected)
    return result

# Historical deployment evidence is authenticated without replaying expired creation authority.
import json,os,pathlib,sys
from rollback_baseline import Baseline
from rollback_drill import verify_baseline,BASE_ART
from backend_recovery import owner_merged,git,REPO,OWNER,BRANCH
from live_inputs import bundle,reader,UPLOAD_ID,MANIFEST_SHA,FORMS
from probe_receipt import unique
from live_activation import write_receipt
from prepare import parse_form
REVIEW_BRANCH='review/revenue-bridge-origin-preflight-20261209'
POINTERS={
'backend':{'deployment_id':'da25df15-eeea-4220-b771-adfa2c2287ee','version_id':'b6222b01-f95d-4a9c-9f7e-a830726f52d8'},
'issuer':{'deployment_id':'165eb4e4-f08f-4bce-9eaf-62134ffb5242','version_id':'b058fbb7-39c7-45cc-85d8-214e889a8b88'},
'resource':{'deployment_id':'00e4e8db-3563-4275-acfa-d2f779aee299','version_id':'12acd139-e5aa-47f9-b39d-865b5157e33e'}}
def evidence(read):
    baseline=verify_baseline(read)
    for role,row in baseline.items():
        need(role in POINTERS)
        for key,value in POINTERS[role].items():
            observed=row.get(key)
            if observed!=value:
                valid=lambda v:isinstance(v,str) and re.fullmatch('[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',v)
                print('PINNED_POINTER_COMPARISON='+json.dumps({'role':role,'field':key,'expected':value,'observed':observed if valid(observed) else 'INVALID'},sort_keys=True),flush=True)
                raise ValueError('PINNED_POINTER_MISMATCH_'+role+'_'+key)
    print('ORIGINAL_POINTERS_PINNED',flush=True)
    manifest,forms=bundle(read('actions/artifacts/'+str(UPLOAD_ID)),read('actions/artifacts/'+str(UPLOAD_ID)+'/zip',True))
    need(set(baseline)==set(forms)==set(NAMES))
    print('EXACT_ORIGIN_UPLOAD_FORMS_AUTHENTICATED',flush=True)
    return baseline,manifest,forms
def root():return pathlib.Path(os.environ['RUNNER_TEMP'])/'bridge-origin-preflight'
def guard():
    head=os.environ['GITHUB_SHA']
    need(os.environ['GITHUB_EVENT_NAME']=='push' and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and int(os.environ['GITHUB_ACTOR_ID'])==OWNER and int(os.environ['GITHUB_RUN_ATTEMPT'])==1 and git('rev-parse','HEAD')==head)
    read=reader()
    rows=[x for x in read('commits/'+head+'/pulls') if x.get('head',{}).get('ref')==REVIEW_BRANCH and x.get('base',{}).get('ref')==BRANCH];need(len(rows)==1)
    pr=read('pulls/'+str(rows[0]['number']));need(owner_merged(pr,pr['number'],pr['head']['sha'],head,REVIEW_BRANCH))
    baseline,manifest,forms=evidence(read);d=root();d.mkdir(mode=0o700)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();need(sha(raw)==MANIFEST_SHA)
    (d/'manifest.json').write_bytes(raw)
    for role,(body,_) in forms.items():(d/(role+'.bin')).write_bytes(body)
    write_receipt(d/'guard.json',{'head':head,'baseline_artifact':BASE_ART,'upload_artifact':UPLOAD_ID,'baseline':baseline})
def live():
    d=root();head=os.environ['GITHUB_SHA'];g=json.loads((d/'guard.json').read_text(),object_pairs_hook=unique)
    need(g['head']==head and g['baseline_artifact']==BASE_ART and g['upload_artifact']==UPLOAD_ID)
    baseline=g['baseline'];need(set(baseline)==set(NAMES) and all({k:v[k] for k in POINTERS[r]}==POINTERS[r] for r,v in baseline.items()))
    raw=(d/'manifest.json').read_bytes();need(sha(raw)==MANIFEST_SHA);m=json.loads(raw,object_pairs_hook=unique)
    forms={}
    for role,(size,digest,count) in FORMS.items():
        body=(d/(role+'.bin')).read_bytes();ct=m['workers'][role]['content_type'];need(len(body)==size and sha(body)==digest and len(parse_form(body,ct))==count);forms[role]=(body,ct)
    out=pathlib.Path(os.environ['RUNNER_TEMP'])/'bridge-origin-preflight-result.json'
    state={'classification':'PARTIAL_OR_UNVERIFIED','authority':'NONE','production_admission':False,'provider_mutations':False,'head':head,'baseline_artifact':BASE_ART,'upload_artifact':UPLOAD_ID,'roles':{}}
    write_receipt(out,state)
    state['roles']=inspect(Baseline(os.environ['CF_ACCOUNT'],os.environ['CF_TOKEN'],forms),forms,baseline)
    state['classification']='THREE_PERMANENT_ORIGINS_CURRENT_EXACT_DISABLED_VERIFIED';write_receipt(out,state)
    print(state['classification'],flush=True)
if __name__=='__main__':
    try:
        need(len(sys.argv)==2 and sys.argv[1] in ('receipt','guard','live'))
        {'receipt':lambda:evidence(reader()),'guard':guard,'live':live}[sys.argv[1]]()
    except Exception as e:
        import traceback
        print('ORIGIN_PREFLIGHT_STOP='+type(e).__name__,flush=True)
        print('ORIGIN_PREFLIGHT_FRAME='+','.join(pathlib.Path(x.filename).stem+':'+x.name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__) if pathlib.Path(x.filename).stem in ('bridge_origin_preflight','live_inputs','prepare','rollback_drill','backend_recovery')),flush=True)
        if isinstance(e,ValueError) and re.fullmatch(r'PINNED_POINTER_MISMATCH_(issuer|resource|backend)_(deployment_id|version_id)',str(e)):print(str(e),flush=True)
        raise SystemExit(1)
