"""Fresh GET-only target reconciliation after the closure deadline.

The caller must authenticate the exact staged lease and closure evidence.
Two delayed samples detect observed late reopening or pointer/history drift.
They do not prove indefinite closure or qualify other Workers.
"""
import json,urllib.request
from bridge_transport_executor import Provider
from bridge_preview_watchdog import validate_lease
from bridge_origin_stage import exact_history
from bridge_preview_provider import closed_preview_locator
from rollback_baseline import deployment_pointer
from probe_receipt import unique

def need(ok):
    if not ok:raise ValueError('POST_EXPIRY_READBACK_UNVERIFIED')

class ReconcileReadOnly(Provider):
    def subdomain(self):
        req=urllib.request.Request(self._base+'/subdomain',method='GET',headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'})
        with self._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and isinstance(d.get('result'),dict))
        return d['result'].get('subdomain')
    def observe(self,l):
        need(self.subdomain()==('musitu-revenue-intelligence' if l['side']=='origin' else 'mft-education-nexus-93f395f5'))
        def closed():
            d,_=self.call('ingress')
            need(isinstance(d,dict) and d.get('enabled') is False and d.get('previews_enabled') is False)
            d,_=self.call('deployments')
            need(deployment_pointer(d)=={'deployment_id':l['deployment_id'],'version_id':l['active_version']})
        closed()
        exact_history(self,set(l['history']))
        d,_=self.call('detail',vid=l['candidate_version'])
        closed_preview_locator(d,l['role'],l['side'],l['candidate_version'])
        closed()

def reconcile(account,token,lease,clock,sleep,opener=None):
    l=validate_lease(lease,lease['not_before']-1,lease['watchdog_run_id'])
    now=clock();need(type(now) is int and now>=l['expires']+60)
    api=ReconcileReadOnly(account,token,l['side'],l['role'],opener)
    observed=[]
    for i in range(2):
        n=clock();need(type(n) is int and n>=l['expires']+60 and (not observed or n>=observed[-1]+30))
        api.observe(l)
        done=clock();need(type(done) is int and done>=n)
        observed.append(n)
        if i==0:sleep(30)
    return {'classification':'POST_EXPIRY_TARGET_READBACK_VERIFIED','authority':'NONE','production_admission':False,'provider_mutations':False,'gate2':'HOLD','side':l['side'],'role':l['role'],'scope_sha256':l['scope_sha256'],'primary_run_id':l['primary_run_id'],'watchdog_run_id':l['watchdog_run_id'],'active_version':l['active_version'],'candidate_version':l['candidate_version'],'deployment_id':l['deployment_id'],'history':l['history'],'ingress_closed':True,'observed_at':observed}
