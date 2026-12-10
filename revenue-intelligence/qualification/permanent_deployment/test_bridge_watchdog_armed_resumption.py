import unittest
from bridge_preview_watchdog import watch_armed
from test_bridge_preview_watchdog import Fake,Tests as Fixtures
class Tests(unittest.TestCase):
    def setUp(self):
        self.f=Fixtures('test_exact_lease_separate_run_only');self.f.setUp()
        self.api=self.f.api;self.l=self.f.lease;self.rows=[]
        self.armed_at=self.f.now
        self.now=self.l['not_before']+1
        self.api.open=True
    def clock(self):return self.now
    def sleep(self,n):self.now+=n
    def go(self):
        return watch_armed(self.api,self.l,self.l['watchdog_run_id'],self.armed_at,self.clock,self.sleep,self.rows.append)
    def test_open_after_arm_is_closed_at_deadline(self):
        self.assertEqual(self.go()['classification'],'WATCHDOG_CLOSURE_VERIFIED')
        self.assertFalse(self.api.open);self.assertEqual(self.api.close_count,1)
        self.assertEqual([x['stage'] for x in self.rows],['closure_attempt','closed_verified'])
    def test_expired_armed_watchdog_closes_immediately(self):
        self.now=self.l['expires']+1
        self.assertEqual(self.go()['classification'],'WATCHDOG_CLOSURE_VERIFIED')
        self.assertFalse(self.api.open);self.assertEqual(self.api.close_count,1)
    def test_wrong_run_or_invalid_original_arm_refuses(self):
        self.armed_at=self.l['not_before']
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.api.close_count,0)
        self.armed_at=self.f.now
        with self.assertRaises(ValueError):
            watch_armed(self.api,self.l,self.l['primary_run_id'],self.armed_at,self.clock,self.sleep,self.rows.append)
        self.assertEqual(self.api.close_count,0)
    def test_interrupted_sleep_still_closes(self):
        def interrupt(n):raise RuntimeError('interrupted')
        self.sleep=interrupt
        with self.assertRaises(RuntimeError):self.go()
        self.assertFalse(self.api.open);self.assertEqual(self.api.close_count,1)
    def test_failed_closure_does_not_report_pass(self):
        self.api.fail=True
        with self.assertRaises(RuntimeError):self.go()
        self.assertEqual(self.api.close_count,1)
        self.assertNotIn('closed_verified',[x['stage'] for x in self.rows])
if __name__=='__main__':unittest.main()
