import json,io,unittest,copy,multiprocessing as mp,os,signal,time
from bridge_preview_watchdog import validate_lease,watch,CloseOnly
A='12345678-1234-4123-8123-123456789abc'
C='abcdef01-1234-4123-8123-123456789abc'
D='87654321-1234-4123-8123-123456789abc'
ACCOUNT='a'*32;TOKEN='b'*32
class Fake:
    def __init__(self):
        self.side='origin';self.role='issuer';self.open=False;self.enabled=False;self.close_count=0;self.ambiguous=False;self.fail=False;self.drift=False;self.unknown=False
    def verify_staged(self,lease):
        if self.open or self.enabled or self.drift or self.unknown:raise ValueError('baseline')
    def verify_closed(self):
        if self.open or self.enabled:raise ValueError('not closed')
    def close(self):
        self.close_count+=1
        if self.fail:raise TimeoutError()
        self.open=False;self.enabled=False
        if self.ambiguous:raise TimeoutError()
    def verify_final(self,lease):
        self.verify_closed()
        if self.drift or self.unknown:raise ValueError('drift')
class Response(io.BytesIO):
    status=200
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
class Opener:
    def __init__(self):self.calls=[];self.fail=False
    def __call__(self,req,timeout):
        self.calls.append(req)
        if self.fail:raise TimeoutError()
        return Response(json.dumps({'success':True,'errors':[],'result':{'enabled':False,'previews_enabled':False}}).encode())
class SharedProvider:
    side='origin';role='issuer'
    def __init__(self,opened,closed_count):self.opened=opened;self.closed_count=closed_count
    def verify_staged(self,l):
        if self.opened.value:raise ValueError('already open')
    def close(self):
        with self.closed_count.get_lock():self.closed_count.value+=1
        self.opened.value=0
    def verify_final(self,l):
        if self.opened.value:raise ValueError('not closed')
def watchdog_process(lease,opened,closed_count,armed,done):
    api=SharedProvider(opened,closed_count)
    def record(row):
        if row['stage']=='armed':armed.set()
    try:done.put(watch(api,lease,lease['watchdog_run_id'],lambda:int(time.time()),time.sleep,record))
    except BaseException as e:done.put({'error':type(e).__name__})
