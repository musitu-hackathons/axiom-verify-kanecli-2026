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

class Provider:
    def __init__(self,*args,**kwargs):pass
    def create(self,*args):return {}
    def close(self,*args):pass
def binding_match(*args):return False
def sqlite_match(*args):return False
