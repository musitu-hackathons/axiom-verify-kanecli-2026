import {front,origin,claimD1} from './bridge.mjs';
const fail=status=>new Response(null,{status,headers:{'cache-control':'no-store'}});
const config=env=>({role:env.BRIDGE_ROLE,publicOrigin:env.BRIDGE_PUBLIC_ORIGIN,upstreamOrigin:env.BRIDGE_UPSTREAM_ORIGIN});
function der(value){
 if(typeof value!=='string'||value.length>256||!/^[A-Za-z0-9+/]+={0,2}$/.test(value))throw Error('invalid key');
 const raw=Uint8Array.from(atob(value),c=>c.charCodeAt(0));
 if(btoa(String.fromCharCode(...raw))!==value)throw Error('invalid key');
 return raw;
}
const hex=a=>[...new Uint8Array(a)].map(b=>b.toString(16).padStart(2,'0')).join('');
async function network(req){
 const h=new Headers(req.headers);h.set('accept-encoding','identity');
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),10000);
 try{return await fetch(req,{headers:h,redirect:'manual',cache:'no-store',signal:ctl.signal})}
 finally{clearTimeout(timer)}
}
export async function frontHandler(req,env,transport=network){
 if(env.BRIDGE_ENABLED!=='true')return fail(503);
 try{
  const key=await crypto.subtle.importKey('pkcs8',der(env.BRIDGE_SIGNING_PKCS8_B64),'Ed25519',false,['sign']);
  return await front(req,config(env),key,transport);
 }catch{return fail(503)}
}
export async function originHandler(req,env,backend){
 if(env.BRIDGE_ENABLED!=='true')return fail(403);
 try{
  const raw=der(env.BRIDGE_VERIFY_SPKI_B64),pin=env.BRIDGE_VERIFY_SPKI_SHA256;
  if(!/^[a-f0-9]{64}$/.test(pin||'')||hex(await crypto.subtle.digest('SHA-256',raw))!==pin)return fail(503);
  const key=await crypto.subtle.importKey('spki',raw,'Ed25519',false,['verify']);
  return await origin(req,config(env),key,(n,e)=>claimD1(env.REVENUE_BRIDGE_DB,n,e),backend);
 }catch{return fail(503)}
}
