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
if __name__=='__main__':unittest.main(verbosity=2)
