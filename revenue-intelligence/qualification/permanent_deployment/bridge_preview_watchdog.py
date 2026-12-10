"""Closure-only watchdog for a separate execution run, not an activation workflow.

The caller must authenticate the lease against the staged receipts, exact reviewed
source and independently running watchdog identity. The durable arm callback
must be externally observable before the primary is permitted to open previews.
This module cannot open previews and does not establish independent custody.
"""
import json,re,urllib.request
from bridge_transport_executor import Provider
from bridge_origin_stage import exact_history
from bridge_preview_provider import closed_preview_locator
from rollback_baseline import uuid,deployment_pointer
from probe_receipt import unique

def need(ok):
    if not ok:raise ValueError('WATCHDOG_CLOSURE_UNVERIFIED')

def validate_lease(l,now,run_id):
    need(isinstance(l,dict) and set(l)=={'action','side','role','active_version','candidate_version','deployment_id','history','primary_run_id','watchdog_run_id','scope_sha256','not_before','expires'})
    need(l['action']=='WATCH_CLOSURE_ONLY' and l['side'] in ('origin','edge') and l['role'] in ('issuer','resource'))
    need(all(uuid(l[k]) for k in ('active_version','candidate_version','deployment_id')) and l['active_version']!=l['candidate_version'])
    h=l['history'];need(isinstance(h,list) and 2<=len(h)<=8 and all(uuid(v) for v in h) and len(h)==len(set(h)) and {l['active_version'],l['candidate_version']}<=set(h))
    if l['side']=='origin':need(len(h)==2)
    need(all(type(l[k]) is int and l[k]>0 for k in ('primary_run_id','watchdog_run_id')) and type(run_id) is int and l['watchdog_run_id']==run_id and l['primary_run_id']!=run_id)
    need(isinstance(l['scope_sha256'],str) and re.fullmatch('[a-f0-9]{64}',l['scope_sha256']))
    start,end=l['not_before'],l['expires']
    need(all(type(v) is int for v in (now,start,end)) and 1000000000<=now<start<end<=now+1800 and end-start<=300)
    return l

def watch(api,lease,run_id,clock,sleep,record):
    l=validate_lease(lease,clock(),run_id)
    need(api.side==l['side'] and api.role==l['role'])
    api.verify_staged(l)
    validate_lease(l,clock(),run_id)
    return _close_at_deadline(api,l,run_id,clock,sleep,record,True)

def watch_armed(api,lease,run_id,armed_at,clock,sleep,record):
    """Resume the closure obligation after an authenticated arm was published.

    The caller must authenticate the durable local arm state and exact lease.
    Validate against the actual arm time, not the current time: an already
    open ingress or expired window MUST NOT suppress a valid closure attempt.
    """
    l=validate_lease(lease,armed_at,run_id)
    need(api.side==l['side'] and api.role==l['role'])
    return _close_at_deadline(api,l,run_id,clock,sleep,record,False)

def _close_at_deadline(api,l,run_id,clock,sleep,record,publish_arm):
    errors=[];close_error=None
    def emit(stage,**fields):
        record({'stage':stage,'side':l['side'],'role':l['role'],'watchdog_run_id':run_id,**fields})
    try:
        if publish_arm:emit('armed',expires=l['expires'],scope_sha256=l['scope_sha256'])
        # A stalled or backward clock must not indefinitely prolong the opening.
        while True:
            n=clock();need(type(n) is int)
            if n>=l['expires']:break
            sleep(l['expires']-n)
            need(clock()>n)
    finally:
        try:emit('closure_attempt')
        except BaseException as e:errors.append(e)
        try:api.close()
        except Exception as e:close_error=e
        # A timeout is ambiguous. No second mutation; independent GET readback
        # decides whether closure and the original active pointer are proven.
        try:api.verify_final(l)
        except BaseException as e:errors.append(e)
        if not errors:
            try:emit('closed_verified',ambiguous_response=close_error is not None)
            except BaseException as e:errors.append(e)
        if errors:raise RuntimeError('WATCHDOG_CLOSURE_OR_EVIDENCE_UNVERIFIED') from errors[0]
    need(clock()>=l['expires'])
    return {'classification':'WATCHDOG_CLOSURE_VERIFIED','authority':'NONE','production_admission':False,'side':l['side'],'role':l['role'],'watchdog_run_id':run_id,'primary_run_id':l['primary_run_id'],'scope_sha256':l['scope_sha256'],'ingress_closed':True}

class CloseOnly(Provider):
    """Fixed GET adapter plus one exact closure-only POST; no opening or deploy."""
    def __init__(self,account,token,side,role,opener=None):
        super().__init__(account,token,side,role,opener)
        self.side=side;self.role=role;self._used=False
    def subdomain(self):
        req=urllib.request.Request(self._base+'/subdomain',method='GET',headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'})
        with self._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and isinstance(d.get('result'),dict))
        return d['result'].get('subdomain')
    def verify_closed(self):
        d,_=self.call('ingress')
        need(isinstance(d,dict) and d.get('enabled') is False and d.get('previews_enabled') is False)
    def verify_final(self,l):
        need(l['side']==self.side and l['role']==self.role)
        need(self.subdomain()==('musitu-revenue-intelligence' if self.side=='origin' else 'mft-education-nexus-93f395f5'))
        self.verify_closed()
        d,_=self.call('deployments')
        need(deployment_pointer(d)=={'deployment_id':l['deployment_id'],'version_id':l['active_version']})
        exact_history(self,set(l['history']))
        d,_=self.call('detail',vid=l['candidate_version']);closed_preview_locator(d,self.role,self.side,l['candidate_version'])
        self.verify_closed()
        d,_=self.call('deployments')
        need(deployment_pointer(d)=={'deployment_id':l['deployment_id'],'version_id':l['active_version']})
    def verify_staged(self,l):
        need(not self._used);self.verify_final(l)
    def close(self):
        need(not self._used);self._used=True
        body=b'{"enabled":false,"previews_enabled":false}'
        req=urllib.request.Request(self._base+'/scripts/'+self._name+'/subdomain',method='POST',data=body,headers={'Authorization':'Bearer '+self._token,'Accept':'application/json','Content-Type':'application/json'})
        with self._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and isinstance(d.get('result'),dict) and d['result'].get('enabled') is False and d['result'].get('previews_enabled') is False)
