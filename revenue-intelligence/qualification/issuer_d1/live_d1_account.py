"""One isolated intended-account D1 OAuth test. No production route or customer admission."""
import base64, hashlib, json, os, pathlib, re, secrets, signal, time
import urllib.error, urllib.parse, urllib.request

ACCOUNT=os.environ['CF_ACCOUNT']
TOKEN=os.environ['CF_TOKEN']
DBID='93133f63-804d-4749-9a5a-684b2d9a19f8'
DBNAME='musitu-revenue-v2-oauth-dedicated'
RUN=os.environ['GITHUB_RUN_ID']
ATTEMPT=os.environ['GITHUB_RUN_ATTEMPT']
assert re.fullmatch('[a-fA-F0-9]{32}',ACCOUNT) and re.fullmatch('[A-Za-z0-9_-]{20,256}',TOKEN)
assert RUN.isdigit() and ATTEMPT.isdigit()
NAME='musitu-revenue-d1-qual-'+RUN+'-'+ATTEMPT
ROOT='/accounts/'+ACCOUNT
DB=ROOT+'/d1/database/'+DBID
SCRIPT=ROOT+'/workers/scripts/'+NAME
RESOURCE='https://revenue-v2-stage.mftintelligence.com/mcp'
CALLBACK='https://chatgpt.com/connector/oauth/revenue-qualification'
UA='MUSITU-Revenue-D1-Qualification/2.0'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def http(url,method='GET',body=None,headers=None):
    req=urllib.request.Request(url,data=body,method=method,headers={'User-Agent':UA,**(headers or {})})
    try:
        with op.open(req,timeout=15) as r:return r.status,r.headers,r.read(2000001)
    except urllib.error.HTTPError as e:return e.code,e.headers,e.read(2000001)
def api(label,path,method='GET',body=None,ctype='application/json',expect=200):
    data=json.dumps(body).encode() if isinstance(body,(dict,list)) else body
    status,_,raw=http('https://api.cloudflare.com/client/v4'+path,method,data,{'Authorization':'Bearer '+TOKEN,'Content-Type':ctype})
    assert len(raw)<=2000000,'API_RESPONSE_OVERSIZE'
    d=json.loads(raw);assert isinstance(d,dict)
    errors=d.get('errors') or []
    print(label+'_HTTP='+str(status)+' CODES='+str([x['code'] for x in errors if isinstance(x,dict) and type(x.get('code')) is int]),flush=True)
    if expect==404:
        assert status==404,label+'_EXISTS'
        return None
    assert status//100==2 and d.get('success') is True and not errors,label+'_REJECTED'
    return d.get('result')
def query(label,sql,params=None):
    r=api(label,DB+'/query','POST',{'sql':sql,**({'params':params} if params is not None else {})})
    assert isinstance(r,list) and len(r)==1 and r[0].get('success') is True,label+'_QUERY_REJECTED'
    return r[0].get('results',[])
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def obj(result,status):
    st,_,raw=result
    assert st==status,'UNEXPECTED_HTTP_'+str(st)+'_EXPECTED_'+str(status)
    x=json.loads(raw);assert isinstance(x,dict)
    return x
