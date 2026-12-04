"""Strict local policy boundary; reviewed registry is a caller-supplied trust boundary.
No network or authentication. Never treat untrusted candidate-supplied observations as reviewed.
"""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
import re
from verify import GATES

PASS, FAIL, UNKNOWN = 'PASS','FAIL','UNKNOWN'
POLICY={
 'G01':({'original_notice','buyer_reply'},7),
 'G02':({'original_notice','official_amendment','buyer_reply'},1),
 'G03':({'approved_budget','escrow','buyer_authorized_funding'},7),
 'G04':({'business_registry','authenticated_marketplace','official_identity'},30),
 'G05':({'capability_review'},7),
 'G06':({'fee_schedule','official_notice'},7),
 'G07':({'outreach_audit'},1),
 'G08':({'submission_route'},1),
 'G09':({'payment_terms','payout_eligibility'},7),
 'G10':({'cost_model'},7),
}
COST_KEYS={'labor','hosting','fees','support','tax','contingency'}

def stamp(s):
    if not isinstance(s,str): raise ValueError('timestamp type')
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None or t.utcoffset() is None: raise ValueError('timezone required')
    return t.astimezone(timezone.utc)

def money(v):
    if not isinstance(v,(int,str)) or isinstance(v,bool): raise ValueError('use integer or decimal string')
    # Constrain the exact decimal representation so context precision cannot hide cost.
    if isinstance(v,int) and (v<0 or v>10**12): raise ValueError('invalid money range')
    if isinstance(v,str) and not re.fullmatch(r'[0-9]{1,13}(?:\.[0-9]{1,4})?',v): raise ValueError('invalid money format')
    try: d=Decimal(v)
    except InvalidOperation as exc: raise ValueError('invalid money') from exc
    if not d.is_finite() or d<0 or d>Decimal('1000000000000'): raise ValueError('invalid money range')
    return d

def currency(v): return isinstance(v,str) and bool(re.fullmatch('[A-Z]{3}',v))
def key(v): return isinstance(v,str) and bool(v.strip()) and v==v.strip() and len(v)<=256

def url_ok(s):
    if not isinstance(s,str) or any(c.isspace() for c in s): return False
    try:
        p=urlsplit(s); return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password and p.port in (None,443) and '.' in p.hostname
    except ValueError: return False

def tri(d,k):
    return PASS if d.get(k) is True else FAIL if d.get(k) is False else UNKNOWN

def all_true(d, keys):
    states=[tri(d,k) for k in keys]
    return FAIL if FAIL in states else UNKNOWN if UNKNOWN in states else PASS

def check(g,d,now):
    if g=='G01':
        if d.get('request_type') in ('employment','inferred_need','vendor_ad','complaint'): return FAIL
        if d.get('request_type')!='paid_service_request': return UNKNOWN
        return tri(d,'explicit')
    if g=='G02':
        if d.get('status') in ('cancelled','closed','awarded','withdrawn','suspended','planning'): return FAIL
        if d.get('status')!='open': return UNKNOWN
        end=stamp(d['deadline'])
        if end<=now: return FAIL
        if 'start' in d and stamp(d['start'])>now: return FAIL
        return PASS
    if g=='G03':
        if d.get('funding_type') not in ('approved_budget','escrow','authorized_confirmation'): return UNKNOWN
        if not currency(d.get('currency')): return UNKNOWN
        return PASS if money(d['amount'])>0 else FAIL
    if g=='G04': return all_true(d,('identity_verified','independent_corroboration','not_fraudulent'))
    if g=='G05': return all_true(d,('scope_covered','production_ready','eligible','dependencies_available','lawful'))
    if g=='G06':
        if not currency(d.get('currency')): return UNKNOWN
        if money(d['mandatory_upfront'])>0: return FAIL
        return all_true(d,('all_fees_checked','free_submission_available'))
    if g=='G07':
        if d.get('contacted') is True or d.get('opt_out') is True: return FAIL
        if d.get('contacted') is not False or d.get('opt_out') is not False: return UNKNOWN
        return PASS if d.get('relevant_coverage_complete') is True else UNKNOWN
    if g=='G08':
        if not url_ok(d.get('submission_url')): return UNKNOWN
        return all_true(d,('working','permitted','accessible'))
    if g=='G09':
        if not currency(d.get('currency')) or not key(d.get('rail')): return UNKNOWN
        return all_true(d,('buyer_accepts','seller_eligible','withdrawal_available','lawful'))
    if g=='G10':
        if not currency(d.get('currency')) or not isinstance(d.get('costs'),dict) or set(d['costs'])!=COST_KEYS: return UNKNOWN
        quote=money(d['quote']); costs=sum(map(money,d['costs'].values()),Decimal(0))
        if quote<=costs: return FAIL
        return all_true(d,('scope_complete','capacity_available'))
    return UNKNOWN

