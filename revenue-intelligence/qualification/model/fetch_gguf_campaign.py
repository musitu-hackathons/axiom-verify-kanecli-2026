"""Retrieve only the exact successful campaign's artifacts and verify provider digests."""
import hashlib,json,os,re,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlsplit
REPO='musitu-hackathons/axiom-verify-kanecli-2026'
RUN=47678310185
HEAD='455ed05ba1f4d514fd0a5723b2b5e634fafc981c'
BASE='https://api.github.com/repos/'+REPO
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def read(url,*,authenticated,limit):
    headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'} if authenticated else {}
    if authenticated:
        u=urlsplit(url)
        assert u.scheme=='https' and u.netloc=='api.github.com' and u.path.startswith('/repos/'+REPO+'/actions/')
        headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    try:
        with op.open(urllib.request.Request(url,headers=headers),timeout=30) as r:data=r.read(limit+1)
    except urllib.error.HTTPError as e:
        if not authenticated or e.code not in (301,302,303,307,308):raise
        loc=e.headers.get('Location','');u=urlsplit(loc)
        assert u.scheme=='https' and u.hostname and not u.username and not u.password and u.port in (None,443)
        assert u.hostname.endswith(('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com'))
        return read(loc,authenticated=False,limit=limit)
    assert len(data)<=limit,'response too large'
    return data
def get(path):return json.loads(read(BASE+path,authenticated=True,limit=2_000_000))
def main():
    # Bounded readiness check. No retry of model execution and no writes to source.
    for _ in range(12):
        r=get('/actions/runs/'+str(RUN))
        assert r['id']==RUN and r['head_sha']==HEAD and r['event']=='push' and r['head_branch']=='engineering/revenue-intelligence-v2'
        assert r['repository']['full_name']==REPO
        if r['status']=='completed':break
        time.sleep(10)
    else:raise RuntimeError('CAMPAIGN_NOT_YET_COMPLETE')
    assert r['conclusion']=='success','CAMPAIGN_NOT_SUCCESSFUL'
    a=get('/actions/runs/'+str(RUN)+'/artifacts?per_page=100')
    expected={'revenue-gguf-shard-'+str(i) for i in range(20)}
    assert a['total_count']==20 and len(a['artifacts'])==20 and {x['name'] for x in a['artifacts']}==expected
    out=Path(os.environ['RUNNER_TEMP'])/'campaign-shards';out.mkdir(exist_ok=False)
    records=[]
    for x in sorted(a['artifacts'],key=lambda x:int(x['name'].rsplit('-',1)[1])):
        assert not x['expired'] and type(x['id']) is int and 0<x['size_in_bytes']<=10_000_000
        assert re.fullmatch(r'sha256:[0-9a-f]{64}',x['digest'])
        assert x['archive_download_url']==BASE+'/actions/artifacts/'+str(x['id'])+'/zip'
        data=read(x['archive_download_url'],authenticated=True,limit=10_000_000)
        digest=hashlib.sha256(data).hexdigest()
        assert len(data)==x['size_in_bytes'] and 'sha256:'+digest==x['digest'],'provider artifact digest mismatch'
        p=out/('shard-'+x['name'].rsplit('-',1)[1]+'.zip');p.write_bytes(data)
        records.append({'id':x['id'],'name':x['name'],'sha256':digest,'size':len(data)})
    (out/'artifact-inventory.json').write_text(json.dumps({'run':RUN,'head':HEAD,'artifacts':records},indent=2)+'\n')
    print('EXACT_CAMPAIGN_ARTIFACTS_VERIFIED=20')
if __name__=='__main__':main()
