"""Regression: a retry must refer to the currently active reservation, not just any historical one."""
import tempfile
import unittest
from pathlib import Path
from ledger import Ledger

T='2026-12-03T11:00:00Z'
LATER='2026-12-03T11:01:00Z'

class ReservationReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=str(Path(self.tmp.name)/'ledger.db')
        self.ledger=Ledger(self.path)
        self.addCleanup(self.ledger.close)
        self.ledger.register('buyer',['alias'])
        self.assertEqual(self.reserve(self.ledger,'old',T),'RESERVED')
        self.assertEqual(self.ledger.record('alias','cancel','project','email','cancelled',LATER,'reviewed-negative-readback'),'RECORDED')
    def reserve(self,ledger,action,ts):
        return ledger.reserve('alias',action,'project','email',ts,'reviewed-evidence',True)
    def test_cancelled_reservation_retry_is_not_clear_or_authorized(self):
        self.assertEqual(self.reserve(self.ledger,'old',T),'RESERVATION_SUPERSEDED')
        self.assertEqual(self.ledger.decision('alias'),'CLEAR_LOCAL_ONLY')
    def test_old_retry_cannot_borrow_another_active_reservation(self):
        self.assertEqual(self.reserve(self.ledger,'new',LATER),'RESERVED')
        other=Ledger(self.path)
        try:
            self.assertEqual(self.reserve(other,'old',T),'RESERVATION_SUPERSEDED')
            self.assertEqual(self.reserve(other,'new',LATER),'IDEMPOTENT')
            self.assertEqual(other.decision('alias'),'IN_FLIGHT')
        finally:
            other.close()
