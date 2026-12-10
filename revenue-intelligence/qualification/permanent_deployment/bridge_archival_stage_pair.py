"""Read-only archival staging provenance anchored to authenticated job times.
No provider authority. The supplied origin authenticator and edge plan/review
callbacks must be the exact reviewed implementations, not fixture substitutes.
"""
import datetime,math
from bridge_live_watchdog import stage_pair,need,pin

def timestamp(value):
    need(isinstance(value,str) and value.endswith('Z'))
    n=datetime.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()
    need(math.isfinite(n) and n==int(n) and n>=1000000000)
    return int(n)

def completion(read,rid,head,side):
    need(type(rid) is int and rid>0 and pin(head,40))
    r=read('actions/runs/'+str(rid))
    need(r['id']==rid and r['head_sha']==head and r['status']=='completed' and r['conclusion']=='success' and type(r['run_attempt']) is int and r['run_attempt']==1)
    j=read('actions/runs/'+str(rid)+'/jobs?per_page=100')
    names={'contract','owner-stage'} if side=='origin' else {'owner-stage'}
    need(j['total_count']==len(names)==len(j['jobs']) and {v['name'] for v in j['jobs']}==names)
    need(all(v['run_id']==rid and v['head_sha']==head and v['status']=='completed' and v['conclusion']=='success' for v in j['jobs']))
    v=next(v for v in j['jobs'] if v['name']=='owner-stage')
    a,b=timestamp(v['started_at']),timestamp(v['completed_at']);need(a<=b)
    return a,b

def reconstruct(read_origin,read_edge,refs,now,authenticate_origin,edge_plan_digest,reviewed_edge,edge_baseline):
    try:
        need(type(now) is int)
        oa,ob=completion(read_origin,refs['origin_run_id'],refs['origin_head'],'origin')
        ea,eb=completion(read_edge,refs['edge_run_id'],refs['edge_head'],'edge')
        need(oa<=ob<=ea<=eb<=now)
        pair=stage_pair(read_origin,read_edge,refs,eb,authenticate_origin,edge_plan_digest,reviewed_edge,edge_baseline)
        s=pair['origin']['scope'];need(s==pair['edge']['scope'] and eb<s['not_before']<s['expires']<=now)
        # The historical time is taken from the completed job, never chosen
        # by the operator to fit an expired lease.
        need(completion(read_origin,refs['origin_run_id'],refs['origin_head'],'origin')==(oa,ob))
        need(completion(read_edge,refs['edge_run_id'],refs['edge_head'],'edge')==(ea,eb))
        return {'classification':'ARCHIVAL_STAGED_PAIR_AUTHENTICATED','authority':'NONE','production_admission':False,'provider_mutations':False,'gate2':'HOLD','pair':pair,'observed_stage_completion':{'origin':ob,'edge':eb}}
    except (KeyError,TypeError,AttributeError,OverflowError,OSError,RuntimeError):raise ValueError('ARCHIVAL_STAGE_PAIR_UNVERIFIED') from None
