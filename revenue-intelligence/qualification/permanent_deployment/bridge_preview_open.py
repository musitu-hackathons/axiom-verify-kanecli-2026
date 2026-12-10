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
