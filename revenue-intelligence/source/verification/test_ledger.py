import unittest,tempfile,os,sqlite3
from ledger import Ledger
T='2026-12-03T11:00:00Z'; LATER='2026-12-03T11:01:00Z'; EARLIER='2026-12-03T10:00:00Z'
class LedgerTests(unittest.TestCase):
    def setUp(self):self.l=Ledger();self.l.register('buyer-1',['alias-1','domain:buyer.example']);self.l.register('buyer-2',['alias-2'])
    def tearDown(self):self.l.close()
    def reserve(self,alias='alias-1',action='a1',project='p1',channel='email',ts=T,evidence='proof',coverage=True):return self.l.reserve(alias,action,project,channel,ts,evidence,coverage)
    def record(self,kind,alias='alias-1',action='a2',project='p1',channel='email',ts=LATER,evidence='proof2'):return self.l.record(alias,action,project,channel,kind,ts,evidence)
    def test_identity_alias(self):self.assertEqual(self.l.resolve('domain:buyer.example'),'buyer-1')
    def test_unknown_identity(self):self.assertEqual(self.reserve(alias='unknown'),'IDENTITY_UNKNOWN')
    def test_duplicate_alias_collision_transaction_rollback(self):
        with self.assertRaises(ValueError):self.l.register('buyer-3',['alias-3','alias-1'])
        self.assertIsNone(self.l.resolve('alias-3'))
    def test_alias_re_register(self):self.l.register('buyer-1',['alias-1']);self.assertEqual(self.l.resolve('alias-1'),'buyer-1')
    def test_clear_local(self):self.assertEqual(self.l.decision('alias-1'),'CLEAR_LOCAL_ONLY')
    def test_reservation(self):self.assertEqual(self.reserve(),'RESERVED');self.assertEqual(self.l.decision('alias-1'),'IN_FLIGHT')
    def test_idempotent_reservation(self):self.reserve();self.assertEqual(self.reserve(),'IDEMPOTENT')
    def test_action_collision(self):self.reserve();self.assertEqual(self.reserve(project='p2'),'ACTION_ID_COLLISION')
    def test_cross_channel_duplicate(self):self.reserve();self.assertEqual(self.reserve(action='a3',channel='whatsapp'),'IN_FLIGHT')
    def test_cross_project_duplicate(self):self.reserve();self.record('sent');self.assertEqual(self.reserve(action='a3',project='p2'),'ALREADY_CONTACTED_OR_UNCERTAIN')
    def test_cross_alias_duplicate(self):self.reserve();self.record('sent');self.assertEqual(self.reserve(alias='domain:buyer.example',action='a3'),'ALREADY_CONTACTED_OR_UNCERTAIN')
    def test_different_buyer_allowed(self):self.reserve();self.assertEqual(self.reserve(alias='alias-2',action='a3'),'RESERVED')
    def test_coverage_false(self):self.assertEqual(self.reserve(coverage=False),'COVERAGE_UNKNOWN')
    def test_coverage_string_rejected(self):self.assertEqual(self.reserve(coverage='true'),'COVERAGE_UNKNOWN')
    def test_cancel_unsent(self):self.reserve();self.record('cancelled');self.assertEqual(self.reserve(action='a3',ts=LATER),'RESERVED')
    def test_cancel_without_reservation(self):self.assertEqual(self.record('cancelled'),'NO_RESERVATION')
    def test_unknown_terminal(self):self.reserve();self.record('unknown');self.assertEqual(self.reserve(action='a3'),'ALREADY_CONTACTED_OR_UNCERTAIN')
    def test_optout_precedence(self):self.record('opt_out');self.assertEqual(self.reserve(action='a3'),'OPT_OUT')
    def test_optout_after_response(self):self.record('responded');self.record('opt_out',action='a3');self.assertEqual(self.l.decision('alias-1'),'OPT_OUT')
    def test_decline_blocks(self):self.record('declined');self.assertEqual(self.reserve(action='a3'),'ALREADY_CONTACTED_OR_UNCERTAIN')
    def test_out_of_order(self):self.reserve();self.assertEqual(self.record('sent',ts=EARLIER),'OUT_OF_ORDER')
    def test_record_idempotency(self):self.record('sent');self.assertEqual(self.record('sent'),'IDEMPOTENT')
    def test_record_collision(self):self.record('sent');self.assertEqual(self.record('declined'),'ACTION_ID_COLLISION')
    def test_optout_record_block(self):self.record('opt_out');self.assertEqual(self.record('sent',action='a3'),'OPT_OUT')
    def test_invalid_event(self):
        with self.assertRaises(ValueError):self.record('made_up')
    def test_invalid_channel(self):
        with self.assertRaises(ValueError):self.reserve(channel='scraped')
    def test_no_evidence(self):
        with self.assertRaises(ValueError):self.reserve(evidence='')
    def test_missing_timezone(self):
        with self.assertRaises(ValueError):self.reserve(ts='2026-12-03T11:00')
    def test_persistence_across_connections(self):
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,'test.sqlite');a=Ledger(path);a.register('one',['one']);a.reserve('one','1','p','email',T,'e',True);a.close();b=Ledger(path);self.assertEqual(b.decision('one'),'IN_FLIGHT');b.close()
    def test_shared_db_reservation_collision(self):
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,'test.sqlite');a=Ledger(path);b=Ledger(path);a.register('one',[]);self.assertEqual(a.reserve('one','1','p','email',T,'e',True),'RESERVED');self.assertEqual(b.reserve('one','2','q','phone',T,'e',True),'IN_FLIGHT');a.close();b.close()
