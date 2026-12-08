"""Assemble exact reviewed disabled-first upload bodies; no provider credentials or writes."""
import base64,hashlib,io,json,os,pathlib,re,stat,urllib.error,urllib.request,zipfile
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit
R=1464287806
PINS={'issuer':'bd457aa6f051259faa6091f7b0d7db7e2cf4a041be1092179f05425314599733','resource':'08d8b7e68ed2cebd26739ea661eb7e3145a18127464fbd3bece111f488b95d53'}
DB='93133f63-804d-4749-9a5a-684b2d9a19f8'
NAMES={'backend':'musitu-revenue-v2-resource-backend','issuer':'musitu-revenue-v2-issuer-origin','resource':'musitu-revenue-v2-resource-origin'}
ARTIFACTS={
 'issuer':(16136160936,47988737952,'9b3e0a27a7b1337cbc7e2b8435bc87366f13a98f',9704,'9683f3fc9c80efd8bb9c53482ffafe07cda2b3324726e4219d357ff001743070','disabled-issuer-nondeployable.zip','b7b696f05abfdc212430a80f6cf898dd6214dccac01854b669563bcf31f67518'),
 'resource':(16152778127,48028053916,'03c37ed05806e5761b92f9c4283026bdc8cf3353',121234,'bdf2858c3ad2f34a7d98c04acd43e5e284071b387d9cae959caa29ea2d2d03c5','disabled-resource-nondeployable.zip','ef3e280e3765adb44733c12d541c94d691198e58d6bc8dca175cdb40b71a416d'),
 'backend':(16159581015,48042134375,'0111b8fb70e97ae67bf49c832f2e1da6ff488024',59695,'1cdaf2958d72061f0f43e7c85c31ae56465f651d1d9ac44ae269345367fa7fed',None,None)}
def require(ok):
    if not ok:raise ValueError('PERMANENT_UPLOAD_SET_UNVERIFIED')
def sha(b):return hashlib.sha256(b).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
def download():
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    base='https://api.github.com/repos/musitu-hackathons/axiom-verify-kanecli-2026/actions/artifacts/'
    token=os.environ['GH_TOKEN']
    def get(path,zip=False):
        req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
        try:
            with op.open(req,timeout=20) as r:require(r.status==200);raw=r.read(1000001)
        except urllib.error.HTTPError as e:
            try:
                require(zip and e.code==302)
                loc=e.headers.get('Location','');u=urlsplit(loc)
                require(u.scheme=='https' and u.hostname and not u.username and not u.password and not u.port and any(u.hostname.endswith(s) for s in ('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com')))
            finally:e.close()
            with op.open(urllib.request.Request(loc),timeout=30) as r:require(r.status==200);raw=r.read(1000001)
        require(len(raw)<=1000000)
        return raw if zip else json.loads(raw)
    result={}
    for role,(aid,rid,head,size,digest,member,inner) in ARTIFACTS.items():
        a=get(str(aid));w=a['workflow_run']
        require(a['id']==aid and a['expired'] is False and a['size_in_bytes']==size and a['digest']=='sha256:'+digest and w['id']==rid and w['repository_id']==R and w['head_repository_id']==R and w['head_sha']==head)
        raw=get(str(aid)+'/zip',True);require(len(raw)==size and sha(raw)==digest);result[role]=raw
    return result
def archive(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();require(len(infos)<=100 and sum(x.file_size for x in infos)<=4000000)
        names=[]
        for m in infos:
            p=pathlib.PurePosixPath(m.filename)
            require(not m.is_dir() and not m.flag_bits&1 and not p.is_absolute() and '..' not in p.parts and '\\' not in m.filename and str(p)==m.filename and stat.S_IFMT(m.external_attr>>16) in (0,stat.S_IFREG));names.append(m.filename)
        require(len(names)==len(set(names)) and z.testzip() is None)
        return {n:z.read(n) for n in names}
def parse_form(raw,ctype):
    require(isinstance(raw,bytes) and len(raw)<=1000000 and isinstance(ctype,str) and re.fullmatch(r'multipart/form-data; boundary=[A-Za-z0-9_-]{10,100}',ctype))
    msg=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+ctype+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+raw)
    require(msg.is_multipart() and not msg.defects);out={}
    for p in msg.iter_parts():
        n=p.get_param('name',header='content-disposition');b=p.get_payload(decode=True)
        require(isinstance(n,str) and re.fullmatch(r'[A-Za-z0-9_./+-]{1,512}',n) and n not in out and not p.defects and isinstance(b,bytes));out[n]=(p.get_content_type(),b)
    require('metadata' in out and out['metadata'][0]=='application/json')
    return out
