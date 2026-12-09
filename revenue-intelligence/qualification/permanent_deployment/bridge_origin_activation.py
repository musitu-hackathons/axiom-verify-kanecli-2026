"""Separate reviewer approval from owner execution authority for read-only preflight."""
from backend_recovery import owner_merged,OWNER,REPO,BRANCH
from rollback_baseline import need
REVIEWER=362307020
def approved_merge(pr,reviews,n,head,merge,branch,owner_activation=False):
    need(owner_merged(pr,n,head,merge,branch))
    relevant=[r for r in reviews if r['user']['id']==REVIEWER and r['state']!='COMMENTED']
    need(relevant and relevant[-1]['state']=='APPROVED' and relevant[-1]['commit_id']==head)
