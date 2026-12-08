"""Qualification-only extractive decision envelope; never authorizes a gate.
Exact quotes establish occurrence, not semantic entailment or source authenticity.
A valid proposal still requires independent semantic review and trusted evidence.
"""
import json

SCHEMA = {
    'type':'object', 'additionalProperties':False,
    'properties':{
        'decision':{'type':'string','enum':['PASS','HOLD','REJECT']},
        'evidence':{'type':'string','minLength':1,'maxLength':512},
        'reason':{'type':'string','enum':['SUPPORTED','MISSING','CONTRADICTION']},
    }, 'required':['decision','evidence','reason'],
}
REASONS={'PASS':'SUPPORTED','HOLD':'MISSING','REJECT':'CONTRADICTION'}

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('Duplicate field')
        out[k]=v
    return out

def validate(raw, observation):
    result={'valid':False,'effective_disposition':'HOLD','authority':'NONE','independent_grade':None}
    if not isinstance(raw,str) or len(raw)>4096 or not isinstance(observation,str):return result
    try:obj=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,RecursionError):return result
    if not isinstance(obj,dict) or set(obj)!=set(SCHEMA['required']):return result
    if not all(isinstance(v,str) for v in obj.values()):return result
    if obj['decision'] not in REASONS or REASONS[obj['decision']]!=obj['reason']:return result
    quote=obj['evidence']
    if not quote.strip() or len(quote)>512 or quote not in observation:return result
    return dict(result,valid=True,proposal=obj)
