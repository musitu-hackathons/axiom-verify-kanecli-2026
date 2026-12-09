import unittest
from bridge_origin_preflight import inspect
from prepare import NAMES,sha
from rollback_baseline import need
class Provider:
    def __init__(self,changed=False,extra=True):
        self.extra=extra;self.changed=changed;self.verified=[]
        self.expected={r:{'deployment_id':f'00000000-0000-4000-8000-{i:012d}','version_id':f'00000001-0000-4000-8000-{i:012d}','etag_sha256':sha(('a'*20+str(i)).encode()),'payload_sha256':sha(r.encode()),'module_count':i+1,'ingress_closed':True} for i,r in enumerate(NAMES)}
        self.forms={r:(r.encode(),'synthetic') for r in NAMES}
    def _request(self,role,kind):
        need(role is None and kind=='inventory')
        rows=[{'id':NAMES[r],'etag':'a'*20+str(i)} for i,r in enumerate(NAMES)]
        return rows+[{'id':'unrelated-'+str(i),'etag':'b'*20} for i in range(5 if self.extra else 4)]
    def pointer(self,r):
        ptr={k:self.expected[r][k] for k in ('deployment_id','version_id')}
        if self.changed and r=='issuer':ptr['version_id']='00000009-0000-4000-8000-000000000001'
        return ptr
    def verify(self,r,created,body,ct):
        self.verified.append(r)
        return {'verified':True,'ingress_closed':True,'payload_sha256':sha(body),'module_count':self.expected[r]['module_count'],'sqlite_verified':r=='backend'}
class Tests(unittest.TestCase):
    def test_retained_workers_with_unrelated_rollback_canary(self):
        a=Provider();self.assertEqual(inspect(a,a.forms,a.expected),a.expected);self.assertEqual(set(a.verified),set(NAMES))
    def test_changed_pointer_is_not_rebaselined(self):
        a=Provider(changed=True,extra=False)
        with self.assertRaises(ValueError):inspect(a,a.forms,a.expected)
    def test_original_exact(self):
        a=Provider(extra=False);self.assertEqual(inspect(a,a.forms,a.expected),a.expected)
if __name__=='__main__':unittest.main()
