"""Local-only cross-worker transport. Never package or deploy.
Issuer, resource, SQLite DOs run real workerd; witness fixture is same-process synthetic custody.
"""
import json
from urllib.parse import urlsplit
from workers import Response
from js import fetch as network_fetch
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
            return await network_fetch('http://127.0.0.1:8788/oauth/introspect',opts)
        core.fetch=issuer
        return await super().fetch(LocalRequest(request))