def primary_process(opened,started):
    opened.value=1;started.set()
    time.sleep(60)
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=1800000000;self.rows=[];self.api=Fake();self.run=202
        self.lease={'action':'WATCH_CLOSURE_ONLY','side':'origin','role':'issuer','active_version':A,'candidate_version':C,'deployment_id':D,'history':[A,C],'primary_run_id':201,'watchdog_run_id':202,'scope_sha256':'c'*64,'not_before':self.now+120,'expires':self.now+240}
    def sleep(self,n):self.now+=n;self.api.open=True
    def go(self,sleep=None):
        return watch(self.api,self.lease,self.run,lambda:self.now,sleep or self.sleep,self.rows.append)
    def test_exact_lease_separate_run_only(self):
        self.assertEqual(validate_lease(self.lease,self.now,self.run),self.lease)
        for key,value in [('action','OPEN'),('watchdog_run_id',201),('primary_run_id',202),('candidate_version',A),('history',[A]),('expires',self.now+421),('scope_sha256','bad')]:
            with self.assertRaises(ValueError):validate_lease({**self.lease,key:value},self.now,self.run)
    def test_arms_before_window_then_closes_and_readbacks(self):
        d=self.go()
        self.assertEqual([r['stage'] for r in self.rows],['armed','closure_attempt','closed_verified'])
        self.assertEqual(self.api.close_count,1);self.assertFalse(self.api.open);self.assertEqual(d['classification'],'WATCHDOG_CLOSURE_VERIFIED')
        self.assertEqual(d['authority'],'NONE');self.assertIs(d['production_admission'],False)
    def test_refuse_unknown_history_and_preexisting_open(self):
        for key in ('unknown','open'):
            setattr(self.api,key,True)
            with self.assertRaises(ValueError):self.go()
            setattr(self.api,key,False)
        self.assertEqual(self.api.close_count,0);self.assertEqual(self.rows,[])
    def test_ambiguous_close_reconciles_without_retry(self):
        self.api.ambiguous=True
        d=self.go();self.assertEqual(self.api.close_count,1);self.assertFalse(self.api.open)
        self.assertEqual(d['classification'],'WATCHDOG_CLOSURE_VERIFIED')
    def test_failed_close_and_drift_never_reports_pass(self):
        self.api.fail=True
        with self.assertRaises(Exception):self.go()
        self.assertEqual(self.api.close_count,1);self.assertNotIn('closed_verified',[r['stage'] for r in self.rows])
    def test_sleep_failure_still_closes(self):
        def failed(n):self.api.open=True;raise RuntimeError('interruption')
        with self.assertRaises(RuntimeError):self.go(failed)
        self.assertFalse(self.api.open);self.assertEqual(self.api.close_count,1)
    def test_deadline_already_started_or_wrong_side_denied(self):
        self.now=self.lease['not_before']
        with self.assertRaises(ValueError):self.go()
        self.now-=120;self.api.side='edge'
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.api.close_count,0)
    def test_primary_process_sigkill_cannot_cancel_separate_watchdog(self):
        ctx=mp.get_context('fork')
        opened=ctx.Value('i',0);count=ctx.Value('i',0)
        armed=ctx.Event();started=ctx.Event();done=ctx.Queue()
        now=int(time.time());lease={**self.lease,'not_before':now+3,'expires':now+5}
        watchdog=ctx.Process(target=watchdog_process,args=(lease,opened,count,armed,done))
        primary=ctx.Process(target=primary_process,args=(opened,started))
        watchdog.start()
        try:
            self.assertTrue(armed.wait(2))
            primary.start();self.assertTrue(started.wait(2));self.assertEqual(opened.value,1)
            os.kill(primary.pid,signal.SIGKILL);primary.join(2)
            self.assertEqual(primary.exitcode,-signal.SIGKILL)
            self.assertTrue(watchdog.is_alive());self.assertEqual(opened.value,1)
            receipt=done.get(timeout=10)
            watchdog.join(2)
            self.assertEqual(watchdog.exitcode,0)
            self.assertEqual(receipt['classification'],'WATCHDOG_CLOSURE_VERIFIED')
            self.assertEqual(opened.value,0);self.assertEqual(count.value,1)
            print('LOCAL_SEPARATE_WATCHDOG_SURVIVED_PRIMARY_SIGKILL',flush=True)
        finally:
            for p in (primary,watchdog):
                if p.pid is not None and p.is_alive():p.kill();p.join(2)
    def test_record_failure_does_not_prevent_closure(self):
        def record(row):
            if row['stage']=='closure_attempt':raise OSError('receipt store unavailable')
            self.rows.append(row)
        with self.assertRaises(RuntimeError):
            watch(self.api,self.lease,self.run,lambda:self.now,self.sleep,record)
        self.assertFalse(self.api.open);self.assertEqual(self.api.close_count,1)
    def test_fixed_close_transport_only_once(self):
        op=Opener();api=CloseOnly(ACCOUNT,TOKEN,'origin','issuer',op)
        api.close();req=op.calls[0]
        self.assertEqual(req.full_url,'https://api.cloudflare.com/client/v4/accounts/'+ACCOUNT+'/workers/scripts/musitu-revenue-v2-issuer-origin/subdomain')
        self.assertEqual(req.get_method(),'POST');self.assertEqual(json.loads(req.data),{'enabled':False,'previews_enabled':False})
        with self.assertRaises(ValueError):api.close()
        self.assertEqual(len(op.calls),1)
    def test_fixed_close_transport_no_retry_on_ambiguity(self):
        op=Opener();api=CloseOnly(ACCOUNT,TOKEN,'edge','resource',op);op.fail=True
        with self.assertRaises(TimeoutError):api.close()
        with self.assertRaises(ValueError):api.close()
        self.assertEqual(len(op.calls),1)
if __name__=='__main__':unittest.main()
