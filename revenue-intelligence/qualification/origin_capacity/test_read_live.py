"""Synthetic provider boundary tests: require actionable diagnostics without leaking provider content."""
import contextlib,io,json,os,tempfile,unittest,urllib.error
from unittest.mock import patch
import read_live
class Response:
    def __init__(self,status,body):
        self.status=status;self.body=json.dumps(body).encode()
    def read(self,n):return self.body[:n]
    def __enter__(self):return self
    def __exit__(self,*args):pass
class Opener:
    def __init__(self,responses):self.responses=iter(responses);self.calls=[]
    def open(self,req,timeout):
        self.calls.append((req.full_url.split('/accounts/')[1].split('/',1)[1],req.get_method()))
        return next(self.responses)
def ok(value,info=None):
    return Response(200,{'success':True,'errors':[],'result':value,'result_info':info or {}})
class Diagnostics(unittest.TestCase):
    def invoke(self,responses):
        buf=io.StringIO();op=Opener(responses)
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'CF_TOKEN':'S'*48,'CF_ACCOUNT':'a'*32,'RUNNER_TEMP':temp,'WITNESS_ACCOUNT':'','WITNESS_TOKEN':''},clear=True),patch.object(read_live.urllib.request,'build_opener',return_value=op),contextlib.redirect_stdout(buf):
            try:read_live.main();err=None
            except Exception as e:err=e
        return buf.getvalue(),err,op.calls
    def test_provider_envelope_rejected_with_stage(self):
        log,err,calls=self.invoke([Response(200,{'success':False,'errors':[{'code':1234,'message':'DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL'}]})])
        self.assertIsNotNone(err)
        self.assertIn('ORIGIN_READ_STAGE=EXACT_D1',log)
        self.assertIn('ORIGIN_READ_HTTP=200 CODES=[1234]',log)
        self.assertNotIn('DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL',log)
        self.assertNotIn('S'*48,log)
        self.assertEqual(len(calls),1)
    def test_bad_identity_fails_closed_with_context(self):
        log,err,calls=self.invoke([ok({'uuid':'wrong','name':'DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL'})])
        self.assertIsNotNone(err)
        self.assertIn('ORIGIN_READ_STAGE=EXACT_D1',log)
        self.assertIn('ORIGIN_READ_HTTP=200 CODES=[]',log)
        self.assertNotIn('DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL',log)
        self.assertEqual(len(calls),1)
    def test_ambiguous_errors_rejected_without_body_log(self):
        log,err,calls=self.invoke([Response(200,{'success':True,'errors':{'message':'DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL'},'result':{'uuid':read_live.DB,'name':read_live.NAME}})])
        self.assertIsNotNone(err)
        self.assertIn('ORIGIN_READ_STAGE=EXACT_D1',log)
        self.assertIn('ORIGIN_READ_HTTP=200 CODES=INVALID',log)
        self.assertNotIn('DO_NOT_LOG_PRIVATE_PROVIDER_DETAIL',log)
        self.assertEqual(len(calls),1)
    def namespace_prefix(self):
        absent=Response(404,{'success':False,'errors':[{'code':10007}],'result':None})
        return [ok({'uuid':read_live.DB,'name':read_live.NAME}),ok({'subdomain':read_live.SUBDOMAIN}),ok([{'id':'existing-worker'}]),absent,absent,absent]
    def test_null_namespace_errors_only_with_complete_success_envelope(self):
        # The actual live endpoint returned 200 with a non-list errors field.
        # Null is a narrowly supported compatibility candidate, not a proven live field value.
        response=Response(200,{'success':True,'errors':None,'result':[], 'result_info':{'page':1,'per_page':100,'count':0,'total_pages':0,'total_count':0}})
        tail=[ok([{'success':True,'results':[{'n':0}]}]) for _ in range(4)]
        schema=[{'name':'revenue_bridge_nonces','sql':'CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL)'},{'name':'revenue_bridge_nonce_expiry','sql':'CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires)'}]
        tail += [ok([{'success':True,'results':schema}]),ok([{'rate_plan':{'scope':'account','public_name':'Workers Free'},'state':'Provisioned','price':0}])]
        log,err,calls=self.invoke(self.namespace_prefix()+[response]+tail)
        self.assertIsNone(err)
        self.assertIn('READ_ONLY_INTENDED_ACCOUNT_CAPACITY=',log)
        self.assertIn('"plan": "FREE"',log)
        self.assertIn('"deployable": false',log)
    def test_namespace_malformed_or_failed_response_still_stops(self):
        for status,success,errors,result,info in [(200,False,None,[],{}),(200,True,{},[],{}),(200,True,'',[],{}),(200,True,None,None,{}),(200,True,None,[],None),(200,True,None,[],{'page':2,'total_count':0,'total_pages':0}),(200,True,None,[],{'page':1,'total_count':3,'total_pages':0}),(403,True,None,[],{})]:
            with self.subTest(status=status,success=success,errors=errors,result=result,info=info):
                log,err,calls=self.invoke(self.namespace_prefix()+[Response(status,{'success':success,'errors':errors,'result':result,'result_info':info})])
                self.assertIsNotNone(err)
                self.assertEqual(len(calls),7)
                self.assertNotIn('READ_ONLY_INTENDED_ACCOUNT_CAPACITY=',log)
    def successful_tail(self):
        tail=[ok([{'success':True,'results':[{'n':0}]}]) for _ in range(4)]
        schema=[{'name':'revenue_bridge_nonces','sql':'CREATE TABLE revenue_bridge_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL)'},{'name':'revenue_bridge_nonce_expiry','sql':'CREATE INDEX revenue_bridge_nonce_expiry ON revenue_bridge_nonces(expires)'}]
        return tail+[ok([{'success':True,'results':schema}]),ok([{'rate_plan':{'scope':'account','public_name':'Workers Free'},'state':'Provisioned','price':0}])]
    def namespace_page(self,rows,info):
        return Response(200,{'success':True,'errors':None,'result':rows,'result_info':info})
    def test_optional_namespace_metadata_with_authoritative_total(self):
        for info in ({'total_count':1},{'total_pages':1,'count':1},{'page':1,'per_page':100,'count':1,'total_count':1}):
            with self.subTest(info=info):
                log,err,calls=self.invoke(self.namespace_prefix()+[self.namespace_page([{'id':'existing-do'}],info)]+self.successful_tail())
                self.assertIsNone(err)
                self.assertIn('"durable_namespace_count": 1',log)
                self.assertIn('"deployable": false',log)
    def test_namespace_count_only_requires_explicit_terminal_page(self):
        one=self.namespace_page([{'id':'existing-do'}],{'page':1,'per_page':100,'count':1})
        two=self.namespace_page([],{'page':2,'per_page':100,'count':0})
        log,err,calls=self.invoke(self.namespace_prefix()+[one,two]+self.successful_tail())
        self.assertIsNone(err)
        self.assertIn('"durable_namespace_count": 1',log)
        self.assertEqual(calls[7][0], 'workers/durable_objects/namespaces?page=2&per_page=100')
    def test_inconsistent_namespace_pagination_rejected(self):
        for info in ({'total_count':2,'count':1},{'total_count':1,'total_pages':2},{'page':1,'per_page':100,'count':2},{'total_count':True},{'total_pages':-1},{'per_page':20,'total_count':1}):
            with self.subTest(info=info):
                log,err,calls=self.invoke(self.namespace_prefix()+[self.namespace_page([{'id':'existing-do'}],info)])
                self.assertIsNotNone(err)
                self.assertEqual(len(calls),7)
                self.assertNotIn('READ_ONLY_INTENDED_ACCOUNT_CAPACITY=',log)
                self.assertIn('NAMESPACE_PAGINATION_SHAPE=',log)
    def test_billing_shape_diagnostic_does_not_expose_values_or_infer_free(self):
        import re
        rows=[{'id':'SECRET_SUBSCRIPTION_ID','rate_plan':{'id':'SECRET_RATE_PLAN_ID','public_name':'PRIVATE_UNRECOGNIZED_PLAN','scope':'PRIVATE_SCOPE'},'state':'PRIVATE_STATE','price':123.45}]
        tail=self.successful_tail()[:-1]+[ok(rows)]
        log,err,calls=self.invoke(self.namespace_prefix()+[self.namespace_page([],{'total_count':0})]+tail)
        self.assertIsNone(err)
        self.assertIn('BILLING_SUBSCRIPTION_SHAPE=',log)
        self.assertIn('"plan": "UNKNOWN"',log)
        for secret in ('SECRET_SUBSCRIPTION_ID','SECRET_RATE_PLAN_ID','PRIVATE_UNRECOGNIZED_PLAN','PRIVATE_SCOPE','PRIVATE_STATE','123.45'):
            self.assertNotIn(secret,log)
        line=next(x for x in log.splitlines() if x.startswith('BILLING_SUBSCRIPTION_SHAPE='))
        shape=json.loads(line.split('=',1)[1])
        self.assertEqual(shape['row_count'],1)
        self.assertEqual(shape['rows'][0]['id_category'],'OTHER')
        self.assertEqual(shape['rows'][0]['price_category'],'POSITIVE')
    def test_empty_subscriptions_are_not_free_evidence(self):
        tail=self.successful_tail()[:-1]+[ok([])]
        log,err,calls=self.invoke(self.namespace_prefix()+[self.namespace_page([],{'total_count':0})]+tail)
        self.assertIsNone(err)
        self.assertIn('BILLING_SUBSCRIPTION_SHAPE=',log)
        self.assertIn('"row_count": 0',log)
        self.assertIn('"plan": "UNKNOWN"',log)
if __name__=='__main__':unittest.main(verbosity=2)
