"""Fail-closed RFC 7662 resource policy. The issuer transport is not an OAuth server.
Every request needs fresh authenticated introspection; never trust a caller's tenant.
"""
import re
from dataclasses import dataclass
from types import MappingProxyType
from urllib.parse import urlsplit

SCOPE='revenue.review'
IDENT=re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
BEARER=re.compile(r'Bearer ([A-Za-z0-9._~+/-]{1,8192}={0,8})\Z',re.ASCII)

def https_url(value):
    if not isinstance(value,str) or not 1<=len(value)<=2048 or any(ord(c)<=32 or ord(c)>=127 for c in value):raise ValueError('invalid HTTPS URL')
    u=urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.port not in (None,443):raise ValueError('invalid HTTPS URL')
    return value

def opaque(value):
    return isinstance(value,str) and 0<len(value)<=512 and all(32<ord(c)<127 for c in value)

def identifier(value):return isinstance(value,str) and IDENT.fullmatch(value) is not None

@dataclass(frozen=True,slots=True)
class Principal:
    subject:str
    tenant:str
    stream:str

class ResourcePolicy:
    def __init__(self,config):
        if not isinstance(config,dict) or set(config)!={'issuer','resource','clients','subjects','tenants'}:raise ValueError('invalid policy fields')
        self.issuer=https_url(config['issuer']);self.resource=https_url(config['resource'])
        clients,subjects,tenants=config['clients'],config['subjects'],config['tenants']
        if not isinstance(clients,list) or not clients or not all(opaque(c) for c in clients) or len(set(clients))!=len(clients):raise ValueError('invalid clients')
        if not isinstance(tenants,dict) or not tenants or not all(identifier(k) and identifier(v) for k,v in tenants.items()) or len(set(tenants.values()))!=len(tenants):raise ValueError('invalid tenants')
        if not isinstance(subjects,dict) or not subjects or not all(opaque(k) and isinstance(v,str) and v in tenants for k,v in subjects.items()):raise ValueError('invalid membership')
        self.clients=frozenset(clients);self.subjects=MappingProxyType(dict(subjects));self.tenants=MappingProxyType(dict(tenants))
    def metadata(self):
        return {'resource':self.resource,'authorization_servers':[self.issuer],'scopes_supported':[SCOPE],'bearer_methods_supported':['header']}
    async def authorize(self,header,introspect,now):
        if not isinstance(header,str) or len(header)>8207 or type(now) is not int or now<0:return None
        match=BEARER.fullmatch(header)
        if not match:return None
        try:
            claim=await introspect(match.group(1))
            if not isinstance(claim,dict) or claim.get('active') is not True:return None
            if claim.get('iss')!=self.issuer or claim.get('aud') not in (self.resource,[self.resource]):return None
            if not isinstance(claim.get('token_type'),str) or claim['token_type'].lower()!='bearer':return None
            if not opaque(claim.get('client_id')) or claim['client_id'] not in self.clients:return None
            if not opaque(claim.get('sub')) or claim['sub'] not in self.subjects:return None
            if not isinstance(claim.get('scope'),str) or SCOPE not in claim['scope'].split(' '):return None
            exp,iat,nbf=claim.get('exp'),claim.get('iat'),claim.get('nbf',now)
            if any(type(x) is not int for x in (exp,iat,nbf)) or not 0<=iat<=now<exp or not 0<=nbf<=now or exp-iat>3600:return None
            tenant=self.subjects[claim['sub']]
            return Principal(claim['sub'],tenant,self.tenants[tenant])
        except Exception:return None
    def permits(self,principal,envelope):
        return (isinstance(principal,Principal) and self.subjects.get(principal.subject)==principal.tenant and self.tenants.get(principal.tenant)==principal.stream and isinstance(envelope,dict) and isinstance(envelope.get('document'),dict) and envelope['document'].get('stream')==principal.stream)
    async def route(self,principal,envelope,review):
        if not self.permits(principal,envelope):return {'status':'HOLD','reason':'TENANT_STREAM_MISMATCH','authority':'NONE'}
        return await review(principal.tenant,principal.stream,envelope)
