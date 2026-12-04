"""Deterministic commercial offer controls. No autonomous outreach or pricing commitments."""
from decimal import Decimal
from evidence import money, currency, key, stamp, COST_KEYS


def offer(requirements, quote, as_of):
    bad={'status':'HOLD','blockers':[]}
    def reject(reason):bad['blockers'].append(reason);return bad
    try:
        now=stamp(as_of)
        if not isinstance(requirements,list) or not requirements or not isinstance(quote,dict):return reject('MISSING_SCOPE')
        if not currency(quote.get('currency')) or stamp(quote['expires_at'])<=now:return reject('EXPIRED_OR_CURRENCY_UNKNOWN')
        price=money(quote['price']); deposit=money(quote['deposit']); budget=money(quote['budget'])
        if not isinstance(quote.get('costs'),dict) or set(quote['costs'])!=COST_KEYS:return reject('COSTS_INCOMPLETE')
        cost=sum(map(money,quote['costs'].values()),Decimal(0))
        if price<=cost or price>budget or price<=0:return reject('PRICE_OUTSIDE_FEASIBLE_RANGE')
        if deposit>price or deposit<money(quote['pre_delivery_cash']):return reject('DEPOSIT_CASHFLOW_MISMATCH')
        if quote.get('terms_verified') is not True or quote.get('payment_rail_verified') is not True:return reject('TERMS_OR_PAYMENT_UNKNOWN')
        seen=set();covered=[];excluded=[]
        for r in requirements:
            if not isinstance(r,dict) or not key(r.get('id')) or r['id'] in seen:return reject('REQUIREMENT_ID_CONFLICT')
            seen.add(r['id'])
            if not isinstance(r.get('mandatory'),bool):return reject('REQUIREMENT_PRIORITY_UNKNOWN')
            if r.get('status')=='covered' and key(r.get('proof')) and key(r.get('acceptance_test')):
                covered.append(r['id'])
            elif r['mandatory']:return reject('MANDATORY_REQUIREMENT_UNPROVEN:'+r['id'])
            else:excluded.append(r['id'])
        milestones=quote.get('milestones')
        if not isinstance(milestones,list) or not milestones:return reject('MILESTONES_MISSING')
        mids=set();total=Decimal(0);previous=now
        for m in milestones:
            if not isinstance(m,dict) or not key(m.get('id')) or m['id'] in mids or not key(m.get('acceptance')):return reject('MILESTONE_INVALID')
            mids.add(m['id']); due=stamp(m['due_at'])
            if due<=previous:return reject('MILESTONE_ORDER_INVALID')
            previous=due;total+=money(m['amount'])
        if total+deposit!=price:return reject('MILESTONE_TOTAL_MISMATCH')
        return {'status':'DRAFT_READY','currency':quote['currency'],'price':str(price),'cost':str(cost),'margin':str(price-cost),'deposit':str(deposit),'expires_at':stamp(quote['expires_at']).isoformat(),'covered':covered,'excluded':excluded,'blockers':[]}
    except (ValueError,TypeError,KeyError,OverflowError):return reject('MALFORMED_COMMERCIAL_INPUT')


def rank(items, as_of):
    """Rank verified candidates by conservative net contribution per delivery hour.
    No guessed conversion probability, no mixing currencies. Caller must pass assessed outcomes.
    """
    if not isinstance(items,list):raise ValueError('items must be a list')
    now=stamp(as_of)
    out={};seen=set()
    for i in items:
        if not isinstance(i,dict) or not key(i.get('id')) or i['id'] in seen:raise ValueError('candidate identity conflict')
        seen.add(i['id'])
        if i.get('assessment',{}).get('decision')!='VERIFIED_OPPORTUNITY':continue
        if i.get('offer',{}).get('status')!='DRAFT_READY':continue
        offer_data=i['offer'];c=offer_data['currency'];margin=money(offer_data['margin']);hours=money(i['delivery_hours']);cash=money(offer_data['deposit'])
        if not currency(c) or hours<=0 or margin<=0:raise ValueError('invalid ranking metric')
        deadline=stamp(i['deadline'])
        if stamp(offer_data['expires_at'])<=now:raise ValueError('expired quote')
        if deadline<=now:raise ValueError('expired opportunity')
        out.setdefault(c,[]).append({'id':i['id'],'margin_per_hour':margin/hours,'deposit':cash,'deadline':deadline})
    for c,rows in out.items():
        rows.sort(key=lambda r:(-r['margin_per_hour'],-r['deposit'],r['deadline'],r['id']))
        for r in rows:r.update(margin_per_hour=str(r['margin_per_hour']),deposit=str(r['deposit']),deadline=r['deadline'].isoformat())
    return out
