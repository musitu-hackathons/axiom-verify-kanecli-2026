import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {once} from 'node:events';
import {webcrypto,createHash,randomBytes} from 'node:crypto';
import {writeFile} from 'node:fs/promises';
import {test} from 'node:test';
import {verifyPossession} from './key_possession.mjs';
if(process.env.NODE_TEST_CONTEXT){test('standalone zero-byte candidate runtime',{skip:'Run dedicated pinned runtime workflow'},()=>{});}else await run();
async function run(){
 const host='proof.example.invalid',nonce=randomBytes(32).toString('hex'),now=1796746800;
 const key=await webcrypto.subtle.generateKey('Ed25519',true,['sign','verify']);
 const pk=Buffer.from(await webcrypto.subtle.exportKey('spki',key.publicKey));
 const sk=Buffer.from(await webcrypto.subtle.exportKey('pkcs8',key.privateKey)).toString('base64');
 const scope={role:'issuer',host,challenge_sha256:createHash('sha256').update(nonce).digest('hex'),public_pin:createHash('sha256').update(pk).digest('hex'),not_before:now-2,expires:now+115};
 // Loopback transport only. Preserve incoming body representation; translate the test URL
 // to a synthetic HTTPS hostname to exercise the exact production module's URL check.
 const worker=`import {possession} from './key_possession_zero_body_candidate.mjs';
 const scope=${JSON.stringify(scope)};
 export default {async fetch(req,env){
  const u=new URL(req.url);
  if(u.pathname==='/health')return new Response('ready');
  const incomingNull=req.body===null;
  const control=u.pathname==='/_synthetic_null_control';
  // This is an in-isolate control, not an observation of network body framing.
  const normalized=control
   ?new Request('https://'+scope.host+'/_musitu/key-possession/v1',{method:'POST',headers:{'x-musitu-proof-challenge':req.headers.get('x-musitu-proof-challenge')}})
   :new Request('https://'+scope.host+u.pathname+u.search,{method:req.method,headers:req.headers,body:req.body,redirect:'manual'});
  const res=await possession(normalized,env,scope,${now});
  return Response.json({incomingNull,normalizedNull:normalized.body===null,length:req.headers.get('content-length'),transfer:req.headers.get('transfer-encoding'),status:res.status,response:await res.text()});
 }};`;
 await writeFile('entry.mjs',worker);
 await writeFile('wrangler.toml',['name = "revenue-empty-post-local"','main = "entry.mjs"','compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]','BRIDGE_SIGNING_PKCS8_B64 = '+JSON.stringify(sk),''].join('\n'),{mode:0o600});
 const proc=spawn(process.cwd()+'/node_modules/.bin/wrangler',['dev','--local','--config','wrangler.toml','--ip','127.0.0.1','--port','8789'],{detached:true,stdio:'ignore',env:{...process.env,WRANGLER_SEND_METRICS:'false'}});
 const root='http://127.0.0.1:8789';
 try{
  let ready=false;
  for(let i=0;i<80;i++){if(proc.exitCode!==null)throw Error('LOCAL_RUNTIME_EXIT');try{const r=await fetch(root+'/health',{signal:AbortSignal.timeout(1000)});if(await r.text()==='ready'){ready=true;break}}catch{}await delay(500)}
  assert.ok(ready,'local runtime readiness');
  // Python urllib default transport and a header-free HTTP/1.1 POST control.
  const py=`import http.client,json,sys,urllib.request
nonce=sys.argv[1]
path='/_musitu/key-possession/v1'
headers={'User-Agent':'MUSITU-Revenue-V2-Qualification/2.0','Accept':'application/json','x-musitu-proof-challenge':nonce}
def req(data=None,path=path,headers=headers):
    with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8789'+path,data=data,method='POST',headers=headers),timeout=5) as r:return json.load(r)
c=http.client.HTTPConnection('127.0.0.1',8789,timeout=5)
c.putrequest('POST',path)
for k,v in headers.items():c.putheader(k,v)
c.endheaders()
raw=json.load(c.getresponse());c.close()
print(json.dumps({'header_free':raw,'urllib_default':req(),'explicit_empty':req(b''),'nonempty':req(b'x'),'wrong_nonce':req(headers={**headers,'x-musitu-proof-challenge':'0'*64}),'wrong_route':req(path='/mcp'),'synthetic_null':req(path='/_synthetic_null_control')}))
`;
  const p=spawnSync('python3',['-c',py,nonce],{encoding:'utf8',timeout:40000});
  assert.equal(p.status,0,'loopback Python client failed');
  const rows=JSON.parse(p.stdout);
  const observed=Object.fromEntries(Object.entries(rows).map(([k,v])=>[k,{incoming_null:v.incomingNull,normalized_null:v.normalizedNull,content_length:v.length,transfer_encoding:v.transfer,status:v.status}]));
  const result={classification:'PARTIAL_CANDIDATE_RUNTIME_OBSERVATION',authority:'NONE',production_admission:false,production_keys_used:false,pinned_blob:'4c38595e28227cbde85e879031b8c7f2eda8fb79',candidate_blob:'4fb7eea582b74e86460412e6e3768157c4693be5',rows:observed,synthetic_signature_verified:false};
  await writeFile('result.json',JSON.stringify(result,null,2)+'\n');
  console.log(JSON.stringify(result));
  assert.equal(rows.synthetic_null.normalizedNull,true);
  assert.equal(rows.synthetic_null.status,200);
  assert.equal(await verifyPossession(JSON.parse(rows.synthetic_null.response),scope,pk.toString('base64'),now),true);
  result.synthetic_signature_verified=true;
  for(const name of ['urllib_default','explicit_empty']){
   const r=rows[name];assert.equal(r.length,'0');assert.equal(r.incomingNull,false);assert.equal(r.normalizedNull,false);assert.equal(r.status,200);assert.equal(await verifyPossession(JSON.parse(r.response),scope,pk.toString('base64'),now),true);
  }
  // Header-free raw HTTP can be reframed by Wrangler; classify actual observation only.
  assert.equal(rows.header_free.status,200);
  if(rows.header_free.status===200)assert.equal(await verifyPossession(JSON.parse(rows.header_free.response),scope,pk.toString('base64'),now),true);
  for(const name of ['nonempty','wrong_nonce','wrong_route']){assert.equal(rows[name].status,403);assert.equal(rows[name].response,'')}
  result.classification='ZERO_BODY_CANDIDATE_PASSED_LOCAL_WORKERD';
  await writeFile('result.json',JSON.stringify(result,null,2)+'\n');
  console.log(JSON.stringify(result));
 }finally{
  if(proc.exitCode===null){try{process.kill(-proc.pid,'SIGTERM')}catch{}await Promise.race([once(proc,'exit'),delay(4000)]);if(proc.exitCode===null)try{process.kill(-proc.pid,'SIGKILL')}catch{}}
 }
}
