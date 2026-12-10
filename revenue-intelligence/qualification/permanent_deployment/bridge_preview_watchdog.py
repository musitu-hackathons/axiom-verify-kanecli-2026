"""One-side closure watchdog contract; no live activation."""
def validate_lease(lease,now,run_id):
    return None
def watch(api,lease,run_id,clock,sleep,record):
    return None
class CloseOnly:
    def __init__(self,*args):pass
    def close(self):return None
