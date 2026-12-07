"""Convert the reviewed public handoff into a disabled, non-deployable preflight.

The independently reviewed handoff.validate implementation is the only
public-key validator. No provider operation, private material or authority.
"""
from handoff import validate

DB='93133f63-804d-4749-9a5a-684b2d9a19f8'

def verify_handoff(raw,approved_sha256,approved_role_pins):
    reviewed=validate(raw,approved_sha256,approved_role_pins)
    origins={}
    def plain(n,v):return {'name':n,'type':'plain_text','text':v}
    def database(n):return {'name':n,'type':'d1','id':DB}
    for role,vars in reviewed.items():
        bindings=[plain(n,v) for n,v in vars.items()]
        bindings.append(database('REVENUE_BRIDGE_DB'))
        if role=='issuer':bindings.append(database('REVENUE_OAUTH_DB'))
        else:bindings.append({'name':'MCP_BACKEND','type':'service','service':'musitu-revenue-v2-resource-backend'})
        origins[role]={'worker':'musitu-revenue-v2-'+role+'-origin','main_module':role+'_origin_worker.mjs',
                       'workers_dev':False,'previews_enabled':False,'bindings':bindings}
    return {'authority':'NONE','production_admission':False,'deployable':False,
            'handoff_sha256':approved_sha256,'origins':origins}
