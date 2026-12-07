"""Temporary tenant bootstrap; final entrypoint is cloudflare_oauth_gateway.py."""
import json
from urllib.parse import urlsplit
from workers import WorkerEntrypoint
from js import fetch,Object,AbortSignal
from pyodide.ffi import to_js
from cloudflare_port import LIMIT
from cloudflare_oauth_gateway import TenantReviewState as RuntimeTenant,policy,tenant_config
from bootstrap_enrollment import parse,tenant_enroll,genesis,digest
from bootstrap_http import answer,request_body

class TenantReviewState(RuntimeTenant):
    async def confirm_anchor(self,config,anchor):
        opts={'method':'POST','redirect':'manual','headers':{'Authorization':'Bearer '+config['witness_token'],'Content-Type':'application/json'},'body':json.dumps({'before':anchor,'after':anchor}),'signal':AbortSignal.timeout(5000)}
        r=await fetch(config['witness_url'],to_js(opts,dict_converter=Object.fromEntries))
        return r.status==200 and await r.text()=='{"committed":true}'
    async def enroll_once(self,tenant,raw,auth):
        try:
            p=policy(self.env)
            if tenant not in p.tenants or str(self.ctx.id)!=str(self.env.REVIEW_STATE.idFromName(tenant)):return False
            expected=parse(str(self.env.TENANT_GENESIS_JSON),16384)
            if not isinstance(expected,dict) or set(expected)!=set(p.tenants) or not all(genesis(v) for v in expected.values()):return False
            cfg=tenant_config(self.env,p,tenant)
            pin=str(self.env.TENANT_ENROLL_PIN_SHA256)
            if any(pin==digest(tenant_config(self.env,p,k)['witness_token']) for k in p.tenants):return False
            async def confirm(anchor):return await self.confirm_anchor(cfg,anchor)
            return await tenant_enroll(self.ctx.storage.sql,raw,auth,tenant=tenant,config=cfg,expected=expected[tenant],enroll_pin=pin,confirm=confirm)
        except Exception:return False
class Default(WorkerEntrypoint):
    async def fetch(self,request):
        try:
            p=policy(self.env)
            status,raw,auth=await request_body(request,urlsplit(p.resource).netloc,'/__tenant_enroll',str(self.env.TENANT_ENROLL_PIN_SHA256),LIMIT+4096)
            if status!=200:return answer(status)
            obj=parse(raw,LIMIT+4096)
            if not isinstance(obj,dict) or set(obj)!={'tenant','body'} or not isinstance(obj['tenant'],str) or obj['tenant'] not in p.tenants:return answer(400)
            tenant=obj['tenant'];stub=self.env.REVIEW_STATE.get(self.env.REVIEW_STATE.idFromName(tenant))
            ok=await stub.enroll_once(tenant,raw,auth)
            return answer(200,'{"enrolled":true}') if ok else answer(409)
        except Exception:return answer(503)
