"""Scoped origin stage candidate. Not an activation workflow."""
def qualification_plan(role,forms,scope,sources):
    return {}
def plan_digest(plan):
    return ''
def stage_closed(api,role,forms,scope,sources,expected_digest,clock,record):
    return None
class StageProvider:
    def __init__(self,*args):pass
    def create(self,plan):return None
