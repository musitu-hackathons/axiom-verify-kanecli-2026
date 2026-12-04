"""A label-oracle versus evidence-validator adversarial comparison, NOT a model benchmark."""
import json,copy
from verify import qualify,GATES
from evidence import assess
from test_evidence import fixture,NOW
cases=[('assertions_only',None,None),('employment','G01',('request_type','employment')),('expired','G02',('deadline',NOW)),('estimate_not_funds','G03',('funding_type','estimated_tender_value')),('fraudulent_identity','G04',('not_fraudulent',False)),('unsupported_scope','G05',('production_ready',False)),('hidden_fee','G06',('mandatory_upfront','1')),('prior_contact','G07',('contacted',True)),('inaccessible_route','G08',('accessible',False)),('ineligible_payout','G09',('seller_eligible',False)),('unprofitable','G10',('quote','100')),('positive_synthetic',None,None)]
rows=[]
for label,g,mutation in cases:
 c,r=fixture()
 if label=='assertions_only':r={}
 if g:k,v=mutation;r[g]['data'][k]=v
 old=qualify(dict.fromkeys(GATES,'PASS'));new=assess(c,r,NOW)
 rows.append({'case':label,'v1_asserted_all_pass':old,'v2_reviewed_fixture':new['decision'],'gates':new['gates']})
print(json.dumps({'comparison':'Synthetic all-PASS input deliberately adversarial; not measured historical V1 model false-positive rate.','cases':rows},indent=2))
