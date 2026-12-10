"""Closed, non-deploying origin staging; no live activation workflow.

The caller must authenticate a fresh, independently reviewed owner activation,
the full three-Worker baseline and the exact plan digest before using this adapter.
Neither this module nor its receipt grants authority to open ingress.
"""
import base64,hashlib,json,re,urllib.request
from bridge_version_plan import origin_plan,canonical
from bridge_preview_provider import version_matches,closed_preview_locator
from bridge_transport_executor import Provider
from bridge_origin_preflight import POINTERS
from prepare import parse_form
from rollback_baseline import uuid,deployment_pointer
from probe_receipt import unique

def need(ok):
    if not ok:raise ValueError('ORIGIN_STAGE_UNVERIFIED')

def qualification_plan(role,forms,scope,sources):
    plan=origin_plan(role,forms,scope,sources)
    if role=='issuer':
        # This is a hash of an invalid UTF-8 byte string, not of any usable
        # credential. The exact scoped wrapper exposes discovery GET only.
        # The actual retained OAuth service still requires real provisioning.
        digest=hashlib.sha256(b'\xffMUSITU-SCOPED-DISCOVERY-ONLY\0'+bytes.fromhex(scope['challenge_sha256'])).hexdigest()
        extra=[{'name':'REVENUE_INTROSPECTION_CLIENT_ID','type':'plain_text','text':'synthetic_scoped_discovery_only'},
               {'name':'REVENUE_INTROSPECTION_SECRET_SHA256','type':'plain_text','text':digest}]
        need(not ({x['name'] for x in plan['bindings']}&{x['name'] for x in extra}))
        plan['bindings']+=extra
    return plan

def plan_digest(plan):
    return hashlib.sha256(canonical(plan).encode()).hexdigest()

def original_plan(role,forms):
    parts=parse_form(*forms[role]);meta=json.loads(parts.pop('metadata')[1],object_pairs_hook=unique)
    return {**meta,'modules':[{'name':n,'content_type':t,'content_base64':base64.b64encode(raw).decode()} for n,(t,raw) in parts.items()]}

def exact_history(api,expected):
    ids=[];total=None;pages=None
    for page in (1,2):
        rows,info=api.call('history',page=page)
        need(isinstance(rows,list) and len(rows)<=100 and isinstance(info,dict) and all(isinstance(x,dict) and uuid(x.get('id')) for x in rows))
        ids.extend(x['id'] for x in rows)
        need(len(ids)==len(set(ids)) and set(ids)<=expected)
        for k in ('page','count','per_page','total_count','total_pages'):
            if k in info:need(type(info[k]) is int and info[k]>=0)
        need(info.get('page',page)==page and info.get('per_page',100)==100 and info.get('count',len(rows))==len(rows))
        if 'total_count' in info:
            need(total in (None,info['total_count']));total=info['total_count']
        if 'total_pages' in info:
            need(pages in (None,info['total_pages']));pages=info['total_pages']
        need(total in (None,len(expected)) and pages in (None,1))
        if page==1:
            need(set(ids)==expected)
            if total==len(expected) or pages==1:break
        else:need(not rows)
    need(set(ids)==expected)

def closed_state(api,role,original,expected):
    need(api.role==role and api.subdomain()=='musitu-revenue-intelligence')
    ingress,_=api.call('ingress');need(ingress.get('enabled') is False and ingress.get('previews_enabled') is False)
    deploy,_=api.call('deployments');base=POINTERS[role];need(deployment_pointer(deploy)==base)
    exact_history(api,expected)
    d,_=api.call('detail',vid=base['version_id']);need(version_matches(d,original,base['version_id']))

def stage_closed(api,role,forms,scope,sources,expected_digest,clock,record):
    need(role in ('issuer','resource') and api.role==role and callable(record))
    plan=qualification_plan(role,forms,scope,sources)
    digest=plan_digest(plan);need(digest==expected_digest)
    def fresh():
        now=clock();need(type(now) is int and now<scope['expires'] and scope['not_before']<=now+1800)
    fresh();base=POINTERS[role]['version_id'];original=original_plan(role,forms)
    closed_state(api,role,original,{base})
    record({'stage':'create_attempt','role':role,'plan_sha256':digest})
    fresh();candidate=api.create(plan)
    need(uuid(candidate) and candidate!=base)
    record({'stage':'candidate_observed','role':role,'candidate_version':candidate})
    d,_=api.call('detail',vid=candidate);need(version_matches(d,plan,candidate))
    url=closed_preview_locator(d,role,'origin',candidate)
    closed_state(api,role,original,{base,candidate});fresh()
    record({'stage':'closed_verified','role':role,'candidate_version':candidate})
    return {'classification':'ORIGIN_CANDIDATE_STAGED_CLOSED','authority':'NONE','production_admission':False,'role':role,'scope':dict(scope),'active_version':base,'candidate_version':candidate,'plan_sha256':digest,'preview_url':url,'ingress_closed':True}

class StageProvider(Provider):
    """Adds exactly one deploy=false POST to the existing fixed GET adapter."""
    def __init__(self,account,token,role,expected_digest,opener=None):
        super().__init__(account,token,'origin',role,opener)
        need(isinstance(expected_digest,str) and re.fullmatch('[a-f0-9]{64}',expected_digest))
        self.role=role;self._expected=expected_digest;self._used=False;self._post_sent=False
    def _request(self,path,method,body=None):
        if method=='GET':
            need(path=='/subdomain' and body is None)
        else:
            need(method=='POST' and path=='/workers/'+self._name+'/versions?deploy=false' and self._used and not self._post_sent and isinstance(body,bytes) and hashlib.sha256(body).hexdigest()==self._expected)
            self._post_sent=True
        req=urllib.request.Request(self._base+path,method=method,data=body,headers={'Authorization':'Bearer '+self._token,'Accept':'application/json','Content-Type':'application/json'})
        with self._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and isinstance(d.get('result'),dict))
        return d['result']
    def subdomain(self):
        return self._request('/subdomain','GET').get('subdomain')
    def create(self,plan):
        need(not self._used and isinstance(plan,dict) and set(plan)=={'annotations','compatibility_date','main_module','bindings','modules'} and plan_digest(plan)==self._expected)
        self._used=True
        d=self._request('/workers/'+self._name+'/versions?deploy=false','POST',canonical(plan).encode())
        need(uuid(d.get('id')));return d['id']
