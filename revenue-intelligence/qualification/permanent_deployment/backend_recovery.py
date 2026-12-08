"""Read-only backend recovery baseline. No provider writes."""
def namespace_inventory(fetch):return []
def read_only_request(req):return False
