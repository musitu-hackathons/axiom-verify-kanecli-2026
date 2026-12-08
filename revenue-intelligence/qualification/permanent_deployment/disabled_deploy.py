"""Permanent disabled-first deployment sequence; caller must separately authenticate authority."""
from prepare import NAMES,sha,parse_form
ORDER=('backend','issuer','resource')
def need(ok):
    if not ok:raise ValueError('PERMANENT_DISABLED_DEPLOYMENT_UNVERIFIED')
def deploy(api,manifest,forms):
    need(manifest['classification']=='EXACT_THREE_PERMANENT_FIRST_CREATE_FORMS_NONDEPLOYABLE' and manifest['authority']=='NONE' and manifest['production_admission'] is False and manifest['deployable'] is False and manifest['provider_mutations'] is False)
    need(manifest['order']==list(ORDER) and set(forms)==set(manifest['workers'])==set(ORDER))
    for role in ORDER:
        raw,ct=forms[role];m=manifest['workers'][role]
        need(m['worker']==NAMES[role] and m['bytes']==len(raw) and m['sha256']==sha(raw) and m['content_type']==ct and m['required_ingress']=={'enabled':False,'previews_enabled':False})
        parse_form(raw,ct)
    api.preflight()
    for role in ORDER:api.absent(role)
    receipts={}
    for role in ORDER:
        raw,ct=forms[role]
        api.absent(role)
        created=api.create(role,raw,ct)
        # Close only a proven creation, never adopt or retry an ambiguous upload.
        api.close(role,created)
        r=api.verify(role,created,raw,ct)
        if r.get('verified') is not True or r.get('ingress_closed') is not True:raise RuntimeError('PERMANENT_READBACK_UNVERIFIED')
        receipts[role]=r
    return {'classification':'PERMANENT_DISABLED_PROVIDER_CREATION_VERIFIED','authority':'NONE','production_admission':False,'deployable':False,'workers':receipts}

import json,re,urllib.error,urllib.request
from email import policy
from email.parser import BytesParser
from prepare import NoRedirect

def binding_match(want,rows,name):
    if not isinstance(want,list) or not isinstance(rows,list) or len(rows)!=len(want):return False
    if not all(isinstance(r,dict) and isinstance(r.get('name'),str) for r in want+rows):return False
    expected={r['name']:r for r in want};actual={r['name']:r for r in rows}
    if len(expected)!=len(want) or len(actual)!=len(rows) or set(expected)!=set(actual):return False
    for n,w in expected.items():
        a=actual[n];typ=w['type']
        if a.get('type')!=typ:return False
        if typ=='plain_text':
            if a!=w:return False
        elif typ=='d1':
            ids=[a[k] for k in ('id','database_id') if k in a]
            if not ids or any(v!=w['id'] for v in ids) or set(a)-{'name','type','id','database_id'}:return False
        elif typ=='service':
            if a.get('service')!=w['service'] or a.get('environment','production')!='production' or a.get('entrypoint') not in (None,'default') or set(a)-{'name','type','service','environment','entrypoint'}:return False
        elif typ=='durable_object_namespace':
            if a.get('class_name')!=w['class_name'] or a.get('script_name',name)!=name or a.get('environment','production')!='production' or not isinstance(a.get('namespace_id'),str) or not a['namespace_id'] or set(a)-{'name','type','class_name','script_name','environment','namespace_id'}:return False
        else:return False
    return True

def sqlite_match(entry,bindings,rows):
    if not isinstance(entry,dict) or entry.get('id')!=NAMES['backend'] or entry.get('migration_tag')!='v1' or not isinstance(rows,list):return False
    exports=entry.get('exports')
    export=exports.get('TenantReviewState',{}) if isinstance(exports,dict) else None
    explicit_export=isinstance(export,dict) and export.get('type')=='durable-object' and export.get('storage')=='sqlite' and export.get('state','created')=='created'
    if exports is not None and not explicit_export:return False
    if not binding_match([{'name':'REVIEW_STATE','type':'durable_object_namespace','class_name':'TenantReviewState'}],bindings,NAMES['backend']):return False
    candidates=[r for r in rows if isinstance(r,dict) and r.get('script')==NAMES['backend'] and r.get('class')=='TenantReviewState']
    return len(candidates)==1 and candidates[0].get('id')==bindings[0]['namespace_id'] and candidates[0].get('use_sqlite',explicit_export) is True

