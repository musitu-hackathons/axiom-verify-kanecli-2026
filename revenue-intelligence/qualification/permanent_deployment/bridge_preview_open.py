"""Exact preview-only opening after two freshly authenticated independent arms."""
import json,urllib.request
from bridge_preview_watchdog import CloseOnly,validate_lease
from bridge_origin_stage import exact_history
from bridge_preview_provider import preview_url
from rollback_baseline import deployment_pointer
from probe_receipt import unique

def need(ok):
    if not ok:raise ValueError('PREVIEW_OPEN_UNVERIFIED')
def bound_arms(arms,l):
    need(isinstance(arms,list) and len(arms)==2 and all(isinstance(a,dict) and set(a)=={'side','role','watchdog_run_id','artifact_id','scope_sha256','expires','authority'} for a in arms))
    need({a['side'] for a in arms}=={'edge','origin'} and len({a['watchdog_run_id'] for a in arms})==len({a['artifact_id'] for a in arms})==2)
    for a in arms:
        need(a['role']==l['role'] and a['scope_sha256']==l['scope_sha256'] and a['expires']==l['expires'] and a['authority']=='NONE' and all(type(a[k]) is int and a[k]>0 for k in ('watchdog_run_id','artifact_id')) and a['watchdog_run_id']!=l['primary_run_id'])
    need(next(a for a in arms if a['side']==l['side'])['watchdog_run_id']==l['watchdog_run_id'])
    return sorted(arms,key=lambda a:a['side'])
def open_guarded(api,l,verify_arms,clock,record):
    def fresh():
        n=clock();validate_lease(l,n,l['watchdog_run_id'])
        need(10<=l['not_before']-n<=120)
    need(api.side==l['side'] and api.role==l['role'])
    fresh();a=bound_arms(verify_arms(),l)
    api.verify_staged(l)
    fresh();need(bound_arms(verify_arms(),l)==a);fresh()
    record({'stage':'open_attempt','side':l['side'],'role':l['role'],'candidate_version':l['candidate_version']})
    fresh();api.open(l)
    url=api.verify_opened(l);need(clock()<l['expires'])
    record({'stage':'open_verified','side':l['side'],'role':l['role'],'candidate_version':l['candidate_version']})
    return {'classification':'SCOPED_PREVIEW_OPENED','authority':'NONE','production_admission':False,'side':l['side'],'role':l['role'],'scope_sha256':l['scope_sha256'],'primary_run_id':l['primary_run_id'],'watchdog_run_id':l['watchdog_run_id'],'candidate_version':l['candidate_version'],'active_version':l['active_version'],'preview_url':url,'worker_ingress_enabled':False,'preview_ingress_enabled':True,'arms':a}

class OpenOnly:
    def __init__(self,account,token,side,role,opener=None):
        self._api=CloseOnly(account,token,side,role,opener);self.side=side;self.role=role;self._used=False
    def verify_staged(self,l):
        need(not self._used);self._api.verify_staged(l)
    def open(self,l):
        need(not self._used and l['side']==self.side and l['role']==self.role);self._used=True
        a=self._api
        req=urllib.request.Request(a._base+'/scripts/'+a._name+'/subdomain',method='POST',data=b'{"enabled":false,"previews_enabled":true}',headers={'Authorization':'Bearer '+a._token,'Accept':'application/json','Content-Type':'application/json'})
        with a._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and isinstance(d.get('result'),dict) and d['result'].get('enabled') is False and d['result'].get('previews_enabled') is True)
    def verify_opened(self,l):
        need(self._used and l['side']==self.side and l['role']==self.role)
        a=self._api
        need(a.subdomain()==('musitu-revenue-intelligence' if self.side=='origin' else 'mft-education-nexus-93f395f5'))
        def opened():
            d,_=a.call('ingress');need(d.get('enabled') is False and d.get('previews_enabled') is True)
        opened();d,_=a.call('deployments')
        need(deployment_pointer(d)=={'deployment_id':l['deployment_id'],'version_id':l['active_version']})
        exact_history(a,set(l['history']))
        d,_=a.call('detail',vid=l['candidate_version']);url=preview_url(d,self.role,self.side,l['candidate_version'])
        opened();d,_=a.call('deployments')
        need(deployment_pointer(d)=={'deployment_id':l['deployment_id'],'version_id':l['active_version']})
        return url

# Cross-account opener evidence. All read callbacks are authenticated, fixed
# repository GET readers; only the separate OpenOnly adapter may mutate.
import base64,hashlib,io,zipfile
from bridge_origin_activation import approved_merge
from bridge_live_watchdog import lease_for,pin
from bridge_watchdog_arm_evidence import verify_arm

STAGE_ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-STAGE-ACTIVATE-ONCE.json'
WATCH_ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-WATCHDOG-ACTIVATE-ONCE.json'
OPEN_ACT='revenue-intelligence/qualification/permanent_deployment/BRIDGE-ORIGIN-OPEN-ACTIVATE-ONCE.json'
RECOVERY='revenue-intelligence/RECOVERY.md'

