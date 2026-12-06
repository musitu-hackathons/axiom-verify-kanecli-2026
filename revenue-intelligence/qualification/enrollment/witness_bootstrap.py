"""Temporary custodian-controlled Worker; final entrypoint is cloudflare_witness.py."""
from workers import WorkerEntrypoint
from cloudflare_witness import WitnessState as RuntimeWitness
from bootstrap_enrollment import parse,witness_enroll
from bootstrap_http import answer,request_body

class WitnessState(RuntimeWitness):
    async def enroll_once(self,raw,auth):
        try:
            stream=str(self.env.REVIEW_STREAM)
            if str(self.ctx.id)!=str(self.env.WITNESS_STATE.idFromName(stream)):return False
            return witness_enroll(self.ctx.storage.sql,raw,auth,stream=stream,
                expected=parse(str(self.env.WITNESS_GENESIS_JSON),1024),
                enroll_pin=str(self.env.WITNESS_ENROLL_PIN_SHA256),
                advance_pin=str(self.env.WITNESS_TOKEN_SHA256))
        except Exception:return False
class Default(WorkerEntrypoint):
    async def fetch(self,request):
        try:
            status,raw,auth=await request_body(request,str(self.env.WITNESS_HOST),'/__custodian_enroll',str(self.env.WITNESS_ENROLL_PIN_SHA256),1024)
            if status!=200:return answer(status)
            stub=self.env.WITNESS_STATE.get(self.env.WITNESS_STATE.idFromName(str(self.env.REVIEW_STREAM)))
            ok=await stub.enroll_once(raw,auth)
            return answer(200,'{"enrolled":true}') if ok else answer(409)
        except Exception:return answer(503)
