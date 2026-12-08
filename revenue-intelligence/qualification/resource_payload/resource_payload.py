"""Exact nondeployable resource and backend package; no provider operations."""
import base64,hashlib,io,json,stat,zipfile
from pathlib import PurePosixPath
from handoff import SPKI_PREFIX,pin
from origin_handoff import DB
MODULES={'bridge.mjs':'fe1b1ec5eee5b822b3e7a5698ee0e6a1896c3d38','entrypoints.mjs':'255e81e7ca94759aad3c1004993e834938d8dbc6','resource_origin_worker.mjs':'6859028f3460d5fd33238fd26a63fdde1baad3fd'}
ARCHIVE='8f860b9312494e82be87816760725e6b239b88e63dadd2c6479e2ebb61286ac4'
MANIFEST='ddc73c8598b0b48bd32ffe64fde364a04b4a647bce75d5f575dca6a727b9e5db'
BACKEND='musitu-revenue-v2-resource-backend'
def require(ok):
    if not ok:raise ValueError('RESOURCE_PAYLOAD_UNVERIFIED')
def sha(b):return hashlib.sha256(b).hexdigest()
def build(observed,expected,raw,modules):
    try:
        require(isinstance(expected,dict) and set(expected)=={'run_id','artifact_id','head_sha','archive_sha256','manifest_sha256','role_pins'})
        require(isinstance(observed,dict) and set(observed)=={'classification','receipt','disabled_preflight','independent_pin_approval'})
        require(observed['classification']=='OBSERVED_PUBLIC_CUSTODY_NOT_DEPLOYMENT_AUTHORITY' and observed['independent_pin_approval'] is False and observed['receipt']==expected)
        pins=expected['role_pins']
        require(isinstance(pins,dict) and set(pins)=={'issuer','resource'} and all(pin(v) for v in pins.values()) and len(set(pins.values()))==2 and pin(expected['manifest_sha256']))
        p=observed['disabled_preflight']
        require(set(p)=={'authority','production_admission','deployable','handoff_sha256','origins'} and p['authority']=='NONE' and p['production_admission'] is False and p['deployable'] is False and p['handoff_sha256']==expected['manifest_sha256'])
        require(set(p['origins'])=={'issuer','resource'})
        r=p['origins']['resource']
        require(set(r)=={'worker','main_module','workers_dev','previews_enabled','bindings'} and r['worker']=='musitu-revenue-v2-resource-origin' and r['main_module']=='resource_origin_worker.mjs' and r['workers_dev'] is False and r['previews_enabled'] is False)
        rows=r['bindings'];require(isinstance(rows,list) and len(rows)==8)
        by={x['name']:x for x in rows};require(len(by)==8)
        b64=by['BRIDGE_VERIFY_SPKI_B64']['text'];require(isinstance(b64,str) and len(b64)==60)
        der=base64.b64decode(b64,validate=True)
        require(len(der)==44 and der.startswith(SPKI_PREFIX) and base64.b64encode(der).decode()==b64 and sha(der)==pins['resource'])
        values={'BRIDGE_ENABLED':'false','BRIDGE_ROLE':'resource','BRIDGE_PUBLIC_ORIGIN':'https://revenue-v2-stage.mftintelligence.com','BRIDGE_UPSTREAM_ORIGIN':'https://musitu-revenue-v2-resource-origin.musitu-revenue-intelligence.workers.dev','BRIDGE_VERIFY_SPKI_B64':b64,'BRIDGE_VERIFY_SPKI_SHA256':pins['resource']}
        bindings=[{'name':k,'type':'plain_text','text':v} for k,v in values.items()]+[{'name':'REVENUE_BRIDGE_DB','type':'d1','id':DB},{'name':'MCP_BACKEND','type':'service','service':BACKEND}]
        require(by=={b['name']:b for b in bindings})
        require(isinstance(modules,dict) and set(modules)==set(MODULES))
        for n,b in modules.items():
            require(isinstance(b,bytes) and 0<len(b)<=1000000 and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==MODULES[n])
        require(isinstance(raw,bytes) and len(raw)==188981 and sha(raw)==ARCHIVE)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist();require(len(infos)==90 and sum(i.file_size for i in infos)<=2000000)
            names=[]
            for i in infos:
                n=i.filename;pp=PurePosixPath(n)
                require(not i.is_dir() and not i.flag_bits&1 and not pp.is_absolute() and '..' not in pp.parts and str(pp)==n and '\\' not in n and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG))
                names.append(n)
            require(len(set(names))==len(names))
            m=z.read('BUILD-SHA256.json');require(sha(m)==MANIFEST)
            manifest=json.loads(m);require(isinstance(manifest,dict) and len(manifest)==89 and set(names)==set(manifest)|{'BUILD-SHA256.json'})
            require(all(pin(h) and sha(z.read(n))==h for n,h in manifest.items()))
            require(z.testzip() is None)
            files={'origin/'+n:b for n,b in modules.items()}
            oauth=[n for n in manifest if n.startswith('oauth/')]
            require(len(oauth)==41 and 'oauth/cloudflare_oauth_gateway.py' in oauth)
            for n in oauth:
                require(not any(x.startswith('test_') or x in ('tests','oauth_probe.py','resource_probe.py','runtime_probe.py','gateway_probe.py') for x in PurePosixPath(n).parts))
                files['backend/'+n.removeprefix('oauth/')]=z.read(n)
            cfg=z.read('locks/oauth.wrangler.toml')
            old=b'name = "musitu-revenue-oauth-staging"'
            new=b'name = "musitu-revenue-v2-resource-backend"'
            expected_cfg=b'name = "musitu-revenue-oauth-staging"\nmain = "cloudflare_oauth_gateway.py"\ncompatibility_date = "2026-09-04"\ncompatibility_flags = ["python_workers"]\nworkers_dev = false\npreview_urls = false\n[[durable_objects.bindings]]\nname = "REVIEW_STATE"\nclass_name = "TenantReviewState"\n[[migrations]]\ntag = "v1"\nnew_sqlite_classes = ["TenantReviewState"]\n'
            require(cfg==expected_cfg and cfg.count(old)==1)
            files['backend/wrangler.toml']=cfg.replace(old,new)
            for n in ('locks/package.json','locks/package-lock.json','locks/pyproject.toml','locks/uv.lock','locks/osv-results.json','locks/resolved-dependency-inventory.json'):
                files[n]=z.read(n)
        out={'authority':'NONE','deployable':False,'production_admission':False,'resource_worker':r['worker'],'backend_worker':BACKEND,
             'expected_ingress':{'enabled':False,'previews_enabled':False},'resource_metadata':{'main_module':r['main_module'],'compatibility_date':'2026-09-04','bindings':bindings},
             'custody_receipt':expected,'locked_build_archive_sha256':ARCHIVE,'locked_build_manifest_sha256':MANIFEST,
             'files_sha256':{n:sha(b) for n,b in sorted(files.items())},
             'credentials_provisioned':False,'required_before_deployment':['independent_pin_inspection','verified_free_capacity','intended_account_create_only_probe','independent_deployment_review','independent_witness_and_backend_policy_before_admission']}
        return out,files
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError,zipfile.BadZipFile,RuntimeError,OSError,NotImplementedError):
        raise ValueError('RESOURCE_PAYLOAD_UNVERIFIED') from None
