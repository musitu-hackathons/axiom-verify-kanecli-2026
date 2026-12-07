"""Local-only OAuth test harness. Never deploy."""
import json,time,base64
from urllib.parse import parse_qs,urlsplit
from workers import Response
import cloudflare_oauth_gateway as core
from cloudflare_witness import WitnessState
from cloudflare_port import load_state
from recovery_anchor import fingerprint_db

class ProbeWitness(WitnessState):
    async def seed(self,digest,seq):
        s=self.ctx.storage.sql
        s.exec('CREATE TABLE IF NOT EXISTS witness_state(id INTEGER PRIMARY KEY CHECK(id=1),digest TEXT NOT NULL,seq TEXT NOT NULL)')
        s.exec('INSERT OR REPLACE INTO witness_state VALUES(1,?,?)',digest,str(seq))
        return True

class Result:
    def __init__(self,status,body):self.status=status;self.body=body
    async def text(self):return self.body

class ProbeReview(core.TenantReviewState):
    async def seed(self,tenant,body):
        p=core.policy(self.env);c=core.tenant_config(self.env,p,tenant)
        db=load_state(body,c['stream'],c['pin'])
        try:digest,seq=fingerprint_db(db,stream=c['stream'],signer=c['pin'])
        finally:db.close()
        s=self.ctx.storage.sql
        s.exec('CREATE TABLE IF NOT EXISTS reviewed_state(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL)')
        s.exec('INSERT OR REPLACE INTO reviewed_state VALUES(1,?)',body)
        w=self.env.PROBE.get(self.env.PROBE.idFromName(tenant))
        return await w.seed(digest,seq)
    async def review_for(self,tenant,stream,raw):
        async def bridge(url,opts):
            c=core.tenant_config(self.env,core.policy(self.env),tenant)
            if url!=c['witness_url']:return Result(403,'')
            if str(opts.headers.Authorization)!='Bearer '+c['witness_token']:return Result(401,'')
            w=self.env.PROBE.get(self.env.PROBE.idFromName(tenant))
            ok=await w.advance(str(opts.body))
            return Result(200 if ok else 409,'{"committed":true}' if ok else '')
        core.fetch=bridge
        return await super().review_for(tenant,stream,raw)

class Default(core.Default):
    async def fetch(self,request):
        if urlsplit(request.url).path=='/__synthetic_seed' and request.method=='POST':
            d=json.loads(await request.text());stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(d['tenant']))
            return Response('ok' if await stub.seed(d['tenant'],d['body']) else 'fail')
        async def issuer(url,opts):
            if url!='https://issuer.invalid/introspect' or str(opts.method)!='POST' or str(opts.redirect)!='manual':return Result(403,'')
            if str(opts.headers.Authorization)!='Basic '+base64.b64encode(b'probe-client:probe-secret').decode():return Result(401,'')
            q=parse_qs(str(opts.body));token=q.get('token',[''])[0]
            if q.get('token_type_hint')!=['access_token']:return Result(400,'')
            if token=='a'*48:sub='alice'
            elif token=='b'*48:sub='bob'
            else:return Result(200,'{"active":false}')
            now=int(time.time())
            return Result(200,json.dumps({'active':True,'iss':'https://issuer.invalid','aud':'https://127.0.0.1/mcp','sub':sub,'client_id':'test-client','token_type':'Bearer','scope':'revenue.review','iat':now-1,'exp':now+60,'tenant':'tenant-b' if sub=='alice' else 'tenant-a'}))
        core.fetch=issuer
        return await super().fetch(request)
