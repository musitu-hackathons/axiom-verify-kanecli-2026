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
        if query is not None:
            stage='D1_'+next(k.upper() for k,v in QUERIES.items() if v==query)
        elif path=='/d1/database/'+DB:stage='EXACT_D1'
        elif path=='/workers/subdomain':stage='ACCOUNT_SUBDOMAIN'
        elif path=='/workers/scripts':stage='WORKER_INVENTORY'
        elif path=='/subscriptions':stage='SUBSCRIPTIONS'
        elif absent:stage='ABSENCE_'+next(n.upper().replace('-','_') for n in PROPOSED if path=='/workers/scripts/'+n+'/settings')
        else:stage='DURABLE_NAMESPACE_INVENTORY'
        print('ORIGIN_READ_STAGE='+stage,flush=True)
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
        errors=body.get('errors',[])
        if isinstance(errors,list) and len(errors)<=100 and all(isinstance(x,dict) and type(x.get('code')) is int and 0<=x['code']<=1000000000 for x in errors):
            codes=str([x['code'] for x in errors])
        else:codes='INVALID'
        print('ORIGIN_READ_HTTP='+str(status)+' CODES='+codes,flush=True)
        # This endpoint actually returns null errors; pagination fields are optional.
        # Validate all supplied fields, never treat an ambiguous response as complete.
        if stage=='DURABLE_NAMESPACE_INVENTORY' and (errors is None or errors==[]):
            page=int(re.search(r'page=([0-9]+)',path).group(1))
            result=body.get('result');info=body.get('result_info')
            fields=('page','per_page','count','total_count','total_pages')
            shape={k:('MISSING' if k not in info else type(info[k]).__name__) for k in fields} if isinstance(info,dict) else {'info_type':type(info).__name__}
            print('NAMESPACE_PAGINATION_SHAPE='+json.dumps(shape,sort_keys=True),flush=True)
            assert status==200 and body.get('success') is True and isinstance(result,list) and isinstance(info,dict),'NAMESPACE_ENVELOPE_UNVERIFIED'
            assert len(result)<=100 and all(k not in info or info[k] is None or (type(info[k]) is int and info[k]>=0) for k in fields),'NAMESPACE_METADATA_UNVERIFIED'
            if info.get('page') is not None:assert info['page']==page,'NAMESPACE_PAGE_UNVERIFIED'
            if info.get('per_page') is not None:assert info['per_page']==100,'NAMESPACE_PAGE_SIZE_UNVERIFIED'
            if info.get('count') is not None:assert info['count']==len(result),'NAMESPACE_COUNT_UNVERIFIED'
            total=info.get('total_count');pages=info.get('total_pages')
            if total is not None:
                assert total<=10000 and (pages is None or pages==(total+99)//100 or (total==0 and pages==1)),'NAMESPACE_TOTAL_UNVERIFIED'
                assert page<=max((total+99)//100,1) and len(result)==min(100,max(0,total-(page-1)*100)),'NAMESPACE_TOTAL_COUNT_UNVERIFIED'
            elif pages is not None:
                assert pages<=100 and page<=max(pages,1),'NAMESPACE_TOTAL_PAGES_UNVERIFIED'
                assert (pages!=0 or not result) and (page>=pages or len(result)==100) and (pages<=1 or page!=pages or bool(result)),'NAMESPACE_PAGE_COUNT_UNVERIFIED'
            else:
                assert info.get('page')==page and info.get('per_page')==100 and info.get('count')==len(result),'NAMESPACE_TERMINAL_PAGE_EVIDENCE_REQUIRED'
            errors=[]
            print('NAMESPACE_RESPONSE_PAGE_VERIFIED',flush=True)
        elif not isinstance(errors,list):
            print('ORIGIN_READ_ERRORS_KIND='+type(errors).__name__,flush=True)
        assert isinstance(errors,list),'PROVIDER_ERROR_ENVELOPE_INVALID'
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
    ns=[];known_total=None;known_pages=None;expect_empty=False
    for page in range(1,102):
        rows,i=get('/workers/durable_objects/namespaces?page='+str(page)+'&per_page=100')
        assert isinstance(rows,list) and len(rows)<=100 and isinstance(i,dict)
        if expect_empty:assert not rows,'NAMESPACE_SHORT_PAGE_NOT_TERMINAL'
        ns.extend(rows)
        assert len(ns)<=99,'INSUFFICIENT_CONSERVATIVE_CAPACITY'
        total=i.get('total_count');pages=i.get('total_pages')
        if total is not None:
            assert known_total is None or known_total==total,'NAMESPACE_TOTAL_CHANGED'
            known_total=total
        if pages is not None:
            assert known_pages is None or known_pages==pages,'NAMESPACE_PAGE_TOTAL_CHANGED'
            known_pages=pages
        if known_total is not None:
            assert len(ns)<=known_total,'NAMESPACE_TOTAL_MISMATCH'
            if len(ns)==known_total:break
            assert rows and len(rows)==100,'NAMESPACE_INCOMPLETE'
        elif known_pages is not None:
            if page>=known_pages:break
            assert len(rows)==100,'NAMESPACE_INCOMPLETE'
        else:
            # Count-only pagination needs an explicit empty terminal page, not just a short first page.
            if not rows and (page==1 or expect_empty):break
            expect_empty=len(rows)<100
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
    # Emit only bounded allowlisted categories, not account IDs, names, prices or raw payloads.
    def category(v,allowed):
        if v is None:return 'MISSING_OR_NULL'
        if not isinstance(v,str):return 'NONSTRING'
        return v if v in allowed else 'OTHER'
    def price_category(v):
        if v is None:return 'MISSING_OR_NULL'
        if type(v) not in (int,float):return 'NONNUMERIC'
        if not __import__('math').isfinite(v):return 'NONFINITE'
        return 'ZERO' if v==0 else 'POSITIVE' if v>0 else 'NEGATIVE'
    summary={'result_type':type(bill).__name__,'row_count':len(bill) if isinstance(bill,list) else None,'rows':[],
             'pagination':{k:('MISSING' if k not in info else type(info[k]).__name__) for k in ('count','page','per_page','total_count')} if isinstance(info,dict) else {'info_type':type(info).__name__}}
    if isinstance(bill,list):
        for row in bill[:64]:
            if not isinstance(row,dict):
                summary['rows'].append({'row_type':type(row).__name__});continue
            r=row.get('rate_plan')
            if not isinstance(r,dict):r={}
            summary['rows'].append({'id_category':category(r.get('id'),('WORKERS_BASIC','WORKERS_PAID','WORKERS_FREE','PARTNERS_WORKERS_BASIC','PARTNERS_WORKERS_SS','PARTNERS_WORKERS_ENT','free')),
                'name_category':category(r.get('public_name'),('Workers Free','Workers Free Plan','Workers Paid','Workers Paid Plan','Workers','Workers Basic')),
                'scope_category':category(r.get('scope'),('account','zone')),
                'state_category':category(row.get('state'),('Trial','Provisioned','Paid','AwaitingPayment','Cancelled','Failed','Expired')),
                'price_category':price_category(row.get('price')),
                'rate_plan_type':type(row.get('rate_plan')).__name__})
    print('BILLING_SUBSCRIPTION_SHAPE='+json.dumps(summary,sort_keys=True),flush=True)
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
        import traceback
        frames=traceback.extract_tb(e.__traceback__)
        own=[x.lineno for x in frames if Path(x.filename).name=='read_live.py']
        print('ORIGIN_CAPACITY_READ_FAILURE_TYPE='+type(e).__name__,flush=True)
        if own:print('ORIGIN_CAPACITY_READ_FAILURE_LINE='+str(own[-1]),flush=True)
        raise SystemExit(1)
