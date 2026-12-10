import base64,copy,hashlib,io,json,unittest
from bridge_origin_stage import qualification_plan,plan_digest,stage_closed,StageProvider
from bridge_version_plan import origin_plan
from bridge_origin_preflight import POINTERS
from test_bridge_version_plan import SOURCES,scope,Plans
from live_inputs import bundle,reader,UPLOAD_ID
from prepare import parse_form
from probe_receipt import unique
V='12345678-1234-4123-8123-123456789abc'
ACCOUNT='a'*32;TOKEN='b'*32
def detail_from(plan,vid):
    d=copy.deepcopy(plan);d['id']=vid;return d
def original_detail(role,forms):
    o=parse_form(*forms[role]);m=json.loads(o.pop('metadata')[1],object_pairs_hook=unique)
    return {'id':POINTERS[role]['version_id'],**m,'modules':[{'name':n,'content_type':t,'content_base64':base64.b64encode(raw).decode()} for n,(t,raw) in o.items()]}
class Fake:
    def __init__(self,role,forms):
        self.role=role;self.forms=forms;self.created=0;self.plan=None;self.open=False;self.drift=False;self.unknown=False;self.ambiguous=False;self.altered=False;self.route_urls=None
    def subdomain(self):return 'musitu-revenue-intelligence'
    def call(self,kind,**kw):
        base=POINTERS[self.role]
        if kind=='ingress':return {'enabled':False,'previews_enabled':self.open},{}
        if kind=='deployments':
            return {'deployments':[{'id':base['deployment_id'],'strategy':'percentage','versions':[{'version_id':V if self.drift and self.created else base['version_id'],'percentage':100}]}]},{}
        if kind=='history':
            ids=[base['version_id']]+([V] if self.created or self.unknown else [])
            return ([{'id':x} for x in ids] if kw['page']==1 else []),{'page':kw['page'],'per_page':100,'count':len(ids) if kw['page']==1 else 0,'total_count':len(ids),'total_pages':1}
        if kind=='detail':
            if kw['vid']==base['version_id']:return original_detail(self.role,self.forms),{}
            d=detail_from(self.plan,V);d['urls']=['https://12345678-musitu-revenue-v2-'+self.role+'-origin.musitu-revenue-intelligence.workers.dev']
            if self.route_urls is not None:d['urls']=self.route_urls
            if self.altered:d['modules'][0]['content_base64']='YQ=='
            return d,{}
        raise AssertionError('unexpected kind')
    def create(self,plan):
        self.created+=1;self.plan=copy.deepcopy(plan)
        if self.ambiguous:raise TimeoutError('uncertain result')
        return V
class Response(io.BytesIO):
    status=200
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Opener:
    def __init__(self):self.calls=[];self.fail=False
    def __call__(self,req,timeout):
        self.calls.append(req)
        if self.fail:raise TimeoutError()
        return Response(json.dumps({'success':True,'errors':[],'result':{'id':V}}).encode())
