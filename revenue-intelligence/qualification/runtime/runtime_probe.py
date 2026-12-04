"""Local workerd-only probe, excluded from every deployable source package."""
import json, sqlite3
from workers import WorkerEntrypoint, DurableObject, Response
from js import crypto, Uint8Array
from pyodide.ffi import to_js
from cloudflare_entry import verify
from cloudflare_witness import WitnessState
from cloudflare_port import load_state, export_state
from trust_boundary import canonical

class ProbeWitness(WitnessState):
    async def seed(self):
        sql=self.ctx.storage.sql
        sql.exec('CREATE TABLE witness_state(id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL, seq TEXT NOT NULL)')
        sql.exec('INSERT INTO witness_state VALUES(1,?,?)','a'*64,'0')
        return True
    async def readback(self):
        return str(self.ctx.storage.sql.exec('SELECT seq FROM witness_state WHERE id=1').one().seq)

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            # Verify the actual production Web Crypto function with a real generated key.
            pair=await crypto.subtle.generateKey('Ed25519',True,to_js(['sign','verify']))
            msg=b'qualification only'
            data=Uint8Array.new(to_js(list(msg)))
            sig=bytes(Uint8Array.new(await crypto.subtle.sign('Ed25519',pair.privateKey,data)).to_py())
            der=bytes(Uint8Array.new(await crypto.subtle.exportKey('spki',pair.publicKey)).to_py())
            assert await verify(der,msg,sig) is True
            assert await verify(der,msg+b'!',sig) is False
            # Exercise the actual canonical staging-state adapter inside the isolate.
            body=canonical({'review_head':[['probe','a'*64,0,'','1970-01-01T00:00:00+00:00']], 'review_history':[], 'review_binding':[]}).decode('ascii')
            db=load_state(body,'probe','a'*64)
            try: assert export_state(db,'probe','a'*64)==body
            finally: db.close()
            # Actual Durable Object RPC and SQL conditional update using witness code.
            obj=self.env.PROBE.get(self.env.PROBE.newUniqueId())
            assert await obj.seed() is True
            assert await obj.advance(json.dumps({'before':['a'*64,0],'after':['b'*64,1]})) is True
            assert await obj.advance(json.dumps({'before':['a'*64,0],'after':['c'*64,2]})) is False
            assert await obj.readback()=='1'
            return Response(json.dumps({'status':'PASS','checks':['webcrypto','tamper','sqlite_state','durable_rpc','witness_cas','stale_cas','readback']}),headers={'Content-Type':'application/json'})
        except Exception as e:
            return Response(json.dumps({'status':'FAIL','type':type(e).__name__,'detail':str(e)[:300]}),status=500)
