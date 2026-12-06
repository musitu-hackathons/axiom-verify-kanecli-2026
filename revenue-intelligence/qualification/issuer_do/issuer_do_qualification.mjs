// TEMPORARY fixture qualification only. Never included in final runtime.
import runtime,{RevenueOAuthState as Runtime} from './issuer_do.mjs';
import {SCHEMA} from './fixture_schema.mjs';
const ORIGIN='https://revenue-v2-auth.mftintelligence.com',OBJECT='revenue-v2-issuer-v1',PATH='/__revenue_qualification';
const out=(v,status=200)=>Response.json(v,{status,headers:{'cache-control':'no-store'}});
const sha=async s=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(x=>x.toString(16).padStart(2,'0')).join('');
const pin=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
function eq(a,b){if(!pin(a)||!pin(b))return false;let n=0;for(let i=0;i<64;i++)n|=a.charCodeAt(i)^b.charCodeAt(i);return n===0}
const now=()=>Math.floor(Date.now()/1000);
function config(env){
 const c=JSON.parse(env.REVENUE_QUAL_CONFIG_JSON);
 if(!c||Object.keys(c).sort().join(',')!=='client,expires,hash_a,hash_b'||!/^qual_[A-Za-z0-9_-]{1,80}$/.test(c.client)||!pin(c.hash_a)||!pin(c.hash_b)||c.hash_a===c.hash_b||!Number.isSafeInteger(c.expires)||c.expires<=now()||c.expires>now()+600)throw Error('invalid fixture config');
 return c
}
export class RevenueOAuthState extends Runtime{
 async fetch(req){
  const u=new URL(req.url);
  if(u.pathname!==PATH)return super.fetch(req);
  if(u.origin!==ORIGIN||u.search||req.method!=='POST'||this.ctx.id.toString()!==this.env.REVENUE_OAUTH_STATE.idFromName(OBJECT).toString())return out({},403);
  const auth=req.headers.get('authorization')||'';
  if(!/^Bearer [A-Za-z0-9_-]{43,128}$/.test(auth)||!eq(await sha(auth.slice(7)),this.env.REVENUE_QUAL_BOOTSTRAP_SHA256))return out({},403);
  // The only accepted request bodies are fixed operation names, not JSON or SQL.
  if(!req.body)return out({},400);
  const reader=req.body.getReader();let length=0,chunks=[];
  try{for(;;){const {done,value}=await reader.read();if(done)break;length+=value.length;if(length>32){await reader.cancel();return out({},413)}chunks.push(value)}}finally{reader.releaseLock()}
  const bytes=new Uint8Array(length);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length}
  const op=new TextDecoder().decode(bytes),sql=this.ctx.storage.sql;
  try{
   // Cleanup can run after the fixture credential expiry. It is scoped to
   // an immutable marker set only by this temporary bootstrap.
   if(op==='enroll'){
    const c=config(this.env);
    this.ctx.storage.transactionSync(()=>{
     if(sql.exec("SELECT count(*) AS n FROM sqlite_schema WHERE name LIKE 'revenue_%'").one().n!==0)throw Error('existing state');
     for(const stmt of SCHEMA)sql.exec(stmt);
     sql.exec('INSERT INTO revenue_members VALUES(?,?,?,?,1,1)','subject-a','tenant-a',c.hash_a,c.expires);
     sql.exec('INSERT INTO revenue_members VALUES(?,?,?,?,1,1)','subject-b','tenant-b',c.hash_b,c.expires);
     sql.exec('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)',c.client,'https://chatgpt.com/connector/oauth/revenue-qualification');
     sql.exec('CREATE TABLE revenue_issuer_ready(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL CHECK(version=1))');
     sql.exec('INSERT INTO revenue_issuer_ready VALUES(1,1)');
     sql.exec('CREATE TABLE revenue_qualification_marker(id INTEGER PRIMARY KEY CHECK(id=1),client TEXT NOT NULL,expires INTEGER NOT NULL)');
     sql.exec('INSERT INTO revenue_qualification_marker VALUES(1,?,?)',c.client,c.expires);
    });
   }else{
    const marker=sql.exec('SELECT client,expires FROM revenue_qualification_marker WHERE id=1').one();
    const actual=sql.exec('SELECT client_id FROM revenue_clients ORDER BY client_id').toArray();
    const members=sql.exec('SELECT subject,tenant FROM revenue_members ORDER BY subject').toArray();
    if(actual.length!==1||actual[0].client_id!==marker.client||members.length!==2||members[0].subject!=='subject-a'||members[0].tenant!=='tenant-a'||members[1].subject!=='subject-b'||members[1].tenant!=='tenant-b')throw Error('fixture scope mismatch');
    if(op==='disable_all'){
     this.ctx.storage.transactionSync(()=>{
      sql.exec("UPDATE revenue_members SET enabled=0 WHERE subject IN ('subject-a','subject-b')");
      sql.exec('UPDATE revenue_clients SET enabled=0 WHERE client_id=?',marker.client);
      sql.exec('UPDATE revenue_tokens SET revoked=1 WHERE client_id=?',marker.client);
     });
     if(sql.exec('SELECT count(*) AS n FROM revenue_members WHERE enabled=1').one().n!==0||sql.exec('SELECT count(*) AS n FROM revenue_clients WHERE enabled=1').one().n!==0||sql.exec('SELECT count(*) AS n FROM revenue_tokens WHERE revoked=0').one().n!==0)throw Error('cleanup not verified');
     return out({disabled:true});
    }
    if(marker.expires<=now())return out({},409);
    if(op==='rotate_member'){
     sql.exec("UPDATE revenue_members SET enabled=0 WHERE subject='subject-a'");
     sql.exec("UPDATE revenue_members SET enabled=1 WHERE subject='subject-a'");
    }else if(op==='rotate_client'){
     sql.exec('UPDATE revenue_clients SET enabled=0 WHERE client_id=?',marker.client);
     sql.exec('UPDATE revenue_clients SET enabled=1 WHERE client_id=?',marker.client);
    }else if(op==='expire'){
     sql.exec("UPDATE revenue_tokens SET exp=0 WHERE subject='subject-a' AND client_id=?",marker.client);
    }else if(op==='check_immutable'){
     let denied=false;
     try{sql.exec("UPDATE revenue_members SET tenant='tenant-b' WHERE subject='subject-a'")}catch{denied=true}
     if(!denied)throw Error('tenant immutability failed');
    }else if(op==='count'){
     return out({flows:sql.exec('SELECT count(*) AS n FROM revenue_flows').one().n,clients:actual.length,trigger_count:sql.exec("SELECT count(*) AS n FROM sqlite_schema WHERE type='trigger' AND name LIKE 'revenue_%'").one().n});
    }else return out({},400)
   }
   return out({ok:true})
  }catch{return out({},409)}
 }
}
export default{async fetch(req,env){
 const u=new URL(req.url);
 if(u.origin===ORIGIN&&u.pathname===PATH)return env.REVENUE_OAUTH_STATE.get(env.REVENUE_OAUTH_STATE.idFromName(OBJECT)).fetch(req);
 return runtime.fetch(req,env)
}};
