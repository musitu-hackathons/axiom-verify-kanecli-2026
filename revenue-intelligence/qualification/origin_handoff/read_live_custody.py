"""Read authenticated GitHub evidence, never Cloudflare. Observed pins only until independent review."""
import json,os,pathlib,urllib.request,urllib.error
from urllib.parse import urlsplit
from custody_provenance import verify_receipt
from origin_handoff import verify_handoff
import io,zipfile

ROOT='https://api.github.com/repos/evansmusitu/mft-axiom-build/actions/'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def main():
    path=pathlib.Path(__file__).resolve().parent/'LIVE-CUSTODY-OBSERVED.json'
    receipt=json.loads(path.read_text())
    assert receipt['run_id']==47934146182 and receipt['artifact_id']==16109584375
    token=os.environ['GH_TOKEN']
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def get(suffix,archive=False):
        req=urllib.request.Request(ROOT+suffix,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
        try:
            with op.open(req,timeout=20) as r:
                assert r.status==200
                data=r.read(1000001)
        except urllib.error.HTTPError as e:
            try:
                if not archive or e.code!=302:
                    print('GITHUB_METADATA_HTTP='+str(e.code),flush=True)
                    raise ValueError('GITHUB_RECEIPT_READ_FAILED') from None
                loc=e.headers.get('Location','')
                u=urlsplit(loc)
                assert u.scheme=='https' and u.hostname and not u.username and not u.password and not u.port
                assert any(u.hostname.endswith(s) for s in ('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com'))
            finally:e.close()
            # Never transmit GitHub credentials to artifact storage.
            with op.open(urllib.request.Request(loc),timeout=30) as r:
                assert r.status==200
                data=r.read(32769)
        assert len(data)<= (32768 if archive else 1000000)
        return data if archive else json.loads(data)
    rid,aid=receipt['run_id'],receipt['artifact_id']
    run=get('runs/'+str(rid))
    jobs=get('runs/'+str(rid)+'/attempts/1/jobs?per_page=100')
    artifact=get('artifacts/'+str(aid))
    raw=get('artifacts/'+str(aid)+'/zip',archive=True)
    verified=verify_receipt(run,jobs,artifact,raw,receipt)
    assert verified['authority']=='NONE' and verified['deployable'] is False
    with zipfile.ZipFile(io.BytesIO(raw)) as z:manifest=z.read('PUBLIC-KEY-HANDOFF.json')
    plan=verify_handoff(manifest,receipt['manifest_sha256'],receipt['role_pins'])
    assert plan['authority']=='NONE' and plan['deployable'] is False
    assert all(not v['workers_dev'] and not v['previews_enabled'] for v in plan['origins'].values())
    output={'classification':'OBSERVED_PUBLIC_CUSTODY_NOT_DEPLOYMENT_AUTHORITY','receipt':receipt,'disabled_preflight':plan,'independent_pin_approval':False}
    p=pathlib.Path(os.environ['RUNNER_TEMP'])/'observed-live-custody.json'
    p.write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
    print('AUTHENTICATED_GITHUB_PUBLIC_CUSTODY_RECEIPT_PASS')
    print('DISABLED_ORIGIN_PREFLIGHT_PASS_INDEPENDENT_PIN_APPROVAL_REQUIRED')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('LIVE_CUSTODY_RECEIPT_FAILURE_TYPE='+type(e).__name__,flush=True)
        raise SystemExit(1)
