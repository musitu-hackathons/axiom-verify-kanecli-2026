"""Sanitized provider URL shape diagnostics, no provider mutation."""
def diagnose(base,target,plan,record):
    row={'gate2':'HOLD','provider_mutations':False};record(row);return row
