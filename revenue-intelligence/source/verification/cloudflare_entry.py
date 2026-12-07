"""Cloudflare Python Worker candidate. Synthetic staging only; no production OAuth."""
import json, re
from urllib.parse import urlsplit
from workers import WorkerEntrypoint, DurableObject, Response
from js import crypto, Uint8Array, fetch, Object
from pyodide.ffi import to_js
from cloudflare_port import PortableBoundary, bearer_ok, hold
from trust_boundary import MAX_BYTES
from review_cli import unique

NAMES=('qualify','procurement','dedupe','offer','authorization_preview','replay','settlement')
VERSIONS=('2025-11-25','2025-06-18','2025-03-26')
SCHEMA={'type':'object','properties':{'envelope':{'type':'object','properties':{'document':{'type':'object'},'signature':{'type':'string'}},'required':['document','signature'],'additionalProperties':False}},'required':['envelope'],'additionalProperties':False}

def reply(body,status=200):return Response(json.dumps(body,separators=(',',':'),allow_nan=False),status=status,headers={'Content-Type':'application/json','Cache-Control':'no-store'})
def reject_constant(_):raise ValueError('non-finite JSON')

async def verify(der,msg,sig):
    key=await crypto.subtle.importKey('spki',Uint8Array.new(to_js(list(der))),'Ed25519',False,to_js(['verify']))
    return bool(await crypto.subtle.verify('Ed25519',key,Uint8Array.new(to_js(list(sig))),Uint8Array.new(to_js(list(msg)))))

class ReviewState(DurableObject):
    async def review(self,raw):
        # Never create or re-enroll state on request. Operator creates table/row separately.
        try:
            envelope=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
            sql=self.ctx.storage.sql
            body=sql.exec('SELECT body FROM reviewed_state WHERE id=1').one().body
            b=PortableBoundary(str(self.env.REVIEWER_PEM).encode('ascii'),str(body),stream=str(self.env.REVIEW_STREAM),expected_key_sha256=str(self.env.REVIEWER_PIN),minimum_sequence=int(str(self.env.MIN_SEQUENCE)))
            u=urlsplit(str(self.env.WITNESS_URL))
            token=str(self.env.WITNESS_TOKEN)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path!='/advance' or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}',token):return json.dumps(hold('WITNESS_CONFIGURATION_INVALID'))
            async def witness(before,after):
                options={'method':'POST','redirect':'manual','headers':{'Authorization':'Bearer '+token,'Content-Type':'application/json'},'body':json.dumps({'before':before,'after':after})}
                r=await fetch(u.geturl(),to_js(options,dict_converter=Object.fromEntries))
                return r.status==200 and await r.text()=='{"committed":true}'
            def commit(before,after):
                # A single conditional SQL write is atomic; no external await inside it.
                return sql.exec('UPDATE reviewed_state SET body=? WHERE id=1 AND body=?',after,before).rowsWritten==1
            return json.dumps(await b.review(envelope,verify,witness,commit),allow_nan=False)
        except Exception:return json.dumps(hold('VALIDATOR_UNAVAILABLE_OR_INVALID'))

class Default(WorkerEntrypoint):
    async def fetch(self,request):
        try:
            url=urlsplit(request.url)
            if url.path!='/mcp' or url.query:return reply({'error':'not found'},404)
            if url.scheme!='https' or url.hostname!=str(self.env.MCP_HOST) or request.headers.get('Origin'):return Response('',status=403,headers={'Cache-Control':'no-store'})
            if not bearer_ok(request.headers.get('Authorization'),str(self.env.MCP_TOKEN_SHA256)):return Response('',status=401,headers={'WWW-Authenticate':'Bearer','Cache-Control':'no-store'})
            if request.method!='POST':return reply({'error':'method'},405)
            if request.headers.get('Content-Type')!='application/json':return reply({'error':'content type'},415)
            if request.headers.get('MCP-Protocol-Version') not in (None,*VERSIONS):return reply({'error':'protocol'},400)
            length=request.headers.get('Content-Length')
            if not isinstance(length,str) or not re.fullmatch(r'[0-9]{1,8}',length) or not 0<int(length)<=MAX_BYTES:return reply({'error':'size'},413)
            raw=await request.text()
            if len(raw.encode('utf-8'))!=int(length):return reply({'error':'length'},400)
            q=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
            if not isinstance(q,dict) or q.get('jsonrpc')!='2.0' or set(q)-{'jsonrpc','id','method','params'} or not isinstance(q.get('params',{}),dict):return reply({'error':'request'},400)
            if 'id' not in q and q.get('method')=='notifications/initialized':return Response('',status=202)
            if type(q.get('id')) not in (str,int):return reply({'error':'id'},400)
            out={'jsonrpc':'2.0','id':q['id']};p=q.get('params',{});method=q.get('method')
            if method=='initialize' and isinstance(p.get('protocolVersion'),str):out['result']={'protocolVersion':p['protocolVersion'] if p['protocolVersion'] in VERSIONS else VERSIONS[0],'capabilities':{'tools':{}},'serverInfo':{'name':'musitu-revenue-staging','version':'2.0.0'}}
            elif method=='ping':out['result']={}
            elif method=='tools/list':out['result']={'tools':[{'name':n,'description':'Review signed snapshot and advance durable review history; no commercial execution authority: '+n,'inputSchema':SCHEMA,'annotations':{'readOnlyHint':False,'destructiveHint':True,'openWorldHint':False}} for n in NAMES]}
            elif method=='tools/call' and p.get('name') in NAMES:
                a=p.get('arguments');e=a.get('envelope') if isinstance(a,dict) else None
                if set(p)-{'name','arguments','_meta'} or not isinstance(a,dict) or set(a)!={'envelope'} or not isinstance(e,dict) or not isinstance(e.get('document'),dict) or e['document'].get('operation')!=p['name']:answer=hold('TOOL_OR_ENVELOPE_MISMATCH')
                else:
                    stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(str(self.env.REVIEW_STREAM)))
                    answer=json.loads(await stub.review(json.dumps(e,allow_nan=False)))
                out['result']={'content':[{'type':'text','text':json.dumps(answer,allow_nan=False)}],'structuredContent':answer,'isError':answer.get('status')!='REVIEW_SIGNATURE_VALID'}
            else:out['error']={'code':-32601,'message':'Method or tool not supported'}
            return reply(out)
        except Exception:return reply({'error':'request unavailable'},503)
