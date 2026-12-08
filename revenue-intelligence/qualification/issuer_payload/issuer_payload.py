"""Nondeployable candidate only. Authentic receipt acquisition is external to build()."""
import base64,hashlib
from handoff import SPKI_PREFIX,pin
from origin_handoff import DB

MODULE_BLOBS={
 'bridge.mjs':'fe1b1ec5eee5b822b3e7a5698ee0e6a1896c3d38',
 'entrypoints.mjs':'255e81e7ca94759aad3c1004993e834938d8dbc6',
 'issuer_origin_worker.mjs':'a788175ef7a2dbc6eaa5308ed88630677db47d9a',
 'issuer.mjs':'a4efe7c5f0ca28b47a39c44ce25a5b8b7569cdf0',
}
def require(ok):
    if not ok:raise ValueError('DISABLED_ISSUER_PAYLOAD_UNVERIFIED')
def build(observed,expected,modules):
    try:
        require(isinstance(expected,dict) and set(expected)=={'run_id','artifact_id','head_sha','archive_sha256','manifest_sha256','role_pins'})
        require(isinstance(observed,dict) and set(observed)=={'classification','receipt','disabled_preflight','independent_pin_approval'})
        require(observed['classification']=='OBSERVED_PUBLIC_CUSTODY_NOT_DEPLOYMENT_AUTHORITY' and observed['independent_pin_approval'] is False and observed['receipt']==expected)
        pins=expected['role_pins']
        require(isinstance(pins,dict) and set(pins)=={'issuer','resource'} and all(pin(v) for v in pins.values()) and len(set(pins.values()))==2 and pin(expected['manifest_sha256']))
        plan=observed['disabled_preflight']
        require(isinstance(plan,dict) and set(plan)=={'authority','production_admission','deployable','handoff_sha256','origins'})
        require(plan['authority']=='NONE' and plan['production_admission'] is False and plan['deployable'] is False and plan['handoff_sha256']==expected['manifest_sha256'])
        require(isinstance(plan['origins'],dict) and set(plan['origins'])=={'issuer','resource'})
        issuer=plan['origins']['issuer']
        require(isinstance(issuer,dict) and set(issuer)=={'worker','main_module','workers_dev','previews_enabled','bindings'})
        require(issuer['worker']=='musitu-revenue-v2-issuer-origin' and issuer['main_module']=='issuer_origin_worker.mjs' and issuer['workers_dev'] is False and issuer['previews_enabled'] is False)
        rows=issuer['bindings']
        require(isinstance(rows,list) and len(rows)==8)
        by_name={r['name']:r for r in rows};require(len(by_name)==8)
        der64=by_name['BRIDGE_VERIFY_SPKI_B64']['text']
        require(isinstance(der64,str) and len(der64)==60)
        der=base64.b64decode(der64,validate=True)
        require(len(der)==44 and der.startswith(SPKI_PREFIX) and base64.b64encode(der).decode()==der64 and hashlib.sha256(der).hexdigest()==pins['issuer'])
        vars={'BRIDGE_ENABLED':'false','BRIDGE_ROLE':'issuer','BRIDGE_PUBLIC_ORIGIN':'https://revenue-v2-auth.mftintelligence.com','BRIDGE_UPSTREAM_ORIGIN':'https://musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev','BRIDGE_VERIFY_SPKI_B64':der64,'BRIDGE_VERIFY_SPKI_SHA256':pins['issuer']}
        bindings=[{'name':k,'type':'plain_text','text':v} for k,v in vars.items()]+[{'name':n,'type':'d1','id':DB} for n in ('REVENUE_BRIDGE_DB','REVENUE_OAUTH_DB')]
        require(by_name=={r['name']:r for r in bindings})
        require(isinstance(modules,dict) and set(modules)==set(MODULE_BLOBS))
        for n,b in modules.items():
            require(isinstance(b,bytes) and 0<len(b)<=1000000)
            require(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==MODULE_BLOBS[n])
        return {'authority':'NONE','deployable':False,'production_admission':False,'worker':issuer['worker'],
            'expected_ingress':{'enabled':False,'previews_enabled':False},
            'metadata':{'main_module':issuer['main_module'],'compatibility_date':'2026-09-04','bindings':bindings},
            'module_sha256':{n:hashlib.sha256(b).hexdigest() for n,b in sorted(modules.items())},
            'custody_receipt':expected,
            'required_before_deployment':['independent_pin_inspection','verified_free_capacity','intended_account_create_only_probe','independent_deployment_review'],
            'introspection_credentials_provisioned':False}
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError):
        raise ValueError('DISABLED_ISSUER_PAYLOAD_UNVERIFIED') from None
