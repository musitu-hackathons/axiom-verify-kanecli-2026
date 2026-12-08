"""One isolated deny-all create-only probe. No CLI, credential acquisition or deployment authority."""
import json,re,secrets,urllib.error,urllib.request
class ConditionalConflict(RuntimeError):pass
def qualify(api,name,marker):
    if not isinstance(name,str) or re.fullmatch(r'musitu-revenue-v2-create-probe-[a-f0-9]{24}',name) is None or not isinstance(marker,str) or re.fullmatch(r'[a-f0-9]{48}',marker) is None:
        raise ValueError('PROBE_IDENTITY_INVALID')
    second=marker+'-collision'
    api.absent(name)
    try:
        api.upload(name,marker)
    except Exception:
        # An ambiguous first write never grants ownership. Only close our proven marker.
        api.verify(name,marker)
        api.close(name)
        raise
    api.verify(name,marker)
    api.close(name)
    try:
        api.upload(name,second)
    except ConditionalConflict:
        api.verify(name,marker)
        api.close(name)
        return {'classification':'CREATE_ONLY_PRECONDITION_VERIFIED','authority':'NONE','deployable':False,'production_admission':False,'ingress_closed':True}
    except Exception:
        try:api.verify(name,marker)
        except Exception:api.verify(name,second)
        api.close(name)
        raise
    else:
        api.verify(name,second)
        api.close(name)
        raise RuntimeError('CREATE_ONLY_UNVERIFIED')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Provider:
    """Only the isolated probe; no arbitrary scripts, routes, secrets or deletion."""
    def __init__(self,account,token,name,*,opener=None):
        if not isinstance(account,str) or re.fullmatch(r'[a-fA-F0-9]{32}',account) is None or not isinstance(token,str) or re.fullmatch(r'[A-Za-z0-9_-]{20,256}',token) is None or not isinstance(name,str) or re.fullmatch(r'musitu-revenue-v2-create-probe-[a-f0-9]{24}',name) is None:
            raise ValueError('PROBE_CONFIGURATION_INVALID')
        self.name=name
        self.url='https://api.cloudflare.com/client/v4/accounts/'+account+'/workers/scripts/'+name
        self.token=token
        self.op=opener if opener is not None else urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def _call(self,name,suffix,method,body=None,ctype='application/json',absent=False):
        if name!=self.name or (suffix,method) not in (('/settings','GET'),('','PUT'),('/subdomain','POST'),('/subdomain','GET')):
            raise ValueError('PROBE_OPERATION_INVALID')
        headers={'Authorization':'Bearer '+self.token,'Content-Type':ctype,'Accept':'application/json'}
        if method=='PUT':headers['If-None-Match']='*'
        req=urllib.request.Request(self.url+suffix,data=body,method=method,headers=headers)
        try:
            with self.op.open(req,timeout=20) as r:status,raw=r.status,r.read(2000001)
        except urllib.error.HTTPError as e:
            try:status,raw=e.code,e.read(2000001)
            finally:e.close()
        except OSError:raise RuntimeError('PROBE_TRANSPORT_UNVERIFIED') from None
        try:
            if len(raw)>2000000:raise ValueError()
            d=json.loads(raw)
            if not isinstance(d,dict):raise ValueError()
            errors=d.get('errors')
            if not isinstance(errors,list) or len(errors)>100 or not all(isinstance(x,dict) and type(x.get('code')) is int and 0<=x['code']<=1000000000 for x in errors):raise ValueError()
            codes=[x['code'] for x in errors]
        except (ValueError,TypeError,UnicodeError):raise RuntimeError('PROBE_ENVELOPE_UNVERIFIED') from None
        print('INTENDED_PROBE_HTTP='+str(status)+' CODES='+str(codes),flush=True)
        if absent:
            if status==404 and d.get('success') is False and codes==[10007] and d.get('result') is None:return None
            raise RuntimeError('PROBE_NAME_OCCUPIED_OR_UNVERIFIED')
        if method=='PUT' and status==412 and d.get('success') is False and codes==[10018]:raise ConditionalConflict('CREATE_ONLY_CONFLICT')
        if status!=200 or d.get('success') is not True or codes or not isinstance(d.get('result'),dict):raise RuntimeError('PROBE_PROVIDER_UNVERIFIED')
        return d['result']
    def absent(self,name):return self._call(name,'/settings','GET',absent=True)
    def upload(self,name,marker):
        if name!=self.name or not isinstance(marker,str) or re.fullmatch(r'[a-f0-9]{48}(-collision)?',marker) is None:raise ValueError('PROBE_IDENTITY_INVALID')
        meta={'main_module':'probe.mjs','compatibility_date':'2026-09-04','bindings':[{'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':marker}]}
        boundary='musitu-'+secrets.token_hex(24)
        def part(n,ctype,b,filename=None):
            head='--'+boundary+'\r\nContent-Disposition: form-data; name="'+n+'"'
            if filename:head+='; filename="'+filename+'"'
            return (head+'\r\nContent-Type: '+ctype+'\r\n\r\n').encode()+b+b'\r\n'
        body=part('metadata','application/json',json.dumps(meta).encode())+part('probe.mjs','application/javascript+module',b'export default {fetch(){return new Response(null,{status:503})}};','probe.mjs')+('--'+boundary+'--\r\n').encode()
        self._call(name,'','PUT',body,'multipart/form-data; boundary='+boundary)
    def verify(self,name,marker):
        row={'name':'PROBE_CUSTODY_MARKER','type':'plain_text','text':marker}
        if self._call(name,'/settings','GET').get('bindings')!=[row]:raise RuntimeError('PROBE_MARKER_UNVERIFIED')
    def close(self,name):
        self._call(name,'/subdomain','POST',json.dumps({'enabled':False,'previews_enabled':False}).encode())
        v=self._call(name,'/subdomain','GET')
        if v.get('enabled') is not False or v.get('previews_enabled') is not False:raise RuntimeError('PROBE_INGRESS_CLOSURE_UNVERIFIED')
