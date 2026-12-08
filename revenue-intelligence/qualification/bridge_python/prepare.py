"""Local-only integration harness; no live provider calls or production credentials."""
import base64,hashlib,json,os,pathlib,shutil,subprocess,uuid
ROOT=pathlib.Path(os.environ['GITHUB_WORKSPACE'])/'revenue-intelligence'
TMP=pathlib.Path(os.environ['RUNNER_TEMP'])
GATEWAY=TMP/'revenue-gateway'
BRIDGE=TMP/'revenue-bridge-python'
PUBLIC='https://revenue-v2-stage.mftintelligence.com'
UPSTREAM='https://musitu-revenue-v2-resource-origin.musitu-revenue-intelligence.workers.dev'
def exact(path,sha):
    b=path.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha
    return b
def change(s,old,new):
    assert s.count(old)==1,'FIXTURE_SOURCE_CHANGED'
    return s.replace(old,new)
def main():
    src=ROOT/'qualification/integrated'
    probe=exact(src/'resource_probe.py','66daa0896e9f4deb02263410379adea89c35cf06').decode()
    probe=change(probe,"if urlsplit(request.url).path=='/__synthetic_seed' and request.method=='POST':","if urlsplit(request.url).hostname=='127.0.0.1' and urlsplit(request.url).path=='/__synthetic_seed' and request.method=='POST':")
    probe=change(probe,'        return await super().fetch(LocalRequest(request))','        return await super().fetch(request)')
    (GATEWAY/'resource_probe.py').write_text(probe)
    cases=exact(src/'integrated_cases.py','27fecdc0c92121742dc59420beb959dd5d96f56c').decode()
    cases=change(cases,"    c=http.client.HTTPSConnection('127.0.0.1',8787,timeout=30,context=ssl._create_unverified_context())","    c=(http.client.HTTPSConnection('127.0.0.1',8787,timeout=30,context=ssl._create_unverified_context()) if path=='/__synthetic_seed' else http.client.HTTPConnection('127.0.0.1',8789,timeout=30))")
    (BRIDGE.parent/'bridge_integrated_cases.py').write_text(cases)
    BRIDGE.mkdir()
    key=BRIDGE/'fixture-private.pem'
    subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(key)],check=True,capture_output=True)
    priv=subprocess.check_output(['openssl','pkey','-in',str(key),'-outform','DER'])
    pub=subprocess.check_output(['openssl','pkey','-in',str(key),'-pubout','-outform','DER'])
    key.unlink()
    def b64(b):return base64.b64encode(b).decode()
    shared={'BRIDGE_ENABLED':'true','BRIDGE_ROLE':'resource','BRIDGE_PUBLIC_ORIGIN':PUBLIC,'BRIDGE_UPSTREAM_ORIGIN':UPSTREAM}
    for role,name,vars,target,service in [
        ('front','revenue-bridge-python-front',dict(shared,BRIDGE_SIGNING_PKCS8_B64=b64(priv)),PUBLIC,'revenue-bridge-python-origin'),
        ('origin','revenue-bridge-python-origin',dict(shared,BRIDGE_VERIFY_SPKI_B64=b64(pub),BRIDGE_VERIFY_SPKI_SHA256=hashlib.sha256(pub).hexdigest()),UPSTREAM,'musitu-revenue-local-oauth')]:
        root=BRIDGE/role;root.mkdir()
        source=ROOT/'qualification/cross_account'
        for n,h in [('bridge.mjs','fe1b1ec5eee5b822b3e7a5698ee0e6a1896c3d38'),('entrypoints.mjs','255e81e7ca94759aad3c1004993e834938d8dbc6')]:
            (root/n).write_bytes(exact(source/n,h))
        if role=='origin':
            (root/'resource_origin_worker.mjs').write_bytes(exact(source/'resource_origin_worker.mjs','6859028f3460d5fd33238fd26a63fdde1baad3fd'))
            imp="import handler from './resource_origin_worker.mjs';"
            call='handler.fetch(req,env)'
            binding='MCP_BACKEND'
        else:
            imp="import {frontHandler} from './entrypoints.mjs';"
            call='frontHandler(req,env,r=>env.ORIGIN.fetch(r))'
            binding='ORIGIN'
        rewrite="const u=new URL(req.url);const b=req.body?await req.arrayBuffer():undefined;req=new Request("+json.dumps(target)+"+u.pathname+u.search,{method:req.method,headers:req.headers,...(b===undefined?{}:{body:b}),redirect:'manual'});"
        (root/'entry.mjs').write_text(imp+"export default {async fetch(req,env){"+rewrite+"return "+call+"}};")
        lines=['name = '+json.dumps(name),'main = "entry.mjs"','compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]']+[k+' = '+json.dumps(v) for k,v in vars.items()]+['[[services]]','binding = '+json.dumps(binding),'service = '+json.dumps(service)]
        if role=='origin':
            lines+=['[[d1_databases]]','binding = "REVENUE_BRIDGE_DB"','database_name = "bridge-python-local-db"','database_id = '+json.dumps(str(uuid.uuid4()))]
            (root/'schema.sql').write_bytes((source/'nonce_schema.sql').read_bytes())
        (root/'wrangler.toml').write_text('\n'.join(lines)+'\n')
    print('LOCKED_BRIDGE_PYTHON_FIXTURES_PREPARED_LOCAL_ONLY')
if __name__=='__main__':main()
