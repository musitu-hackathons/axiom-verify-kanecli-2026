// Expiring, metadata-only transport qualification. Never a general gateway or admission authority.
import {frontHandler,originHandler} from './entrypoints.mjs';
const enc=new TextEncoder();
const fail=status=>new Response(null,{status,headers:{'cache-control':'no-store'}});
const json=d=>new Response(JSON.stringify(d),{headers:{'content-type':'application/json','cache-control':'no-store'}});
const now=()=>Math.floor(Date.now()/1000);
const hex=a=>[...new Uint8Array(a)].map(x=>x.toString(16).padStart(2,'0')).join('');
const digest=async x=>hex(await crypto.subtle.digest('SHA-256',enc.encode(x)));
const publicOrigin=r=>'https://revenue-v2-'+(r==='issuer'?'auth':'stage')+'.mftintelligence.com';
const upstreamBase=r=>'https://musitu-revenue-v2-'+r+'-origin.musitu-revenue-intelligence.workers.dev';
const metadata=r=>r==='issuer'?'/.well-known/oauth-authorization-server':'/.well-known/oauth-protected-resource/mcp';
const backendStatus=r=>r==='issuer'?200:503;
function live(s){
 return s&&['issuer','resource'].includes(s.role)&&Object.keys(s).sort().join(',')==='challenge_sha256,expires,not_before,public_pin,role'&&/^[a-f0-9]{64}$/.test(s.challenge_sha256)&&/^[a-f0-9]{64}$/.test(s.public_pin)&&Number.isSafeInteger(s.not_before)&&Number.isSafeInteger(s.expires)&&s.expires>s.not_before&&s.expires-s.not_before<=300&&now()>=s.not_before&&now()<s.expires;
}
function preview(url,role,side){
 const suffix=side==='edge'?'mft-education-nexus-93f395f5':'musitu-revenue-intelligence';
 return typeof url==='string'&&new RegExp('^https://[a-f0-9]{8}-musitu-revenue-v2-'+role+'-'+side+'\\.'+suffix+'\\.workers\\.dev$').test(url);
}
function baseline(env,s){
 return env&&env.BRIDGE_ENABLED==='false'&&env.BRIDGE_ROLE===s.role&&env.BRIDGE_PUBLIC_ORIGIN===publicOrigin(s.role)&&env.BRIDGE_UPSTREAM_ORIGIN===upstreamBase(s.role);
}
async function challengeOK(value,s){return typeof value==='string'&&/^[a-f0-9]{64}$/.test(value)&&await digest(value)===s.challenge_sha256&&live(s)}
function plain(s,upstream){return {BRIDGE_ENABLED:'true',BRIDGE_ROLE:s.role,BRIDGE_PUBLIC_ORIGIN:publicOrigin(s.role),BRIDGE_UPSTREAM_ORIGIN:upstream}}
async function network(req){return fetch(req,{redirect:'manual',cache:'no-store',signal:AbortSignal.timeout(5000)})}
async function bytes(r){
 if(!r.body)return new Uint8Array();
 const reader=r.body.getReader(),parts=[];let n=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;n+=value.byteLength;if(n>512){void reader.cancel().catch(()=>{});throw Error('response bound')}parts.push(value)}}finally{reader.releaseLock()}
 const b=new Uint8Array(n);let i=0;for(const part of parts){b.set(part,i);i+=part.length}return b;
}
async function denied(r){return r.status===403&&(await bytes(r)).length===0}
async function accepted(r,s){
 if(r.status!==200||r.headers.get('content-type')!=='application/json')throw Error('unexpected origin response');
 const text=new TextDecoder('utf-8',{fatal:true}).decode(await bytes(r));
 const expected=JSON.stringify({classification:'SIGNED_ORIGIN_METADATA_OBSERVED',role:s.role,backend_status:backendStatus(s.role),production_admission:false});
 if(text!==expected)throw Error('origin receipt mismatch');
 return backendStatus(s.role);
}
export async function originProbe(req,env,s,backend){
 try{
  if(!live(s)||!baseline(env,s)||env.BRIDGE_VERIFY_SPKI_SHA256!==s.public_pin||typeof backend!=='function')return fail(403);
  const u=new URL(req.url);if(!preview(u.origin,s.role,'origin')||req.url!==u.origin+metadata(s.role)||req.method!=='GET'||req.body!==null)return fail(403);
  const auth=req.headers.get('authorization');if(!auth?.startsWith('Bearer ')||!await challengeOK(auth.slice(7),s))return fail(403);
  const runtime={...plain(s,u.origin),BRIDGE_VERIFY_SPKI_B64:env.BRIDGE_VERIFY_SPKI_B64,BRIDGE_VERIFY_SPKI_SHA256:env.BRIDGE_VERIFY_SPKI_SHA256,REVENUE_BRIDGE_DB:env.REVENUE_BRIDGE_DB};
  return originHandler(req,runtime,async request=>{
   if(!live(s)||request.method!=='GET'||request.url!==publicOrigin(s.role)+metadata(s.role))return fail(403);
   const r=await backend(new Request(request.url,{method:'GET',headers:{accept:'application/json'}}));
   if(r.body)void r.body.cancel().catch(()=>{});
   if(!live(s)||r.status!==backendStatus(s.role))return fail(503);
   return json({classification:'SIGNED_ORIGIN_METADATA_OBSERVED',role:s.role,backend_status:r.status,production_admission:false});
  });
 }catch{return fail(503)}
}
export async function frontProbe(req,env,s,upstream,transport=network){
 try{
  if(!live(s)||!baseline(env,s)||env.BRIDGE_CUSTODY_PIN!==s.public_pin||!preview(upstream,s.role,'origin'))return fail(403);
  const u=new URL(req.url);if(!preview(u.origin,s.role,'edge')||req.url!==u.origin+'/__musitu_bridge_probe'||req.method!=='GET'||req.body!==null)return fail(403);
  const challenge=req.headers.get('x-musitu-probe');if(!await challengeOK(challenge,s))return fail(403);
  const runtime={...plain(s,upstream),BRIDGE_SIGNING_PKCS8_B64:env.BRIDGE_SIGNING_PKCS8_B64};
  const dest=upstream+metadata(s.role);
  const logical=()=>new Request(publicOrigin(s.role)+metadata(s.role),{headers:{authorization:'Bearer '+challenge,accept:'application/json'}});
  const send=async request=>{if(!live(s)||request.url!==dest||request.method!=='GET')throw Error('scope closed');return transport(request)};
  const first=await frontHandler(logical(),runtime,async signed=>{
   const primary=await send(signed.clone());
   if(primary.status!==200)return primary;
   if(!await denied(await send(signed.clone())))throw Error('replay accepted');
   const altered=new Headers(signed.headers);altered.set('accept','text/plain');
   if(!await denied(await send(new Request(dest,{headers:altered}))))throw Error('tampered request accepted');
   if(!await denied(await send(new Request(dest,{headers:{authorization:'Bearer '+challenge,accept:'application/json'}}))))throw Error('unsigned request accepted');
   return primary;
  });
  const a=await accepted(first,s);
  const second=await frontHandler(logical(),runtime,send);
  const b=await accepted(second,s);
  if(!live(s))return fail(403);
  return json({classification:'SIGNED_TRANSPORT_QUALIFICATION_ONLY',role:s.role,first:a,second:b,replay:403,tamper:403,unsigned:403,production_admission:false});
 }catch{return fail(503)}
}
