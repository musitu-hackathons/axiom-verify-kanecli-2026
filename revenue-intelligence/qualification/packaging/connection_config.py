"""Build portable MCP configuration only, not an admission or release authority.

Input describes a pre-registered public OAuth client. It must be obtained from
actual controlled registration; this generator cannot authenticate that fact.
Never include user credentials, introspection secrets, or customer data.
"""
import argparse,json,re
from pathlib import Path
ISSUER='https://revenue-v2-auth.mftintelligence.com'
RESOURCE='https://revenue-v2-stage.mftintelligence.com/mcp'
SCOPE='revenue.review'
PLUGIN='musitu-revenue-intelligence'
FIELDS={'client_id','redirect_uri','issuer','resource','scope','token_endpoint_auth_method'}
def build(registration):
    if not isinstance(registration,dict) or set(registration)!=FIELDS:raise ValueError('registration fields')
    client=registration['client_id'];callback=registration['redirect_uri']
    if not isinstance(client,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',client):raise ValueError('client ID')
    # This issuer does not advertise RFC 9207 issuer response identification;
    # choose the callback-specific URI shown in the actual management interface.
    if not isinstance(callback,str) or not re.fullmatch(r'https://chatgpt\.com/connector/oauth/[A-Za-z0-9_-]{1,256}',callback):raise ValueError('exact callback required')
    if (registration['issuer'],registration['resource'],registration['scope'],registration['token_endpoint_auth_method'])!=(ISSUER,RESOURCE,SCOPE,'none'):raise ValueError('issuer/resource/client mode mismatch')
    return {'$schema':'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json','mcpServers':{'revenue-review':{'type':'streamable-http','url':RESOURCE,'extensions':{'com.openai':{'auth':{'type':'oauth','client':{'mode':'provided','clientId':client,'tokenEndpointAuthMethod':'none'},'authorizationUrl':ISSUER+'/oauth/authorize','tokenUrl':ISSUER+'/oauth/token','resource':RESOURCE,'baseScopes':[SCOPE],'oidcEnabled':False}}}}}}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--registration',required=True)
    p.add_argument('--output',required=True)
    a=p.parse_args()
    reg=json.loads(Path(a.registration).read_text())
    conf=build(reg)
    # Exclusive create avoids replacing an existing plugin configuration.
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(conf,f,indent=2);f.write('\n')
    print('CONFIGURATION_ONLY_NO_RELEASE_AUTHORITY')
if __name__=='__main__':main()
