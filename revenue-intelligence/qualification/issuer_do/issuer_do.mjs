// Candidate alternate storage for exact Revenue issuer. No initialization or admin RPC in runtime.
import {DurableObject} from 'cloudflare:workers';
import issuer from './revenue_v2_oauth_worker.mjs';
const ORIGIN='https://revenue-v2-auth.mftintelligence.com', OBJECT='revenue-v2-issuer-v1';
const unavailable=()=>new Response('{"error":"temporarily_unavailable"}',{status:503,headers:{'content-type':'application/json','cache-control':'no-store'}});
export function adapter(sql){
 return {prepare(statement){return {bind(...args){return {
  first:async()=>{const rows=sql.exec(statement,...args).toArray();return rows[0]??null},
  run:async()=>{sql.exec(statement,...args).toArray();const result=sql.exec('SELECT changes() AS n').one();if(!Number.isSafeInteger(result.n)||result.n<0)throw Error('invalid changes');return {meta:{changes:result.n}}}
 }}}}};
}
export class RevenueOAuthState extends DurableObject{
 async fetch(req){
  try{
   if(new URL(req.url).origin!==ORIGIN)return new Response(null,{status:403});
   if(this.ctx.id.toString()!==this.env.REVENUE_OAUTH_STATE.idFromName(OBJECT).toString())return unavailable();
   // Missing/corrupt state is HOLD, never a new enrollment.
   const marker=this.ctx.storage.sql.exec('SELECT version FROM revenue_issuer_ready WHERE id=1').one();
   if(marker.version!==1)return unavailable();
   return await issuer.fetch(req,{REVENUE_OAUTH_DB:adapter(this.ctx.storage.sql),REVENUE_INTROSPECTION_CLIENT_ID:this.env.REVENUE_INTROSPECTION_CLIENT_ID,REVENUE_INTROSPECTION_SECRET_SHA256:this.env.REVENUE_INTROSPECTION_SECRET_SHA256});
  }catch{return unavailable()}
 }
}
export default{async fetch(req,env){
 try{
  if(new URL(req.url).origin!==ORIGIN)return new Response(null,{status:403});
  return await env.REVENUE_OAUTH_STATE.get(env.REVENUE_OAUTH_STATE.idFromName(OBJECT)).fetch(req);
 }catch{return unavailable()}
}};
