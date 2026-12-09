import {test} from 'node:test';
import assert from 'node:assert/strict';
import {possession,verifyPossession} from './key_possession_zero_body_candidate.mjs';
const now=1796746800,host='proof.example.invalid',nonce='a'.repeat(64);
const pair=await crypto.subtle.generateKey('Ed25519',true,['sign','verify']);
const enc=new TextEncoder(),b64=b=>Buffer.from(b).toString('base64');
const hash=async b=>Buffer.from(await crypto.subtle.digest('SHA-256',b)).toString('hex');
const pk=await crypto.subtle.exportKey('spki',pair.publicKey);
const scope={role:'issuer',host,challenge_sha256:await hash(enc.encode(nonce)),public_pin:await hash(pk),not_before:now-2,expires:now+115};
const env={BRIDGE_SIGNING_PKCS8_B64:b64(await crypto.subtle.exportKey('pkcs8',pair.privateKey))};
function req(body,headers={'content-length':'0'},url='https://'+host+'/_musitu/key-possession/v1',method='POST'){
 return new Request(url,{method,headers:{'x-musitu-proof-challenge':nonce,...headers},...(body===undefined?{}:{body,duplex:'half'})});
}
async function success(r){
 const out=await possession(r,env,scope,now);
 assert.equal(out.status,200);
 assert.equal(await verifyPossession(await out.json(),scope,b64(pk),now),true);
}
async function deny(r,s=scope,time=now){
 const out=await possession(r,env,s,time);assert.equal(out.status,403);assert.equal(await out.text(),'');
}
test('explicit zero-length incoming stream proves possession after EOF',async()=>{
 const r=req(new ReadableStream({start(c){c.close()}}));assert.notEqual(r.body,null);await success(r);
});
test('zero-byte fixed body proves possession, without accepting nonempty content',async()=>{
 await success(req(new Uint8Array(0)));
 await deny(req(new Uint8Array([1])));
});
test('null body remains valid',async()=>{await success(req(undefined,{}));});
test('ambiguous or inconsistent framing fails closed',async()=>{
 await deny(req(new Uint8Array(0),{}));
 await deny(req(new Uint8Array(0),{'content-length':'1'}));
 await deny(req(new Uint8Array(0),{'content-length':'0','transfer-encoding':'chunked'}));
 await deny(req(undefined,{'content-length':'1'}));
 await deny(req(undefined,{'transfer-encoding':'chunked'}));
});
test('unreadable, never-ending and excessive empty chunks fail closed',async()=>{
 const locked=req(new ReadableStream({start(c){c.close()}}));const reader=locked.body.getReader();
 try{await deny(locked)}finally{reader.releaseLock()}
 await deny(req(new ReadableStream({start(c){c.error(new Error('synthetic stream error'))}})));
 const begin=Date.now();await deny(req(new ReadableStream({start(){}})));assert.ok(Date.now()-begin<3000);
 await deny(req(new ReadableStream({start(c){for(let i=0;i<4;i++)c.enqueue(new Uint8Array(0));c.close()}})));
});
test('original challenge binding and expiry remain mandatory for empty streams',async()=>{
 const empty=()=>new ReadableStream({start(c){c.close()}});
 await deny(req(empty(),{'content-length':'0','x-musitu-proof-challenge':'b'.repeat(64)}));
 await deny(req(empty(),{'content-length':'0'},'https://'+host+'/mcp'));
 await deny(req(empty(),{'content-length':'0'},'https://other.invalid/_musitu/key-possession/v1'));
 await deny(req(empty(),{'content-length':'0'},'https://'+host+'/_musitu/key-possession/v1?x=1'));
 await deny(req(empty()),scope,scope.expires+1);
 await deny(req(empty()),{...scope,role:'foreign'});
});
