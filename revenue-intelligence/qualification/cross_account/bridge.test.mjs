import {test} from 'node:test';
import assert from 'node:assert/strict';
import {webcrypto} from 'node:crypto';
import {front, origin, claimD1} from './bridge.mjs';
globalThis.crypto ??= webcrypto;
const pair=await crypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const pub='https://revenue-v2-auth.mftintelligence.com';
const upstream='https://revenue-issuer-origin.example.workers.dev';
const config={role:'issuer',publicOrigin:pub,upstreamOrigin:upstream};
const resource={role:'resource',publicOrigin:'https://revenue-v2-stage.mftintelligence.com',upstreamOrigin:'https://revenue-resource-origin.example.workers.dev'};
const now=1796664000;
function fixture(cfg=config){
 const used=new Set(),calls=[];
 const claim=async(n,e)=>{assert.ok(e>=now);if(used.has(n))return false;used.add(n);return true};
 const backend=async req=>{calls.push(req);return new Response('ok',{status:200,headers:{'content-type':'text/plain'}})};
 const send=(req)=>origin(req,cfg,pair.publicKey,claim,backend,now);
 const issue=(req,transport=send,t=now)=>front(req,cfg,pair.privateKey,transport,t);
 return {issue,send,calls,claim,backend};
}
test('fixed destination and reconstructed public URL preserve signed request body and credentials',async()=>{
 const f=fixture();const body='flow_id=abc&account_key=synthetic';
 const r=await f.issue(new Request(pub+'/oauth/authorize',{method:'POST',body,headers:{'content-type':'application/x-www-form-urlencoded',cookie:'__Host-revenue_flow=fixture',origin:pub,'x-forwarded-host':'attacker.invalid','x-musitu-signature':'spoof'}}));
 assert.equal(r.status,200);assert.equal(f.calls.length,1);const req=f.calls[0];
 assert.equal(req.url,pub+'/oauth/authorize');assert.equal(await req.text(),body);
 assert.equal(req.headers.get('cookie'),'__Host-revenue_flow=fixture');assert.equal(req.headers.get('origin'),pub);
 assert.equal(req.headers.get('x-forwarded-host'),null);assert.equal(req.headers.get('x-musitu-signature'),null);
});
test('direct-origin access and wrong public host are denied',async()=>{
 const f=fixture();assert.equal((await f.send(new Request(upstream+'/.well-known/oauth-authorization-server'))).status,403);
 assert.equal((await f.issue(new Request('https://attacker.invalid/oauth/authorize'))).status,403);
 assert.equal(f.calls.length,0);
});
test('replayed, altered body, altered authorization and stale signed requests are denied',async()=>{
 const f=fixture(resource);let captured;
 const request=()=>new Request(resource.publicOrigin+'/mcp',{method:'POST',body:'{}',headers:{authorization:'Bearer synthetic','content-type':'application/json'}});
 const capture=async req=>{captured=req.clone();return new Response('captured')};
 await f.issue(request(),capture);const first=captured.clone();
 assert.equal((await f.send(captured.clone())).status,200);assert.equal((await f.send(first)).status,403);
 await f.issue(request(),capture);
 assert.equal((await f.send(new Request(captured.url,{method:'POST',body:'{"changed":true}',headers:captured.headers}))).status,403);
 const h=new Headers(captured.headers);h.set('authorization','Bearer altered');
 assert.equal((await f.send(new Request(captured.url,{method:'POST',body:'{}',headers:h}))).status,403);
 await f.issue(request(),capture,now-120);assert.equal((await f.send(captured)).status,403);assert.equal(f.calls.length,1);
});
test('wrong destination, unknown path, and oversized request never reach upstream',async()=>{
 const f=fixture();let sent=0;const transport=async()=>{sent++;return new Response('no')};
 assert.equal((await f.issue(new Request(pub+'/admin'),transport)).status,404);
 assert.equal((await f.issue(new Request(pub+'/oauth/token',{method:'POST',body:'x'.repeat(1048577)}),transport)).status,413);
 assert.equal(sent,0);
 let captured;await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{captured=req.clone();return new Response('ok')});
 assert.equal((await f.send(new Request('https://wrong.invalid'+new URL(captured.url).pathname,{headers:captured.headers}))).status,403);
});
test('OAuth redirect and cookies survive without a second fetch; response is no-store',async()=>{
 const f=fixture();let count=0;
 const r=await f.issue(new Request(pub+'/oauth/authorize?state=x'),async req=>{
  count++;assert.equal(req.redirect,'manual');assert.equal(new URL(req.url).origin,upstream);
  return new Response(null,{status:302,headers:[['location','https://chatgpt.com/connector/oauth/test?code=fixture'],['set-cookie','__Host-revenue_flow=; Path=/; Secure; HttpOnly'],['cache-control','public, max-age=600']]});
 });
 assert.equal(count,1);assert.equal(r.status,302);assert.equal(r.headers.get('location'),'https://chatgpt.com/connector/oauth/test?code=fixture');assert.match(r.headers.get('set-cookie'),/HttpOnly/);assert.equal(r.headers.get('cache-control'),'no-store');
});
test('resource SSE response is not buffered; MCP headers preserved',async()=>{
 const f=fixture(resource);let controller;
 const stream=new ReadableStream({start(c){controller=c}});
 const pending=f.issue(new Request(resource.publicOrigin+'/mcp',{method:'POST',body:'{}',headers:{'mcp-protocol-version':'2025-03-26','mcp-session-id':'synthetic','content-type':'application/json','authorization':'Bearer synthetic'}}),async req=>{
  assert.equal(req.headers.get('mcp-session-id'),'synthetic');assert.equal(req.headers.get('mcp-protocol-version'),'2025-03-26');
  return new Response(stream,{headers:{'content-type':'text/event-stream','mcp-session-id':'synthetic'}});
 });
 const response=await pending;assert.equal(response.status,200);assert.equal(response.headers.get('mcp-session-id'),'synthetic');
 controller.enqueue(new TextEncoder().encode('data: test\n\n'));controller.close();
 assert.equal(await response.text(),'data: test\n\n');
});
test('replay-store outage fails closed, never invokes backend',async()=>{
 const f=fixture();let captured;await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{captured=req;return new Response('ok')});
 const r=await origin(captured,config,pair.publicKey,async()=>{throw Error('unavailable')},f.backend,now);
 assert.equal(r.status,503);assert.equal(f.calls.length,0);
});
test('D1 claim uses atomic insert and bounded expiry cleanup',async()=>{
 const seen=new Set();let statements=[];
 const db={prepare(sql){statements.push(sql);return {bind(...args){return {async run(){if(sql.startsWith('INSERT')){const nonce=args[0];if(seen.has(nonce))return {success:true,meta:{changes:0}};seen.add(nonce);return {success:true,meta:{changes:1}}}return {success:true,meta:{changes:0}}}}}}}};
 assert.equal(await claimD1(db,'issuer:abc',now+60,now),true);assert.equal(await claimD1(db,'issuer:abc',now+60,now),false);
 assert.ok(statements.some(s=>s.includes('ON CONFLICT')&&s.includes('DO NOTHING')));
 assert.ok(statements.some(s=>s.includes('LIMIT 128')));
});

