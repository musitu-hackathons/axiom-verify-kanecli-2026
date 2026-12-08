import unittest
from rollback_drill import drill
class Boundary:
    def __init__(self,fault=None):self.fault=fault;self.calls=[]
    def preflight(self):self.calls.append('preflight')
    def create(self):self.calls.append('create');return 'initial'
    def close(self):self.calls.append('close')
    def original(self):self.calls.append('original');return 'version-a'
    def candidate(self,a):
        self.calls.append('candidate')
        if self.fault=='upload':raise RuntimeError('UPLOAD_AMBIGUOUS')
        return 'version-b'
    def check(self,version):self.calls.append(('check',version))
    def shift(self,version):
        self.calls.append(('shift',version))
        if self.fault=='shift' and version=='version-b':raise RuntimeError('SHIFT_AMBIGUOUS')
    def postflight(self):self.calls.append('postflight')
class Rollback(unittest.TestCase):
    def test_real_sequence_changes_only_probe_and_restores_baseline(self):
        a=Boundary();rows=[];result=drill(a,lambda x:rows.append(dict(x)))
        self.assertEqual(a.calls,['preflight','create','close','original','candidate',('check','version-a'),('shift','version-b'),('check','version-b'),('shift','version-a'),('check','version-a'),'postflight'])
        self.assertTrue(result['rollback_verified']);self.assertFalse(result['production_admission'])
        self.assertEqual(result['classification'],'ISOLATED_CONTROL_PLANE_ROLLBACK_VERIFIED')
    def test_ambiguous_upload_or_shift_is_not_retried(self):
        for fault in ('upload','shift'):
            a=Boundary(fault);rows=[]
            with self.assertRaises(RuntimeError):drill(a,lambda x:rows.append(dict(x)))
            self.assertNotIn(('shift','version-a'),a.calls)
            self.assertEqual(a.calls.count('candidate'),1)
            self.assertTrue(rows);self.assertFalse(any(x.get('rollback_verified') for x in rows))
if __name__=='__main__':unittest.main(verbosity=2)
