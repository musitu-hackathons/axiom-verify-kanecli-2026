import {Miniflare} from 'miniflare';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
const p=await mkdtemp(join(tmpdir(),'revenue-issuer-do-'));
const origin='https://revenue-v2-auth.mftintelligence.com',resource='https://revenue-v2-stage.mftintelligence.com/mcp',callback='https://chatgpt.com/connector/oauth/revenue-test';
const client='fixture_client',verifier='v'.repeat(64),challenge=createHash('sha256').update(verifier).digest('base64url'),secret='s'.repeat(64);
const auth='Basic '+Buffer.from('resource-client:'+secret).toString('base64');
let mf;
async function start(scriptPath){
 const names=scriptPath==='issuer_do_harness.mjs'?[scriptPath,'issuer_do.mjs','fixture_schema.mjs','revenue_v2_oauth_worker.mjs']:[scriptPath,'revenue_v2_oauth_worker.mjs'];
 mf=new Miniflare({resourcePersistencePath:p,workers:[{name:'revenue-issuer',modules:names.map(name=>({type:'ESModule',path:join(process.cwd(),name)})),modulesRoot:process.cwd(),compatibilityDate:'2026-09-04',durableObjects:{REVENUE_OAUTH_STATE:{className:'RevenueOAuthState',useSQLite:true}},bindings:{REVENUE_INTROSPECTION_CLIENT_ID:'resource-client',REVENUE_INTROSPECTION_SECRET_SHA256:createHash('sha256').update(secret).digest('hex')}}]});
 await mf.ready;
}
const req=(path,form,headers={})=>mf.dispatchFetch(origin+path,{method:form===undefined?'GET':'POST',headers:{...(form===undefined?{}:{'content-type':'application/x-www-form-urlencoded'}),...headers},body:form===undefined?undefined:new URLSearchParams(form).toString(),redirect:'manual'});
const fixture=op=>mf.dispatchFetch(origin+'/__fixture',{method:'POST',headers:{authorization:'Bearer local-fixture-only'},body:op,redirect:'manual'});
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
 await start('issuer_do_harness.mjs');
 assert.equal((await req('/.well-known/oauth-authorization-server')).status,503);
 await ok('enroll');assert.equal((await fixture('enroll')).status,409);
 const count=await (await fixture('count')).json();assert.equal(count.trigger_count,6);assert.equal(count.clients,1);
 assert.equal((await req('/.well-known/oauth-authorization-server')).status,200);
 assert.equal((await inspect('unknown','')).status,401);await inactive('unknown');
 assert.equal((await begin({scope:'axiom.execute'})).status,400);
 assert.equal((await begin({resource:'https://mcp.mftintelligence.com/mcp'})).status,400);
 const a=await issue(),b=await issue('b'.repeat(64));await active(a,'subject-a');await active(b,'subject-b');
 assert.equal((await fixture('reassign')).status,409);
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
 await mf.dispose();mf=undefined;
 // Exact final module, same persisted namespace; fixture route is absent.
 await start('issuer_do.mjs');
 await active(e,'subject-a');await inactive(a);await inactive(d);
 const denied=await fixture('enroll');assert.equal(denied.status,404);
 await active(e,'subject-a');
 console.log('ACTUAL_WORKERD_DO_OAUTH_PERSISTENCE_REVOCATION_BOUNDS_CUTOVER_PASS');
}finally{if(mf)await mf.dispose();await rm(p,{recursive:true,force:true})}
