import unittest
from bridge_preview_lifecycle import qualify
class Fake:
    def __init__(self,name,events,*,ambiguous=False,close_error=False,drift=False):
        self.name=name;self.events=events;self.opened=False;self.ambiguous=ambiguous;self.close_error=close_error;self.drift=drift
    def verify_closed(self,role):
        self.events.append((self.name,'verify'))
        if self.opened or self.drift:raise ValueError('unverified state')
    def open(self,role):
        self.events.append((self.name,'open'));self.opened=True
        if self.ambiguous:raise TimeoutError()
    def close(self,role):
        self.events.append((self.name,'close'))
        if self.close_error:raise TimeoutError()
        self.opened=False
class Tests(unittest.TestCase):
    def setUp(self):
        self.events=[];self.rows=[];self.now=100
        self.o=Fake('origin',self.events);self.e=Fake('edge',self.events)
    def probe(self):
        self.events.append(('probe','call'));return {'signed':True}
    def run_case(self,probe=None,expiry=200):
        return qualify(self.o,self.e,'issuer',expiry,lambda:self.now,probe or self.probe,self.rows.append)
    def test_success_requires_final_readback(self):
        self.assertEqual(self.run_case(),{'signed':True})
        self.assertEqual(self.events[-2:],[('edge','verify'),('origin','verify')])
        self.assertFalse(self.o.opened or self.e.opened)
    def test_ambiguous_origin_open_still_closes(self):
        self.o.ambiguous=True
        with self.assertRaises(TimeoutError):self.run_case()
        self.assertFalse(self.o.opened);self.assertNotIn(('edge','open'),self.events)
    def test_ambiguous_edge_open_closes_both(self):
        self.e.ambiguous=True
        with self.assertRaises(TimeoutError):self.run_case()
        self.assertFalse(self.o.opened or self.e.opened)
    def test_probe_failure_closes_both(self):
        def fail():raise ValueError('probe')
        with self.assertRaises(ValueError):self.run_case(fail)
        self.assertFalse(self.o.opened or self.e.opened)
    def test_failed_edge_close_does_not_prevent_origin_close(self):
        self.e.close_error=True
        with self.assertRaises(Exception):self.run_case()
        self.assertFalse(self.o.opened)
        self.assertIn(('origin','verify'),self.events)
        self.assertTrue(any(r.get('stage')=='close' and r.get('side')=='edge' and r.get('ok') is False for r in self.rows))
    def test_expired_before_open_denied(self):
        with self.assertRaises(ValueError):self.run_case(expiry=100)
        self.assertNotIn(('origin','open'),self.events)
    def test_expiry_after_probe_never_reports_success(self):
        def expires():self.now=201;return self.probe()
        with self.assertRaises(ValueError):self.run_case(expires)
        self.assertFalse(self.o.opened or self.e.opened)
    def test_pointer_drift_after_probe_denies(self):
        def drift():self.o.drift=True;return self.probe()
        with self.assertRaises(Exception):self.run_case(drift)
        self.assertFalse(self.o.opened or self.e.opened)
if __name__=='__main__':unittest.main()
