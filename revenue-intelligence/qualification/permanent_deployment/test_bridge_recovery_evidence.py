import unittest
from bridge_recovery_evidence import recovery_contract
from bridge_partial_origin_reconcile import C
from bridge_origin_preflight import POINTERS
from prepare import PINS
OLD={'role':'issuer','challenge_sha256':'9b8a417c5c7edac8cabedcd531e9198a1a94b4b13a144947f6e4ef402931015f','public_pin':PINS['issuer'],'not_before':1796906921,'expires':1796907161}
class Tests(unittest.TestCase):
    def setUp(self):
        self.now=OLD['expires']+90
        self.new={**OLD,'challenge_sha256':'e'*64,'not_before':self.now+1500,'expires':self.now+1740}
    def test_fresh_scope_preserves_exact_retained_history_and_no_open_authority(self):
        d=recovery_contract(OLD,self.new,self.now)
        self.assertEqual(d.get('origin_history'),{role:sorted({row['version_id']}|({C} if role=='issuer' else set())) for role,row in POINTERS.items()})
        self.assertEqual(d.get('retained_candidate'),C)
        self.assertEqual(d.get('scope'),self.new)
        self.assertEqual(d.get('gate2'),'HOLD')
        self.assertIs(d.get('route_open_authorized'),False)
        self.assertIs(d.get('provider_mutations'),False)
    def test_old_challenge_and_unexpired_old_scope_rejected(self):
        for bad,now in (({**self.new,'challenge_sha256':OLD['challenge_sha256']},self.now),(self.new,OLD['expires']-1)):
            with self.assertRaises(ValueError):recovery_contract(OLD,bad,now)
    def test_invalid_fresh_window_role_pin_or_fields_rejected(self):
        for bad in ({**self.new,'not_before':self.now-1},{**self.new,'expires':self.new['not_before']+301},{**self.new,'expires':self.now+1801},{**self.new,'role':'resource'},{**self.new,'public_pin':'0'*64},{**self.new,'challenge_sha256':'not-digest'},{**self.new,'raw_challenge':'secret'}):
            with self.assertRaises(ValueError):recovery_contract(OLD,bad,self.now)
    def test_unpinned_old_scope_rejected(self):
        with self.assertRaises(ValueError):recovery_contract({**OLD,'challenge_sha256':'f'*64},self.new,self.now)
if __name__=='__main__':unittest.main()
