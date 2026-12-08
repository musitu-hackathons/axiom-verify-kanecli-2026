"""Fail-closed budget and disabled deployment preflight contract."""
import unittest
from readiness import classify, assess, PROPOSED
def subscription(name,price,state='Provisioned'):
    return {'rate_plan':{'public_name':name,'scope':'account'},'price':price,'state':state}
def workers(n=3):return [{'id':'worker-'+str(i)} for i in range(n)]
def namespaces(n=2):return [{'id':'namespace-'+str(i)} for i in range(n)]
class Readiness(unittest.TestCase):
    def test_explicit_free_only(self):
        self.assertEqual(classify([subscription('Workers Free',0)]),'FREE')
        self.assertEqual(classify([subscription('Workers Paid',5)]),'PAID')
        for value in (None,[],[subscription('Free',0)],[subscription('Workers Free',5)],[subscription('Workers Free',0,'Cancelled')],[subscription('Workers Free',0),subscription('Workers Paid',5)]):
            with self.subTest(value=value):self.assertEqual(classify(value),'UNKNOWN')
    def test_free_headroom_and_witness(self):
        result=assess(workers(),namespaces(),[subscription('Workers Free',0)],False)
        self.assertEqual(result['worker_count'],3)
        self.assertEqual(result['durable_namespace_count'],2)
        self.assertTrue(result['capacity_conservative'])
        self.assertEqual(result['plan'],'FREE')
        self.assertFalse(result['witness_inputs_present'])
        self.assertFalse(result['deployable'])
        self.assertFalse(result['production_admission'])
    def test_name_conflicts_and_limit(self):
        for value in ([{'id':PROPOSED[0]}],workers(97),[{'id':'x'},{'id':'x'}],[{}]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):assess(value,namespaces(),[subscription('Workers Free',0)],False)
        with self.assertRaises(ValueError):assess(workers(),namespaces(100),[subscription('Workers Free',0)],False)
    def test_billing_unknown_does_not_authorize(self):
        result=assess(workers(),namespaces(),None,True)
        self.assertEqual(result['plan'],'UNKNOWN')
        self.assertFalse(result['deployable'])
        self.assertEqual(result['authority'],'NONE')
if __name__=='__main__':unittest.main(verbosity=2)
