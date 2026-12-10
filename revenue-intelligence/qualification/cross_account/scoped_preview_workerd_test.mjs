import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {once} from 'node:events';
import {webcrypto,createHash,randomUUID,randomBytes} from 'node:crypto';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {test} from 'node:test';
if(process.env.NODE_TEST_CONTEXT){test('standalone scoped workerd qualification',{skip:'Dedicated locked workerd workflow'},()=>{});}else{for(const role of ['issuer','resource'])await qualify(role);}
async function qualify(role){
 const hash=s=>createHash('sha256').update(s).digest('hex');
 const pair=await webcrypto.subtle.generateKey('Ed25519',true,['sign','verify']);
 const pk=Buffer.from(await webcrypto.subtle.exportKey('spki',pair.publicKey));
 const sk=Buffer.from(await webcrypto.subtle.exportKey('pkcs8',pair.privateKey)).toString('base64');
 const pin=hash(pk),challenge=randomBytes(32).toString('hex');
 const now=Math.floor(Date.now()/1000);
 const scope={role,challenge_sha256:hash(challenge),public_pin:pin,not_before:now-2,expires:now+270};
 const pub='https://revenue-v2-'+(role==='issuer'?'auth':'stage')+'.mftintelligence.com';
 const upstreamBase='https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev';
 const upstream='https://12345678-musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev';
 const edge='https://abcdef01-musitu-revenue-v2-'+role+'-edge.mft-education-nexus-93f395f5.workers.dev';
 const metadata=role==='issuer'?'/.well-known/oauth-authorization-server':'/.well-known/oauth-protected-resource/mcp';
 const folder='scoped-'+role,frontDir=folder+'/front',originDir=folder+'/origin',state=process.cwd()+'/'+folder+'/state';
 const wrangler=process.cwd()+'/node_modules/.bin/wrangler',procs=[];
 const env={...process.env,WRANGLER_SEND_METRICS:'false'};
 const config=(name,vars,extra)=>['name = '+JSON.stringify(name),'main = "entry.mjs"','compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]',...Object.entries(vars).map(([k,v])=>k+' = '+JSON.stringify(v)),extra,''].join('\n');
 function run(args){const r=spawnSync(wrangler,args,{stdio:'inherit',env,timeout:60000});assert.equal(r.status,0,'local D1 setup failed')}
 async function start(args,url){
  const p=spawn(wrangler,args,{detached:true,stdio:'inherit',env});procs.push(p);
  for(let i=0;i<80;i++){if(p.exitCode!==null)throw Error('runtime terminated');try{const r=await fetch(url,{signal:AbortSignal.timeout(1000)});await r.arrayBuffer();return}catch{}await delay(500)}
  throw Error('runtime readiness timeout');
 }
 async function stop(){for(const p of procs.reverse()){if(p.exitCode===null){try{process.kill(-p.pid,'SIGTERM')}catch{}await Promise.race([once(p,'exit'),delay(4000)]);if(p.exitCode===null)try{process.kill(-p.pid,'SIGKILL')}catch{}}}}
 const frontName='revenue-scoped-local-'+role+'-front',originName='revenue-scoped-local-'+role+'-origin';
 const common={BRIDGE_ENABLED:'false',BRIDGE_ROLE:role,BRIDGE_PUBLIC_ORIGIN:pub,BRIDGE_UPSTREAM_ORIGIN:upstreamBase};
 try{
  await mkdir(frontDir,{recursive:true});await mkdir(originDir,{recursive:true});
  for(const dir of [frontDir,originDir])for(const n of ['bridge.mjs','entrypoints.mjs','scoped_preview_probe.mjs'])await writeFile(dir+'/'+n,await readFile(n));
  await writeFile(originDir+'/issuer.mjs',await readFile('issuer.mjs'));
  const translation=url=>'const u=new URL(req.url);req=new Request('+JSON.stringify(url)+'+u.pathname+u.search,{method:req.method,headers:req.headers});';
  const originSource=(role==='issuer'?"import issuer from './issuer.mjs';\n":"")+"import {originProbe} from './scoped_preview_probe.mjs';\nconst scope="+JSON.stringify(scope)+";export default {async fetch(req,env){"+translation(upstream)+"return originProbe(req,env,scope,"+(role==='issuer'?'r=>issuer.fetch(r,env)':"r=>new Response(null,{status:503})")+");}};";
  const edgeSource="import {frontProbe} from './scoped_preview_probe.mjs';\nconst scope="+JSON.stringify(scope)+";export default {async fetch(req,env){"+translation(edge)+"return frontProbe(req,env,scope,"+JSON.stringify(upstream)+",r=>env.ORIGIN.fetch(r));}};";
  await writeFile(originDir+'/entry.mjs',originSource);await writeFile(frontDir+'/entry.mjs',edgeSource);
  const dbid=randomUUID(),db='scoped-local-'+role;
  await writeFile(originDir+'/wrangler.toml',config(originName,{...common,REVENUE_INTROSPECTION_CLIENT_ID:'synthetic_scoped_runtime_client',REVENUE_INTROSPECTION_SECRET_SHA256:hash(randomBytes(32)),BRIDGE_VERIFY_SPKI_B64:pk.toString('base64'),BRIDGE_VERIFY_SPKI_SHA256:pin},'[[d1_databases]]\nbinding = "REVENUE_OAUTH_DB"\ndatabase_name = "'+db+'"\ndatabase_id = "'+dbid+'"\n[[d1_databases]]\nbinding = "REVENUE_BRIDGE_DB"\ndatabase_name = "'+db+'"\ndatabase_id = "'+dbid+'"'));
  await writeFile(frontDir+'/wrangler.toml',config(frontName,{...common,BRIDGE_CUSTODY_PIN:pin,BRIDGE_SIGNING_PKCS8_B64:sk},'[[services]]\nbinding = "ORIGIN"\nservice = "'+originName+'"'));
  const schema=JSON.parse(await readFile('schema.json','utf8'));
  await writeFile(originDir+'/schema.sql',[...schema,'CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL);','CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires);'].join('\n'));
  run(['d1','execute',db,'--local','--config',originDir+'/wrangler.toml','--persist-to',state,'--file',originDir+'/schema.sql']);
  await start(['dev','--local','--config',originDir+'/wrangler.toml','--ip','127.0.0.1','--port','8790','--persist-to',state],'http://127.0.0.1:8790/ready');
  await start(['dev','--local','--config',frontDir+'/wrangler.toml','--ip','127.0.0.1','--port','8789'],'http://127.0.0.1:8789/ready');
  const edgeFetch=(path,token)=>fetch('http://127.0.0.1:8789'+path,{headers:{'x-musitu-probe':token},redirect:'manual',signal:AbortSignal.timeout(20000)});
  for(const [path,token] of [['/mcp',challenge],['/__musitu_bridge_probe','0'.repeat(64)]]){
   const r=await edgeFetch(path,token);assert.equal(r.status,403);assert.equal((await r.arrayBuffer()).byteLength,0);
  }
  const unsigned=await fetch('http://127.0.0.1:8790'+metadata,{headers:{authorization:'Bearer '+challenge},signal:AbortSignal.timeout(5000)});
  assert.equal(unsigned.status,403);assert.equal((await unsigned.arrayBuffer()).byteLength,0);
  const response=await edgeFetch('/__musitu_bridge_probe',challenge);
  assert.equal(response.status,200,'scoped probe failed in '+role);
  const status=role==='issuer'?200:503;
  assert.deepEqual(await response.json(),{classification:'SIGNED_TRANSPORT_QUALIFICATION_ONLY',role,first:status,second:status,replay:403,tamper:403,unsigned:403,production_admission:false});
  console.log('ACTUAL_SCOPED_WORKERD_D1_'+role.toUpperCase()+'_PASS');
  // Confirm actual persisted D1 has precisely two accepted nonce rows.
  const q=spawnSync(wrangler,['d1','execute',db,'--local','--config',originDir+'/wrangler.toml','--persist-to',state,'--command','SELECT COUNT(*) AS accepted FROM revenue_bridge_nonces','--json'],{encoding:'utf8',env,timeout:30000});
  assert.equal(q.status,0);const result=JSON.parse(q.stdout);assert.equal(result[0].results[0].accepted,2);
  console.log('ACTUAL_SCOPED_D1_'+role.toUpperCase()+'_EXACT_TWO_ACCEPTED_NONCES');
 }finally{await stop()}
}
