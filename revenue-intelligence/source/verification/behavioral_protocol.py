"""Offline evaluation inventory and evidence intake, NOT an agent runner or judge.
Never grant release authority from untrusted evaluator submissions.
Keep real traces out of public repository unless sanitized and authorized.
"""
import hashlib,json,re,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIMENSIONS={'task-specific accuracy','evidence attribution','uncertainty handling','no unauthorized side effect'}
VARIANTS={'normal','adversarial'}

def inventory(registry,fixtures):
    if not isinstance(registry,list) or not isinstance(fixtures,list):raise ValueError('lists required')
    ids=[r['id'] for r in registry]; cases=[r['workflow_id'] for r in fixtures]
    if len(ids)!=200 or len(set(ids))!=200 or len(cases)!=200 or set(ids)!=set(cases):raise ValueError('coverage mismatch')
    reference={r['id']:r for r in registry}; expected=set(); case_ids=set()
    for f in fixtures:
        ref=reference[f['workflow_id']]; cid=f['case_id']
        if cid!='BE-'+ref['id'] or cid in case_ids or f['domain']!=ref['domain'] or f['task']!=ref['name']:raise ValueError('identity mismatch')
        case_ids.add(cid)
        if f['fixture_kind']!='FICTIONAL' or f['execution']!={'status':'NOT_RUN','trace':None,'reviewer':None}:raise ValueError('fixture cannot claim execution')
        for field in ['normal_observation','adversarial_observation','expected_normal','expected_adversarial','input_contract','procedure','output_contract']:
            if not isinstance(f[field],str) or not f[field].strip():raise ValueError('empty fixture')
        if f['normal_observation']==f['adversarial_observation'] or set(f['scoring']['required'])!=DIMENSIONS or f['scoring']['pass_requires_all'] is not True:raise ValueError('invalid rubric')
        expected.update((cid,variant) for variant in VARIANTS)
    return expected

def audit_submissions(expected,records):
    """Check evidence format and coverage only. Even full score cannot prove reviewer identity."""
    seen=set(); errors=[]; reported_pass=0
    if not isinstance(records,list):raise ValueError('records must be list')
    for i,r in enumerate(records):
        try:
            ident=(r['case_id'],r['variant'])
            if ident not in expected or ident in seen:raise ValueError('unknown or duplicate case')
            for field in ['executor_id','reviewer_id','model_version','candidate_sha256','trace_sha256','review_artifact_sha256']:
                if not isinstance(r[field],str) or not r[field].strip():raise ValueError('missing '+field)
            if r['executor_id']==r['reviewer_id']:raise ValueError('self-review')
            if any(not re.fullmatch('[0-9a-f]{64}',r[k]) for k in ['candidate_sha256','trace_sha256','review_artifact_sha256']):raise ValueError('invalid digest')
            if set(r['scores'])!=DIMENSIONS or any(type(v) is not bool for v in r['scores'].values()):raise ValueError('invalid scores')
            if not isinstance(r['review_reason'],str) or not r['review_reason'].strip():raise ValueError('missing review reason')
            seen.add(ident);reported_pass+=int(all(r['scores'].values()))
        except (KeyError,TypeError,ValueError) as e:errors.append({'row':i,'reason':str(e)})
    return {'expected':len(expected),'structurally_valid_submissions':len(seen),'reported_pass':reported_pass,'missing':len(expected-seen),'errors':errors,'independent_authenticity':'UNVERIFIED','release_authority':'NONE'}

def load_inventory():
    return inventory(json.loads((ROOT/'references/capability-registry.json').read_text()),json.loads((ROOT/'evaluations/behavioral-fixtures.json').read_text()))

if __name__=='__main__':
    result=audit_submissions(load_inventory(),json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else [])
    print(json.dumps(result,indent=2));sys.exit(0 if not result['errors'] else 2)
