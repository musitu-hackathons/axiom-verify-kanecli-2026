import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {once} from 'node:events';
import {webcrypto,createHash,randomUUID} from 'node:crypto';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {test} from 'node:test';
// This runtime qualification needs the separately prepared exact-lock fixture directory.
// The dedicated workflow executes it directly; generic Node discovery records the separation.
if(process.env.NODE_TEST_CONTEXT){
 test('standalone workerd qualification', {skip:'Run via the dedicated locked workerd workflow with prepared issuer/schema fixtures'},()=>{});
}else{
 await qualify();
}
async function qualify(){
const hash=s=>createHash('sha256').update(s).digest('hex');
const pair=await webcrypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const pk=Buffer.from(await webcrypto.subtle.exportKey('spki',pair.publicKey)).toString('base64');
const sk=Buffer.from(await webcrypto.subtle.exportKey('pkcs8',pair.privateKey)).toString('base64');
const c={role:'issuer',publicOrigin:'https://revenue-v2-auth.mftintelligence.com',upstreamOrigin:'https://revenue-issuer-origin.example.workers.dev'};
const resource='https://revenue-v2-stage.mftintelligence.com/mcp';
const callback='https://chatgpt.com/connector/oauth/revenue-qualification';
const secret='synthetic-introspection-secret',client='qual_bridge',member='a'.repeat(64);
const raw=await readFile('bridge.mjs','utf8'),entries=await readFile('entrypoints.mjs','utf8'),issuer=await readFile('issuer.mjs','utf8');
const frontSrc="import {frontHandler} from './entrypoints.mjs'; export default {async fetch(req,env){return frontHandler(req,env,r=>env.ORIGIN.fetch(r))}};";
const originSrc="import {originHandler} from './entrypoints.mjs';import issuer from './issuer.mjs';export default {async fetch(req,env){return originHandler(req,env,r=>issuer.fetch(r,env))}};";
const common={BRIDGE_ENABLED:'true',BRIDGE_ROLE:c.role,BRIDGE_PUBLIC_ORIGIN:c.publicOrigin,BRIDGE_UPSTREAM_ORIGIN:c.upstreamOrigin};
const wrangler=process.cwd()+'/node_modules/.bin/wrangler';
const procs=[];
const configText=(name,main,vars,extra='')=>['name = '+JSON.stringify(name),'main = '+JSON.stringify(main),'compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]',...Object.entries(vars).map(([k,v])=>k+' = '+JSON.stringify(v)),extra,''].join('\n');
function run(args){const r=spawnSync(wrangler,args,{stdio:'inherit',env:{...process.env,WRANGLER_SEND_METRICS:'false'},timeout:60000});assert.equal(r.status,0,'wrangler command failed')}
async function start(args,url){
 const p=spawn(wrangler,args,{detached:true,stdio:'inherit',env:{...process.env,WRANGLER_SEND_METRICS:'false'}});procs.push(p);
 for(let i=0;i<80;i++){if(p.exitCode!==null)throw Error('runtime terminated');try{const r=await fetch(url,{signal:AbortSignal.timeout(1000)});await r.text();return}catch{}await delay(500)}
 throw Error('runtime readiness timeout')
}
const translate=(origin,url,init={})=>fetch(origin+new URL(url).pathname+new URL(url).search,{...init,redirect:'manual'});
try{
 await mkdir('front');await mkdir('origin');
 await writeFile('front/bridge.mjs',raw);await writeFile('origin/bridge.mjs',raw);await writeFile('front/entrypoints.mjs',entries);await writeFile('origin/entrypoints.mjs',entries);await writeFile('origin/issuer.mjs',issuer);
 // Local ingress translation only; bridge reconstructs and authenticates the fixed public/upstream origins.
 const wrapper=(src,publicOrigin)=>src.replace('async fetch(req,env){','async fetch(req,env){const u=new URL(req.url);const bytes=req.body?await req.arrayBuffer():undefined;req=new Request('+JSON.stringify(publicOrigin)+'+u.pathname+u.search,{method:req.method,headers:req.headers,...(bytes===undefined?{}:{body:bytes}),redirect:"manual"});');
 await writeFile('front/entry.mjs',wrapper(frontSrc,c.publicOrigin));await writeFile('origin/entry.mjs',wrapper(originSrc,c.upstreamOrigin));
 const dbid=randomUUID();
 await writeFile('front/wrangler.toml',configText('revenue-bridge-local-front','entry.mjs',{...common,BRIDGE_SIGNING_PKCS8_B64:sk},'[[services]]\nbinding = "ORIGIN"\nservice = "revenue-bridge-local-origin"'));
 await writeFile('origin/wrangler.toml',configText('revenue-bridge-local-origin','entry.mjs',{...common,BRIDGE_VERIFY_SPKI_B64:pk,BRIDGE_VERIFY_SPKI_SHA256:createHash('sha256').update(Buffer.from(pk,'base64')).digest('hex'),REVENUE_INTROSPECTION_CLIENT_ID:'resource-client',REVENUE_INTROSPECTION_SECRET_SHA256:hash(secret)},'[[d1_databases]]\nbinding = "REVENUE_OAUTH_DB"\ndatabase_name = "bridge-local-db"\ndatabase_id = "'+dbid+'"\n[[d1_databases]]\nbinding = "REVENUE_BRIDGE_DB"\ndatabase_name = "bridge-local-db"\ndatabase_id = "'+dbid+'"'));
 const schema=JSON.parse(await readFile('schema.json','utf8'));
 const now=Math.floor(Date.now()/1000);
 const quote=v=>"'"+String(v).replaceAll("'","''")+"'";
 const fixtureSql=[
 ...schema,'CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL);','CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires);',
 'INSERT INTO revenue_members(subject,tenant,key_hash,key_expires,enabled,generation) VALUES('+['subject-a','tenant-a',hash(member)].map(quote).join(',')+','+(now+600)+',1,1);',
 'INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES('+[client,callback].map(quote).join(',')+',1);'
 ].join('\n');
 await writeFile('origin/schema.sql',fixtureSql);
 // Wrangler's local-only D1 executor runs in the identical persistence directory as the origin.
 run(['d1','execute','bridge-local-db','--local','--config','origin/wrangler.toml','--persist-to',process.cwd()+'/state','--file','origin/schema.sql']);
 await start(['dev','--local','--config','origin/wrangler.toml','--ip','127.0.0.1','--port','8790','--persist-to',process.cwd()+'/state'],'http://127.0.0.1:8790/.well-known/oauth-authorization-server');
 await start(['dev','--local','--config','front/wrangler.toml','--ip','127.0.0.1','--port','8789'],'http://127.0.0.1:8789/.well-known/oauth-authorization-server');
 const edge={fetch:(url,init)=>translate('http://127.0.0.1:8789',url,init)},back={fetch:(url,init)=>translate('http://127.0.0.1:8790',url,init)};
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
}finally{for(const p of procs.reverse()){if(p.exitCode===null){try{process.kill(-p.pid,'SIGTERM')}catch{}await Promise.race([once(p,'exit'),delay(4000)]);if(p.exitCode===null)try{process.kill(-p.pid,'SIGKILL')}catch{}}}}

}