def multipart(meta,modules):
    m=json.dumps(meta,sort_keys=True,separators=(',',':')).encode()
    boundary='musitu-disabled-'+sha(m)[:40];bb=boundary.encode()
    def part(n,typ,b,filename=False):
        require(b'\r\n--'+bb not in b)
        h=b'--'+bb+b'\r\nContent-Disposition: form-data; name="'+n.encode()+b'"'
        if filename:h+=b'; filename="'+n.encode()+b'"'
        return h+b'\r\nContent-Type: '+typ.encode()+b'\r\n\r\n'+b+b'\r\n'
    raw=part('metadata','application/json',m)
    for n,b in sorted(modules.items()):raw+=part(n,'application/javascript+module',b,True)
    raw+=b'--'+bb+b'--\r\n';ct='multipart/form-data; boundary='+boundary
    p=parse_form(raw,ct);require(p=={'metadata':('application/json',m),**{n:('application/javascript+module',b) for n,b in modules.items()}})
    return raw,ct
def bindings(role,meta):
    require(set(meta)=={'bindings','compatibility_date','main_module'} and meta['compatibility_date']=='2026-09-04' and meta['main_module']==role+'_origin_worker.mjs')
    rows=meta['bindings'];require(isinstance(rows,list) and len(rows)==8)
    by={r['name']:r for r in rows};require(len(by)==8)
    b64=by['BRIDGE_VERIFY_SPKI_B64']['text'];der=base64.b64decode(b64,validate=True);require(len(der)==44 and der[:12]==bytes.fromhex('302a300506032b6570032100') and sha(der)==PINS[role])
    values={'BRIDGE_ENABLED':'false','BRIDGE_ROLE':role,'BRIDGE_PUBLIC_ORIGIN':'https://revenue-v2-'+('auth' if role=='issuer' else 'stage')+'.mftintelligence.com','BRIDGE_UPSTREAM_ORIGIN':'https://'+NAMES[role]+'.musitu-revenue-intelligence.workers.dev','BRIDGE_VERIFY_SPKI_B64':b64,'BRIDGE_VERIFY_SPKI_SHA256':PINS[role]}
    expected=[{'name':k,'type':'plain_text','text':v} for k,v in values.items()]+[{'name':'REVENUE_BRIDGE_DB','type':'d1','id':DB}]
    expected += [{'name':'REVENUE_OAUTH_DB','type':'d1','id':DB}] if role=='issuer' else [{'name':'MCP_BACKEND','type':'service','service':NAMES['backend']}]
    require(by=={r['name']:r for r in expected})
