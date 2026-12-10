import io,json,unittest
from bridge_post_expiry_readback import reconcile
from bridge_preview_watchdog import validate_lease
from test_bridge_preview_watchdog import A,C,D,ACCOUNT,TOKEN,Response
class Opener:
    def __init__(self):
        self.calls=[];self.samples=0;self.reopen=False;self.drift=False;self.extra=False;self.urls=None
    def __call__(self,req,timeout):
        self.calls.append((req.get_method(),req.full_url,req.data))
        url=req.full_url;info={}
        if url.endswith('/workers/subdomain'):
            self.samples+=1;result={'subdomain':'musitu-revenue-intelligence'}
        elif url.endswith('/scripts/musitu-revenue-v2-issuer-origin/subdomain'):
            result={'enabled':False,'previews_enabled':self.reopen and self.samples>=2}
        elif url.endswith('/deployments'):
            result={'deployments':[{'id':D,'strategy':'percentage','versions':[{'version_id':C if self.drift else A,'percentage':100}]}]}
        elif '/versions?page=1' in url:
            result=[{'id':A},{'id':C}]+([{'id':'abcdef03-1234-4123-8123-123456789abc'}] if self.extra else [])
            info={'page':1,'count':len(result),'per_page':100,'total_count':len(result),'total_pages':1}
        elif '/versions/'+C+'?include=modules' in url:
            result={'id':C,'urls':['https://abcdef01-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev']}
        else:raise AssertionError('unexpected URL '+url)
        if '/versions/'+C+'?include=modules' in url and self.urls is not None:result['urls']=self.urls
        return Response(json.dumps({'success':True,'errors':[],'result':result,'result_info':info}).encode())
class Tests(unittest.TestCase):
    def setUp(self):
        self.start=1800000120;self.end=self.start+240;self.now=self.end+60
        self.lease={'action':'WATCH_CLOSURE_ONLY','side':'origin','role':'issuer','active_version':A,'candidate_version':C,'deployment_id':D,'history':[A,C],'primary_run_id':201,'watchdog_run_id':202,'scope_sha256':'c'*64,'not_before':self.start,'expires':self.end}
        self.op=Opener()
    def sleep(self,n):self.now+=n
    def go(self):return reconcile(ACCOUNT,TOKEN,self.lease,lambda:self.now,self.sleep,self.op)
    def test_fresh_two_samples_get_only(self):
        d=self.go()
        self.assertEqual(d['classification'],'POST_EXPIRY_TARGET_READBACK_VERIFIED')
        self.assertEqual(d['observed_at'],[self.end+60,self.end+90])
        self.assertIs(d['provider_mutations'],False);self.assertEqual(d['authority'],'NONE')
        self.assertEqual(d['gate2'],'HOLD')
        self.assertEqual(self.op.samples,2)
        self.assertTrue(self.op.calls and all(m=='GET' and body is None for m,_,body in self.op.calls))
    def test_closed_readback_and_watchdog_accept_empty_routable_urls(self):
        from bridge_preview_watchdog import CloseOnly
        self.op.urls=[]
        try:
            CloseOnly(ACCOUNT,TOKEN,'origin','issuer',self.op).verify_staged(self.lease)
            d=self.go()
        except ValueError as e:self.fail('closed readback incorrectly demanded routable URL: '+str(e))
        self.assertIs(d['ingress_closed'],True)
        self.assertTrue(all(m=='GET' and body is None for m,_,body in self.op.calls))
    def test_late_open_detected_in_second_readback(self):
        self.op.reopen=True
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.op.samples,2)
        self.assertTrue(all(m=='GET' for m,_,_ in self.op.calls))
    def test_drift_extra_history_and_early_readback_rejected(self):
        for key in ('drift','extra'):
            self.op=Opener();setattr(self.op,key,True)
            with self.assertRaises(ValueError):self.go()
        self.op=Opener();self.now=self.end+59
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.op.calls,[])
if __name__=='__main__':unittest.main()
