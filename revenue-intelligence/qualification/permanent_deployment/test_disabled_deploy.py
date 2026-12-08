"""Deployment sequencing tested at the external provider boundary."""
import unittest
from disabled_deploy import deploy,ORDER,NAMES
from prepare import sha,multipart
class Boundary:
    def __init__(self,mode='safe'):
        self.mode=mode;self.calls=[];self.created={};self.closed=set()
    def preflight(self):
        self.calls.append('preflight')
        if self.mode=='bad_preflight':raise RuntimeError('HOLD')
    def absent(self,role):
        self.calls.append(('absent',role))
        if self.mode=='occupied' and role=='resource':raise RuntimeError('OCCUPIED')
    def create(self,role,body,ctype):
        self.calls.append(('create',role))
        if self.mode=='ambiguous' and role=='issuer':raise RuntimeError('AMBIGUOUS')
        self.created[role]=sha(body)
        return {'etag':'e-'+role,'name':NAMES[role]}
    def close(self,role,created):
        self.calls.append(('close',role))
        if self.mode=='close_failed' and role=='backend':raise RuntimeError('CLOSE_FAILED')
        self.closed.add(role)
    def verify(self,role,created,body,ctype):
        self.calls.append(('verify',role))
        if self.mode=='mismatch' and role=='issuer':raise RuntimeError('READBACK_MISMATCH')
        return {'verified':True,'ingress_closed':True}
def fixture():
    forms={r:multipart({'main_module':r+'.mjs'}, {r+'.mjs':b'export default {fetch(){return new Response(null,{status:503})}};'}) for r in ORDER}
    manifest={'order':list(ORDER),'classification':'EXACT_THREE_PERMANENT_FIRST_CREATE_FORMS_NONDEPLOYABLE','authority':'NONE','production_admission':False,'deployable':False,'provider_mutations':False,'workers':{r:{'worker':NAMES[r],'bytes':len(v[0]),'sha256':sha(v[0]),'content_type':v[1],'required_ingress':{'enabled':False,'previews_enabled':False}} for r,v in forms.items()}}
    return manifest,forms
class Sequence(unittest.TestCase):
    def test_three_sequential_creations_closed_before_next(self):
        api=Boundary();r=deploy(api,*fixture())
        self.assertEqual(r.get('classification'),'PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED')
        self.assertEqual(r['authority'],'NONE')
        self.assertFalse(r['production_admission'])
        self.assertEqual(list(api.created),list(ORDER))
        self.assertEqual(api.closed,set(ORDER))
        self.assertEqual(api.calls,['preflight']+[('absent',r) for r in ORDER]+[c for r in ORDER for c in [('absent',r),('create',r),('close',r),('verify',r)]])
    def test_occupied_or_incomplete_preflight_no_write(self):
        for mode in ('occupied','bad_preflight'):
            api=Boundary(mode)
            with self.subTest(mode=mode),self.assertRaises(RuntimeError):deploy(api,*fixture())
            self.assertEqual(api.created,{})
    def test_tampered_or_missing_form_no_provider_call(self):
        for mode in ('tamper','missing','authority'):
            m,f=fixture();api=Boundary()
            if mode=='tamper':f['issuer']=(f['issuer'][0]+b'x',f['issuer'][1])
            elif mode=='missing':del f['resource']
            else:m['production_admission']=True
            with self.subTest(mode=mode),self.assertRaises(ValueError):deploy(api,m,f)
            self.assertEqual(api.calls,[])
    def test_failure_never_creates_subsequent_worker_or_retries(self):
        for mode,created,closed in [('ambiguous',['backend'],{'backend'}),('close_failed',['backend'],set()),('mismatch',['backend','issuer'],{'backend','issuer'})]:
            api=Boundary(mode)
            with self.subTest(mode=mode),self.assertRaises(RuntimeError):deploy(api,*fixture())
            self.assertEqual(list(api.created),created)
            self.assertEqual(api.closed,closed)
            self.assertEqual(api.calls.count(('create','backend')),1)
            self.assertNotIn(('create','resource'),api.calls)
