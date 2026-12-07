"""OAuth resource-server candidate, separate from the fixed-bearer staging Worker.
No issuer, enrollment, or independently administered witness is supplied by this module.
"""
import base64,hashlib,json,re,time
from urllib.parse import urlencode,quote_plus,urlsplit
from workers import WorkerEntrypoint,DurableObject,Response
from js import fetch,Object,AbortSignal
from pyodide.ffi import to_js
from cloudflare_entry import NAMES,VERSIONS,SCHEMA,reply,reject_constant,verify
from cloudflare_port import PortableBoundary,hold,public_der
from oauth_resource import ResourcePolicy,SCOPE,https_url
from review_cli import unique
from trust_boundary import MAX_BYTES,valid_config

METADATA='/.well-known/oauth-protected-resource/mcp'

def read_json(raw):return json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)

def policy(env):return ResourcePolicy(read_json(str(env.OAUTH_POLICY_JSON)))

def tenant_config(env,p,tenant):
    rows=read_json(str(env.TENANT_REVIEW_CONFIG_JSON))
    if not isinstance(rows,dict) or set(rows)!=set(p.tenants):raise ValueError('tenant configuration')
    endpoints=set();tokens=set()
    for name,r in rows.items():
        if not isinstance(r,dict) or set(r)!={'stream','pem','pin','minimum_sequence','witness_url','witness_token'}:raise ValueError('tenant configuration')
        if r['stream']!=p.tenants[name] or not valid_config(r['stream'],r['pin'],r['minimum_sequence']):raise ValueError('tenant configuration')
        pem=r['pem'].encode('ascii');public_der(pem)
        if hashlib.sha256(pem).hexdigest()!=r['pin']:raise ValueError('reviewer pin')
        u=https_url(r['witness_url']);t=r['witness_token']
        if urlsplit(u).path!='/advance' or not isinstance(t,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}',t) or u in endpoints or t in tokens:raise ValueError('witness isolation')
        endpoints.add(u);tokens.add(t)
    return rows[tenant]

class TenantReviewState(DurableObject):
    async def review_for(self,tenant,stream,raw):
        try:
            p=policy(self.env)
            if p.tenants.get(tenant)!=stream or str(self.ctx.id)!=str(self.env.REVIEW_STATE.idFromName(tenant)):return json.dumps(hold('TENANT_STREAM_MISMATCH'))
            c=tenant_config(self.env,p,tenant)
            envelope=read_json(raw)
            if not isinstance(envelope,dict) or not isinstance(envelope.get('document'),dict) or envelope['document'].get('stream')!=stream:return json.dumps(hold('TENANT_STREAM_MISMATCH'))
            sql=self.ctx.storage.sql
            body=sql.exec('SELECT body FROM reviewed_state WHERE id=1').one().body
            boundary=PortableBoundary(c['pem'].encode('ascii'),str(body),stream=stream,expected_key_sha256=c['pin'],minimum_sequence=c['minimum_sequence'])
            async def witness(before,after):
                opts={'method':'POST','redirect':'manual','headers':{'Authorization':'Bearer '+c['witness_token'],'Content-Type':'application/json'},'body':json.dumps({'before':before,'after':after}),'signal':AbortSignal.timeout(5000)}
                r=await fetch(c['witness_url'],to_js(opts,dict_converter=Object.fromEntries))
                return r.status==200 and await r.text()=='{"committed":true}'
            def commit(before,after):return sql.exec('UPDATE reviewed_state SET body=? WHERE id=1 AND body=?',after,before).rowsWritten==1
            return json.dumps(await boundary.review(envelope,verify,witness,commit),allow_nan=False)
        except Exception:return json.dumps(hold('VALIDATOR_UNAVAILABLE_OR_INVALID'))

