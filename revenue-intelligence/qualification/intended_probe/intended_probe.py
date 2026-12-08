"""One isolated deny-all create-only probe. No CLI, credential acquisition or deployment authority."""
import re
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

class Provider:
    def __init__(self,account,token,name,*,opener=None):pass
    def absent(self,name):pass
    def upload(self,name,marker):pass
    def verify(self,name,marker):pass
    def close(self,name):pass