class Stage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read=reader();_,cls.forms=bundle(read('actions/artifacts/'+str(UPLOAD_ID)),read('actions/artifacts/'+str(UPLOAD_ID)+'/zip',True))
    def setUp(self):
        self.role='issuer';self.s=scope(self.role);self.now=self.s['not_before']+1;self.api=Fake(self.role,self.forms);self.records=[]
    def go(self,digest=None):
        plan=qualification_plan(self.role,self.forms,self.s,SOURCES)
        return stage_closed(self.api,self.role,self.forms,self.s,SOURCES,plan_digest(plan) if digest is None else digest,lambda:self.now,self.records.append)
    def test_issuer_only_has_non_authenticating_discovery_configuration(self):
        base=origin_plan('issuer',self.forms,self.s,SOURCES);p=qualification_plan('issuer',self.forms,self.s,SOURCES)
        by={x['name']:x for x in p['bindings']}
        self.assertEqual(p['bindings'][:len(base['bindings'])],base['bindings'])
        self.assertEqual(len(by),len(base['bindings'])+2)
        self.assertEqual(by['REVENUE_INTROSPECTION_CLIENT_ID'],{'name':'REVENUE_INTROSPECTION_CLIENT_ID','type':'plain_text','text':'synthetic_scoped_discovery_only'})
        digest=hashlib.sha256(b'\xffMUSITU-SCOPED-DISCOVERY-ONLY\0'+bytes.fromhex(self.s['challenge_sha256'])).hexdigest()
        self.assertEqual(by['REVENUE_INTROSPECTION_SECRET_SHA256'],{'name':'REVENUE_INTROSPECTION_SECRET_SHA256','type':'plain_text','text':digest})
        self.assertEqual(p['modules'],base['modules'])
        self.assertEqual(qualification_plan('resource',self.forms,scope('resource'),SOURCES),origin_plan('resource',self.forms,scope('resource'),SOURCES))
    def test_stage_exact_candidate_and_closed_baseline(self):
        result=self.go();self.assertEqual(self.api.created,1)
        self.assertEqual(result['classification'],'ORIGIN_CANDIDATE_STAGED_CLOSED')
        self.assertEqual(result['authority'],'NONE');self.assertIs(result['production_admission'],False);self.assertIs(result['ingress_closed'],True)
        self.assertEqual(result['candidate_version'],V);self.assertEqual(result['active_version'],POINTERS['issuer']['version_id'])
        self.assertEqual(result['preview_url'],'https://12345678-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev')
        self.assertEqual([r['stage'] for r in self.records],['create_attempt','candidate_observed','closed_verified'])
    def test_closed_staging_accepts_empty_routable_urls_without_opening(self):
        self.api.route_urls=[]
        try:result=self.go()
        except ValueError as e:self.fail('closed stage incorrectly demanded routable URL: '+str(e))
        self.assertEqual(result['preview_url'],'https://12345678-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev')
        self.assertIs(result['ingress_closed'],True)
        self.assertEqual(self.api.created,1)
        self.assertEqual(self.records[-1]['stage'],'closed_verified')
    def test_wrong_plan_digest_denied_before_write(self):
        with self.assertRaises(ValueError):self.go('f'*64)
        self.assertEqual(self.api.created,0)
    def test_unknown_history_and_open_ingress_denied_before_write(self):
        for flag in ('unknown','open'):
            setattr(self.api,flag,True)
            with self.assertRaises(ValueError):self.go()
            setattr(self.api,flag,False)
        self.assertEqual(self.api.created,0)
    def test_expired_scope_denied_before_write(self):
        self.now=self.s['expires']
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.api.created,0)
    def test_ambiguous_create_not_retried(self):
        self.api.ambiguous=True
        with self.assertRaises(TimeoutError):self.go()
        self.assertEqual(self.api.created,1);self.assertEqual([r['stage'] for r in self.records],['create_attempt'])
    def test_readback_drift_never_returns_success(self):
        for flag in ('drift','altered'):
            self.api=Fake(self.role,self.forms);self.records=[]
            setattr(self.api,flag,True)
            with self.assertRaises(ValueError):self.go()
            self.assertEqual(self.api.created,1)
            self.assertNotIn('closed_verified',[r['stage'] for r in self.records])
    def test_exact_post_only_and_single_attempt(self):
        p=qualification_plan(self.role,self.forms,self.s,SOURCES);op=Opener();api=StageProvider(ACCOUNT,TOKEN,self.role,plan_digest(p),op)
        self.assertEqual(api.create(p),V)
        req=op.calls[0]
        self.assertEqual(req.get_method(),'POST');self.assertEqual(req.full_url,'https://api.cloudflare.com/client/v4/accounts/'+ACCOUNT+'/workers/workers/musitu-revenue-v2-issuer-origin/versions?deploy=false')
        self.assertEqual(json.loads(req.data),p)
        with self.assertRaises(ValueError):api.create(p)
        self.assertEqual(len(op.calls),1)
    def test_private_transport_cannot_be_used_to_deploy_or_open_ingress(self):
        plan=qualification_plan(self.role,self.forms,self.s,SOURCES);op=Opener();api=StageProvider(ACCOUNT,TOKEN,self.role,plan_digest(plan),op)
        for path,method,body in (('/scripts/musitu-revenue-v2-issuer-origin/subdomain','POST',b'{}'),('/scripts/musitu-revenue-v2-issuer-origin/deployments','POST',b'{}'),('/workers/musitu-revenue-v2-issuer-origin/versions?deploy=true','POST',b'{}'),('/subdomain','DELETE',None),('/workers/musitu-revenue-v2-resource-origin/versions?deploy=false','POST',b'{}'),('/workers/musitu-revenue-v2-issuer-origin/versions?deploy=false','POST',b'{}')):
            with self.assertRaises(ValueError):api._request(path,method,body)
        self.assertEqual(op.calls,[])
    def test_transport_ambiguity_and_tamper_fail_closed(self):
        p=qualification_plan(self.role,self.forms,self.s,SOURCES);op=Opener();api=StageProvider(ACCOUNT,TOKEN,self.role,plan_digest(p),op)
        with self.assertRaises(ValueError):api.create({**p,'main_module':'other.mjs'})
        self.assertEqual(len(op.calls),0)
        op.fail=True
        with self.assertRaises(TimeoutError):api.create(p)
        with self.assertRaises(ValueError):api.create(p)
        self.assertEqual(len(op.calls),1)
if __name__=='__main__':unittest.main()
