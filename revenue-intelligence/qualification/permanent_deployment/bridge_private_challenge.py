"""One-use private process challenge. Callers authenticate both live arms and
the exact staged candidate before invoking. No mutation/activation authority.
"""
import hashlib,json,secrets,urllib.request
from prepare import PINS,NoRedirect
from bridge_version_plan import canonical
from rollback_baseline import uuid
from probe_receipt import unique

def need(ok):
    if not ok:raise ValueError('PRIVATE_CHALLENGE_UNVERIFIED')

class Challenge:
    __slots__=('_raw','_scope','_used')
    def __init__(self,role,not_before,expires):
        need(role in ('issuer','resource') and type(not_before) is int and type(expires) is int and 1000000000<=not_before<expires<10000000000 and expires-not_before<=300)
        self._raw=secrets.token_hex(32)
        self._scope={'role':role,'public_pin':PINS[role],'challenge_sha256':hashlib.sha256(self._raw.encode()).hexdigest(),'not_before':not_before,'expires':expires}
        self._used=False
    def __repr__(self):return '<PrivateChallenge redacted>'
    def __reduce__(self):raise TypeError('private challenge cannot be serialized')
    def public_scope(self):return dict(self._scope)
    def probe(self,edge,arms,clock,transport=None):
        s=self._scope;role=s['role']
        def fresh():
            n=clock();need(type(n) is int and s['not_before']<=n<s['expires'])
        need(not self._used and self._raw is not None and isinstance(edge,dict) and edge.get('classification')=='EDGE_CANDIDATE_STAGED_CLOSED' and edge.get('authority')=='NONE' and edge.get('production_admission') is False and edge.get('ingress_closed') is True and edge.get('role')==role and edge.get('scope')==s)
        v=edge.get('candidate_version');need(uuid(v))
        url='https://'+v[:8]+'-musitu-revenue-v2-'+role+'-edge.mft-education-nexus-93f395f5.workers.dev'
        need(edge.get('preview_url')==url)
        need(isinstance(arms,list) and len(arms)==2 and all(isinstance(a,dict) for a in arms))
        digest=hashlib.sha256(canonical(s).encode()).hexdigest()
        need({a.get('side') for a in arms}=={'origin','edge'})
        for a in arms:
            need(set(a)=={'side','role','watchdog_run_id','artifact_id','scope_sha256','expires','authority'} and a['role']==role and a['scope_sha256']==digest and a['expires']==s['expires'] and a['authority']=='NONE' and all(type(a[k]) is int and a[k]>0 for k in ('watchdog_run_id','artifact_id')))
        need(len({a['watchdog_run_id'] for a in arms})==2 and len({a['artifact_id'] for a in arms})==2)
        fresh()
        op=transport or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open
        self._used=True
        raw=self._raw;self._raw=None
        try:
            req=urllib.request.Request(url+'/__musitu_bridge_probe',method='GET',headers={'X-Musitu-Probe':raw,'Accept':'application/json','Cache-Control':'no-store'})
            with op(req,timeout=12) as res:
                need(res.status==200 and res.headers.get('Content-Type')=='application/json')
                data=res.read(513)
            need(len(data)<=512)
            result=json.loads(data,object_pairs_hook=unique)
            expected={'classification':'SIGNED_TRANSPORT_QUALIFICATION_ONLY','role':role,'first':200 if role=='issuer' else 503,'second':200 if role=='issuer' else 503,'replay':403,'tamper':403,'unsigned':403,'production_admission':False}
            need(result==expected and result['production_admission'] is False and all(type(result[k]) is int for k in ('first','second','replay','tamper','unsigned')))
            fresh()
            return expected
        except Exception:
            # Provider/transport errors can contain request headers. Never propagate
            # their text or attach them to a public receipt; never retry a probe.
            raise ValueError('PRIVATE_CHALLENGE_PROBE_UNVERIFIED') from None
        finally:
            del raw