class ProviderTransport(unittest.TestCase):
    def fixture(self):
        m,forms=fixture();return m,forms
    def test_exact_create_only_and_readback(self):
        import io,json,urllib.error
        from disabled_deploy import Provider
        m,forms=self.fixture();raw,ct=forms['issuer']
        class Response:
            def __init__(self,result,status=200,ctype='application/json'):
                self.status=status;self.headers={'Content-Type':ctype};self.data=result if isinstance(result,bytes) else json.dumps({'success':True,'errors':[],'result':result}).encode()
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return self.data[:n]
        class Op:
            def __init__(self):self.requests=[]
            def open(self,req,timeout):
                self.requests.append(req)
                suffix=req.full_url.split('/workers/scripts',1)[1]
                if req.get_method()=='PUT':return Response({'id':NAMES['issuer'],'etag':'a'*64})
                if suffix=='':return Response([{'id':NAMES['issuer'],'etag':'a'*64}])
                if suffix.endswith('/subdomain'):return Response({'enabled':False,'previews_enabled':False})
                if suffix.endswith('/settings'):return Response({'bindings':[],'compatibility_date':'2026-09-04','compatibility_flags':[]})
                return Response(raw,ctype=ct)
        op=Op();p=Provider('a'*32,'T'*48,forms,lambda:None,opener=op)
        r=p.create('issuer',raw,ct)
        self.assertEqual(r,{'name':NAMES['issuer'],'etag':'a'*64})
        self.assertEqual(op.requests[0].get_header('If-none-match'),'*')
        self.assertEqual(op.requests[0].data,raw)
        p.close('issuer',r)
        self.assertEqual([x.get_method() for x in op.requests],['PUT','GET','POST','GET'])
        self.assertEqual(json.loads(op.requests[2].data),{'enabled':False,'previews_enabled':False})
        with self.assertRaises(ValueError):p.create('issuer',raw+b'x',ct)
        self.assertEqual(len(op.requests),4)
    def test_identity_mismatch_never_closes(self):
        import json
        from disabled_deploy import Provider
        _,forms=self.fixture()
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return json.dumps({'success':True,'errors':[],'result':[{'id':NAMES['backend'],'etag':'b'*64}]}).encode()
        class Op:
            def __init__(self):self.requests=[]
            def open(self,req,timeout):self.requests.append(req);return Response()
        op=Op();p=Provider('a'*32,'T'*48,forms,lambda:None,opener=op)
        with self.assertRaises(RuntimeError):p.close('backend',{'name':NAMES['backend'],'etag':'a'*64})
        self.assertEqual([x.get_method() for x in op.requests],['GET'])
    def test_exact_binding_projection_rejects_wrong_targets(self):
        from disabled_deploy import binding_match
        want=[{'name':'REVENUE_BRIDGE_DB','type':'d1','id':'db'},{'name':'BRIDGE_ENABLED','type':'plain_text','text':'false'},{'name':'MCP_BACKEND','type':'service','service':NAMES['backend']}]
        rows=[{'name':'REVENUE_BRIDGE_DB','type':'d1','database_id':'db'},{'name':'BRIDGE_ENABLED','type':'plain_text','text':'false'},{'name':'MCP_BACKEND','type':'service','service':NAMES['backend'],'environment':'production'}]
        self.assertTrue(binding_match(want,rows,NAMES['resource']))
        for key,value in [('database_id','wrong'),('id','wrong')]:
            bad=[dict(x) for x in rows];bad[0][key]=value
            self.assertFalse(binding_match(want,bad,NAMES['resource']))
        bad=[dict(x) for x in rows];bad[2]['environment']='staging'
        self.assertFalse(binding_match(want,bad,NAMES['resource']))
        self.assertFalse(binding_match(want,rows+[{'name':'SECRET','type':'secret_text'}],NAMES['resource']))
    def test_sqlite_migration_and_namespace_readback(self):
        from disabled_deploy import sqlite_match
        entry={'id':NAMES['backend'],'migration_tag':'v1','exports':{'TenantReviewState':{'type':'durable-object','storage':'sqlite','state':'created'}}}
        binding={'name':'REVIEW_STATE','type':'durable_object_namespace','class_name':'TenantReviewState','namespace_id':'n'}
        self.assertTrue(sqlite_match(entry,[binding],[{'id':'n','class':'TenantReviewState','script':NAMES['backend']}]))
        self.assertFalse(sqlite_match(dict(entry,migration_tag='v0'),[binding],[{'id':'n','class':'TenantReviewState','script':NAMES['backend']}]))
        self.assertFalse(sqlite_match(entry,[binding],[{'id':'n','class':'TenantReviewState','script':'foreign'}]))
