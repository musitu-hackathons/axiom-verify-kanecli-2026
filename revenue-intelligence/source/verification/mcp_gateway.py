"""Restricted loopback MCP prototype, not an Internet-facing production server.
Single operator-configured stream. Test bearer key, NOT OAuth or tenant identity.
No dispatch, signing, network fetching, or agent-controlled configuration.
"""
import argparse,hashlib,hmac,json,re
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from review_cli import unique
from recovery_anchor import verify as verify_recovery
from witness import RemoteWitness
from trust_boundary import TrustBoundary,MAX_BYTES,valid_config

PROTOCOL='2025-11-25'
VERSIONS={PROTOCOL,'2025-06-18','2025-03-26'}
TOOLS={
    'qualify':'Validate a signed buyer evidence snapshot.',
    'procurement':'Parse a signed procurement record; discovery only.',
    'dedupe':'Check a signed contact snapshot; not a contact reservation.',
    'offer':'Check a signed commercial offer.',
    'authorization_preview':'Evaluate eligibility; no execution authority.',
    'replay':'Replay signed contract state records.',
    'settlement':'Reconcile signed payment and refund records; not provider authentication.',
}
SCHEMA={'type':'object','properties':{'envelope':{'type':'object','properties':{'document':{'type':'object'},'signature':{'type':'string'}},'required':['document','signature'],'additionalProperties':False}},'required':['envelope'],'additionalProperties':False}

def reject_constant(value):raise ValueError('non-finite JSON')
def hold(reason):return {'status':'HOLD','reason':reason,'authority':'NONE'}
def tool_result(answer):return {'content':[{'type':'text','text':json.dumps(answer,sort_keys=True,allow_nan=False)}],'structuredContent':answer,'isError':answer['status']!='REVIEW_SIGNATURE_VALID'}

class Handler(BaseHTTPRequestHandler):
    # Single-request connections and bounded socket wait. Use a production SDK,
    # TLS, OAuth and ingress resource controls before remote exposure.
    def setup(self):
        self.request.settimeout(5)
        super().setup()
    def log_message(self,*args):pass
    def reply(self,status,body=None):
        data=b'' if body is None else json.dumps(body,allow_nan=False,separators=(',',':')).encode()
        self.send_response(status)
        self.send_header('Cache-Control','no-store');self.send_header('Connection','close')
        self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)))
        if status==401:self.send_header('WWW-Authenticate','Bearer')
        self.end_headers();self.wfile.write(data);self.close_connection=True
    def allowed(self):
        if self.headers.get_all('Host')!=['127.0.0.1:'+str(self.server.server_port)] or self.headers.get_all('Origin'):
            self.reply(403);return False
        auth=self.headers.get_all('Authorization') or []
        if len(auth)!=1 or not re.fullmatch(r'Bearer [A-Za-z0-9_-]{43,128}',auth[0]) or not hmac.compare_digest(hashlib.sha256(auth[0][7:].encode()).hexdigest(),self.server.token_hash):
            self.reply(401);return False
        if self.path!='/mcp':self.reply(404);return False
        return True
    def do_GET(self):
        if self.allowed():self.reply(405)
    def do_DELETE(self):
        if self.allowed():self.reply(405)
    def do_POST(self):
        if not self.allowed():return
        lengths=self.headers.get_all('Content-Length') or []
        if self.headers.get_all('Transfer-Encoding') or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,8}',lengths[0]):self.reply(400);return
        n=int(lengths[0])
        if not 0<n<=MAX_BYTES:self.reply(413);return
        if self.headers.get_all('Content-Type')!=['application/json']:self.reply(415);return
        versions=self.headers.get_all('MCP-Protocol-Version') or []
        if len(versions)>1 or (versions and versions[0] not in VERSIONS):self.reply(400);return
        try:
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError('truncated')
            q=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
            if not isinstance(q,dict) or q.get('jsonrpc')!='2.0' or set(q)-{'jsonrpc','id','method','params'} or not isinstance(q.get('method'),str) or not isinstance(q.get('params',{}),dict):raise ValueError('request')
            if 'id' not in q:
                if q['method']=='notifications/initialized':self.reply(202);return
                raise ValueError('unsupported notification')
            if type(q['id']) not in (str,int):raise ValueError('id')
        except (ValueError,TypeError,RecursionError,OSError):self.reply(400);return
        out={'jsonrpc':'2.0','id':q['id']};method=q['method'];p=q.get('params',{})
        if method=='initialize' and isinstance(p.get('protocolVersion'),str):
            out['result']={'protocolVersion':p['protocolVersion'] if p['protocolVersion'] in VERSIONS else PROTOCOL,'capabilities':{'tools':{}},'serverInfo':{'name':'musitu-revenue-readonly','version':'2.0.0'}}
        elif method=='ping':out['result']={}
        elif method=='tools/list':
            out['result']={'tools':[{'name':name,'description':desc+' Advances durable review history; no commercial execution authority.','inputSchema':SCHEMA,'annotations':{'readOnlyHint':False,'destructiveHint':True,'openWorldHint':False}} for name,desc in TOOLS.items()]}
        elif method=='tools/call' and isinstance(p.get('name'),str) and p['name'] in TOOLS:
            a=p.get('arguments');e=a.get('envelope') if isinstance(a,dict) else None
            if set(p)-{'name','arguments','_meta'} or not isinstance(a,dict) or set(a)!={'envelope'} or not isinstance(e,dict) or not isinstance(e.get('document'),dict) or e['document'].get('operation')!=p['name']:
                answer=hold('TOOL_OR_ENVELOPE_MISMATCH')
            else:answer=self.server.boundary.evaluate(e)
            out['result']=tool_result(answer)
        else:out['error']={'code':-32601,'message':'Method or tool not supported'}
        self.reply(200,out)

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=0)
    for x in ('public-key','state','stream','expected-key-sha256','token-sha256'):p.add_argument('--'+x,required=True)
    p.add_argument('--minimum-sequence',type=int,required=True);p.add_argument('--recovery-anchor-sha256');p.add_argument('--witness-url');p.add_argument('--witness-token-file');p.add_argument('--allow-loopback-witness-test',action='store_true');a=p.parse_args()
    if not valid_config(a.stream,a.expected_key_sha256,a.minimum_sequence) or not re.fullmatch(r'[0-9a-f]{64}',a.token_sha256):p.error('invalid operator configuration')
    if not Path(a.state).is_file() or not Path(a.public_key).is_file():p.error('operator state or pin missing')
    if a.recovery_anchor_sha256 is not None and not verify_recovery(a.state,stream=a.stream,signer=a.expected_key_sha256,expected=a.recovery_anchor_sha256):p.error('recovery anchor mismatch or invalid state')
    witness=None
    if a.witness_url or a.witness_token_file or a.allow_loopback_witness_test:
        try:
            if not a.witness_url or not a.witness_token_file:raise ValueError('incomplete witness configuration')
            with open(a.witness_token_file,encoding='ascii') as f:token=f.read(130).strip()
            witness=RemoteWitness(a.witness_url,token,loopback_test=a.allow_loopback_witness_test)
        except (OSError,ValueError):p.error('invalid witness configuration')
    with HTTPServer(('127.0.0.1',a.port),Handler) as server:
        server.boundary=TrustBoundary(a.public_key,a.state,stream=a.stream,expected_key_sha256=a.expected_key_sha256,minimum_sequence=a.minimum_sequence,witness=witness)
        server.token_hash=a.token_sha256;print(server.server_port,flush=True);server.serve_forever()
if __name__=='__main__':main()
