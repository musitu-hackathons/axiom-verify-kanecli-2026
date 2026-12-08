import unittest
from live_activation import pin_decision,inventory_matches
HEAD='a'*40
REVIEWER=362307020
PIN_LINE='I independently inspected and accept artifact 16109584375, archive 894751f74ea11bf6a53af8ca2943a494f791b2b4e9d654e5c3e7c5db6b6a0914, manifest 4bb64fdfa180367a8ffaca8108304259c5794a5395e44876e8041d6750c33467, issuer bd457aa6f051259faa6091f7b0d7db7e2cf4a041be1092179f05425314599733 and resource 08d8b7e68ed2cebd26739ea661eb7e3145a18127464fbd3bece111f488b95d53.'
def rev(body=PIN_LINE,actor=REVIEWER,head=HEAD,state='APPROVED'):
    return {'user':{'id':actor},'commit_id':head,'state':state,'body':body}
def receipt():
    return {'all_origin_names_absent':True,'authority':'NONE','capacity_conservative':True,'deployable':False,'durable_namespace_count':2,'exact_d1_identity':True,'exact_subdomain':True,'plan':'UNKNOWN','production_admission':False,'provider_mutations':False,'replay_schema_exact':True,'witness_inputs_present':False,'worker_count':4,'zero_admission_and_nonces':True}
class LiveActivation(unittest.TestCase):
    def test_recorded_independent_pin_decision(self):
        self.assertTrue(pin_decision([rev()],HEAD))
        # Exact-head approval of the explicitly scoped policy needs no review-body phrase.
        self.assertTrue(pin_decision([rev('')],HEAD))
        self.assertTrue(pin_decision([rev(),rev('')],HEAD))
        self.assertTrue(pin_decision([rev('Reviewed deployment scope and pinned inputs.')],HEAD))
        for rows in ([],[rev(actor=285482095)],[rev(head='b'*40)],[rev(state='DISMISSED')],[rev(),rev('',state='CHANGES_REQUESTED')],[rev(),rev('',state='DISMISSED')],[rev('',state='COMMENTED')]):
            self.assertFalse(pin_decision(rows,HEAD))
    def test_post_probe_inventory_only(self):
        bill={'result_type':'list','row_count':0,'rows':[]}
        self.assertTrue(inventory_matches(receipt(),bill))
        for k,v in [('worker_count',3),('worker_count',5),('plan','PAID'),('zero_admission_and_nonces',False),('all_origin_names_absent',False),('durable_namespace_count',3)]:
            d=receipt();d[k]=v
            self.assertFalse(inventory_matches(d,bill))
        self.assertFalse(inventory_matches(receipt(),{'result_type':'list','row_count':1,'rows':[]}))
if __name__=='__main__':unittest.main(verbosity=2)
