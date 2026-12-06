"""Read current public schemas and validate a fixture-only configuration.
An incompatible or inaccessible schema is a HOLD, never a successful host test.
"""
import hashlib,json,os,pathlib,urllib.request,urllib.error
from connection_config import build,ISSUER,RESOURCE,SCOPE
from jsonschema import Draft202012Validator
out=pathlib.Path(os.environ['RUNNER_TEMP'])/'connection-schema';out.mkdir()
cfg=build({'client_id':'fixture_only_client','redirect_uri':'https://chatgpt.com/connector/oauth/fixture-only','issuer':ISSUER,'resource':RESOURCE,'scope':SCOPE,'token_endpoint_auth_method':'none'})
(out/'fixture-only-mcp.json').write_text(json.dumps(cfg,indent=2)+'\n')
root=pathlib.Path('revenue-intelligence/source')
results=[]
for name,value in [('plugin',json.loads((root/'plugin.json').read_text())),('mcp',cfg)]:
    url='https://agent-plugins.org/schemas/1.0.0/'+name+'.schema.json'
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'MUSITU-Revenue-Compatibility/2.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as r:
            assert r.geturl()==url
            raw=r.read(1_000_001);assert len(raw)<=1_000_000
        doc=json.loads(raw);assert doc['$id']==url
        Draft202012Validator.check_schema(doc)
        # No external schema resolution: public schemas must be self-contained.
        def walk(x):
            if isinstance(x,dict):
                for k,v in x.items():
                    if k=='$ref':assert isinstance(v,str) and v.startswith('#'),'remote schema reference'
                    else:walk(v)
            elif isinstance(x,list):
                for v in x:walk(v)
        walk(doc)
        errs=list(Draft202012Validator(doc).iter_errors(value))
        result={'name':name,'schema_sha256':hashlib.sha256(raw).hexdigest(),'valid':not errs,'errors':[{'path':list(e.absolute_path),'validator':e.validator,'message':e.message[:500]} for e in errs]}
        (out/(name+'.schema.json')).write_bytes(raw)
    except Exception as e:
        result={'name':name,'valid':False,'failure_type':type(e).__name__}
    results.append(result)
    print('PUBLIC_SCHEMA_RESULT='+json.dumps(result,sort_keys=True),flush=True)
(out/'schema-validation.json').write_text(json.dumps({'results':results,'scope':'FIXTURE_ONLY_NOT_HOST_ACCEPTANCE','release_authority':'NONE'},indent=2)+'\n')
assert all(r['valid'] for r in results),'PORTABLE_SCHEMA_VALIDATION_HOLD'
print('PORTABLE_SCHEMA_FIXTURE_PASS_NOT_HOST_ACCEPTANCE')
