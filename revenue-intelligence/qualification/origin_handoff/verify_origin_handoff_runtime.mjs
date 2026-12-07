// Synthetic, credential-free compatibility check. Actual Ed25519 keys, WebCrypto
// and merged bridge entrypoints. In-memory D1-shaped test double; not live D1.
import assert from 'node:assert/strict';
import {createHash,generateKeyPairSync} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {frontHandler,originHandler} from '../cross_account/entrypoints.mjs';

const sha=b=>createHash('sha256').update(b).digest('hex');
const roles={issuer:'auth',resource:'stage'};
const rows={},privateKeys={},pins={};
for(const [role,host] of Object.entries(roles)){
  const {publicKey,privateKey}=generateKeyPairSync('ed25519');
  const spki=publicKey.export({type:'spki',format:'der'});
  privateKeys[role]=privateKey.export({type:'pkcs8',format:'der'}).toString('base64');
  pins[role]=sha(spki);
  rows[role]={
    worker:'musitu-revenue-v2-'+role+'-edge',
    public_origin:'https://revenue-v2-'+host+'.mftintelligence.com',
    upstream_origin:'https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev',
    spki_b64:spki.toString('base64'),spki_sha256:pins[role],state:'DISABLED_INGRESS_CLOSED'
  };
}
const raw=Buffer.from(JSON.stringify({status:'DISABLED_FRONTS_VERIFIED',roles:rows}));
const input=JSON.stringify({raw:raw.toString('base64'),sha:sha(raw),pins});
const py=spawnSync('python3',['-c',"import base64,json,sys;from origin_handoff import verify_handoff;x=json.load(sys.stdin);print(json.dumps(verify_handoff(base64.b64decode(x['raw']),x['sha'],x['pins'])))"],{cwd:fileURLToPath(new URL('.',import.meta.url)),input,encoding:'utf8',timeout:10000,maxBuffer:32768});
assert.equal(py.status,0,'public handoff generation failed');
const result=JSON.parse(py.stdout);
assert.equal(result.authority,'NONE');assert.equal(result.deployable,false);
assert.equal(result.production_admission,false);
assert.equal(JSON.stringify(result).includes(privateKeys.issuer),false);
assert.equal(JSON.stringify(result).includes(privateKeys.resource),false);

function memoryD1(){
  const seen=new Set();
  return {prepare(sql){
    return {bind(...args){return {async run(){
      if(sql.startsWith('DELETE FROM '))return {success:true,meta:{changes:0}};
      assert.ok(sql.startsWith('INSERT INTO revenue_bridge_nonces'));
      const nonce=args[0];if(seen.has(nonce))return {success:true,meta:{changes:0}};
      seen.add(nonce);return {success:true,meta:{changes:1}};
    }}}};
  }};
}
let checks=0;
for(const role of Object.keys(roles)){
  const row=rows[role];
  const config=Object.fromEntries(result.origins[role].bindings.filter(b=>b.type==='plain_text').map(b=>[b.name,b.text]));
  config.REVENUE_BRIDGE_DB=memoryD1();
  const enabled={...config,BRIDGE_ENABLED:'true'};
  const frontEnv={BRIDGE_ENABLED:'true',BRIDGE_ROLE:role,BRIDGE_PUBLIC_ORIGIN:row.public_origin,BRIDGE_UPSTREAM_ORIGIN:row.upstream_origin,BRIDGE_SIGNING_PKCS8_B64:privateKeys[role]};
  const path=role==='issuer'?'/.well-known/oauth-authorization-server':'/mcp';
  const request=()=>new Request(row.public_origin+path,role==='issuer'?{}:{method:'POST',headers:{'content-type':'application/json'},body:'{}'});
  let called=0;
  const backend=async r=>{
    called++;assert.equal(new URL(r.url).origin,row.public_origin);
    if(role==='resource')assert.equal(await r.text(),'{}');
    return new Response('ok',{status:200});
  };
  const through=(env)=>frontHandler(request(),frontEnv,r=>originHandler(r,env,backend));
  assert.equal((await through(config)).status,403);
  assert.equal(called,0);checks++;
  const direct=new Request(row.upstream_origin+path,role==='issuer'?{}:{method:'POST',body:'{}'});
  assert.equal((await originHandler(direct,enabled,backend)).status,403);
  assert.equal(called,0);checks++;
  const badPin={...enabled,BRIDGE_VERIFY_SPKI_SHA256:'0'.repeat(64)};
  assert.equal((await through(badPin)).status,503);
  assert.equal(called,0);checks++;
  const other=role==='issuer'?'resource':'issuer';
  const wrong={...enabled,BRIDGE_VERIFY_SPKI_B64:rows[other].spki_b64,BRIDGE_VERIFY_SPKI_SHA256:pins[other]};
  assert.equal((await through(wrong)).status,403);
  assert.equal(called,0);checks++;
  let replay;
  const response=await frontHandler(request(),frontEnv,r=>{replay=r.clone();return originHandler(r,enabled,backend)});
  assert.equal(response.status,200);assert.equal(await response.text(),'ok');
  assert.equal(called,1);checks++;
  assert.equal((await originHandler(replay,enabled,backend)).status,403);
  assert.equal(called,1);checks++;
}
assert.equal(checks,12);
console.log('PUBLIC_HANDOFF_ACTUAL_ED25519_ENTRYPOINT_COMPATIBILITY_PASS='+checks);
console.log('SYNTHETIC_ONLY_NO_PROVIDER_NO_ADMISSION');
