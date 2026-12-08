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
if __name__=='__main__':unittest.main(verbosity=2)
