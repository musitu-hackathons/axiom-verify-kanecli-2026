"""Fixed GET-only Cloudflare transport; no mutation or activation authority."""
import json,re,urllib.request
from prepare import NoRedirect
from probe_receipt import unique
from rollback_baseline import uuid
def need(ok):
    if not ok:raise ValueError('BRIDGE_TRANSPORT_UNVERIFIED')
class Provider:
    def __init__(self,account,token,side,role,opener=None):
        need(isinstance(account,str) and re.fullmatch('[a-f0-9]{32}',account) and isinstance(token,str) and re.fullmatch('[A-Za-z0-9_-]{20,256}',token))
        need(side in ('origin','edge') and role in ('issuer','resource'))
        self._base='https://api.cloudflare.com/client/v4/accounts/'+account+'/workers'
        self._name='musitu-revenue-v2-'+role+'-'+side
        self._token=token
        self._open=opener if opener is not None else urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open
    def call(self,kind,*,vid=None,page=None,plan=None):
        need(plan is None and kind in ('ingress','deployments','history','detail'))
        script='/scripts/'+self._name
        version='/workers/'+self._name+'/versions'
        if kind=='history':
            need(vid is None and type(page) is int and page in (1,2))
            path=version+'?page='+str(page)+'&per_page=100'
        elif kind=='detail':
            need(page is None and uuid(vid))
            path=version+'/'+vid+'?include=modules'
        else:
            need(vid is None and page is None)
            path=script+('/subdomain' if kind=='ingress' else '/deployments')
        req=urllib.request.Request(self._base+path,method='GET',headers={'Authorization':'Bearer '+self._token,'Accept':'application/json'})
        with self._open(req,timeout=20) as r:
            need(r.status==200);raw=r.read(2000001)
        need(len(raw)<=2000000);d=json.loads(raw,object_pairs_hook=unique)
        need(isinstance(d,dict) and d.get('success') is True and d.get('errors') in ([],None) and 'result' in d)
        info=d.get('result_info') or {};need(isinstance(info,dict))
        return d['result'],info
