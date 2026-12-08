"""Red baseline. No credentials or provider operations."""
ACTIVATION_PATH='revenue-intelligence/qualification/intended_probe/ACTIVATE-ONCE.json'
REPO=1464287806
OWNER=285482095
REVIEWER=362307020
BRANCH='engineering/revenue-intelligence-v2'
MANUAL='OWNER_ATTESTED_FREE_MANUAL_PROBE_ONLY'
def activation(*args):return {}
def reviewed(*args):return False
def fresh(*args):return {'classification':'UNIMPLEMENTED','machine_plan':'UNKNOWN','authority':'NONE','deployable':False}
