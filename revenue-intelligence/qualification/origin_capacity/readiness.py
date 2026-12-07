"""Candidate: red phase, not provider code."""
PROPOSED=('musitu-revenue-v2-issuer-origin','musitu-revenue-v2-resource-origin','musitu-revenue-v2-resource-backend')
def classify(value):return 'UNKNOWN'
def assess(workers,namespaces,subscriptions,witness):return {'worker_count':0,'durable_namespace_count':0,'capacity_conservative':False,'plan':'UNKNOWN','witness_inputs_present':False,'deployable':False,'production_admission':False,'authority':'NONE'}