class Provider:
    """Only exact supplied first-create forms, fixed three names, and closed ingress operations.
    Caller must authenticate authority and pinned forms before construction.
    """
    def __init__(self,account,token,forms,preflight,*,opener=None):
        need(isinstance(account,str) and re.fullmatch(r'[a-fA-F0-9]{32}',account) and isinstance(token,str) and re.fullmatch(r'[A-Za-z0-9_-]{20,256}',token))
        need(set(forms)==set(ORDER) and callable(preflight))
        self._forms=dict(forms);self._preflight=preflight;self._token=token
        self._base='https://api.cloudflare.com/client/v4/accounts/'+account+'/workers'
        self._op=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def preflight(self):self._preflight()
    def _request(self,role,kind,body=None,ctype='application/json'):
        if kind=='inventory' and role is None:method,path='GET','/scripts'
        elif kind=='namespaces' and role=='backend':method,path='GET','/durable_objects/namespaces?page=1&per_page=100'
        else:
            need(role in ORDER and kind in ('absent','settings','create','close','ingress','content'))
            method,suffix={'absent':('GET','/settings'),'settings':('GET','/settings'),'create':('PUT',''),'close':('POST','/subdomain'),'ingress':('GET','/subdomain'),'content':('GET','/content/v2')}[kind]
            path='/scripts/'+NAMES[role]+suffix
        headers={'Authorization':'Bearer '+self._token,'Content-Type':ctype,'Accept':'application/json'}
        if kind=='content':headers['Accept']='multipart/form-data'
        if kind=='create':headers['If-None-Match']='*'
        req=urllib.request.Request(self._base+path,data=body,headers=headers,method=method)
        response_type=''
        try:
            with self._op.open(req,timeout=30) as r:
                status=r.status;raw=r.read(2000001)
                if kind=='content':response_type=r.headers.get('Content-Type','')
        except urllib.error.HTTPError as e:
            try:status=e.code;raw=e.read(2000001)
            finally:e.close()
        except OSError:raise RuntimeError('PERMANENT_TRANSPORT_AMBIGUOUS') from None
        if len(raw)>2000000:raise RuntimeError('PERMANENT_RESPONSE_BOUND')
        if kind=='content':
            if status!=200:raise RuntimeError('PERMANENT_CONTENT_READBACK_UNVERIFIED')
            return raw,response_type
        try:
            d=json.loads(raw);errors=d.get('errors')
            if kind=='namespaces' and errors is None and d.get('success') is True and status==200:errors=[]
            if not isinstance(errors,list) or len(errors)>100 or not all(isinstance(x,dict) and type(x.get('code')) is int and 0<=x['code']<=1000000000 for x in errors):raise ValueError()
            codes=[x['code'] for x in errors]
        except (ValueError,TypeError,AttributeError,UnicodeError):raise RuntimeError('PERMANENT_PROVIDER_ENVELOPE_UNVERIFIED') from None
        print('PERMANENT_PROVIDER_STAGE='+str(role)+':'+kind+' HTTP='+str(status)+' CODES='+str(codes),flush=True)
        if kind=='absent':
            if status==404 and d.get('success') is False and codes==[10007] and d.get('result') is None:return None
            raise RuntimeError('PERMANENT_NAME_OCCUPIED_OR_UNVERIFIED')
        if status!=200 or d.get('success') is not True or codes:raise RuntimeError('PERMANENT_PROVIDER_UNVERIFIED')
        result=d.get('result')
        if kind in ('inventory','namespaces'):
            info=d.get('result_info') or {}
            if not isinstance(result,list) or not isinstance(info,dict) or len(result)>100:raise RuntimeError('PERMANENT_INVENTORY_UNVERIFIED')
            if kind=='namespaces':
                if not (type(info.get('total_count')) is int and info['total_count']==len(result) and info.get('page',1)==1 and info.get('per_page',100)==100 and info.get('count',len(result))==len(result) and info.get('total_pages',1) in (0,1)):raise RuntimeError('PERMANENT_NAMESPACE_INVENTORY_INCOMPLETE')
            elif info.get('total_count') not in (None,len(result)) or info.get('total_pages',1)>1:raise RuntimeError('PERMANENT_WORKER_INVENTORY_INCOMPLETE')
        elif not isinstance(result,dict):raise RuntimeError('PERMANENT_PROVIDER_RESULT_UNVERIFIED')
        return result
    def absent(self,role):return self._request(role,'absent')
    def create(self,role,body,ctype):
        need(role in ORDER and self._forms[role]==(body,ctype))
        r=self._request(role,'create',body,ctype)
        if r.get('id')!=NAMES[role] or not isinstance(r.get('etag'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}',r['etag']):raise RuntimeError('PERMANENT_CREATE_IDENTITY_UNVERIFIED')
        return {'name':NAMES[role],'etag':r['etag']}
    def _identity(self,role,created):
        need(role in ORDER and created.get('name')==NAMES[role])
        rows=self._request(None,'inventory')
        found=[r for r in rows if isinstance(r,dict) and r.get('id')==NAMES[role]]
        if len(found)!=1 or found[0].get('etag')!=created.get('etag'):raise RuntimeError('PERMANENT_OWNERSHIP_UNVERIFIED')
        return found[0]
    def _closed(self,role):
        r=self._request(role,'ingress')
        if r.get('enabled') is not False or r.get('previews_enabled') is not False:raise RuntimeError('PERMANENT_INGRESS_UNVERIFIED')
    def close(self,role,created):
        self._identity(role,created)
        self._request(role,'close',b'{"enabled":false,"previews_enabled":false}')
        self._closed(role)
    def verify(self,role,created,body,ctype):
        need(self._forms[role]==(body,ctype))
        entry=self._identity(role,created)
        expected=parse_form(body,ctype);meta=json.loads(expected.pop('metadata')[1])
        s=self._request(role,'settings')
        if not binding_match(meta['bindings'],s.get('bindings'),NAMES[role]) or s.get('compatibility_date')!=meta['compatibility_date'] or s.get('compatibility_flags',[])!=meta.get('compatibility_flags',[]):raise RuntimeError('PERMANENT_SETTINGS_UNVERIFIED')
        if role=='backend' and not sqlite_match(entry,s['bindings'],self._request('backend','namespaces')):raise RuntimeError('PERMANENT_SQLITE_UNVERIFIED')
        raw,ct=self._request(role,'content')
        # Raw module download need not include upload metadata. All module bytes must match.
        if not isinstance(ct,str) or not re.fullmatch(r'multipart/form-data;\s*boundary="?[-A-Za-z0-9_]{10,100}"?',ct):raise RuntimeError('PERMANENT_CONTENT_TYPE_UNVERIFIED')
        msg=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+ct+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+raw)
        if not msg.is_multipart() or msg.defects:raise RuntimeError('PERMANENT_CONTENT_UNVERIFIED')
        parts={}
        for p in msg.iter_parts():
            n=p.get_param('name',header='content-disposition');v=p.get_payload(decode=True)
            if not isinstance(n,str) or n in parts or p.defects or not isinstance(v,bytes):raise RuntimeError('PERMANENT_CONTENT_UNVERIFIED')
            parts[n]=(p.get_content_type(),v)
        if 'metadata' in parts:
            if parts['metadata'][0]!='application/json' or json.loads(parts['metadata'][1])!=meta:raise RuntimeError('PERMANENT_CONTENT_METADATA_UNVERIFIED')
            del parts['metadata']
        if parts!=expected:raise RuntimeError('PERMANENT_MODULE_BYTES_UNVERIFIED')
        self._closed(role)
        self._identity(role,created)
        return {'verified':True,'ingress_closed':True,'worker':NAMES[role],'payload_sha256':sha(body),'module_count':len(expected),'sqlite_verified':role=='backend'}
