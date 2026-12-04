"""Separate-account Cloudflare witness candidate. No public enrollment/reset."""
import json, re
from urllib.parse import urlsplit
from workers import WorkerEntrypoint, DurableObject, Response
from cloudflare_port import bearer_ok
from review_cli import unique
from witness import valid

class WitnessState(DurableObject):
    async def advance(self,raw):
        try:
            p=json.loads(raw,object_pairs_hook=unique)
            if not isinstance(p,dict) or set(p)!={'before','after'}:return False
            before,after=p['before'],p['after']
            if not valid(before) or not valid(after) or after[1]<before[1]:return False
            # TEXT sequence values preserve signed 64-bit integers across JS FFI.
            return self.ctx.storage.sql.exec('UPDATE witness_state SET digest=?, seq=? WHERE id=1 AND digest=? AND seq=?',after[0],str(after[1]),before[0],str(before[1])).rowsWritten==1
        except Exception:return False

class Default(WorkerEntrypoint):
    async def fetch(self,request):
        try:
            u=urlsplit(request.url)
            if u.scheme!='https' or u.hostname!=str(self.env.WITNESS_HOST) or u.path!='/advance' or u.query or request.headers.get('Origin'):return Response('',status=403)
            if not bearer_ok(request.headers.get('Authorization'),str(self.env.WITNESS_TOKEN_SHA256)):return Response('',status=401)
            if request.method!='POST' or request.headers.get('Content-Type')!='application/json':return Response('',status=405)
            length=request.headers.get('Content-Length')
            if not isinstance(length,str) or not re.fullmatch(r'[0-9]{1,4}',length) or not 0<int(length)<=1024:return Response('',status=413)
            raw=await request.text()
            if len(raw.encode('utf-8'))!=int(length):return Response('',status=400)
            stub=self.env.WITNESS_STATE.get(self.env.WITNESS_STATE.idFromName(str(self.env.REVIEW_STREAM)))
            ok=await stub.advance(raw)
            return Response('{"committed":true}' if ok else '',status=200 if ok else 409,headers={'Cache-Control':'no-store'})
        except Exception:return Response('',status=503)
