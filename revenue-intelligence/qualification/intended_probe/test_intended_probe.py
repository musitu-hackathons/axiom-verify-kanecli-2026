"""Contract against synthetic external provider boundary, no live credentials."""
import io,json,urllib.error,unittest
from intended_probe import qualify,ConditionalConflict,Provider
NAME='musitu-revenue-v2-create-probe-'+'a'*24
MARKER='b'*48
class Boundary:
    def __init__(self,mode='safe'):
        self.mode=mode;self.calls=[];self.marker=None;self.closed=False
    def absent(self,name):
        self.calls.append('absent')
        if self.mode=='occupied':raise RuntimeError('OCCUPIED')
    def upload(self,name,marker):
        self.calls.append('upload')
        if self.marker is not None and self.mode=='safe':raise ConditionalConflict()
        if self.marker is not None and self.mode=='unexpected':raise RuntimeError('TRANSPORT')
        if self.mode=='ambiguous' and self.marker is None:raise RuntimeError('TRANSPORT')
        self.marker=marker
    def verify(self,name,marker):
        self.calls.append('verify')
        if self.marker!=marker:raise RuntimeError('UNVERIFIED')
    def close(self,name):
        self.calls.append('close');self.closed=True
class Probe(unittest.TestCase):
    def test_conflict_and_original_closed(self):
        b=Boundary();r=qualify(b,NAME,MARKER)
        self.assertEqual(r['classification'],'CREATE_ONLY_PRECONDITION_VERIFIED')
        self.assertEqual(r['authority'],'NONE')
        self.assertFalse(r['deployable'])
        self.assertEqual(b.marker,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls,['absent','upload','verify','close','upload','verify','close'])
    def test_occupied_name_never_written(self):
        b=Boundary('occupied')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertEqual(b.calls,['absent'])
    def test_ambiguous_creation_never_closes_foreign_resource(self):
        b=Boundary('ambiguous')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertNotIn('close',b.calls)
        self.assertEqual(b.calls.count('upload'),1)
    def test_collision_overwrite_is_failure_with_ingress_closed(self):
        b=Boundary('overwrite')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls.count('upload'),2)
    def test_transport_failure_preserves_closed_original_without_retry(self):
        b=Boundary('unexpected')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls.count('upload'),2)
    def test_invalid_probe_identity_no_calls(self):
        for name,marker in [('other',MARKER),(NAME,'invalid')]:
            b=Boundary()
            with self.assertRaises(ValueError):qualify(b,name,marker)
            self.assertEqual(b.calls,[])
class HttpResponse:
    def __init__(self,status,body):self.status=status;self.raw=json.dumps(body).encode()
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return self.raw[:n]
class HttpBoundary:
    def __init__(self,responses):self.responses=iter(responses);self.requests=[]
    def open(self,req,timeout):
        self.requests.append(req)
        status,body=next(self.responses)
        if status>=400:raise urllib.error.HTTPError(req.full_url,status,'synthetic',{},io.BytesIO(json.dumps(body).encode()))
        return HttpResponse(status,body)
def response(status=200,result=None,codes=None):
    return status,{'success':status==200,'errors':[{'code':c} for c in (codes or [])],'result':result}
class ProviderTransport(unittest.TestCase):
    def provider(self,responses):
        op=HttpBoundary(responses)
        return Provider('a'*32,'T'*48,NAME,opener=op),op
    def test_only_exact_name_and_create_only_upload(self):
        p,op=self.provider([response(result={})])
        p.upload(NAME,MARKER)
        self.assertEqual(len(op.requests),1)
        req=op.requests[0]
        self.assertEqual(req.get_method(),'PUT')
        self.assertEqual(req.get_header('If-none-match'),'*')
        self.assertEqual(req.full_url,'https://api.cloudflare.com/client/v4/accounts/'+'a'*32+'/workers/scripts/'+NAME)
        from email import policy
        from email.parser import BytesParser
        message=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+req.get_header('Content-type')+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+req.data)
        parts={x.get_param('name',header='content-disposition'):x.get_payload(decode=True) for x in message.iter_parts()}
        self.assertEqual(set(parts),{'metadata','probe.mjs'})
        meta=json.loads(parts['metadata'])
        self.assertEqual(meta['bindings'],[{'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':MARKER}])
        self.assertEqual(parts['probe.mjs'],b'export default {fetch(){return new Response(null,{status:503})}};')
        self.assertNotIn(b'T'*48,req.data)
        with self.assertRaises(ValueError):p.upload('existing-service',MARKER)
        self.assertEqual(len(op.requests),1)
    def test_precise_conditional_conflict_and_absence(self):
        p,op=self.provider([response(404,codes=[10007]),response(412,codes=[10018])])
        self.assertIsNone(p.absent(NAME))
        with self.assertRaises(ConditionalConflict):p.upload(NAME,MARKER)
        for status,codes in [(412,[123]),(403,[10018]),(200,[])]:
            p,op=self.provider([response(status,codes=codes)])
            with self.assertRaises(RuntimeError):p.absent(NAME)
    def test_exact_binding_and_closed_ingress_readback(self):
        p,op=self.provider([response(result={'bindings':[{'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':MARKER}]}),response(result={}),response(result={'enabled':False,'previews_enabled':False})])
        p.verify(NAME,MARKER);p.close(NAME)
        self.assertEqual([r.get_method() for r in op.requests],['GET','POST','GET'])
        self.assertEqual(json.loads(op.requests[1].data),{'enabled':False,'previews_enabled':False})
        p,op=self.provider([response(result={'bindings':[{'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':'foreign'}]})])
        with self.assertRaises(RuntimeError):p.verify(NAME,MARKER)
        p,op=self.provider([response(result={}),response(result={'enabled':False,'previews_enabled':True})])
        with self.assertRaises(RuntimeError):p.close(NAME)
if __name__=='__main__':unittest.main(verbosity=2)
