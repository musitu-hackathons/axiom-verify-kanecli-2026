"""Credential-free preview lifecycle contract; no provider adapter."""
def qualify(origin,edge,role,expires,clock,probe,record):
    origin.verify_closed(role);edge.verify_closed(role)
    origin.open(role);edge.open(role)
    result=probe()
    edge.close(role);origin.close(role)
    return result
