"""Disabled deployment baseline; no provider operation."""
from prepare import NAMES
ORDER=('backend','issuer','resource')
def deploy(api,manifest,forms):return {'classification':'UNIMPLEMENTED','authority':'NONE','production_admission':False}
