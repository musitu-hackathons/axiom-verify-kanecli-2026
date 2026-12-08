import unittest
from remaining_two import complete
from test_disabled_deploy import Boundary,fixture
from prepare import NAMES,sha
class Existing(Boundary):
    def __init__(self,mode='safe'):super().__init__(mode);self.created['backend']='existing';self.closed.add('backend')
    def verify_backend(self,expected,body,ct):
        self.calls.append('verify_backend')
        if self.mode=='bad_backend':raise RuntimeError('BACKEND_CHANGED')
        return {'verified':True,'ingress_closed':True,'sqlite_verified':True,'worker':NAMES['backend'],'payload_sha256':sha(body)}
class Continuation(unittest.TestCase):
    def test_never_recreate_backend(self):
        api=Existing();seen=[]
        result=complete(api,*fixture(),'a'*64,lambda r,d:seen.append(r))
        self.assertEqual(result['classification'],'PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED')
        self.assertEqual(seen,['backend','issuer','resource'])
        self.assertNotIn(('create','backend'),api.calls);self.assertNotIn(('close','backend'),api.calls)
        self.assertEqual([x for x in api.calls if isinstance(x,tuple) and x[0]=='create'],[('create','issuer'),('create','resource')])
    def test_bad_backend_or_preflight_no_write(self):
        for mode in ('bad_backend','bad_preflight','occupied'):
            api=Existing(mode)
            with self.assertRaises(RuntimeError):complete(api,*fixture(),'a'*64,lambda r,d:None)
            self.assertEqual(api.created,{'backend':'existing'})
    def test_ambiguous_issuer_never_continue(self):
        api=Existing('ambiguous');seen=[]
        with self.assertRaises(RuntimeError):complete(api,*fixture(),'a'*64,lambda r,d:seen.append(r))
        self.assertEqual(seen,['backend']);self.assertNotIn(('create','resource'),api.calls)
if __name__=='__main__':unittest.main(verbosity=2)
