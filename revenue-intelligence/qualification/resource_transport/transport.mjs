// Actual locked local workerd service-binding resource transport, synthetic only.
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import {createHash,generateKeyPairSync,randomUUID} from 'node:crypto';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
const publicOrigin='https://revenue-v2-stage.mftintelligence.com';
const upstream='https://musitu-revenue-v2-resource-origin.musitu-revenue-intelligence.workers.dev';
const {publicKey,privateKey}=generateKeyPairSync('ed25519');
const pub=publicKey.export({format:'der',type:'spki'});
const common={BRIDGE_ENABLED:'true',BRIDGE_ROLE:'resource',BRIDGE_PUBLIC_ORIGIN:publicOrigin,BRIDGE_UPSTREAM_ORIGIN:upstream};
const frontVars={...common,BRIDGE_SIGNING_PKCS8_B64:privateKey.export({format:'der',type:'pkcs8'}).toString('base64')};
const originVars={...common,BRIDGE_VERIFY_SPKI_B64:pub.toString('base64'),BRIDGE_VERIFY_SPKI_SHA256:createHash('sha256').update(pub).digest('hex')};
const wrangler=process.cwd()+'/node_modules/.bin/wrangler';
const ps=[];
const cfg=(name,vars,extra='')=>['name = '+JSON.stringify(name),'main = "entry.mjs"','compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]',...Object.entries(vars).map(([k,v])=>k+' = '+JSON.stringify(v)),extra,''].join('\n');
const rewrite=(target)=>"const u=new URL(req.url);const bytes=req.body?await req.arrayBuffer():undefined;req=new Request("+JSON.stringify(target)+"+u.pathname+u.search,{method:req.method,headers:req.headers,...(bytes===undefined?{}:{body:bytes}),redirect:'manual'});";
async function start(dir,port){
 const p=spawn(wrangler,['dev','--local','--config',dir+'/wrangler.toml','--ip','127.0.0.1','--port',String(port),'--persist-to',process.cwd()+'/state-'+dir],{detached:true,stdio:'inherit',env:{...process.env,WRANGLER_SEND_METRICS:'false'}});
 ps.push(p);
 for(let i=0;i<80;i++){if(p.exitCode!==null)throw Error('runtime exited');try{const r=await fetch('http://127.0.0.1:'+port+'/.well-known/oauth-protected-resource/mcp',{signal:AbortSignal.timeout(1000)});await r.text();return}catch{}await delay(500)}
 throw Error('runtime readiness timeout')
}
try{
 for(const dir of ['front','origin','backend'])await mkdir(dir);
 for(const dir of ['front','origin'])for(const n of ['bridge.mjs','entrypoints.mjs'])await writeFile(dir+'/'+n,await readFile(n));
 await writeFile('origin/resource_origin_worker.mjs',await readFile('resource_origin_worker.mjs'));
 await writeFile('front/entry.mjs',"import {frontHandler} from './entrypoints.mjs';export default {async fetch(req,env){"+rewrite(publicOrigin)+"return frontHandler(req,env,r=>env.ORIGIN.fetch(r))}};");
 await writeFile('origin/entry.mjs',"import origin from './resource_origin_worker.mjs';export default {async fetch(req,env){"+rewrite(upstream)+"return origin.fetch(req,env)}};");
 await writeFile('backend/entry.mjs',`export default {async fetch(req){const body=await req.text();return new Response(JSON.stringify({method:req.method,origin:new URL(req.url).origin,body,length:req.headers.get('content-length'),auth:req.headers.get('authorization'),bridgeHeader:req.headers.get('x-musitu-signature'),contentType:req.headers.get('content-type')}),{headers:{'content-type':'application/json'}})}};`);
 const dbid=randomUUID();
 await writeFile('backend/wrangler.toml',cfg('revenue-local-transport-backend',{}));
 await writeFile('origin/wrangler.toml',cfg('revenue-local-transport-origin',originVars,'[[services]]\nbinding = "MCP_BACKEND"\nservice = "revenue-local-transport-backend"\n[[d1_databases]]\nbinding = "REVENUE_BRIDGE_DB"\ndatabase_name = "transport-local-db"\ndatabase_id = "'+dbid+'"'));
 await writeFile('front/wrangler.toml',cfg('revenue-local-transport-front',frontVars,'[[services]]\nbinding = "ORIGIN"\nservice = "revenue-local-transport-origin"'));
 await writeFile('origin/schema.sql','CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL);CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires);');
 const init=spawnSync(wrangler,['d1','execute','transport-local-db','--local','--config','origin/wrangler.toml','--persist-to',process.cwd()+'/state-origin','--file','origin/schema.sql'],{stdio:'inherit',timeout:60000});assert.equal(init.status,0);
 await start('backend',8791);await start('origin',8790);await start('front',8789);
 const body=JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/list',params:{test:'é'}});
 const headers={'content-type':'application/json','authorization':'Bearer synthetic-local-token','x-musitu-signature':'untrusted-client-header'};
 const resp=await fetch('http://127.0.0.1:8789/mcp',{method:'POST',headers,body,redirect:'manual'});
 assert.equal(resp.status,200);const out=await resp.json();
 assert.equal(out.method,'POST');assert.equal(out.origin,publicOrigin);assert.equal(out.body,body);assert.equal(out.auth,'Bearer synthetic-local-token');assert.equal(out.bridgeHeader,null);assert.equal(out.contentType,'application/json');
 assert.equal(out.length,String(Buffer.byteLength(body)),'PYTHON_MCP_CONTENT_LENGTH_CONTRACT');
 const direct=await fetch('http://127.0.0.1:8790/mcp',{method:'POST',headers,body});assert.equal(direct.status,403);
 console.log('ACTUAL_RESOURCE_SERVICE_BINDING_BODY_LENGTH_AND_DIRECT_DENIAL_PASS');
}finally{for(const p of ps.reverse()){if(p.exitCode===null){try{process.kill(-p.pid,'SIGTERM')}catch{}await Promise.race([once(p,'exit'),delay(4000)]);if(p.exitCode===null)try{process.kill(-p.pid,'SIGKILL')}catch{}}}}
