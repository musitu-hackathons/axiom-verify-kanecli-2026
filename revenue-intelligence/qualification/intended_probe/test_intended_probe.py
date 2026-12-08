"""Contract against synthetic external provider boundary, no live credentials."""
import unittest
from intended_probe import qualify,ConditionalConflict
NAME='musitu-revenue-v2-create-probe-'+'a'*24
MARKER='b'*48
class Boundary:
    def __init__(self,mode='safe'):
        self.mode=mode;self.calls=[];self.marker=None;self.closed=False
    def absent(self,name):
        self.calls.append('absent')
        if self.mode=='occupied':raise RuntimeError('OCCUPIED')
    def upload(self,name,marker):
        self.calls.append('upload')
        if self.marker is not None and self.mode=='safe':raise ConditionalConflict()
        if self.marker is not None and self.mode=='unexpected':raise RuntimeError('TRANSPORT')
        if self.mode=='ambiguous' and self.marker is None:raise RuntimeError('TRANSPORT')
        self.marker=marker
    def verify(self,name,marker):
        self.calls.append('verify')
        if self.marker!=marker:raise RuntimeError('UNVERIFIED')
    def close(self,name):
        self.calls.append('close');self.closed=True
class Probe(unittest.TestCase):
    def test_conflict_and_original_closed(self):
        b=Boundary();r=qualify(b,NAME,MARKER)
        self.assertEqual(r['classification'],'CREATE_ONLY_PRECONDITION_VERIFIED')
        self.assertEqual(r['authority'],'NONE')
        self.assertFalse(r['deployable'])
        self.assertEqual(b.marker,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls,['absent','upload','verify','close','upload','verify','close'])
    def test_occupied_name_never_written(self):
        b=Boundary('occupied')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertEqual(b.calls,['absent'])
    def test_ambiguous_creation_never_closes_foreign_resource(self):
        b=Boundary('ambiguous')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertNotIn('close',b.calls)
        self.assertEqual(b.calls.count('upload'),1)
    def test_collision_overwrite_is_failure_with_ingress_closed(self):
        b=Boundary('overwrite')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls.count('upload'),2)
    def test_transport_failure_preserves_closed_original_without_retry(self):
        b=Boundary('unexpected')
        with self.assertRaises(RuntimeError):qualify(b,NAME,MARKER)
        self.assertTrue(b.closed)
        self.assertEqual(b.calls.count('upload'),2)
    def test_invalid_probe_identity_no_calls(self):
        for name,marker in [('other',MARKER),(NAME,'invalid')]:
            b=Boundary()
            with self.assertRaises(ValueError):qualify(b,name,marker)
            self.assertEqual(b.calls,[])
if __name__=='__main__':unittest.main(verbosity=2)
