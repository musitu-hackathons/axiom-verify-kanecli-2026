"""Independent approval and owner authorization are distinct; GET-only preflight."""
import re
from backend_recovery import OWNER,REPO,BRANCH
from rollback_baseline import need
REVIEWER=362307020
def approved_merge(pr,reviews,n,head,merge,branch,owner_activation=False):
    need(type(n) is int and n>=45 and all(isinstance(v,str) and re.fullmatch('[a-f0-9]{40}',v) for v in (head,merge)))
    need(pr['number']==n and pr['merged'] is True and pr['merge_commit_sha']==merge and pr['head']['sha']==head and pr['head']['ref']==branch and pr['head']['repo']['id']==REPO and pr['base']['ref']==BRANCH and pr['base']['repo']['id']==REPO)
    need(pr['merged_by']['id']==OWNER or (owner_activation is True and pr['merged_by']['id']==REVIEWER))
    need(isinstance(reviews,list) and len(reviews)<100)
    relevant=[r for r in reviews if r['user']['id']==REVIEWER and r['state']!='COMMENTED']
    need(relevant and relevant[-1]['state']=='APPROVED' and relevant[-1]['commit_id']==head)
