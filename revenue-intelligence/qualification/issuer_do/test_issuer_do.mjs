import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
const p=await mkdtemp(join(tmpdir(),'revenue-issuer-do-'));
const origin='https://revenue-v2-auth.mftintelligence.com',resource='https://revenue-v2-stage.mftintelligence.com/mcp',callback='https://chatgpt.com/connector/oauth/revenue-qualification';
const client='qual_local',verifier='v'.repeat(64),challenge=createHash('sha256').update(verifier).digest('base64url'),secret='s'.repeat(64);
const fixtureSecret='q'.repeat(64),fixtureExpiry=Math.floor(Date.now()/1000)+540;
const hash=s=>createHash('sha256').update(s).digest('hex');
const auth='Basic '+Buffer.from('resource-client:'+secret).toString('base64');
let child;
const local='http://127.0.0.1:8787';
async function start(scriptPath){
 // Local transport consumes the incoming socket-backed body before calling the
 // exact issuer for early-denial fixture/introspection routes. Preserve other OAuth request transport.
 const source=`import entry,{RevenueOAuthState} from './${scriptPath}';
export {RevenueOAuthState};
export default {async fetch(req,env){
 const u=new URL(req.url);
 if(u.origin!=='${origin}'&&u.hostname!=='127.0.0.1'&&u.hostname!=='localhost')return new Response(null,{status:403});
 const url='${origin}'+u.pathname+u.search;
 if(['/__revenue_qualification','/oauth/introspect'].includes(u.pathname)&&req.method==='POST'){
  const headers=new Headers(req.headers);headers.delete('content-length');
  const body=req.body?await req.arrayBuffer():undefined;
  if(body&&body.byteLength>65536)return new Response(null,{status:413});
  return entry.fetch(new Request(url,{method:req.method,headers,body}),env);
 }
 return entry.fetch(new Request(url,req),env)
}};
`;
 await writeFile('local_transport.mjs',source);
 await writeFile('wrangler.toml',[
  'name = "revenue-issuer-do-test"',
  'main = "local_transport.mjs"',
  'compatibility_date = "2026-09-04"',
  'workers_dev = false','preview_urls = false',
  '[vars]','REVENUE_INTROSPECTION_CLIENT_ID = "resource-client"',
  'REVENUE_INTROSPECTION_SECRET_SHA256 = "'+createHash('sha256').update(secret).digest('hex')+'"',
  ...(scriptPath==='issuer_do_qualification.mjs'?['REVENUE_QUAL_BOOTSTRAP_SHA256 = '+JSON.stringify(hash(fixtureSecret)),'REVENUE_QUAL_CONFIG_JSON = '+JSON.stringify(JSON.stringify({client,expires:fixtureExpiry,hash_a:hash('a'.repeat(64)),hash_b:hash('b'.repeat(64))}))]:[]),
  '[[durable_objects.bindings]]','name = "REVENUE_OAUTH_STATE"','class_name = "RevenueOAuthState"',
  '[[migrations]]','tag = "v1"','new_sqlite_classes = ["RevenueOAuthState"]',''
 ].join('\n'));
 child=spawn('./node_modules/.bin/wrangler',['dev','--local','--ip','127.0.0.1','--port','8787','--persist-to',p],{detached:true,stdio:'inherit',env:{...process.env,WRANGLER_SEND_METRICS:'false'}});
 for(let i=0;i<80;i++){
  if(child.exitCode!==null)throw Error('local runtime terminated');
  try{const r=await fetch(local+'/.well-known/oauth-authorization-server',{signal:AbortSignal.timeout(1000)});if([200,503].includes(r.status)){await r.text();return}}catch{}
  await delay(500)
 }
 throw Error('local runtime readiness timeout')
}
async function stop(){
 if(!child)return;
 const c=child;child=undefined;
 if(c.exitCode===null){
  try{process.kill(-c.pid,'SIGTERM')}catch{}
  await Promise.race([once(c,'exit'),delay(4000)]);
  if(c.exitCode===null){try{process.kill(-c.pid,'SIGKILL')}catch{}}
 }
 await delay(300)
}
const req=(path,form,headers={})=>fetch(local+path,{method:form===undefined?'GET':'POST',headers:{...(form===undefined?{}:{'content-type':'application/x-www-form-urlencoded'}),...headers},body:form===undefined?undefined:new URLSearchParams(form).toString(),redirect:'manual'});
const fixture=op=>fetch(local+'/__revenue_qualification',{method:'POST',headers:{authorization:'Bearer '+fixtureSecret},body:op,redirect:'manual'});
async function ok(op){const r=await fixture(op);assert.equal(r.status,200,op+': '+await r.text())}
const params=(x={})=>new URLSearchParams({response_type:'code',client_id:client,redirect_uri:callback,resource,scope:'revenue.review',code_challenge:challenge,code_challenge_method:'S256',state:'fixture-state',...x});
async function begin(x={}){return req('/oauth/authorize?'+params(x))}
async function issue(key='a'.repeat(64)){
 const a=await begin();assert.equal(a.status,200);
 const id=(await a.text()).match(/name="flow_id" value="([^"]+)"/)?.[1];assert.ok(id);
 const cookie=a.headers.get('set-cookie').split(';')[0];
 const b=await req('/oauth/authorize',{flow_id:id,account_key:key},{cookie});assert.equal(b.status,302);
 const u=new URL(b.headers.get('location'));assert.equal(u.searchParams.get('state'),'fixture-state');
 const fields={grant_type:'authorization_code',client_id:client,redirect_uri:callback,resource,code:u.searchParams.get('code'),code_verifier:verifier};
 const t=await req('/oauth/token',fields);assert.equal(t.status,200);
 const token=(await t.json()).access_token;assert.ok(token);
 assert.equal((await req('/oauth/token',fields)).status,400);return token
}
const inspect=async (token,authorization=auth)=>req('/oauth/introspect',{token,token_type_hint:'access_token'},{authorization});
const active=async(token,sub)=>{const r=await inspect(token);assert.equal(r.status,200);const j=await r.json();assert.equal(j.active,true);assert.equal(j.sub,sub);assert.equal(j.aud,resource);assert.equal(j.tenant,undefined)};
const inactive=async token=>assert.deepEqual(await (await inspect(token)).json(),{active:false});
try{
 await start('issuer_do_qualification.mjs');
 assert.equal((await req('/.well-known/oauth-authorization-server')).status,503);
 const unauthorized=await fetch(local+'/__revenue_qualification',{method:'POST',headers:{authorization:'Bearer '+'z'.repeat(64)},body:'enroll'});assert.equal(unauthorized.status,403);await unauthorized.text();
 await ok('enroll');assert.equal((await fixture('enroll')).status,409);
 const count=await (await fixture('count')).json();assert.equal(count.trigger_count,6);assert.equal(count.clients,1);
 assert.equal((await req('/.well-known/oauth-authorization-server')).status,200);
 assert.equal((await inspect('unknown','')).status,401);await inactive('unknown');
 assert.equal((await begin({scope:'axiom.execute'})).status,400);
 assert.equal((await begin({resource:'https://mcp.mftintelligence.com/mcp'})).status,400);
 const a=await issue(),b=await issue('b'.repeat(64));await active(a,'subject-a');await active(b,'subject-b');
 await ok('check_immutable');
 await ok('rotate_member');await inactive(a);await active(b,'subject-b');
 await ok('rotate_client');await inactive(b);
 const c=await issue();await active(c,'subject-a');
 await ok('expire');await inactive(c);
 const d=await issue();await active(d,'subject-a');
 assert.equal((await req('/oauth/revoke',{token:d,client_id:'other'})).status,200);await active(d,'subject-a');
 assert.equal((await req('/oauth/revoke',{token:d,client_id:client})).status,200);await inactive(d);
 const e=await issue();await active(e,'subject-a');
 const flow=await begin();assert.equal(flow.status,200);
 const id=(await flow.text()).match(/name="flow_id" value="([^"]+)"/)[1],cookie=flow.headers.get('set-cookie').split(';')[0];
 for(let i=0;i<5;i++)assert.equal((await req('/oauth/authorize',{flow_id:id,account_key:'wrong'.repeat(12)},{cookie})).status,401);
 assert.equal((await req('/oauth/authorize',{flow_id:id,account_key:'a'.repeat(64)},{cookie})).status,429);
 const concurrent=await Promise.all(Array.from({length:48},()=>begin()));
 assert.ok(concurrent.every(r=>[200,429].includes(r.status)));assert.ok(concurrent.some(r=>r.status===429));
 for(const r of concurrent)await r.text();
 const n=await (await fixture('count')).json();assert.equal(n.flows,40);
 await stop();
 // Restart temporary code and prove grant persistence, then permanently disable all fixtures.
 await start('issuer_do_qualification.mjs');
 await active(e,'subject-a');await inactive(a);await inactive(d);
 const cleanup=await fixture('disable_all');assert.equal(cleanup.status,200);assert.deepEqual(await cleanup.json(),{disabled:true});await inactive(e);
 await stop();
 // Exact final module, same persisted namespace; fixture route and bindings are absent.
 await start('issuer_do.mjs');
 await inactive(e);await inactive(a);await inactive(d);
 const denied=await fixture('enroll');assert.equal(denied.status,404);await denied.text();
 const absent=await req('/__revenue_qualification');assert.equal(absent.status,404);await absent.text();
 await inactive(e);
 console.log('ACTUAL_WORKERD_DO_OAUTH_PERSISTENCE_REVOCATION_BOUNDS_CUTOVER_PASS');
 console.log('QUALIFICATION_FIXTURES_DISABLED_AND_BOOTSTRAP_BINDINGS_REMOVED_PASS');
}finally{await stop();await rm(p,{recursive:true,force:true})}