def assess(candidate, registry, as_of):
    """Return derived gate states; registry must be populated by an authorized reviewer.
    Unknown, malformed, stale or foreign evidence cannot pass. Conflicting current
    observations hold rather than using a favorable cherry-picked observation.
    """
    invalid={'decision':'INVALID_RECORD','gates':{},'reasons':['INVALID_INPUT']}
    try: now=stamp(as_of)
    except (ValueError,TypeError): return invalid
    if not isinstance(candidate,dict) or not isinstance(registry,dict): return invalid
    if not key(candidate.get('buyer_id')) or not key(candidate.get('project_id')): return invalid
    refs=candidate.get('refs')
    if not isinstance(refs,dict) or set(refs)-set(GATES): return invalid
    if any(not isinstance(v,list) or any(not key(i) for i in v) or len(v)!=len(set(v)) for v in refs.values()): return invalid
    gates={}; reasons=[]; valid_data={}
    for g,(kinds,days) in POLICY.items():
        states=[]; evidence_rows=[]
        # Inspect the full trusted registry for this subject/gate, not just selected IDs.
        relevant={i for i,e in registry.items() if isinstance(e,dict) and e.get('gate')==g and e.get('buyer_id')==candidate['buyer_id'] and e.get('project_id')==candidate['project_id']}
        selected=set(refs.get(g,[]))
        # Company-level suppression persists across projects and evidence freshness windows.
        if g=='G07':
            suppressed=False
            for e in registry.values():
                if not isinstance(e,dict) or e.get('gate')!='G07' or e.get('buyer_id')!=candidate['buyer_id']: continue
                try:
                    if e.get('kind')!='outreach_audit' or not url_ok(e.get('source')) or not key(e.get('excerpt')) or not key(e.get('reviewer')) or stamp(e['checked_at'])>now: continue
                    d=e.get('data')
                    if isinstance(d,dict) and (d.get('contacted') is True or d.get('opt_out') is True): suppressed=True
                except (KeyError,TypeError,ValueError,OverflowError): continue
            if suppressed:
                gates[g]=FAIL; reasons.append(g+':DURABLE_SUPPRESSION'); continue
        if not selected or not selected.issubset(relevant):
            gates[g]=UNKNOWN; reasons.append(g+':MISSING_OR_FOREIGN_REFERENCE'); continue
        for i in relevant:
            e=registry[i]
            try:
                if e.get('kind') not in kinds or not url_ok(e.get('source')) or not key(e.get('excerpt')) or not key(e.get('reviewer')): raise ValueError('bad provenance')
                observed=stamp(e['checked_at'])
                if observed>now or now-observed>timedelta(days=days): raise ValueError('stale/future')
                d=e['data']
                if not isinstance(d,dict): raise ValueError('bad data')
                state=check(g,d,now)
                states.append(state); evidence_rows.append((state,d))
            except (KeyError,ValueError,TypeError,OverflowError):
                states.append(UNKNOWN)
        if not states: state=UNKNOWN
        elif FAIL in states: state=FAIL
        elif UNKNOWN in states or not all(i in relevant for i in selected): state=UNKNOWN
        else: state=PASS
        gates[g]=state
        if state!=PASS: reasons.append(g+':'+state)
        if state==PASS: valid_data[g]=[d for s,d in evidence_rows if s==PASS]
    # Cross-gate consistency: budget, payout and quote must use same currency;
    # do not assume a conversion or promise a price beyond the verified ceiling.
    if all(gates[g]==PASS for g in ('G03','G09','G10')):
        budgets=valid_data['G03']; payouts=valid_data['G09']; quotes=valid_data['G10']
        currencies={d['currency'] for d in budgets+payouts+quotes}
        if len(currencies)!=1:
            gates['G10']=UNKNOWN; reasons.append('G10:CURRENCY_CONFLICT')
        elif max(money(d['quote']) for d in quotes)>min(money(d['amount']) for d in budgets):
            gates['G10']=FAIL; reasons.append('G10:QUOTE_EXCEEDS_FUNDS')
    decision='REJECTED' if FAIL in gates.values() else 'HOLD' if UNKNOWN in gates.values() else 'VERIFIED_OPPORTUNITY'
    return {'decision':decision,'gates':gates,'reasons':reasons,'buyer':candidate['buyer_id'],'project':candidate['project_id'],'checked_at':now.isoformat()}


