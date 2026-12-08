import {test} from 'node:test';
import assert from 'node:assert/strict';
import {possession,verifyPossession} from './key_possession.mjs';
const now=1796746800, role='issuer', host='proof.example.invalid', nonce='a'.repeat(64);
const key=await crypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const b64=b=>Buffer.from(b).toString('base64');
const hex=b=>Buffer.from(b).toString('hex');
const hash=async b=>hex(await crypto.subtle.digest('SHA-256',b));
const enc=new TextEncoder();
const pin=await hash(await crypto.subtle.exportKey('spki',key.publicKey));
const scope={role,host,challenge_sha256:await hash(enc.encode(nonce)),public_pin:pin,not_before:now-5,expires:now+45};
const env={BRIDGE_SIGNING_PKCS8_B64:b64(await crypto.subtle.exportKey('pkcs8',key.privateKey))};
const request=(over={})=>new Request(over.url??('https://'+host+'/_musitu/key-possession/v1'),{method:over.method??'POST',headers:over.headers??{'content-type':'text/plain','x-musitu-proof-challenge':nonce},...(over.body!==undefined?{body:over.body}:{})});
test('exact challenge proves possession, not a bridge message',async()=>{
 const res=await possession(request(),env,scope,now);
 assert.equal(res.status,200);assert.equal(res.headers.get('cache-control'),'no-store');
 const d=await res.json();
 assert.deepEqual(Object.keys(d).sort(),['challenge_sha256','expires','public_pin','role','signature']);
 const msg=enc.encode(JSON.stringify(['musitu-edge-key-possession-v1',role,host,scope.challenge_sha256,pin,scope.expires]));
 assert.equal(await crypto.subtle.verify('Ed25519',key.publicKey,Buffer.from(d.signature,'base64'),msg),true);
 assert.equal(await crypto.subtle.verify('Ed25519',key.publicKey,Buffer.from(d.signature,'base64'),enc.encode(JSON.stringify(['musitu-bridge-v1',role,host]))),false);
});
test('deny wrong nonce, route, host, method, body and expiry',async()=>{
 for(const req of [request({headers:{'x-musitu-proof-challenge':'b'.repeat(64)}}),request({url:'https://'+host+'/mcp'}),request({url:'https://other.invalid/_musitu/key-possession/v1'}),request({url:'https://'+host+'/_musitu/key-possession/v1?x=1'}),request({method:'GET'}),request({body:'x'})])assert.equal((await possession(req,env,scope,now)).status,403);
 for(const time of [now-6,now+46])assert.equal((await possession(request(),env,scope,time)).status,403);
 assert.equal((await possession(request(),env,{...scope,role:'foreign'},now)).status,403);
 assert.equal((await possession(request(),env,{...scope,expires:now+3600},now)).status,403);
});
test('missing or malformed key fails closed without disclosure',async()=>{
 for(const e of [{},{BRIDGE_SIGNING_PKCS8_B64:'invalid'}]){
  const r=await possession(request(),e,scope,now);assert.equal(r.status,503);assert.equal(await r.text(),'');
 }
});

test('external verifier binds the signature to exact retained public pin and role',async()=>{
 const d=await (await possession(request(),env,scope,now)).json();
 const spki=b64(await crypto.subtle.exportKey('spki',key.publicKey));
 assert.equal(await verifyPossession(d,scope,spki,now),true);
 const foreign=await crypto.subtle.generateKey('Ed25519',true,['sign','verify']);
 const other=b64(await crypto.subtle.exportKey('spki',foreign.publicKey));
 for(const [proof,s,pub,time] of [[d,scope,other,now],[{...d,role:'resource'},scope,spki,now],[{...d,signature:'a'.repeat(88)},scope,spki,now],[d,scope,spki,now+46],[d,{...scope,host:'other.invalid'},spki,now],[{...d,extra:true},scope,spki,now]])assert.equal(await verifyPossession(proof,s,pub,time),false);
});
