"""Local test transport only. Final runtime classes contain no bootstrap methods."""
import base64,json,time
from urllib.parse import parse_qs,urlsplit
import cloudflare_oauth_gateway as core
from cloudflare_witness import WitnessState,Default as WitnessRuntime
class Result:
    def __init__(self,status,body):self.status=status;self.body=body
    async def text(self):return self.body
class TenantReviewState(core.TenantReviewState):
    async def review_for(self,tenant,stream,raw):
        async def bridge(url,opts):
            c=core.tenant_config(self.env,core.policy(self.env),tenant)
            if url!=c['witness_url'] or str(opts.headers.Authorization)!='Bearer '+c['witness_token']:return Result(403,'')
            w=self.env.WITNESS_STATE.get(self.env.WITNESS_STATE.idFromName(stream))
            ok=await w.advance(str(opts.body))
            return Result(200 if ok else 409,'{"committed":true}' if ok else '')
        core.fetch=bridge
        return await super().review_for(tenant,stream,raw)
class Default(core.Default):
    async def fetch(self,request):
        if urlsplit(request.url).path=='/advance':return await WitnessRuntime.fetch(self,request)
        async def issuer(url,opts):
            if url!='https://issuer.invalid/introspect' or str(opts.method)!='POST' or str(opts.redirect)!='manual':return Result(403,'')
            if str(opts.headers.Authorization)!='Basic '+base64.b64encode(b'probe-client:probe-secret').decode():return Result(401,'')
            q=parse_qs(str(opts.body))
            if q.get('token')!=['b'*48] or q.get('token_type_hint')!=['access_token']:return Result(200,'{"active":false}')
            now=int(time.time())
            return Result(200,json.dumps({'active':True,'iss':'https://issuer.invalid','aud':'https://127.0.0.1/mcp','sub':'alice','client_id':'test-client','token_type':'Bearer','scope':'revenue.review','iat':now-1,'exp':now+60}))
        core.fetch=issuer
        # Local Miniflare can lose the connection when an unknown POST path returns
        # before consuming the body. Drain only removed bootstrap paths in this
        # synthetic harness, then exercise the actual runtime's denial response.
        if urlsplit(request.url).path in ('/__custodian_enroll','/__tenant_enroll') and request.method=='POST':
            await request.text()
        return await super().fetch(request)
