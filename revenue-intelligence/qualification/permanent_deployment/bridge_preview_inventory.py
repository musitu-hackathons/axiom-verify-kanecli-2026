"""Origin version history qualification, no mutations."""
def verify_inventory(api,role,expected,record):
    rows,info=api.history_page(role,1)
    ids=[r['id'] for r in rows]
    record({'pages':[{'ids':ids,'metadata':info}],'exact':set(ids)==expected})
    if set(ids)!=expected:raise ValueError('INVENTORY_MISMATCH')
    return set(ids)
