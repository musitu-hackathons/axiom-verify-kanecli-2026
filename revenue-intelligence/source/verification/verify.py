"""Offline reference oracle. Gate evidence is supplied by reviewer, not automatically authenticated."""
GATES=tuple(f'G{i:02}' for i in range(1,11))
VALID={'PASS','FAIL','UNKNOWN'}
def qualify(gates):
    if not isinstance(gates,dict) or set(gates)!=set(GATES) or any(not isinstance(v,str) or v not in VALID for v in gates.values()):
        return 'INVALID_RECORD'
    if 'FAIL' in gates.values(): return 'REJECTED'
    if 'UNKNOWN' in gates.values(): return 'HOLD'
    return 'VERIFIED_OPPORTUNITY'
def settled(receipt, seen):
    required=('provider_verified','invoice_matches','currency_matches','amount_matches','authorized_source')
    return (all(receipt.get(k) is True for k in required) and receipt.get('status')=='settled' and isinstance(receipt.get('id'),str) and bool(receipt['id'].strip()) and receipt['id'] not in seen)
