"""Local-only cross-worker transport. Never package or deploy.
Issuer, resource, SQLite DOs run real workerd; witness fixture is same-process synthetic custody.
"""
import json
from urllib.parse import urlsplit
from workers import Response
from js import Request
import cloudflare_oauth_gateway as core
from oauth_probe import ProbeWitness,ProbeReview,Result
ISSUER='https://revenue-v2-auth.mftintelligence.com'
RESOURCE='https://revenue-v2-stage.mftintelligence.com'
class LocalRequest:
    def __init__(self,request):
        u=urlsplit(request.url)
        if u.hostname!='127.0.0.1':raise ValueError('non-loopback test request')
        self.url=RESOURCE+u.path+('?' + u.query if u.query else '')
        self.method=request.method
        self.headers=request.headers
        self.request=request
    async def text(self):return await self.request.text()
class Default(core.Default):
    async def fetch(self,request):
        if urlsplit(request.url).path=='/__synthetic_seed' and request.method=='POST':
            d=json.loads(await request.text());stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(d['tenant']))
            return Response('ok' if await stub.seed(d['tenant'],d['body']) else 'fail')
        async def issuer(url,opts):
            if url!=ISSUER+'/oauth/introspect' or str(opts.method)!='POST' or str(opts.redirect)!='error':return Result(403,'')
            # Local service binding, not global fetch to a production hostname.
            try:
                response=await self.env.LOCAL_ISSUER.fetch(Request.new(url,opts))
                print('LOCAL_ISSUER_INTROSPECTION_HTTP='+str(response.status))
                return response
            except Exception as e:
                print('LOCAL_ISSUER_TRANSPORT_ERROR='+type(e).__name__)
                raise
        core.fetch=issuer
        return await super().fetch(LocalRequest(request))
