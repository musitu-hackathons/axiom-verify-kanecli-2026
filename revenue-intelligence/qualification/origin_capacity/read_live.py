"""Intended account read-only inventory. Never changes provider state or billing."""
import json,os,re,urllib.error,urllib.request
from pathlib import Path
from readiness import assess,PROPOSED
DB='93133f63-804d-4749-9a5a-684b2d9a19f8'
NAME='musitu-revenue-v2-oauth-dedicated'
SUBDOMAIN='musitu-revenue-intelligence'
QUERIES={
 'members':'SELECT count(*) AS n FROM revenue_members WHERE enabled=1',
 'clients':'SELECT count(*) AS n FROM revenue_clients WHERE enabled=1',
 'tokens':'SELECT count(*) AS n FROM revenue_tokens WHERE revoked=0',
 'nonces':'SELECT count(*) AS n FROM revenue_bridge_nonces',
 'schema':"SELECT type,name,sql FROM sqlite_master WHERE name IN ('revenue_bridge_nonces','revenue_bridge_nonce_expiry') ORDER BY type,name"}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def main():
    token=os.environ.get('CF_TOKEN','');account=os.environ.get('CF_ACCOUNT','')
    assert re.fullmatch('[A-Za-z0-9_-]{20,256}',token) and re.fullmatch('[a-fA-F0-9]{32}',account),'ACCOUNT_CREDENTIAL_UNAVAILABLE'
    base='https://api.cloudflare.com/client/v4/accounts/'+account
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def get(path,*,query=None,billing=False,absent=False):
        allowed=('/workers/scripts','/workers/subdomain','/subscriptions','/d1/database/'+DB,'/d1/database/'+DB+'/query')
        assert path in allowed or re.fullmatch(r'/workers/durable_objects/namespaces\?page=[0-9]+&per_page=100',path) or path in ['/workers/scripts/'+x+'/settings' for x in PROPOSED]
        assert query is None or (path=='/d1/database/'+DB+'/query' and query in QUERIES.values())
        req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+token,'Accept':'application/json','Content-Type':'application/json'},data=json.dumps({'sql':query}).encode() if query is not None else None,method='POST' if query is not None else 'GET')
        try:
            with opener.open(req,timeout=20) as r:status,raw=r.status,r.read(2000001)
        except urllib.error.HTTPError as e:
            try:status,raw=e.code,e.read(2000001)
            finally:e.close()
        if billing and status in (401,403):
            print('BILLING_READ_UNAVAILABLE_NO_PERMISSION_CHANGE');return None,{}
        assert len(raw)<=2000000
        body=json.loads(raw);assert isinstance(body,dict)
        errors=body.get('errors',[]);assert isinstance(errors,list)
        if absent:
            assert status==404 and body.get('success') is False and body.get('result') is None and len(errors)==1 and errors[0].get('code')==10007,'ORIGIN_NAME_NOT_PROVEN_ABSENT'
            return None,{}
        assert status==200 and body.get('success') is True and not errors,'PROVIDER_READ_UNVERIFIED'
        return body.get('result'),body.get('result_info') or {}
    d,_=get('/d1/database/'+DB)
    assert d['uuid']==DB and d['name']==NAME,'D1_IDENTITY_UNVERIFIED'
    sub,_=get('/workers/subdomain');assert sub['subdomain']==SUBDOMAIN,'SUBDOMAIN_UNVERIFIED'
    w,info=get('/workers/scripts')
    assert isinstance(w,list) and (info.get('total_count') in (None,len(w))) and info.get('total_pages',1)<=1,'WORKER_INVENTORY_INCOMPLETE'
    for name in PROPOSED:get('/workers/scripts/'+name+'/settings',absent=True)
    ns=[]
    for page in range(1,102):
        rows,i=get('/workers/durable_objects/namespaces?page='+str(page)+'&per_page=100')
        assert isinstance(rows,list) and len(rows)<=100 and isinstance(i,dict)
        ns.extend(rows)
        if type(i.get('total_pages')) is int:
            if page>=i['total_pages']:break
        elif type(i.get('total_count')) is int:
            if len(ns)==i['total_count']:break
            assert len(ns)<i['total_count'] and rows,'NAMESPACE_INCOMPLETE'
        elif len(rows)<100:break
    else:raise ValueError('NAMESPACE_PAGINATION_BOUND')
    for name,sql in QUERIES.items():
        r,_=get('/d1/database/'+DB+'/query',query=sql)
        assert isinstance(r,list) and len(r)==1 and r[0]['success'] is True
        result=r[0]['results']
        if name!='schema':assert result==[{'n':0}],'ADMISSION_OR_NONCE_STATE_NOT_EMPTY'
        else:
            compact=lambda s:re.sub(r'\s+','',s).lower().rstrip(';')
            assert len(result)==2 and {x['name']:compact(x['sql']) for x in result}=={'revenue_bridge_nonces':'createtablerevenue_bridge_nonces(noncetextprimarykey,expiresintegernotnull)','revenue_bridge_nonce_expiry':'createindexrevenue_bridge_nonce_expiryonrevenue_bridge_nonces(expires)'},'REPLAY_SCHEMA_NOT_EXACT'
    bill,info=get('/subscriptions',billing=True)
    if bill is not None and (not isinstance(bill,list) or info.get('total_count') not in (None,len(bill))):bill=None
    wa=os.environ.get('WITNESS_ACCOUNT','');wt=os.environ.get('WITNESS_TOKEN','')
    witness=bool(re.fullmatch('[a-fA-F0-9]{32}',wa) and wa.lower()!=account.lower() and re.fullmatch('[A-Za-z0-9_-]{20,256}',wt))
    result=assess(w,ns,bill,witness)
    result.update({'exact_d1_identity':True,'exact_subdomain':True,'all_origin_names_absent':True,'replay_schema_exact':True,'zero_admission_and_nonces':True,'provider_mutations':False})
    (Path(os.environ['RUNNER_TEMP'])/'origin-capacity.json').write_text(json.dumps(result,sort_keys=True)+'\n')
    print('READ_ONLY_INTENDED_ACCOUNT_CAPACITY='+json.dumps(result,sort_keys=True))
    print('ORIGIN_CAPACITY_EVIDENCE_ONLY_NO_PROVIDER_MUTATION')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('ORIGIN_CAPACITY_READ_FAILURE_TYPE='+type(e).__name__,flush=True)
        raise SystemExit(1)
