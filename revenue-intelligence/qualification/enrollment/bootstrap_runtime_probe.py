"""Local test transport only. Never deploy this combined harness."""
import json
from urllib.parse import urlsplit
from workers import WorkerEntrypoint
from witness_bootstrap import WitnessState,Default as WitnessBootstrap
from gateway_bootstrap import TenantReviewState as TenantBootstrap,Default as GatewayBootstrap
class TenantReviewState(TenantBootstrap):
    async def confirm_anchor(self,c,anchor):
        if c['witness_url']!='https://witness.invalid/advance' or c['witness_token']!='a'*48:return False
        w=self.env.WITNESS_STATE.get(self.env.WITNESS_STATE.idFromName('stream-a'))
        return await w.advance(json.dumps({'before':anchor,'after':anchor}))
class Default(WorkerEntrypoint):
    async def fetch(self,request):
        if urlsplit(request.url).path=='/__custodian_enroll':return await WitnessBootstrap.fetch(self,request)
        return await GatewayBootstrap.fetch(self,request)
