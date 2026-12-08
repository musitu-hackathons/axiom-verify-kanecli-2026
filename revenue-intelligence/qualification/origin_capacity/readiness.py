"""Readiness classification never confers deployment or spending authority."""
import math,re

PROPOSED=('musitu-revenue-v2-issuer-origin','musitu-revenue-v2-resource-origin','musitu-revenue-v2-resource-backend')

def classify(value):
    if not isinstance(value,list):return 'UNKNOWN'
    known=[]
    for row in value:
        if not isinstance(row,dict):return 'UNKNOWN'
        r=row.get('rate_plan')
        if not isinstance(r,dict) or r.get('scope')!='account':continue
        name=r.get('public_name')
        if name not in ('Workers Free','Workers Free Plan','Workers Paid','Workers Paid Plan'):continue
        if row.get('state') not in ('Provisioned','Paid'):continue
        price=row.get('price')
        if type(price) not in (int,float) or not math.isfinite(price) or price<0:return 'UNKNOWN'
        if name in ('Workers Free','Workers Free Plan') and price==0:known.append('FREE')
        elif name in ('Workers Paid','Workers Paid Plan') and price>0:known.append('PAID')
        else:return 'UNKNOWN'
    return known[0] if len(known)==1 else 'UNKNOWN'

def identifiers(rows):
    if not isinstance(rows,list):raise ValueError('INVENTORY_UNVERIFIED')
    ids=[]
    for r in rows:
        if not isinstance(r,dict) or not isinstance(r.get('id'),str) or re.fullmatch(r'[A-Za-z0-9_.-]{1,256}',r['id']) is None:
            raise ValueError('INVENTORY_ID_UNVERIFIED')
        ids.append(r['id'])
    if len(ids)!=len(set(ids)):raise ValueError('INVENTORY_DUPLICATE')
    return set(ids)

def assess(workers,namespaces,subscriptions,witness):
    w,d=identifiers(workers),identifiers(namespaces)
    if w.intersection(PROPOSED):raise ValueError('ORIGIN_NAME_OCCUPIED')
    # Conservative documented free-plan capacity, with four new Worker slots and one DO namespace.
    # This is an inventory bound only, not a usage or billing guarantee.
    if len(w)>96 or len(d)>99:raise ValueError('INSUFFICIENT_CONSERVATIVE_CAPACITY')
    return {'worker_count':len(w),'durable_namespace_count':len(d),'capacity_conservative':True,
            'plan':classify(subscriptions),'witness_inputs_present':witness is True,
            'deployable':False,'production_admission':False,'authority':'NONE'}
