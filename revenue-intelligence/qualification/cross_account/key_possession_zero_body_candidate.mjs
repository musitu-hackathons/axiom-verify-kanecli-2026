// Qualification-only module: no upstream fetch, storage, OAuth, or arbitrary signing.
// A separate provider executor must pin a fresh, secret challenge hash and exact host.
const enc=new TextEncoder();
const hex=a=>[...new Uint8Array(a)].map(x=>x.toString(16).padStart(2,'0')).join('');
const hash=async a=>hex(await crypto.subtle.digest('SHA-256',a));
const fail=status=>new Response(null,{status,headers:{'cache-control':'no-store'}});
const validHex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
function validScope(s,now){
 return s&&['issuer','resource'].includes(s.role)&&typeof s.host==='string'&&/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(s.host)&&s.host.length<=253&&validHex(s.challenge_sha256)&&validHex(s.public_pin)&&Number.isSafeInteger(now)&&Number.isSafeInteger(s.not_before)&&Number.isSafeInteger(s.expires)&&s.expires>s.not_before&&s.expires-s.not_before<=120&&now>=s.not_before&&now<=s.expires;
}
// Distinguish no payload bytes from the Fetch runtime's representation of the stream.
async function zeroPayload(req){
 const length=req.headers.get('content-length');
 if(req.headers.has('transfer-encoding')||req.bodyUsed||(length!==null&&length!=='0'))return false;
 if(req.body===null)return true;
 if(length!=='0'||req.body.locked)return false;
 const reader=req.body.getReader();
 let timer;
 try{
  const deadline=new Promise(resolve=>{timer=setTimeout(()=>resolve(null),1000)});
  // Require actual EOF, allow at most one empty chunk, never buffer request content.
  for(let i=0;i<2;i++){
   const item=await Promise.race([reader.read(),deadline]);
   if(item===null)return false;
   if(item.done===true)return item.value===undefined;
   if(!(item.value instanceof Uint8Array)||item.value.byteLength!==0)return false;
  }
  return false;
 }catch{return false}
 finally{clearTimeout(timer);try{reader.releaseLock()}catch{}}
}
export async function possession(req,env,scope,now=undefined){
 const clock=()=>now??Math.floor(Date.now()/1000);
 if(!validScope(scope,clock()))return fail(403);
 try{
  if(req.method!=='POST'||req.url!=='https://'+scope.host+'/_musitu/key-possession/v1')return fail(403);
  const nonce=req.headers.get('x-musitu-proof-challenge');
  if(!validHex(nonce)||await hash(enc.encode(nonce))!==scope.challenge_sha256)return fail(403);
  if(!await zeroPayload(req)||!validScope(scope,clock()))return fail(403);
  const value=env.BRIDGE_SIGNING_PKCS8_B64;
  if(typeof value!=='string'||value.length>256||!/^[A-Za-z0-9+/]+={0,2}$/.test(value))return fail(503);
  const raw=Uint8Array.from(atob(value),c=>c.charCodeAt(0));
  if(btoa(String.fromCharCode(...raw))!==value)return fail(503);
  const key=await crypto.subtle.importKey('pkcs8',raw,'Ed25519',false,['sign']);
  raw.fill(0);
  const msg=enc.encode(JSON.stringify(['musitu-edge-key-possession-v1',scope.role,scope.host,scope.challenge_sha256,scope.public_pin,scope.expires]));
  if(!validScope(scope,clock()))return fail(403);
  const sig=new Uint8Array(await crypto.subtle.sign('Ed25519',key,msg));
  if(!validScope(scope,clock()))return fail(403);
  return new Response(JSON.stringify({role:scope.role,challenge_sha256:scope.challenge_sha256,public_pin:scope.public_pin,expires:scope.expires,signature:btoa(String.fromCharCode(...sig))}),{status:200,headers:{'content-type':'application/json','cache-control':'no-store'}});
 }catch{return fail(503)}
}

export async function verifyPossession(proof,scope,spki,now){
 try{
  if(!validScope(scope,now)||!proof||Object.keys(proof).sort().join(',')!=='challenge_sha256,expires,public_pin,role,signature')return false;
  if(proof.challenge_sha256!==scope.challenge_sha256||proof.expires!==scope.expires||proof.public_pin!==scope.public_pin||proof.role!==scope.role)return false;
  const canonicalB64=(v,len)=>{
   if(typeof v!=='string'||v.length>256||!/^[A-Za-z0-9+/]+={0,2}$/.test(v))throw Error('invalid base64');
   const raw=Uint8Array.from(atob(v),c=>c.charCodeAt(0));
   if(raw.length!==len||btoa(String.fromCharCode(...raw))!==v)throw Error('invalid size or encoding');
   return raw;
  };
  const pub=canonicalB64(spki,44),sig=canonicalB64(proof.signature,64);
  if(await hash(pub)!==scope.public_pin)return false;
  const key=await crypto.subtle.importKey('spki',pub,'Ed25519',false,['verify']);
  const msg=enc.encode(JSON.stringify(['musitu-edge-key-possession-v1',scope.role,scope.host,scope.challenge_sha256,scope.public_pin,scope.expires]));
  return await crypto.subtle.verify('Ed25519',key,sig,msg);
 }catch{return false}
}
