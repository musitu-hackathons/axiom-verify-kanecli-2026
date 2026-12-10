import datetime,hashlib,io,unittest,zipfile
from bridge_archival_stage_pair import reconstruct
from bridge_version_plan import canonical
from test_bridge_live_watchdog import Tests as Fixture

def iso(n):return datetime.datetime.fromtimestamp(n,datetime.timezone.utc).isoformat().replace('+00:00','Z')
class Tests(unittest.TestCase):
    def setUp(self):
        f=Fixture('test_pair_and_lease_bind_exact_candidates_and_history');f.setUp();self.f=f
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('edge-stage-result.json',canonical(f.edge))
        f.raw=out.getvalue();f.art.update(size_in_bytes=len(f.raw),digest='sha256:'+hashlib.sha256(f.raw).hexdigest())
        self.now=f.scope['expires']+90
        self.origin={'id':100,'head_sha':f.h,'status':'completed','conclusion':'success','run_attempt':1}
        self.oj={'total_count':2,'jobs':[{'name':'contract','run_id':100,'head_sha':f.h,'status':'completed','conclusion':'success'},{'name':'owner-stage','run_id':100,'head_sha':f.h,'status':'completed','conclusion':'success','started_at':iso(f.now-30),'completed_at':iso(f.now+10)}]}
        f.jobs['jobs'][0].update(started_at=iso(f.now+20),completed_at=iso(f.now+40))
        self.times=[]
    def read_origin(self,path,binary=False):
        if path=='actions/runs/100':return self.origin
        if path=='actions/runs/100/jobs?per_page=100':return self.oj
        raise AssertionError(path)
    def auth(self,read,head,rid,aid,at):
        self.times.append(at)
        return self.f.auth(read,head,rid,aid,at)
    def go(self):
        f=self.f
        return reconstruct(self.read_origin,f.read,f.refs,self.now,self.auth,lambda o:'e'*64,lambda n,h:f.review,lambda r:f.base)
    def test_archival_pair_uses_actual_edge_completion_and_preserves_hold(self):
        d=self.go()
        self.assertEqual(self.times,[self.f.now+40])
        self.assertEqual(d['classification'],'ARCHIVAL_STAGED_PAIR_AUTHENTICATED')
        self.assertEqual(d['pair']['edge']['candidate_version'],self.f.ev)
        self.assertEqual(d['observed_stage_completion'],{'origin':self.f.now+10,'edge':self.f.now+40})
        self.assertEqual(d['gate2'],'HOLD');self.assertIs(d['provider_mutations'],False)
    def test_edge_completion_after_window_or_origin_rejected(self):
        for n in (self.f.now+120,self.f.now+5):
            self.f.jobs['jobs'][0]['completed_at']=iso(n)
            with self.assertRaises(ValueError):self.go()
    def test_future_or_unfinished_origin_and_preexpiry_rejected(self):
        self.oj['jobs'][1]['completed_at']=iso(self.now+1)
        with self.assertRaises(ValueError):self.go()
        self.oj['jobs'][1]['completed_at']=iso(self.f.now+10)
        self.origin['conclusion']='failure'
        with self.assertRaises(ValueError):self.go()
        self.origin['conclusion']='success';self.now=self.f.scope['expires']-1
        with self.assertRaises(ValueError):self.go()
if __name__=='__main__':unittest.main()