def main():
    rd=api('EXACT_D1',DB)
    assert rd.get('uuid')==DBID and rd.get('name')==DBNAME,'DB_IDENTITY_UNVERIFIED'
    # Do not adopt an existing Worker or a previously populated identity database.
    api('NEW_WORKER_NAME',SCRIPT+'/settings',expect=404)
    for table in ('revenue_members','revenue_clients','revenue_flows','revenue_codes','revenue_tokens'):
        assert query('EMPTY_D1_CHECK','SELECT count(*) AS n FROM '+table)==[{'n':0}],'D1_NOT_EMPTY_NO_REUSE'
    sub=api('ACCOUNT_SUBDOMAIN',ROOT+'/workers/subdomain')
    assert isinstance(sub,dict) and re.fullmatch('[a-z0-9][a-z0-9-]{0,62}',str(sub.get('subdomain',''))),'SUBDOMAIN_UNVERIFIED'
    host=NAME+'.'+sub['subdomain']+'.workers.dev'
    issuer='https://'+host
    source=pathlib.Path('canonical-issuer/auth/revenue_v2_oauth_worker.mjs').read_bytes()
    old=b"const ISSUER='https://revenue-v2-auth.mftintelligence.com';"
    assert source.count(old)==1,'ISSUER_SOURCE_UNVERIFIED'
    # Exact one-line qualification-only origin substitution; no auth logic change.
    new=("const ISSUER='"+issuer+"';").encode()
    test_source=source.replace(old,new)
    assert test_source.replace(new,old)==source
    print('QUALIFICATION_SOURCE_SHA256='+hashlib.sha256(test_source).hexdigest())
    print('QUALIFICATION_HOST='+host,flush=True)
    cid='qual_'+RUN+'_'+ATTEMPT
    iid='resource_'+RUN+'_'+ATTEMPT
    secret=secrets.token_urlsafe(48)
    basic='Basic '+base64.b64encode((iid+':'+secret).encode()).decode()
    subjects=['qual-a-'+RUN,'qual-b-'+RUN]
    keys=[secrets.token_urlsafe(48),secrets.token_urlsafe(48)]
    def form(path,fields,headers=None):
        return http(issuer+path,'POST',urllib.parse.urlencode(fields).encode(),{'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json',**(headers or {})})
    def inspect(t,auth=basic):
        return form('/oauth/introspect',{'token':t,'token_type_hint':'access_token'},{'Authorization':auth})
    def close():
        api('CLOSE_INGRESS',SCRIPT+'/subdomain','POST',{'enabled':False,'previews_enabled':False})
        for _ in range(8):
            s=api('CLOSURE_READBACK',SCRIPT+'/subdomain')
            if s.get('enabled') is False and s.get('previews_enabled') is False:
                print('QUALIFICATION_INGRESS_CLOSED',flush=True);return
            time.sleep(2)
        raise RuntimeError('INGRESS_CLOSURE_UNVERIFIED')
    def exchange(key):
        v=secrets.token_urlsafe(48)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip('=')
        state=secrets.token_urlsafe(24)
        q={'response_type':'code','client_id':cid,'redirect_uri':CALLBACK,'resource':RESOURCE,'scope':'revenue.review','code_challenge':challenge,'code_challenge_method':'S256','state':state}
        st,h,b=http(issuer+'/oauth/authorize?'+urllib.parse.urlencode(q))
        assert st==200,'AUTHORIZE_GET_REJECTED'
        flow=re.search(r'name="flow_id" value="([A-Za-z0-9_-]+)"',b.decode())
        assert flow and h.get('Set-Cookie'),'FLOW_COOKIE_MISSING'
        st,h,_=form('/oauth/authorize',{'flow_id':flow.group(1),'account_key':key},{'Cookie':h['Set-Cookie'].split(';',1)[0]})
        assert st==302,'AUTHORIZE_POST_REJECTED'
        u=urllib.parse.urlsplit(h['Location'])
        assert (u.scheme,u.netloc,u.path)==('https','chatgpt.com','/connector/oauth/revenue-qualification')
        qs=urllib.parse.parse_qs(u.query);assert qs.get('state')==[state]
        fields={'grant_type':'authorization_code','client_id':cid,'redirect_uri':CALLBACK,'resource':RESOURCE,'code':qs['code'][0],'code_verifier':v}
        t=obj(form('/oauth/token',fields),200)
        assert t.get('scope')=='revenue.review' and t.get('expires_in')==900 and 'refresh_token' not in t
        assert form('/oauth/token',fields)[0]==400,'CODE_REPLAY_ACCEPTED'
        return t['access_token']
    def active(t,sub):
        x=obj(inspect(t),200)
        assert x.get('active') is True and x.get('sub')==sub and x.get('aud')==RESOURCE and x.get('iss')==issuer and x.get('client_id')==cid and x.get('scope')=='revenue.review' and x['exp']-x['iat']==900 and 'tenant' not in x
    def inactive(t):assert obj(inspect(t),200)=={'active':False},'TOKEN_STILL_ACTIVE'
    created=False;fixture_attempted=False;passed=False
    try:
        meta={'main_module':'issuer.mjs','compatibility_date':'2026-09-04','bindings':[{'type':'d1','name':'REVENUE_OAUTH_DB','id':DBID},{'type':'plain_text','name':'REVENUE_INTROSPECTION_CLIENT_ID','text':iid},{'type':'secret_text','name':'REVENUE_INTROSPECTION_SECRET_SHA256','text':sha(secret)}]}
        boundary='musitu-'+secrets.token_hex(20)
        def part(n,typ,b,filename=None):
            header='--'+boundary+'\r\nContent-Disposition: form-data; name="'+n+'"'
            if filename:header+='; filename="'+filename+'"'
            return (header+'\r\nContent-Type: '+typ+'\r\n\r\n').encode()+b+b'\r\n'
        raw=part('metadata','application/json',json.dumps(meta).encode())+part('issuer.mjs','application/javascript+module',test_source,'issuer.mjs')+('--'+boundary+'--\r\n').encode()
        created=True
        api('ISOLATED_D1_WORKER_UPLOAD',SCRIPT,'PUT',raw,'multipart/form-data; boundary='+boundary)
        close()
        b=api('WORKER_BINDING_READBACK',SCRIPT+'/settings').get('bindings')
        assert isinstance(b,list) and len(b)==3 and {x['name'] for x in b}=={'REVENUE_OAUTH_DB','REVENUE_INTROSPECTION_CLIENT_ID','REVENUE_INTROSPECTION_SECRET_SHA256'}
        assert any(x.get('name')=='REVENUE_OAUTH_DB' and x.get('type')=='d1' and x.get('id')==DBID for x in b),'D1_BINDING_UNVERIFIED'
        print('EXACT_D1_WORKER_BINDING_VERIFIED',flush=True)
        # Only unique, synthetic fixtures, no real users.
        fixture_attempted=True
        now=int(time.time())
        for sub,key,tenant in zip(subjects,keys,['fixture-a','fixture-b']):
            query('ENROLL_SYNTHETIC_MEMBER','INSERT INTO revenue_members(subject,tenant,key_hash,key_expires,enabled,generation) VALUES(?,?,?,?,1,1)',[sub,tenant,sha(key),now+600])
        query('ENROLL_SYNTHETIC_CLIENT','INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)',[cid,CALLBACK])
        api('TEMPORARY_QUALIFICATION_INGRESS',SCRIPT+'/subdomain','POST',{'enabled':True,'previews_enabled':False})
        s=api('INGRESS_READBACK',SCRIPT+'/subdomain')
        assert s.get('enabled') is True and s.get('previews_enabled') is False
        deadline=time.monotonic()+120;streak=0
        while time.monotonic()<deadline:
            try:
                st,_,raw=http(issuer+'/.well-known/oauth-authorization-server')
                doc=json.loads(raw) if st==200 else {}
                ok=st==200 and doc.get('issuer')==issuer and doc.get('introspection_endpoint')==issuer+'/oauth/introspect' and doc.get('scopes_supported')==['revenue.review']
                print('DISCOVERY_HTTP='+str(st),flush=True)
            except (OSError,ValueError):ok=False
            streak=streak+1 if ok else 0
            if streak==3:break
            time.sleep(3)
        assert streak==3,'DISCOVERY_UNVERIFIED'
        assert inspect('unknown','')[0]==401,'UNAUTHENTICATED_INTROSPECTION_ACCEPTED'
        inactive('unknown')
        a,b=exchange(keys[0]),exchange(keys[1])
        active(a,subjects[0]);active(b,subjects[1])
        print('LIVE_D1_PKCE_TWO_TENANTS_AND_REPLAY_DENIAL_PASS',flush=True)
        assert obj(form('/oauth/revoke',{'token':a,'client_id':cid}),200)=={}
        inactive(a);active(b,subjects[1])
        query('ROTATE_MEMBER_DISABLED','UPDATE revenue_members SET enabled=0 WHERE subject=?',[subjects[1]])
        query('ROTATE_MEMBER_ENABLED','UPDATE revenue_members SET enabled=1 WHERE subject=?',[subjects[1]])
        inactive(b)
        c=exchange(keys[0]);active(c,subjects[0])
        query('EXPIRE_SYNTHETIC_TOKEN','UPDATE revenue_tokens SET exp=0 WHERE hash=? AND client_id=?',[sha(c),cid])
        inactive(c)
        d=exchange(keys[0]);active(d,subjects[0])
        query('DISABLE_SYNTHETIC_CLIENT','UPDATE revenue_clients SET enabled=0 WHERE client_id=?',[cid])
        inactive(d)
        print('LIVE_D1_REVOCATION_EXPIRY_AND_CLIENT_ROTATION_PASS',flush=True)
        passed=True
    finally:
        # Close ingress first, then retire only this run's identities even on failure.
        try:
            if created:close()
        finally:
            if fixture_attempted:
                for sub in subjects:query('RETIRE_SYNTHETIC_MEMBER','UPDATE revenue_members SET enabled=0 WHERE subject=?',[sub])
                query('RETIRE_SYNTHETIC_CLIENT','UPDATE revenue_clients SET enabled=0 WHERE client_id=?',[cid])
                query('REVOKE_SYNTHETIC_TOKENS','UPDATE revenue_tokens SET revoked=1 WHERE client_id=?',[cid])
                assert query('MEMBERSHIP_RETIREMENT_READBACK','SELECT count(*) AS n FROM revenue_members WHERE enabled=1')==[{'n':0}]
                assert query('CLIENT_RETIREMENT_READBACK','SELECT count(*) AS n FROM revenue_clients WHERE enabled=1')==[{'n':0}]
                assert query('TOKEN_RETIREMENT_READBACK','SELECT count(*) AS n FROM revenue_tokens WHERE revoked=0')==[{'n':0}]
                print('ALL_SYNTHETIC_IDENTITIES_AND_TOKENS_RETIRED',flush=True)
    assert passed
    print('ACTUAL_D1_HTTPS_OAUTH_QUALIFICATION_PASS_NO_CUSTOMER_ADMISSION',flush=True)
if __name__=='__main__':
    def interrupted(*_):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
    try:main()
    except BaseException as e:
        print('QUALIFICATION_FAILURE_TYPE='+type(e).__name__,flush=True)
        if isinstance(e,(AssertionError,RuntimeError)) and re.fullmatch('[A-Z0-9_]+',str(e)):print(str(e),flush=True)
        raise SystemExit(1)
