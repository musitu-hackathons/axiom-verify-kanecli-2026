"""Credential-free exact candidate construction. No provider access or activation authority."""
import base64,hashlib,json,re
from prepare import NAMES,PINS,sha,parse_form,bindings
from live_inputs import FORMS
from probe_receipt import unique
BASE={'issuer':'38043b17-545e-4cc9-821e-0e121b74e019','resource':'29a5bf35-bad7-451f-86a3-5793948b1c9c'}
BLOBS={'bridge.mjs':'27918773f1df9ea408f5dd0e876cb3e7d5e1a8a9','entrypoints.mjs':'255e81e7ca94759aad3c1004993e834938d8dbc6','scoped_preview_probe.mjs':'7a9bef11e51835f6aae58ab4d94266ec9ae3a90d'}
def need(ok):
    if not ok:raise ValueError('BRIDGE_VERSION_PLAN_UNVERIFIED')
def scope_check(role,scope,sources):
    need(role in BASE and isinstance(scope,dict) and set(scope)=={'role','challenge_sha256','public_pin','not_before','expires'})
    need(scope['role']==role and scope['public_pin']==PINS[role] and isinstance(scope['challenge_sha256'],str) and re.fullmatch('[a-f0-9]{64}',scope['challenge_sha256']))
    start,end=scope['not_before'],scope['expires']
    need(type(start) is int and type(end) is int and 1000000000<=start<end<10000000000 and end-start<=300)
    need(isinstance(sources,dict) and set(sources)==set(BLOBS))
    for n,blob in BLOBS.items():
        v=sources[n];need(isinstance(v,bytes) and hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()==blob)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def pack(role,side,main,rows,modules):
    need(main in modules)
    return {'annotations':{'workers/message':'Expiring metadata-only bridge qualification; never deploy active','workers/tag':'revenue-bridge-preview-'+role+'-'+side},'compatibility_date':'2026-09-04','main_module':main,'bindings':rows,'modules':[{'name':n,'content_type':'application/javascript+module','content_base64':base64.b64encode(v).decode('ascii')} for n,v in sorted(modules.items())]}
def origin_plan(role,forms,scope,sources):
    scope_check(role,scope,sources)
    need(set(forms)==set(FORMS))
    raw,ct=forms[role];size,digest,count=FORMS[role]
    need(len(raw)==size and sha(raw)==digest)
    original=parse_form(raw,ct);need(len(original)==count)
    meta=json.loads(original.pop('metadata')[1],object_pairs_hook=unique);bindings(role,meta)
    main=role+'_origin_worker.mjs'
    need(set(original)==({'bridge.mjs','entrypoints.mjs',main,'issuer.mjs'} if role=='issuer' else {'bridge.mjs','entrypoints.mjs',main}))
    need(all(t=='application/javascript+module' for t,_ in original.values()))
    modules={n:v for n,(_,v) in original.items()}
    modules.update(sources)
    prefix="import issuer from './issuer.mjs';\n" if role=='issuer' else ''
    backend="r=>issuer.fetch(r,env)" if role=='issuer' else "r=>env.MCP_BACKEND.fetch(r)"
    wrapper=prefix+"import {originProbe} from './scoped_preview_probe.mjs';\nconst scope="+canonical(scope)+";\nexport default {fetch(req,env){return originProbe(req,env,scope,"+backend+");}};\n"
    modules[main]=wrapper.encode()
    return pack(role,'origin',main,meta['bindings'],modules)
def edge_plan(role,base,scope,upstream,sources):
    scope_check(role,scope,sources)
    need(base==BASE[role] and isinstance(upstream,str) and re.fullmatch(r'https://[a-f0-9]{8}-'+re.escape(NAMES[role])+r'\.musitu-revenue-intelligence\.workers\.dev',upstream))
    plain={'BRIDGE_ROLE':role,'BRIDGE_ENABLED':'false','BRIDGE_PUBLIC_ORIGIN':'https://revenue-v2-'+('auth' if role=='issuer' else 'stage')+'.mftintelligence.com','BRIDGE_UPSTREAM_ORIGIN':'https://'+NAMES[role]+'.musitu-revenue-intelligence.workers.dev','BRIDGE_CUSTODY_PIN':PINS[role]}
    rows=[{'name':n,'type':'plain_text','text':v} for n,v in plain.items()]+[{'name':'BRIDGE_SIGNING_PKCS8_B64','type':'inherit','version_id':base}]
    wrapper="import {frontProbe} from './scoped_preview_probe.mjs';\nconst scope="+canonical(scope)+";\nconst upstream="+canonical(upstream)+";\nexport default {fetch(req,env){return frontProbe(req,env,scope,upstream);}};\n"
    return pack(role,'edge','front_worker.mjs',rows,{**sources,'front_worker.mjs':wrapper.encode()})
