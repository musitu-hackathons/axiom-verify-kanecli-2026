"""GET-only fresh permanent origin/backend baseline; no bridge activation."""
import re
from prepare import NAMES,sha
from rollback_baseline import need

def inspect(api,forms,expected):
    need(set(forms)==set(expected)==set(NAMES))
    rows=api._request(None,'inventory')
    need(isinstance(rows,list) and all(isinstance(r,dict) and isinstance(r.get('id'),str) for r in rows))
    need(len({r['id'] for r in rows})==len(rows))
    result={}
    for role in NAMES:
        own=[x for x in rows if x['id']==NAMES[role]];need(len(own)==1)
        tag=own[0]['etag'];need(isinstance(tag,str) and re.fullmatch('[A-Za-z0-9_-]{16,256}',tag))
        old=expected[role]
        pointer={k:old[k] for k in ('deployment_id','version_id')}
        need(api.pointer(role)==pointer and sha(tag.encode())==old['etag_sha256'])
        r=api.verify(role,{'name':NAMES[role],'etag':tag},*forms[role])
        need(r['verified'] is True and r['ingress_closed'] is True and r['payload_sha256']==sha(forms[role][0])==old['payload_sha256'])
        need(r['module_count']==old['module_count'] and r['sqlite_verified'] is (role=='backend'))
        need(api.pointer(role)==pointer)
        result[role]={**pointer,'etag_sha256':sha(tag.encode()),'payload_sha256':r['payload_sha256'],'module_count':r['module_count'],'ingress_closed':True}
    for role,row in result.items():need(api.pointer(role)=={k:row[k] for k in ('deployment_id','version_id')})
    need(result==expected)
    return result
