// Cross-account bridge. Deployment requires independent review, pinned origins and key custody.
const enc=new TextEncoder();
const MAX=1048576, SKEW=30;
const requestHeaders=['accept','authorization','content-type','cookie','last-event-id','mcp-protocol-version','mcp-session-id','origin'];
const responseHeaders=['content-type','content-security-policy','location','mcp-protocol-version','mcp-session-id','retry-after','www-authenticate','x-content-type-options','referrer-policy'];
const fail=(status)=>new Response(null,{status,headers:{'cache-control':'no-store'}});
const time=()=>Math.floor(Date.now()/1000);
const b64=a=>btoa(String.fromCharCode(...new Uint8Array(a))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
const digest=async b=>b64(await crypto.subtle.digest('SHA-256',b));
function validConfig(c){
 if(!c||!['issuer','resource'].includes(c.role))return false;
 const expected=c.role==='issuer'?'https://revenue-v2-auth.mftintelligence.com':'https://revenue-v2-stage.mftintelligence.com';
 if(c.publicOrigin!==expected)return false;
 try{const u=new URL(c.upstreamOrigin);return u.origin===c.upstreamOrigin&&u.protocol==='https:'&&u.hostname.endsWith('.workers.dev')&&!u.username&&!u.password&&!u.port&&u.origin!==expected}catch{return false}
}
function permitted(role,method,u){
 if(u.hash||u.username||u.password||u.href.length>8192)return false;
 if(role==='issuer'){
  if(u.pathname==='/.well-known/oauth-authorization-server')return method==='GET'&&!u.search;
  if(u.pathname==='/oauth/authorize')return method==='GET'||method==='POST'&&!u.search;
  return method==='POST'&&!u.search&&['/oauth/token','/oauth/introspect','/oauth/revoke'].includes(u.pathname);
 }
 return !u.search&&((u.pathname==='/.well-known/oauth-protected-resource/mcp'&&method==='GET')||(u.pathname==='/mcp'&&['GET','POST','DELETE'].includes(method)));
}
function clean(h){
 const out=new Headers();
 for(const k of requestHeaders){const v=h.get(k);if(v!==null){if(v.length>8192)throw Error('header bound');out.set(k,v)}}
 // Fetch transports may synthesize Accept: */*. Canonicalize that standard
 // default at both ends rather than signing an absent value.
 if(!out.has('accept'))out.set('accept','*/*');
 return out;
}
async function body(req){
 if(!req.body)return new Uint8Array();
 const len=req.headers.get('content-length');
 if(len!==null&&(!/^\d+$/.test(len)||Number(len)>MAX))throw new RangeError('body bound');
 const reader=req.body.getReader(),parts=[];let n=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;n+=value.byteLength;if(n>MAX){await reader.cancel();throw new RangeError('body bound')}parts.push(value)}}finally{reader.releaseLock()}
 const b=new Uint8Array(n);let offset=0;for(const x of parts){b.set(x,offset);offset+=x.byteLength}return b;
}
async function message(c,method,u,t,n,h,b){
 return enc.encode(JSON.stringify(['musitu-bridge-v1',c.role,c.publicOrigin,c.upstreamOrigin,method,u.pathname+u.search,t,n,requestHeaders.map(k=>[k,h.get(k)]),await digest(b)]));
}
function forwarded(url,method,h,b){
 return new Request(url,{method,headers:h,...(['GET','HEAD'].includes(method)?{}:{body:b}),redirect:'manual'});
}
function response(r){
 const h=new Headers();
 for(const k of responseHeaders){const v=r.headers.get(k);if(v!==null)h.set(k,v)}
 const cookies=typeof r.headers.getSetCookie==='function'?r.headers.getSetCookie():typeof r.headers.getAll==='function'?r.headers.getAll('Set-Cookie'):[];
 if(r.headers.has('set-cookie')&&!cookies.length)throw Error('cookie representation unavailable');
 for(const c of cookies)h.append('set-cookie',c);
 h.set('cache-control','no-store');h.set('pragma','no-cache');
 return new Response(r.body,{status:r.status,headers:h});
}
export async function front(req,c,key,transport=fetch,t=time()){
 try{
  if(!validConfig(c)||!key)return fail(503);
  const u=new URL(req.url);if(u.origin!==c.publicOrigin)return fail(403);
  if(!permitted(c.role,req.method,u))return fail(404);
  const h=clean(req.headers),b=await body(req),n=b64(crypto.getRandomValues(new Uint8Array(24)));
  const sig=await crypto.subtle.sign('Ed25519',key,await message(c,req.method,u,t,n,h,b));
  h.set('x-musitu-timestamp',String(t));h.set('x-musitu-nonce',n);h.set('x-musitu-signature',b64(sig));
  const dest=new URL(c.upstreamOrigin);dest.pathname=u.pathname;dest.search=u.search;
  // Explicit fixed HTTPS destination and manual redirect. Never forward caller-supplied bridge headers.
  return response(await transport(forwarded(dest.href,req.method,h,b)));
 }catch(e){return fail(e instanceof RangeError?413:503)}
}
export async function origin(req,c,key,claim,backend,t=time){
 try{
  if(!validConfig(c)||!key||typeof claim!=='function'||typeof backend!=='function')return fail(503);
  const u=new URL(req.url);if(u.origin!==c.upstreamOrigin||!permitted(c.role,req.method,u))return fail(403);
  const ts=req.headers.get('x-musitu-timestamp'),n=req.headers.get('x-musitu-nonce'),s=req.headers.get('x-musitu-signature');
  if(!ts||!/^\d{10}$/.test(ts)||!n||!/^[A-Za-z0-9_-]{32}$/.test(n)||!s||!/^[A-Za-z0-9_-]{86}$/.test(s))return fail(403);
  const stamp=Number(ts),clock=typeof t==='function'?t:()=>t;
  const before=clock();if(!Number.isInteger(before)||Math.abs(before-stamp)>SKEW)return fail(403);
  const h=clean(req.headers),b=await body(req);
  if(!await crypto.subtle.verify('Ed25519',key,decode(s),await message(c,req.method,u,stamp,n,h,b)))return fail(403);
  // Claim only after signature validation. The unique database constraint rejects races and replays.
  const after=clock();if(!Number.isInteger(after)||Math.abs(after-stamp)>SKEW)return fail(403);
  if(!await claim(c.role+':'+n,stamp+SKEW+1))return fail(403);
  const claimed=clock();if(!Number.isInteger(claimed)||Math.abs(claimed-stamp)>SKEW)return fail(403);
  const dest=new URL(c.publicOrigin);dest.pathname=u.pathname;dest.search=u.search;
  return response(await backend(forwarded(dest.href,req.method,h,b)));
 }catch(e){return fail(e instanceof RangeError?413:503)}
}
export async function claimD1(db,nonce,expires,now=time()){
 if(!db||!Number.isInteger(expires)||!Number.isInteger(now)||expires<now||expires>now+2*SKEW+1)throw Error('nonce invalid');
 const clean=await db.prepare('DELETE FROM revenue_bridge_nonces WHERE nonce IN (SELECT nonce FROM revenue_bridge_nonces WHERE expires < ? AND expires < unixepoch() ORDER BY expires LIMIT 128)').bind(now).run();
 if(clean.success!==true)throw Error('replay cleanup unavailable');
 const r=await db.prepare('INSERT INTO revenue_bridge_nonces(nonce,expires) SELECT ?,? WHERE ? >= unixepoch() AND ? <= unixepoch()+61 ON CONFLICT(nonce) DO NOTHING').bind(nonce,expires,expires,expires).run();
 if(r.success!==true||![0,1].includes(r.meta?.changes))throw Error('replay claim unavailable');
 return r.meta.changes===1;
}