def reconcile(invoice, receipt_ids, reviewed_receipts):
    """Reconcile immutable provider readback records supplied by an authorized caller.
    Caller must fetch the complete invoice transaction history (including reversals).
    Receipt IDs are selectors only, never evidence of an amount or status.
    """
    result={'status':'UNVERIFIED','net':'0','reasons':[]}
    try:
        if not isinstance(invoice,dict) or not key(invoice.get('id')) or not currency(invoice.get('currency')) or not key(invoice.get('merchant_id')): raise ValueError('invalid invoice')
        due=money(invoice['amount'])
        if due<=0 or not isinstance(receipt_ids,list) or not isinstance(reviewed_receipts,dict): raise ValueError('invalid collection')
        if any(not key(i) for i in receipt_ids) or len(receipt_ids)!=len(set(receipt_ids)): raise ValueError('invalid or duplicate receipt id')
        # Do not omit unfavorable records, including known reversals.
        relevant={i for i,r in reviewed_receipts.items() if isinstance(r,dict) and r.get('invoice_id')==invoice['id']}
        if set(receipt_ids)!=relevant: raise ValueError('incomplete or foreign receipt selection')
        payments={}; reversals=[]
        for i in receipt_ids:
            r=reviewed_receipts[i]
            if r.get('id')!=i or (r.get('invoice_id'),r.get('currency'),r.get('merchant_id'))!=(invoice['id'],invoice['currency'],invoice['merchant_id']): raise ValueError('receipt mismatch')
            amt=money(r['amount'])
            if amt<=0: raise ValueError('nonpositive receipt')
            status=r.get('status')
            if status=='settled': payments[i]=amt
            elif status in ('refunded','chargeback'): reversals.append((r.get('original_id'),amt))
            else: raise ValueError('not final')
        reversed_amount={}
        for origin,amt in reversals:
            if not key(origin) or origin not in payments: raise ValueError('unlinked reversal')
            reversed_amount[origin]=reversed_amount.get(origin,Decimal(0))+amt
            if reversed_amount[origin]>payments[origin]: raise ValueError('over-reversal')
        net=sum(payments.values(),Decimal(0))-sum(reversed_amount.values(),Decimal(0))
        if net<0 or net>due: raise ValueError('amount reconciliation conflict')
        return {'status':'SETTLED' if net==due else 'PARTIAL' if net>0 else 'UNPAID','net':str(net),'reasons':[]}
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        result['reasons'].append(str(exc)); return result