def build(raws):
    require(set(raws)==set(ARTIFACTS));z={}
    for role,raw in raws.items():
        _,_,_,size,digest,member,inner=ARTIFACTS[role]
        require(len(raw)==size and sha(raw)==digest);a=archive(raw)
        if member:
            require(set(a)=={member} and sha(a[member])==inner);a=archive(a[member])
        z[role]=a
    forms={};manifest={}
    i=z['issuer'];r=z['resource'];b=z['backend']
    ic=json.loads(i.pop('NONDEPLOYABLE-CANDIDATE.json'));rc=json.loads(r.pop('NONDEPLOYABLE-CANDIDATE.json'))
    for c in (ic,rc):
        require(c['authority']=='NONE' and c['deployable'] is False and c['production_admission'] is False and c['expected_ingress']=={'enabled':False,'previews_enabled':False} and c['custody_receipt']['role_pins']==PINS)
    require(ic['worker']==NAMES['issuer'] and rc['resource_worker']==NAMES['resource'] and rc['backend_worker']==NAMES['backend'])
    require(ic['introspection_credentials_provisioned'] is False and rc['credentials_provisioned'] is False)
    require(set(i)=={'bridge.mjs','entrypoints.mjs','issuer.mjs','issuer_origin_worker.mjs'} and {n:sha(v) for n,v in i.items()}==ic['module_sha256'])
    require({n:sha(v) for n,v in r.items()}==rc['files_sha256'])
    rm={n.removeprefix('origin/'):v for n,v in r.items() if n.startswith('origin/')};require(set(rm)=={'bridge.mjs','entrypoints.mjs','resource_origin_worker.mjs'})
    require(i['bridge.mjs']==rm['bridge.mjs'] and i['entrypoints.mjs']==rm['entrypoints.mjs'])
    for role,meta,modules in [('issuer',ic['metadata'],i),('resource',rc['resource_metadata'],rm)]:
        bindings(role,meta);forms[role]=multipart(meta,modules)
    require(set(b)=={'first-create-candidate.bin','receipt.json','local-disabled-smoke.json'} and sha(b['receipt.json'])=='dfcf75a35aae93992526b2c2020153333483ccc32f2786292bf95796300b189c' and sha(b['local-disabled-smoke.json'])=='61b4988035d308e28cf9361b5574c30b8140cf682838026901dd303c9b246c21')
    br=json.loads(b['receipt.json']);sm=json.loads(b['local-disabled-smoke.json']);raw=b['first-create-candidate.bin'];require(sha(raw)==br['candidate_sha256']==sm['candidate_sha256']=='496d41aeda2de04d1f125c78d3d30b15a3af8baeecb1a1ae571cea3e90036d1b' and sm['http_status']==503)
    require(br['authority']=='NONE' and br['deployable'] is False and br['production_admission'] is False and br['provider_mutations'] is False)
    bp=parse_form(raw,br['content_type']);require(len(bp)==42 and set(bp)==set(br['parts']) and all(sha(v)==br['parts'][n]['sha256'] for n,(_,v) in bp.items()))
    expected={n.removeprefix('backend/'):sha(v) for n,v in r.items() if n.startswith('backend/') and n!='backend/wrangler.toml'}
    require(len(expected)==41 and {n:sha(v) for n,(_,v) in bp.items() if n!='metadata'}==expected)
    require(json.loads(bp['metadata'][1])=={'bindings':[{'class_name':'TenantReviewState','name':'REVIEW_STATE','type':'durable_object_namespace'}],'compatibility_date':'2026-09-04','compatibility_flags':['python_workers'],'main_module':'cloudflare_oauth_gateway.py','migrations':{'new_tag':'v1','steps':[{'new_sqlite_classes':['TenantReviewState']}]}})
    forms['backend']=(raw,br['content_type'])
    for role,(body,ct) in forms.items():manifest[role]={'worker':NAMES[role],'bytes':len(body),'sha256':sha(body),'content_type':ct,'parts':len(parse_form(body,ct)),'required_ingress':{'enabled':False,'previews_enabled':False},'artifact_id':ARTIFACTS[role][0]}
    result={'classification':'EXACT_THREE_PERMANENT_FIRST_CREATE_FORMS_NONDEPLOYABLE','authority':'NONE','production_admission':False,'deployable':False,'provider_mutations':False,'order':['backend','issuer','resource'],'workers':manifest,'required_before_write':['actual_intended_account_create_only_pass','independent_pin_inspection','independent_deployment_review','owner_one_shot_activation','fresh_inventory_and_name_absence'],'required_before_admission':['independent_witness_and_policy','key_possession_and_signed_https','live_mcp_and_revocation']}
    return result,forms
if __name__=='__main__':
    result,forms=build(download());out=pathlib.Path(os.environ['RUNNER_TEMP'])/'permanent-upload-set';out.mkdir()
    (out/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    for role,(raw,ct) in forms.items():(out/(role+'.bin')).write_bytes(raw)
    print('THREE_EXACT_PERMANENT_UPLOAD_FORMS_VERIFIED_NO_DEPLOYMENT',flush=True)
    for role in result['order']:print(role+' '+str(result['workers'][role]['bytes'])+' '+result['workers'][role]['sha256'],flush=True)
