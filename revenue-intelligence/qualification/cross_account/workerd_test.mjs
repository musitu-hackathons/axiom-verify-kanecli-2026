import assert from 'node:assert/strict';
import {Miniflare} from 'miniflare';
import {webcrypto,createHash,randomUUID} from 'node:crypto';
import {readFile} from 'node:fs/promises';
const hash=s=>createHash('sha256').update(s).digest('hex');
const pair=await webcrypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const pk=JSON.stringify(await webcrypto.subtle.exportKey('jwk',pair.publicKey));
const sk=JSON.stringify(await webcrypto.subtle.exportKey('jwk',pair.privateKey));
const c={role:'issuer',publicOrigin:'https://revenue-v2-auth.mftintelligence.com',upstreamOrigin:'https://revenue-issuer-origin.example.workers.dev'};
const resource='https://revenue-v2-stage.mftintelligence.com/mcp';
const callback='https://chatgpt.com/connector/oauth/revenue-qualification';
const secret='synthetic-introspection-secret',client='qual_bridge',member='a'.repeat(64);
const raw=await readFile('bridge.mjs','utf8'),issuer=await readFile('issuer.mjs','utf8');
const frontSrc="import {front} from './bridge.mjs'; export default {async fetch(req,env){const key=await crypto.subtle.importKey('jwk',JSON.parse(env.SK),'Ed25519',false,['sign']);return front(req,JSON.parse(env.CONFIG),key,r=>env.ORIGIN.fetch(r))}};";
const originSrc="import {origin,claimD1} from './bridge.mjs';import issuer from './issuer.mjs';export default {async fetch(req,env){const key=await crypto.subtle.importKey('jwk',JSON.parse(env.PK),'Ed25519',false,['verify']);return origin(req,JSON.parse(env.CONFIG),key,(n,e)=>claimD1(env.REVENUE_OAUTH_DB,n,e),r=>issuer.fetch(r,env))}};";
const modules=(main,src,extra=[])=>[{type:'ESModule',path:main,contents:src},{type:'ESModule',path:'bridge.mjs',contents:raw},...extra];
const mf=new Miniflare({cf:false,workers:[
 {name:'front',compatibilityDate:'2026-09-04',modules:modules('front.mjs',frontSrc),bindings:{CONFIG:JSON.stringify(c),SK:sk},serviceBindings:{ORIGIN:'origin'}},
 {name:'origin',compatibilityDate:'2026-09-04',modules:modules('origin.mjs',originSrc,[{type:'ESModule',path:'issuer.mjs',contents:issuer}]),bindings:{CONFIG:JSON.stringify(c),PK:pk,REVENUE_INTROSPECTION_CLIENT_ID:'resource-client',REVENUE_INTROSPECTION_SECRET_SHA256:hash(secret)},d1Databases:{REVENUE_OAUTH_DB:randomUUID()}}
]});
try{
 const db=await mf.getD1Database('REVENUE_OAUTH_DB','origin');
 const schema=JSON.parse(await readFile('schema.json','utf8'));
 for(const stmt of schema){const r=await db.prepare(stmt).run();assert.equal(r.success,true)}
 await db.prepare('CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL)').run();
 await db.prepare('CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires)').run();
 const now=Math.floor(Date.now()/1000);
 await db.prepare('INSERT INTO revenue_members(subject,tenant,key_hash,key_expires,enabled,generation) VALUES(?,?,?,?,1,1)').bind('subject-a','tenant-a',hash(member),now+600).run();
 await db.prepare('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)').bind(client,callback).run();
 const edge=await mf.getWorker('front'),back=await mf.getWorker('origin');
 const send=(path,fields,headers={})=>edge.fetch(c.publicOrigin+path,{method:fields===undefined?'GET':'POST',headers:{...(fields===undefined?{}:{'content-type':'application/x-www-form-urlencoded'}),...headers},body:fields===undefined?undefined:new URLSearchParams(fields).toString(),redirect:'manual'});
 const discover=await send('/.well-known/oauth-authorization-server');assert.equal(discover.status,200);assert.equal((await discover.json()).issuer,c.publicOrigin);
 assert.equal((await back.fetch(c.upstreamOrigin+'/.well-known/oauth-authorization-server')).status,403);
 const v='v'.repeat(64),challenge=createHash('sha256').update(v).digest('base64url');
 const params=new URLSearchParams({response_type:'code',client_id:client,redirect_uri:callback,resource,scope:'revenue.review',code_challenge:challenge,code_challenge_method:'S256',state:'test-state'});
 const begin=await send('/oauth/authorize?'+params);assert.equal(begin.status,200);
 const flow=(await begin.text()).match(/name="flow_id" value="([^"]+)"/)?.[1];assert.ok(flow);
 const cookie=begin.headers.get('set-cookie');assert.match(cookie,/Secure/);assert.match(cookie,/HttpOnly/);
 const auth=await send('/oauth/authorize',{flow_id:flow,account_key:member},{cookie:cookie.split(';')[0],origin:c.publicOrigin});assert.equal(auth.status,302);
 const dest=new URL(auth.headers.get('location'));assert.equal(dest.origin,'https://chatgpt.com');assert.equal(dest.searchParams.get('state'),'test-state');
 const fields={grant_type:'authorization_code',client_id:client,redirect_uri:callback,resource,code:dest.searchParams.get('code'),code_verifier:v};
 const tokenResponse=await send('/oauth/token',fields);assert.equal(tokenResponse.status,200);const token=(await tokenResponse.json()).access_token;assert.ok(token);
 assert.equal((await send('/oauth/token',fields)).status,400);
 const basic='Basic '+Buffer.from('resource-client:'+secret).toString('base64');
 const inspect=async()=>send('/oauth/introspect',{token,token_type_hint:'access_token'},{authorization:basic});
 const active=await inspect();assert.equal(active.status,200);const info=await active.json();assert.equal(info.active,true);assert.equal(info.iss,c.publicOrigin);assert.equal(info.aud,resource);
 assert.equal((await send('/oauth/revoke',{token,client_id:client})).status,200);assert.deepEqual(await (await inspect()).json(),{active:false});
 // Capture a genuine signed edge request, then deliver concurrent duplicate requests to real D1.
 const {front}=await import('./bridge.mjs');globalThis.crypto??=webcrypto;let captured;
 await front(new Request(c.publicOrigin+'/.well-known/oauth-authorization-server'),c,pair.privateKey,async r=>{captured=r;return new Response('captured')});
 const copies=Array.from({length:12},()=>back.fetch(captured.url,{headers:new Headers(captured.headers),redirect:'manual'}));
 const results=await Promise.all(copies);assert.equal(results.filter(r=>r.status===200).length,1);assert.equal(results.filter(r=>r.status===403).length,11);
 for(const r of results)await r.text();
 console.log('ACTUAL_WORKERD_D1_BRIDGE_PUBLIC_ISSUER_PKCE_REVOCATION_PASS');
 console.log('ACTUAL_D1_ATOMIC_CONCURRENT_REPLAY_1_ACCEPT_11_DENY');
}finally{await mf.dispose()}