class Default(WorkerEntrypoint):
    async def introspect(self,token):
        url=https_url(str(self.env.OAUTH_INTROSPECTION_URL))
        client=str(self.env.OAUTH_RESOURCE_CLIENT_ID);secret=str(self.env.OAUTH_RESOURCE_CLIENT_SECRET)
        if not client or not secret or client=='None' or secret=='None' or len(client)>512 or len(secret)>2048:raise ValueError('missing introspection credential')
        basic=base64.b64encode((quote_plus(client)+':'+quote_plus(secret)).encode('ascii')).decode('ascii')
        opts={'method':'POST','redirect':'manual','headers':{'Authorization':'Basic '+basic,'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'},'body':urlencode({'token':token,'token_type_hint':'access_token'}),'signal':AbortSignal.timeout(5000)}
        r=await fetch(url,to_js(opts,dict_converter=Object.fromEntries))
        if r.status!=200:return None
        raw=await r.text()
        if not isinstance(raw,str) or len(raw.encode('utf-8'))>16384:return None
        return read_json(raw)
    async def fetch(self,request):
        try:
            p=policy(self.env);resource=urlsplit(p.resource);u=urlsplit(request.url)
            if u.scheme!='https' or u.netloc!=resource.netloc or u.query or u.fragment or request.headers.get('Origin'):return Response('',status=403,headers={'Cache-Control':'no-store'})
            if u.path==METADATA and request.method=='GET':return reply(p.metadata())
            if u.path!='/mcp' or resource.path!='/mcp':return reply({'error':'not found'},404)
            principal=await p.authorize(request.headers.get('Authorization'),self.introspect,int(time.time()))
            if principal is None:
                challenge='Bearer resource_metadata="https://'+resource.netloc+METADATA+'", scope="'+SCOPE+'"'
                return Response('',status=401,headers={'WWW-Authenticate':challenge,'Cache-Control':'no-store'})
            if request.method!='POST':return reply({'error':'method'},405)
            if request.headers.get('Content-Type')!='application/json':return reply({'error':'content type'},415)
            if request.headers.get('MCP-Protocol-Version') not in (None,*VERSIONS):return reply({'error':'protocol'},400)
            length=request.headers.get('Content-Length')
            if not isinstance(length,str) or not re.fullmatch(r'[0-9]{1,8}',length) or not 0<int(length)<=MAX_BYTES:return reply({'error':'size'},413)
            raw=await request.text()
            if len(raw.encode('utf-8'))!=int(length):return reply({'error':'length'},400)
            q=read_json(raw)
            if not isinstance(q,dict) or q.get('jsonrpc')!='2.0' or set(q)-{'jsonrpc','id','method','params'} or not isinstance(q.get('params',{}),dict):return reply({'error':'request'},400)
            if 'id' not in q and q.get('method')=='notifications/initialized':return Response('',status=202)
            if type(q.get('id')) not in (str,int):return reply({'error':'id'},400)
            out={'jsonrpc':'2.0','id':q['id']};params=q.get('params',{});method=q.get('method')
            if method=='initialize' and isinstance(params.get('protocolVersion'),str):out['result']={'protocolVersion':params['protocolVersion'] if params['protocolVersion'] in VERSIONS else VERSIONS[0],'capabilities':{'tools':{}},'serverInfo':{'name':'musitu-revenue-oauth-candidate','version':'2.0.0'}}
            elif method=='ping':out['result']={}
            elif method=='tools/list':out['result']={'tools':[{'name':n,'description':'Review signed tenant snapshot and advance durable review history; no commercial execution authority: '+n,'inputSchema':SCHEMA,'securitySchemes':[{'type':'oauth2','scopes':[SCOPE]}],'annotations':{'readOnlyHint':False,'destructiveHint':True,'openWorldHint':False}} for n in NAMES]}
            elif method=='tools/call' and params.get('name') in NAMES:
                a=params.get('arguments');e=a.get('envelope') if isinstance(a,dict) else None
                if set(params)-{'name','arguments','_meta'} or not isinstance(a,dict) or set(a)!={'envelope'} or not isinstance(e,dict) or not isinstance(e.get('document'),dict) or e['document'].get('operation')!=params['name']:answer=hold('TOOL_OR_ENVELOPE_MISMATCH')
                else:
                    async def review(tenant,stream,envelope):
                        stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(tenant))
                        return read_json(await stub.review_for(tenant,stream,json.dumps(envelope,allow_nan=False)))
                    answer=await p.route(principal,e,review)
                out['result']={'content':[{'type':'text','text':json.dumps(answer,allow_nan=False)}],'structuredContent':answer,'isError':answer.get('status')!='REVIEW_SIGNATURE_VALID'}
            else:out['error']={'code':-32601,'message':'Method or tool not supported'}
            return reply(out)
        except Exception:return reply({'error':'request unavailable'},503)
