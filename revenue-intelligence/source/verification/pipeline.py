"""Commercial state machine and non-executing action authorization guard.
The event registry and authorization object must be independently reviewed/owner supplied.
No external operation is implemented here. ALLOW is not a send receipt.
"""
from evidence import key, stamp, money, currency
from datetime import timedelta

TRANSITIONS={
 'DISCOVERED':{'qualify':'VERIFIED_OPPORTUNITY','reject':'REJECTED','hold':'HOLD','opt_out':'OPT_OUT'},
 'HOLD':{'qualify':'VERIFIED_OPPORTUNITY','reject':'REJECTED','opt_out':'OPT_OUT'},
 'VERIFIED_OPPORTUNITY':{'draft':'DRAFT_READY','reject':'REJECTED','hold':'HOLD','opt_out':'OPT_OUT'},
 'DRAFT_READY':{'submission_unknown':'SUBMISSION_UNKNOWN','submit':'SUBMITTED','hold':'HOLD','withdraw':'WITHDRAWN','opt_out':'OPT_OUT'},
 'SUBMITTED':{'buyer_reply':'RESPONDED','decline':'LOST','opt_out':'OPT_OUT'},
 'SUBMISSION_UNKNOWN':{'readback_sent':'SUBMITTED','readback_not_sent':'DRAFT_READY','opt_out':'OPT_OUT'},
 'RESPONDED':{'negotiate':'NEGOTIATING','decline':'LOST','opt_out':'OPT_OUT'},
 'NEGOTIATING':{'contract_signed':'CONTRACTED','decline':'LOST','opt_out':'OPT_OUT'},
 'CONTRACTED':{'invoice_issued':'INVOICED','terminate':'TERMINATED'},
 'INVOICED':{'partial_payment':'PARTIALLY_PAID','settlement':'PAID','terminate':'TERMINATED'},
 'PARTIALLY_PAID':{'partial_payment':'PARTIALLY_PAID','settlement':'PAID','reversal':'PAYMENT_REVIEW','terminate':'TERMINATED'},
 'PAID':{'delivery_accepted':'DELIVERED','reversal':'PAYMENT_REVIEW'},
 'DELIVERED':{'renewal_signed':'RENEWAL_CONTRACTED','reversal':'PAYMENT_REVIEW','churn':'CHURNED'},
 'RENEWAL_CONTRACTED':{'invoice_issued':'INVOICED','terminate':'TERMINATED'},
 'PAYMENT_REVIEW':{'settlement':'PAID','partial_payment':'PARTIALLY_PAID','readback_unpaid':'INVOICED'},
}
PROOF={
 'qualify':'evidence_assessment','reject':'evidence_assessment','hold':'evidence_assessment',
 'draft':'validated_offer','submit':'provider_submission_receipt','submission_unknown':'provider_uncertain_result',
 'readback_sent':'provider_submission_readback','readback_not_sent':'provider_negative_readback',
 'buyer_reply':'authenticated_buyer_message','negotiate':'buyer_confirmed_next_step','decline':'authenticated_buyer_message',
 'contract_signed':'mutually_signed_contract','invoice_issued':'invoice_provider_readback',
 'partial_payment':'settlement_reconciliation','settlement':'settlement_reconciliation','reversal':'settlement_reconciliation','readback_unpaid':'settlement_reconciliation',
 'delivery_accepted':'buyer_acceptance_record','renewal_signed':'mutually_signed_contract','churn':'authenticated_buyer_message',
 'opt_out':'authenticated_optout','withdraw':'owner_withdrawal','terminate':'contract_termination_record',
}
EXPECTED={'qualify':'VERIFIED_OPPORTUNITY','reject':'REJECTED','hold':'HOLD','draft':'DRAFT_READY','submit':'SUBMITTED','readback_sent':'SUBMITTED','readback_not_sent':'NOT_SENT','partial_payment':'PARTIAL','settlement':'SETTLED','reversal':'REVERSED','readback_unpaid':'UNPAID'}


