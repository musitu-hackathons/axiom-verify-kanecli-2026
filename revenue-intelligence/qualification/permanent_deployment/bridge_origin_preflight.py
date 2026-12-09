"""GET-only fresh permanent origin/backend baseline; no bridge activation."""
from rollback_baseline import capture
def inspect(api,forms,expected):
    return capture(api,forms)
