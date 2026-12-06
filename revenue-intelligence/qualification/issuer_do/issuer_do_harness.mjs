// Local fixture-only module. Never package or deploy.
import runtime,{RevenueOAuthState as Runtime} from './issuer_do.mjs';
import {SCHEMA} from './fixture_schema.mjs';
const ORIGIN='https://revenue-v2-auth.mftintelligence.com',OBJECT='revenue-v2-issuer-v1';
const out=(v,status=200)=>Response.json(v,{status});
const sha=async s=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(x=>x.toString(16).padStart(2,'0')).join('');
export class RevenueOAuthState extends Runtime{
 async fetch(req){
  const u=new URL(req.url);
  if(u.pathname!=='/__fixture')return super.fetch(req);
  if(req.method!=='POST'||req.headers.get('authorization')!=='Bearer local-fixture-only')return out({},403);
  const op=await req.text(),sql=this.ctx.storage.sql;
  try{
   if(op==='enroll'){
    const a=await sha('a'.repeat(64)),b=await sha('b'.repeat(64)),now=Math.floor(Date.now()/1000);
    this.ctx.storage.transactionSync(()=>{
     if(sql.exec("SELECT count(*) AS n FROM sqlite_schema WHERE name LIKE 'revenue_%'").one().n!==0)throw Error('existing state');
     for(const stmt of SCHEMA)sql.exec(stmt);
     sql.exec('INSERT INTO revenue_members VALUES(?,?,?,?,1,1)','subject-a','tenant-a',a,now+3600);
     sql.exec('INSERT INTO revenue_members VALUES(?,?,?,?,1,1)','subject-b','tenant-b',b,now+3600);
     sql.exec('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)','fixture_client','https://chatgpt.com/connector/oauth/revenue-test');
     sql.exec('CREATE TABLE revenue_issuer_ready(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL CHECK(version=1))');
     sql.exec('INSERT INTO revenue_issuer_ready VALUES(1,1)');
    });
   }else if(op==='rotate_member'){
    sql.exec("UPDATE revenue_members SET enabled=0 WHERE subject='subject-a'");
    sql.exec("UPDATE revenue_members SET enabled=1 WHERE subject='subject-a'");
   }else if(op==='rotate_client'){
    sql.exec("UPDATE revenue_clients SET enabled=0 WHERE client_id='fixture_client'");
    sql.exec("UPDATE revenue_clients SET enabled=1 WHERE client_id='fixture_client'");
   }else if(op==='expire'){
    sql.exec("UPDATE revenue_tokens SET exp=0 WHERE subject='subject-a'");
   }else if(op==='reassign'){
    sql.exec("UPDATE revenue_members SET tenant='tenant-b' WHERE subject='subject-a'");
   }else if(op==='count'){
    return out({flows:sql.exec('SELECT count(*) AS n FROM revenue_flows').one().n,clients:sql.exec('SELECT count(*) AS n FROM revenue_clients').one().n,trigger_count:sql.exec("SELECT count(*) AS n FROM sqlite_schema WHERE type='trigger' AND name LIKE 'revenue_%'").one().n});
   }else return out({},400);
   return out({ok:true});
  }catch(e){return out({error_type:e.name},409)}
 }
}
export default{async fetch(req,env){
 const u=new URL(req.url);
 if(u.origin===ORIGIN&&u.pathname==='/__fixture')return env.REVENUE_OAUTH_STATE.get(env.REVENUE_OAUTH_STATE.idFromName(OBJECT)).fetch(req);
 return runtime.fetch(req,env);
}};
