import {test} from 'node:test';
import assert from 'node:assert/strict';
import {webcrypto,createHash} from 'node:crypto';
import {frontProbe,originProbe} from './scoped_preview_probe.mjs';
globalThis.crypto??=webcrypto;
const pair=await crypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const pk=Buffer.from(await crypto.subtle.exportKey('spki',pair.publicKey));
const sk=Buffer.from(await crypto.subtle.exportKey('pkcs8',pair.privateKey)).toString('base64');
const pin=createHash('sha256').update(pk).digest('hex');
const challenge='a'.repeat(64);
const hash=createHash('sha256').update(challenge).digest('hex');
function fixture(role='issuer'){
 const now=Math.floor(Date.now()/1000);
 const publicOrigin='https://revenue-v2-'+(role==='issuer'?'auth':'stage')+'.mftintelligence.com';
 const upstream='https://12345678-musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev';
 const edge='https://abcdef01-musitu-revenue-v2-'+role+'-edge.mft-education-nexus-93f395f5.workers.dev';
 const path=role==='issuer'?'/.well-known/oauth-authorization-server':'/.well-known/oauth-protected-resource/mcp';
 const scope={role,challenge_sha256:hash,public_pin:pin,not_before:now-1,expires:now+60};
 const seen=new Set(),calls=[],requests=[];
 const db={prepare(sql){return {bind(...args){return {async run(){if(sql.startsWith('INSERT')){const n=args[0];if(seen.has(n))return {success:true,meta:{changes:0}};seen.add(n);return {success:true,meta:{changes:1}}}return {success:true,meta:{changes:0}}}}}}}};
 const common={BRIDGE_ROLE:role,BRIDGE_ENABLED:'false',BRIDGE_PUBLIC_ORIGIN:publicOrigin,BRIDGE_UPSTREAM_ORIGIN:'https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev'};
 const edgeEnv={...common,BRIDGE_CUSTODY_PIN:pin,BRIDGE_SIGNING_PKCS8_B64:sk};
 const originEnv={...common,BRIDGE_VERIFY_SPKI_B64:pk.toString('base64'),BRIDGE_VERIFY_SPKI_SHA256:pin,REVENUE_BRIDGE_DB:db};
 const backend=async req=>{calls.push(req);return new Response('never disclose backend body',{status:role==='issuer'?200:503})};
 const network=async req=>{requests.push(req.clone());return originProbe(req,originEnv,scope,backend)};
 const req=()=>new Request(edge+'/__musitu_bridge_probe',{headers:{'x-musitu-probe':challenge}});
 return {role,scope,edgeEnv,originEnv,backend,network,req,edge,upstream,path,calls,requests,seen,publicOrigin};
}
test('issuer exact scope qualifies signed metadata, duplicate and tampered traffic without returning backend body',async()=>{
 const f=fixture();
 const r=await frontProbe(f.req(),f.edgeEnv,f.scope,f.upstream,f.network);
 assert.equal(r.status,200);
 assert.deepEqual(await r.json(),{classification:'SIGNED_TRANSPORT_QUALIFICATION_ONLY',role:'issuer',first:200,second:200,replay:403,tamper:403,unsigned:403,production_admission:false});
 assert.equal(f.calls.length,2);assert.equal(f.seen.size,2);
 for(const req of f.calls){assert.equal(req.url,f.publicOrigin+f.path);assert.equal(req.headers.get('authorization'),null)}
});
test('resource disabled backend status is observed but never represents MCP acceptance',async()=>{
 const f=fixture('resource');const r=await frontProbe(f.req(),f.edgeEnv,f.scope,f.upstream,f.network);
 assert.equal(r.status,200);const d=await r.json();
 assert.equal(d.first,503);assert.equal(d.second,503);assert.equal(d.production_admission,false);
 assert.equal(f.calls.length,2);assert.equal(f.seen.size,2);
});
test('front rejects invalid scope, path, challenge, upstream, host and enabled baseline before network',async()=>{
 const f=fixture();
 for(const [req,env,scope,upstream] of [
  [new Request(f.edge+'/mcp',{headers:{'x-musitu-probe':challenge}}),f.edgeEnv,f.scope,f.upstream],
  [new Request(f.edge+'/__musitu_bridge_probe',{headers:{'x-musitu-probe':'b'.repeat(64)}}),f.edgeEnv,f.scope,f.upstream],
  [f.req(),f.edgeEnv,{...f.scope,expires:f.scope.not_before},f.upstream],
  [f.req(),f.edgeEnv,{...f.scope,expires:f.scope.not_before+301},f.upstream],
  [f.req(),f.edgeEnv,f.scope,'https://attacker.workers.dev'],
  [new Request('https://attacker.workers.dev/__musitu_bridge_probe',{headers:{'x-musitu-probe':challenge}}),f.edgeEnv,f.scope,f.upstream],
  [f.req(),{...f.edgeEnv,BRIDGE_ENABLED:'true'},f.scope,f.upstream]
 ]) assert.equal((await frontProbe(req,env,scope,upstream,f.network)).status,403);
 assert.equal(f.requests.length,0);
});
test('unsigned and wrong-role origin requests never reach D1 or backend',async()=>{
 const f=fixture();
 for(const url of [f.upstream+f.path,f.upstream+'/oauth/token',f.upstream.replace('issuer','resource')+f.path]){
  const r=await originProbe(new Request(url,{headers:{authorization:'Bearer '+challenge}}),f.originEnv,f.scope,f.backend);
  assert.equal(r.status,403);
 }
 assert.equal(f.calls.length,0);assert.equal(f.seen.size,0);
});
test('front cannot report success when replay rejection is missing',async()=>{
 const f=fixture();let calls=0;
 const r=await frontProbe(f.req(),f.edgeEnv,f.scope,f.upstream,async req=>{
  calls++;const r=await f.network(req);
  return calls===2?new Response(null,{status:200}):r;
 });
 assert.equal(r.status,503);
});
