import unittest
from runtime_rollback import cycle
class Boundary:
    def __init__(self,fault=None):self.calls=[];self.fault=fault
    def preflight(self):self.calls.append('preflight');return ('a','b')
    def open(self):self.calls.append('open')
    def close(self):self.calls.append('close')
    def sample(self,version):
        self.calls.append(('sample',version))
        if self.fault=='sample':raise RuntimeError('MARKER_MISMATCH')
        return {'matched':3,'median_ms':5}
    def shift(self,v):
        self.calls.append(('shift',v))
        if self.fault=='shift':raise RuntimeError('AMBIGUOUS_WRITE')
    def postflight(self):self.calls.append('postflight')
class RuntimeRollback(unittest.TestCase):
    def test_closed_between_runtime_phases(self):
        a=Boundary();rows=[];d=cycle(a,lambda x:rows.append(dict(x)))
        self.assertEqual(a.calls,['preflight','open',('sample','a'),'close',('shift','b'),'open',('sample','b'),'close',('shift','a'),'open',('sample','a'),'close','postflight'])
        self.assertTrue(d.get('runtime_http_tested'));self.assertTrue(d.get('rollback_verified'));self.assertTrue(d.get('ingress_closed'))
    def test_failure_closes_and_does_not_retry_ambiguous_shift(self):
        for fault,expected in [('sample',['preflight','open',('sample','a'),'close']),('shift',['preflight','open',('sample','a'),'close',('shift','b')])]:
            a=Boundary(fault);rows=[]
            with self.assertRaises(RuntimeError):cycle(a,lambda x:rows.append(dict(x)))
            self.assertEqual(a.calls,expected);self.assertFalse(any(x.get('rollback_verified') for x in rows))
if __name__=='__main__':unittest.main(verbosity=2)