test('canonical Accept default survives transport-added header normalization',async()=>{
 const f=fixture();const r=await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{
  assert.equal(req.headers.get('accept'),'*/*');return f.send(req);
 });
 assert.equal(r.status,200);assert.equal(f.calls[0].headers.get('accept'),'*/*');
});

test('valid signature cannot become admissible after its freshness window while being verified',async()=>{
 const f=fixture();let captured;
 await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{captured=req;return new Response('ok')});
 let checks=0;
 const result=await origin(captured,config,pair.publicKey,f.claim,f.backend,()=>checks++===0?now:now+31);
 assert.equal(result.status,403);assert.equal(f.calls.length,0);
});
test('deployment entrypoints deny disabled admission and invalid public-key pin before backend invocation',async()=>{
 const {frontHandler,originHandler}=await import('./entrypoints.mjs');
 const priv=Buffer.from(await crypto.subtle.exportKey('pkcs8',pair.privateKey)).toString('base64');
 const spki=Buffer.from(await crypto.subtle.exportKey('spki',pair.publicKey));
 const pin=Buffer.from(await crypto.subtle.digest('SHA-256',spki)).toString('hex');
 const env={BRIDGE_ROLE:'issuer',BRIDGE_PUBLIC_ORIGIN:pub,BRIDGE_UPSTREAM_ORIGIN:upstream,BRIDGE_SIGNING_PKCS8_B64:priv,BRIDGE_VERIFY_SPKI_B64:spki.toString('base64'),BRIDGE_VERIFY_SPKI_SHA256:pin,BRIDGE_ENABLED:'false'};
 let called=0;const backend=async()=>{called++;return new Response('ok')};
 const req=()=>new Request(pub+'/.well-known/oauth-authorization-server');
 assert.equal((await frontHandler(req(),env,backend)).status,503);
 assert.equal((await originHandler(new Request(upstream+'/.well-known/oauth-authorization-server'),env,backend)).status,403);
 assert.equal(called,0);
 let captured;
 const active={...env,BRIDGE_ENABLED:'true'};
 assert.equal((await frontHandler(req(),active,async r=>{captured=r;return new Response('ok')})).status,200);
 assert.ok(captured);
 assert.equal((await originHandler(captured.clone(),{...active,BRIDGE_VERIFY_SPKI_SHA256:'0'.repeat(64)},backend)).status,503);
 assert.equal(called,0);
});

test('fresh signature that expires during atomic replay claim cannot reach backend',async()=>{
 const f=fixture();let captured,clock=now,claims=0;
 await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{captured=req;return new Response('ok')});
 const claim=async(n,e)=>{claims++;const accepted=await f.claim(n,e);clock=now+31;return accepted};
 const r=await origin(captured,config,pair.publicKey,claim,f.backend,()=>clock);
 assert.equal(r.status,403);assert.equal(claims,1);assert.equal(f.calls.length,0);
});
test('atomic replay claim completed at inclusive freshness boundary permits request',async()=>{
 const f=fixture();let captured,clock=now,claims=0;
 await f.issue(new Request(pub+'/.well-known/oauth-authorization-server'),async req=>{captured=req;return new Response('ok')});
 const claim=async(n,e)=>{claims++;const accepted=await f.claim(n,e);clock=now+30;return accepted};
 const r=await origin(captured,config,pair.publicKey,claim,f.backend,()=>clock);
 assert.equal(r.status,200);assert.equal(claims,1);assert.equal(f.calls.length,1);
});