def origin_record(read,head,path,action,refs,primary,arms=None):
    need(pin(head,40) and path in (WATCH_ACT,OPEN_ACT))
    c=read('commits/'+head)
    need(c['sha']==head and len(c['parents'])==1 and len(c['files'])==1 and c['files'][0]['filename']==path and c['files'][0]['status']=='added')
    x=read('contents/'+path+'?ref='+head)
    need(x['type']=='file' and x['path']==path and x['encoding']=='base64' and type(x['size']) is int and 0<x['size']<=8192)
    raw=base64.b64decode(x['content'].replace('\n',''),validate=True);need(len(raw)==x['size'])
    d=json.loads(raw,object_pairs_hook=unique)
    keys={'action','executor_pr','executor_head','executor_merge','primary_run_id','refs'}
    if path==OPEN_ACT:keys.add('arm_refs')
    need(set(d)==keys and d['action']==action and d['refs']==refs and d['primary_run_id']==primary and type(d['executor_pr']) is int and d['executor_pr']>=63 and pin(d['executor_head'],40) and pin(d['executor_merge'],40))
    if path==OPEN_ACT:need(d['arm_refs']==arms)
    n=d['executor_pr'];m=d['executor_merge'];p=read('pulls/'+str(n));branch=p['head']['ref']
    need(branch in ('review/revenue-live-watchdog-integration-20261210','review/revenue-origin-stage-activation-20261210'))
    approved_merge(p,read('pulls/'+str(n)+'/reviews?per_page=100'),n,d['executor_head'],m,branch,owner_activation=True)
    cmp=read('compare/'+m+'...'+head)
    need(cmp['status']=='ahead' and cmp['behind_by']==0 and cmp['merge_base_commit']['sha']==m and 1<=cmp['total_commits']<=20 and len(cmp['files'])<=4)
    files={(f['filename'],f['status']) for f in cmp['files']}
    expected={(STAGE_ACT,'added'),(WATCH_ACT,'added')}
    if path==OPEN_ACT:expected.add((OPEN_ACT,'added'))
    need(files in (expected,expected|{(RECOVERY,'modified')}))
    return d

def authenticate_arms(read_origin,read_edge,refs,pair,primary,arm_refs,now,*,during_window=False):
    need(isinstance(arm_refs,list) and len(arm_refs)==2 and all(isinstance(a,dict) and set(a)=={'side','head','run_id','artifact_id'} for a in arm_refs) and {a['side'] for a in arm_refs}=={'origin','edge'})
    need(len({a['run_id'] for a in arm_refs})==2 and len({a['artifact_id'] for a in arm_refs})==2)
    results=[]
    for a in sorted(arm_refs,key=lambda a:a['side']):
        side=a['side'];need(pin(a['head'],40) and all(type(a[k]) is int and a[k]>0 for k in ('run_id','artifact_id')))
        read=read_origin if side=='origin' else read_edge
        if side=='origin':origin_record(read,a['head'],WATCH_ACT,'ARM_ORIGIN_CLOSURE_ONLY',refs,primary)
        else:need(a['head']==refs['edge_head'])
        l=lease_for(pair,side,primary,a['run_id'])
        results.append(verify_arm(read,{'head':a['head'],'artifact_id':a['artifact_id'],'lease':l},now,during_window=during_window))
    return results

def verify_origin_open(read,head,rid,aid,refs,pair,primary,arm_refs,arms):
    origin_record(read,head,OPEN_ACT,'OPEN_ORIGIN_SCOPED_PREVIEW_ONLY',refs,primary,arm_refs)
    r=read('actions/runs/'+str(rid))
    need(r['id']==rid and r['head_sha']==head and r['head_branch']=='engineering/revenue-intelligence-v2' and r['event']=='push' and r['run_attempt']==1 and r['status']=='completed' and r['conclusion']=='success' and r['repository']['id']==r['head_repository']['id']==1464287806 and r['actor']['id']==r['triggering_actor']['id']==285482095 and r['path'].split('@',1)[0]=='.github/workflows/revenue-origin-preview-open-live.yml')
    j=read('actions/runs/'+str(rid)+'/jobs?per_page=100');need(j['total_count']==1 and len(j['jobs'])==1)
    v=j['jobs'][0];need(v['name']=='owner-open' and v['run_id']==rid and v['head_sha']==head and v['status']=='completed' and v['conclusion']=='success')
    for name in ('Authenticate exact reviewed opening and both active arms','Open exact scoped origin preview only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f'):
        rows=[s for s in v['steps'] if s['name']==name];need(len(rows)==1 and rows[0]['conclusion']=='success')
    role=pair['origin']['role'];a=read('actions/artifacts/'+str(aid));w=a['workflow_run']
    need(a['id']==aid and a['name']=='revenue-origin-open-'+str(rid) and a['expired'] is False and w['id']==rid and w['repository_id']==w['head_repository_id']==1464287806 and w['head_sha']==head and w['head_branch']=='engineering/revenue-intelligence-v2')
    raw=read('actions/artifacts/'+str(aid)+'/zip',True)
    need(isinstance(raw,bytes) and 0<len(raw)<=65536 and len(raw)==a['size_in_bytes'] and a['digest']=='sha256:'+hashlib.sha256(raw).hexdigest())
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist()==['origin-open-result.json'] and 0<z.getinfo('origin-open-result.json').file_size<=16384 and not z.getinfo('origin-open-result.json').flag_bits&1 and z.testzip() is None)
        d=json.loads(z.read('origin-open-result.json'),object_pairs_hook=unique)
    l=lease_for(pair,'origin',primary,next(a['run_id'] for a in arm_refs if a['side']=='origin'))
    need(d=={'classification':'SCOPED_PREVIEW_OPENED','authority':'NONE','production_admission':False,'side':'origin','role':role,'scope_sha256':l['scope_sha256'],'primary_run_id':primary,'watchdog_run_id':l['watchdog_run_id'],'candidate_version':l['candidate_version'],'active_version':l['active_version'],'preview_url':pair['origin']['preview_url'],'worker_ingress_enabled':False,'preview_ingress_enabled':True,'arms':bound_arms(arms,l),'head':head,'run_id':rid} and d['production_admission'] is False and d['worker_ingress_enabled'] is False and d['preview_ingress_enabled'] is True)
    return d