class CompleteReadback(unittest.TestCase):
    def test_documented_optional_export_state_and_sqlite_namespace(self):
        from disabled_deploy import sqlite_match
        entry={'id':NAMES['backend'],'migration_tag':'v1','exports':{'TenantReviewState':{'type':'durable-object','storage':'sqlite'}}}
        bindings=[{'name':'REVIEW_STATE','type':'durable_object_namespace','class_name':'TenantReviewState','namespace_id':'n'}]
        row={'id':'n','class':'TenantReviewState','script':NAMES['backend'],'use_sqlite':True}
        self.assertTrue(sqlite_match(entry,bindings,[row]))
        self.assertFalse(sqlite_match(entry,bindings,[dict(row,use_sqlite=False)]))
    def test_full_module_readback_and_changed_content_denial(self):
        import json
        from disabled_deploy import Provider
        _,forms=fixture()
        meta={'main_module':'issuer.mjs','compatibility_date':'2026-09-04','bindings':[{'name':'BRIDGE_ENABLED','type':'plain_text','text':'false'}]}
        forms['issuer']=multipart(meta,{'issuer.mjs':b'export default {fetch(){return new Response(null,{status:503})}};'})
        raw,ct=forms['issuer'];created={'name':NAMES['issuer'],'etag':'a'*64}
        class Response:
            status=200
            def __init__(self,result,ctype='application/json'):
                self.headers={'Content-Type':ctype};self.data=result if isinstance(result,bytes) else json.dumps({'success':True,'errors':[],'result':result}).encode()
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return self.data[:n]
        class Op:
            def __init__(self,alter=False):self.requests=[];self.alter=alter
            def open(self,req,timeout):
                self.requests.append(req)
                suffix=req.full_url.split('/workers/scripts',1)[1]
                if not suffix:return Response([{'id':NAMES['issuer'],'etag':'a'*64}])
                if suffix.endswith('/settings'):return Response({'bindings':meta['bindings'],'compatibility_date':meta['compatibility_date']})
                if suffix.endswith('/subdomain'):return Response({'enabled':False,'previews_enabled':False})
                if suffix.endswith('/content/v2'):
                    return Response(raw.replace(b'status:503',b'status:200') if self.alter else raw,ct)
                raise AssertionError('WRONG_CONTENT_ENDPOINT')
        for altered in (False,True):
            op=Op(altered);p=Provider('a'*32,'T'*48,forms,lambda:None,opener=op)
            if altered:
                with self.assertRaisesRegex(RuntimeError,'PERMANENT_MODULE_BYTES_UNVERIFIED'):p.verify('issuer',created,raw,ct)
            else:
                result=p.verify('issuer',created,raw,ct)
                self.assertTrue(result['verified'] and result['ingress_closed'])
                self.assertEqual(result['payload_sha256'],sha(raw))
            self.assertTrue(all(r.get_method()=='GET' for r in op.requests))
if __name__=='__main__':unittest.main(verbosity=2)
