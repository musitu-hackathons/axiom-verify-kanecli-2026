"""Credential-free preview lifecycle contract; no provider adapter."""
def need(ok):
    if not ok:raise ValueError('PREVIEW_LIFECYCLE_UNVERIFIED')
def qualify(origin,edge,role,expires,clock,probe,record):
    need(role in ('issuer','resource') and type(expires) is int and clock()<expires)
    origin.verify_closed(role);edge.verify_closed(role)
    attempted=[];errors=[]
    try:
        for side,api in (('origin',origin),('edge',edge)):
            need(clock()<expires)
            record({'stage':'open_attempt','side':side})
            attempted.append((side,api))
            api.open(role)
        need(clock()<expires)
        result=probe()
        need(clock()<expires)
    finally:
        # Close each attempted preview even if open returned an ambiguous error.
        # Failure on one account must not suppress closure of the other.
        observations=[]
        for side,api in reversed(attempted):
            try:
                api.close(role)
                observations.append({'stage':'close','side':side,'ok':True})
            except BaseException as exc:
                errors.append(exc);observations.append({'stage':'close','side':side,'ok':False,'error_type':type(exc).__name__})
        for side,api in (('edge',edge),('origin',origin)):
            try:
                api.verify_closed(role)
                observations.append({'stage':'verify','side':side,'ok':True})
            except BaseException as exc:
                errors.append(exc);observations.append({'stage':'verify','side':side,'ok':False,'error_type':type(exc).__name__})
        # Receipt failures cannot interrupt cleanup or readback.
        for row in observations:
            record(row)
        if errors:raise RuntimeError('PREVIEW_CLOSURE_OR_BASELINE_UNVERIFIED') from errors[0]
    return result
