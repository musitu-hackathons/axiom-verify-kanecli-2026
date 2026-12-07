"""Prepare an ephemeral, synthetic-only workerd integration harness from approved source."""
import pathlib
import sys

def once(source,old,new):
    if source.count(old)!=1:raise ValueError('LOCKED_HARNESS_TRANSFORM_MISMATCH')
    return source.replace(old,new)

def prepare(source):
    source=once(source,"const c={role:'issuer',publicOrigin:'https://revenue-v2-auth.mftintelligence.com',upstreamOrigin:'https://revenue-issuer-origin.example.workers.dev'};",
"""const roleRows={};
for(const role of ['issuer','resource']){
 const publicDer=role==='issuer'?Buffer.from(pk,'base64'):Buffer.from(await webcrypto.subtle.exportKey('spki',(await webcrypto.subtle.generateKey('Ed25519',true,['sign','verify'])).publicKey));
 const host=role==='issuer'?'auth':'stage';
 roleRows[role]={worker:'musitu-revenue-v2-'+role+'-edge',public_origin:'https://revenue-v2-'+host+'.mftintelligence.com',upstream_origin:'https://musitu-revenue-v2-'+role+'-origin.musitu-revenue-intelligence.workers.dev',spki_b64:publicDer.toString('base64'),spki_sha256:hash(publicDer),state:'DISABLED_INGRESS_CLOSED'};
}
const handoffRaw=Buffer.from(JSON.stringify({status:'DISABLED_FRONTS_VERIFIED',roles:roleRows}));
const handoffPins=Object.fromEntries(Object.entries(roleRows).map(([role,row])=>[role,row.spki_sha256]));
const handoff=spawnSync('python3',['-c',"import base64,json,sys;from origin_handoff import verify_handoff;x=json.load(sys.stdin);print(json.dumps(verify_handoff(base64.b64decode(x['raw']),x['sha'],x['pins'])))"],{input:JSON.stringify({raw:handoffRaw.toString('base64'),sha:hash(handoffRaw),pins:handoffPins}),encoding:'utf8',timeout:10000,maxBuffer:32768});
assert.equal(handoff.status,0,'public handoff validation failed');
const approved=JSON.parse(handoff.stdout);
assert.equal(approved.authority,'NONE');assert.equal(approved.deployable,false);assert.equal(approved.production_admission,false);
assert.equal(JSON.stringify(approved).includes(sk),false);
const approvedVars=Object.fromEntries(approved.origins.issuer.bindings.filter(x=>x.type==='plain_text').map(x=>[x.name,x.text]));
assert.equal(approvedVars.BRIDGE_ENABLED,'false');
const c={role:approvedVars.BRIDGE_ROLE,publicOrigin:approvedVars.BRIDGE_PUBLIC_ORIGIN,upstreamOrigin:approvedVars.BRIDGE_UPSTREAM_ORIGIN};""")
    source=once(source,"{...common,BRIDGE_VERIFY_SPKI_B64:pk,BRIDGE_VERIFY_SPKI_SHA256:createHash('sha256').update(Buffer.from(pk,'base64')).digest('hex'),REVENUE_INTROSPECTION_CLIENT_ID:","{...approvedVars,BRIDGE_ENABLED:'true',REVENUE_INTROSPECTION_CLIENT_ID:")
    source=once(source,"console.log('ACTUAL_D1_ATOMIC_CONCURRENT_REPLAY_1_ACCEPT_11_DENY');","console.log('ACTUAL_D1_ATOMIC_CONCURRENT_REPLAY_1_ACCEPT_11_DENY');\n console.log('VALIDATED_PUBLIC_HANDOFF_ACTUAL_LOCKED_WORKERD_D1_PASS');")
    return source

if __name__=='__main__':
    path=pathlib.Path(sys.argv[1])
    path.write_text(prepare(path.read_text()))
