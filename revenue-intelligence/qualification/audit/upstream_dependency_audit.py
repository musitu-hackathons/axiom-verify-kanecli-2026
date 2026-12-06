"""Audit actual candidate imports and resolved build dependency inventory; no release authority."""
import ast, hashlib, json, os, pathlib, sys, tomllib, urllib.request, urllib.error
from collections import defaultdict
ROOT=pathlib.Path('revenue-intelligence/source')
OUT=pathlib.Path(os.environ['RUNNER_TEMP'])/'revenue-upstream-audit'
OUT.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(name,x):(OUT/name).write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
manifest=json.loads((ROOT/'SOURCE-SHA256.json').read_text())
assert {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}==set(manifest)|{'SOURCE-SHA256.json'}
for name,h in manifest.items():assert digest(ROOT/name)==h,name
local={p.stem for p in (ROOT/'verification').glob('*.py')}
imports=defaultdict(set)
for path in ROOT.rglob('*.py'):
    for n in ast.walk(ast.parse(path.read_text(),filename=str(path))):
        if isinstance(n,ast.Import):
            for a in n.names:imports[a.name.split('.')[0]].add(path.relative_to(ROOT).as_posix())
        elif isinstance(n,ast.ImportFrom) and not n.level and n.module:imports[n.module.split('.')[0]].add(path.relative_to(ROOT).as_posix())
classify={}
for name,files in sorted(imports.items()):
    kind='candidate_local' if name in local else 'python_stdlib' if name in sys.stdlib_module_names else 'external_or_runtime'
    classify[name]={'kind':kind,'files':sorted(files)}
external=sorted(k for k,v in classify.items() if v['kind']=='external_or_runtime')
dump('source-import-inventory.json',{'manifest_sha256':digest(ROOT/'SOURCE-SHA256.json'),'files':len(manifest)+1,'imports':classify,'external_or_runtime':external})
register=(ROOT/'research/source-register.tsv').read_text().splitlines()[1:]
assert len(register)==50
dump('research-dispositions.json',[dict(zip(['name','url','inspection','license_evidence','decision'],line.split('|'))) for line in register])
print('SOURCE_MANIFEST_VERIFIED='+str(len(manifest)+1))
print('RESEARCH_REGISTER_COUNT='+str(len(register)))
print('EXTERNAL_OR_RUNTIME_IMPORTS='+','.join(external))
# Actual dependency inventory from newly resolved, pinned build toolchain. Not proof of old artifact contents.
lock=tomllib.loads((OUT/'uv.lock').read_text())
npm=json.loads((OUT/'package-lock.json').read_text())
pypi=[]
for p in lock.get('package',[]):
    src=p.get('source',{})
    if 'registry' not in src:continue
    pypi.append({'name':p['name'],'version':p['version'],'source':src,'sdist':p.get('sdist'),'wheels':p.get('wheels',[])})
npms=[]
for path,p in npm.get('packages',{}).items():
    if not path or not p.get('version'):continue
    name=path.rsplit('node_modules/',1)[-1]
    npms.append({'name':name,'version':p['version'],'resolved':p.get('resolved'),'integrity':p.get('integrity'),'license':p.get('license'),'optional':p.get('optional',False)})
dump('resolved-dependency-inventory.json',{'pypi':pypi,'npm':npms,'toolchain':{'uv':'0.12.3','wrangler':'4.127.1','workers-py':'1.17.5','workers-runtime-sdk':'1.9.2'},'lock_sha256':{n:digest(OUT/n) for n in ('uv.lock','package-lock.json')}})
print('PYPI_RESOLVED_COUNT='+str(len(pypi)))
print('NPM_RESOLVED_COUNT='+str(len(npms)))
print('NPM_MISSING_INTEGRITY_COUNT='+str(sum(not p['integrity'] for p in npms)))
print('NPM_MISSING_LICENSE_METADATA_COUNT='+str(sum(not p['license'] for p in npms)))
queries=sorted({(eco,p['name'],p['version']) for eco,items in [('PyPI',pypi),('npm',npms)] for p in items})
results=[]
try:
    for i in range(0,len(queries),50):
        chunk=queries[i:i+50]
        req=urllib.request.Request('https://api.osv.dev/v1/querybatch',data=json.dumps({'queries':[{'package':{'ecosystem':eco,'name':name},'version':version} for eco,name,version in chunk]}).encode(),headers={'Content-Type':'application/json','User-Agent':'MUSITU-Revenue-Dependency-Audit/2.0'},method='POST')
        with urllib.request.urlopen(req,timeout=20) as r:
            raw=r.read(4_000_001);assert len(raw)<=4_000_000
            data=json.loads(raw)['results']
        assert len(data)==len(chunk)
        for q,row in zip(chunk,data):
            results.append({'ecosystem':q[0],'name':q[1],'version':q[2],'advisories':[v['id'] for v in row.get('vulns',[])]})
    complete=len(results)==len(queries)
except Exception as e:
    complete=False
    print('OSV_QUERY_FAILURE_TYPE='+type(e).__name__)
dump('osv-results.json',{'complete':complete,'queried':len(results),'expected':len(queries),'results':results,'release_authority':'NONE'})
print('OSV_QUERY_COMPLETE='+str(complete).upper())
print('OSV_QUERIED_COUNT='+str(len(results)))
print('OSV_PACKAGES_WITH_ADVISORIES='+str(sum(bool(r['advisories']) for r in results)))
print('AUDIT_SCOPE=FROZEN_SOURCE_AND_NEW_TOOLCHAIN_RESOLUTION_NOT_ALL_UPSTREAM_SOURCE_OR_PREVIOUS_DEPLOYMENT')
print('RELEASE_AUTHORITY=NONE')