def replay(buyer,project,event_ids,registry,as_of):
    """Events must be complete, subject-bound, chronological and read by trusted caller."""
    result={'stage':'DISCOVERED','status':'HOLD','reason':None,'events_applied':0}
    try:
        now=stamp(as_of)
        if not key(buyer) or not key(project) or not isinstance(event_ids,list) or not isinstance(registry,dict):raise ValueError('invalid input')
        if any(not key(i) for i in event_ids) or len(event_ids)!=len(set(event_ids)):raise ValueError('duplicate or invalid event')
        relevant={i for i,e in registry.items() if isinstance(e,dict) and e.get('buyer')==buyer and e.get('project')==project}
        if relevant!=set(event_ids):raise ValueError('incomplete or foreign history')
        previous=None
        for i in event_ids:
            e=registry[i];kind=e.get('event');when=stamp(e['occurred_at'])
            if e.get('id')!=i or not key(e.get('proof_ref')) or not key(e.get('reviewer')):raise ValueError('unbound evidence')
            if when>now or (previous and when<previous):raise ValueError('invalid chronology')
            if kind not in PROOF or e.get('proof_kind')!=PROOF[kind]:raise ValueError('event provenance mismatch')
            if kind in EXPECTED and e.get('proof_result')!=EXPECTED[kind]:raise ValueError('event result mismatch')
            nxt=TRANSITIONS.get(result['stage'],{}).get(kind)
            if not nxt:raise ValueError('illegal transition')
            result['stage']=nxt;result['events_applied']+=1;previous=when
        result['status']='REPLAYED';return result
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        result['last_valid_stage']=result['stage'];result['stage']='UNVERIFIED';result['reason']=str(exc);return result


def authorization(action, grant, assessment, ledger_status, as_of):
    """One zero-cost action, subject/route/content-bound owner grant, no wildcard authority.
    Returns a guard result only. A separate authorized connector must perform the action.
    """
    def deny(reason):return {'decision':'DENY','reason':reason}
    try:
        now=stamp(as_of)
        if not isinstance(action,dict) or not isinstance(grant,dict) or not isinstance(assessment,dict):return deny('INVALID_INPUT')
        fields=('buyer','project','channel','recipient','action_type','content_sha256')
        if any(not key(action.get(k)) or action.get(k)!=grant.get(k) for k in fields):return deny('SCOPE_MISMATCH')
        if action['action_type'] not in ('submit_proposal','send_approved_message'):return deny('ACTION_NOT_SUPPORTED')
        if len(action['content_sha256'])!=64 or any(c not in '0123456789abcdef' for c in action['content_sha256']):return deny('INVALID_CONTENT_DIGEST')
        if grant.get('owner_approved') is not True or not key(grant.get('grant_id')):return deny('NO_OWNER_APPROVAL')
        start=stamp(grant['issued_at']);end=stamp(grant['expires_at'])
        if not start<=now<end or end-start>timedelta(days=1):return deny('GRANT_EXPIRED_OR_INVALID')
        if grant.get('revoked') is not False or grant.get('used') is not False:return deny('GRANT_NOT_FRESH')
        if assessment.get('decision')!='VERIFIED_OPPORTUNITY' or assessment.get('buyer')!=action['buyer'] or assessment.get('project')!=action['project']:return deny('NOT_QUALIFIED')
        checked=stamp(assessment['checked_at'])
        if checked>now or now-checked>timedelta(hours=1):return deny('ASSESSMENT_STALE')
        if ledger_status!='RESERVED':return deny('DUPLICATE_OR_UNRESERVED')
        if not currency(action.get('currency')) or money(action['mandatory_cost'])!=0:return deny('COST_NOT_ZERO')
        if action.get('terms_confirmed') is not True or action.get('permitted_route') is not True:return deny('ROUTE_OR_TERMS_UNKNOWN')
        return {'decision':'ALLOW_ONE','reason':'SCOPE_BOUND_REVIEWED_GRANT'}
    except (ValueError,TypeError,KeyError,OverflowError):return deny('INVALID_INPUT')
