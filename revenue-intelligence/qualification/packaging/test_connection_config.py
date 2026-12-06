import copy,json,unittest
from pathlib import Path
from connection_config import build,ISSUER,RESOURCE,SCOPE,PLUGIN
F={'client_id':'fixture_only_client','redirect_uri':'https://chatgpt.com/connector/oauth/fixture-only','issuer':ISSUER,'resource':RESOURCE,'scope':SCOPE,'token_endpoint_auth_method':'none'}
class Configuration(unittest.TestCase):
    def test_exact_public_client(self):
        m=build(F);s=m['mcpServers']['revenue-review'];a=s['extensions']['com.openai']['auth']
        self.assertEqual(s['type'],'streamable-http');self.assertEqual(s['url'],RESOURCE)
        self.assertEqual(a['client'],{'mode':'provided','clientId':F['client_id'],'tokenEndpointAuthMethod':'none'})
        self.assertEqual(a['baseScopes'],[SCOPE]);self.assertEqual(a['resource'],RESOURCE)
        self.assertEqual(a['authorizationUrl'],ISSUER+'/oauth/authorize');self.assertEqual(a['tokenUrl'],ISSUER+'/oauth/token')
        self.assertIs(a['oidcEnabled'],False)
        self.assertNotIn('headers',s);self.assertNotIn('clientSecret',json.dumps(m));self.assertNotIn('registrationUrl',a)
    def test_wrong_origin_scope_and_callback_denied(self):
        for k,v in [('issuer',ISSUER+'/'),('resource','https://mcp.mftintelligence.com/mcp'),('scope','axiom.execute'),('token_endpoint_auth_method','client_secret_basic'),('client_id','https://chatgpt.com/oauth/client.json'),('redirect_uri','https://evil.invalid/connector/oauth/x'),('redirect_uri','https://chatgpt.com/connector_platform_oauth_redirect'),('redirect_uri','https://chatgpt.com/connector/oauth/x?extra=1')]:
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):build({**F,k:v})
    def test_extra_fields_and_secrets_rejected(self):
        for k in ['clientSecret','introspection_secret','access_token','tenant','identity','release_authority']:
            with self.subTest(k=k),self.assertRaises(ValueError):build({**F,k:'not-accepted'})
    def test_frozen_plugin_identity(self):
        root=Path('revenue-intelligence/source')
        for p in [root/'plugin.json',root/'.codex-plugin/plugin.json']:
            m=json.loads(p.read_text());self.assertEqual(m['name'],PLUGIN);self.assertEqual(m['version'],'2.0.0')
if __name__=='__main__':unittest.main(verbosity=2)
