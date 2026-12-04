"""Local workerd test harness ONLY. Never deploy or package this module."""
import json
from urllib.parse import urlsplit
from workers import Response
import cloudflare_entry as core
from cloudflare_witness import WitnessState
from cloudflare_port import load_state
from recovery_anchor import fingerprint_db

class ProbeWitness(WitnessState):
    async def seed(self,digest,seq):
        s=self.ctx.storage.sql
        s.exec('CREATE TABLE IF NOT EXISTS witness_state(id INTEGER PRIMARY KEY CHECK(id=1),digest TEXT NOT NULL,seq TEXT NOT NULL)')
        s.exec('INSERT OR REPLACE INTO witness_state VALUES(1,?,?)',digest,str(seq))
        return True

class BridgeResult:
    def __init__(self,ok):self.status=200 if ok else 409
    async def text(self):return '{"committed":true}' if self.status==200 else ''

class ProbeReview(core.ReviewState):
    async def seed(self,body,reset_witness=True):
        db=load_state(body,str(self.env.REVIEW_STREAM),str(self.env.REVIEWER_PIN))
        try:digest,seq=fingerprint_db(db,stream=str(self.env.REVIEW_STREAM),signer=str(self.env.REVIEWER_PIN))
        finally:db.close()
        sql=self.ctx.storage.sql
        sql.exec('CREATE TABLE IF NOT EXISTS reviewed_state(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL)')
        sql.exec('INSERT OR REPLACE INTO reviewed_state VALUES(1,?)',body)
        if reset_witness:
            stub=self.env.PROBE.get(self.env.PROBE.idFromName(str(self.env.REVIEW_STREAM)))
            return await stub.seed(digest,str(seq))
        return True
    async def review(self,raw):
        # Replace outbound HTTPS only with real local DO RPC. The gateway,
        # verifier, SQL CAS and witness advance implementation are unchanged.
        async def bridge(url,options):
            if url!='https://witness.invalid/advance':return BridgeResult(False)
            stub=self.env.PROBE.get(self.env.PROBE.idFromName(str(self.env.REVIEW_STREAM)))
            return BridgeResult(await stub.advance(str(options.body)))
        core.fetch=bridge
        return await super().review(raw)

class Default(core.Default):
    async def fetch(self,request):
        if urlsplit(request.url).path=='/__synthetic_seed' and request.method=='POST':
            p=json.loads(await request.text())
            stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(str(self.env.REVIEW_STREAM)))
            return Response('ok' if await stub.seed(p['body'],p['reset_witness']) else 'fail')
        return await super().fetch(request)
