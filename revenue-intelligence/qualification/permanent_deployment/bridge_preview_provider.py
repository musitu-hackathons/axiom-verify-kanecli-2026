"""Exact candidate version readback. No provider access or activation authority."""
import base64
from rollback_baseline import uuid
from disabled_deploy import binding_match
from prepare import NAMES
def need(ok):
    if not ok:raise ValueError('BRIDGE_PREVIEW_READBACK_UNVERIFIED')
def indexed(rows):
    need(isinstance(rows,list) and all(isinstance(r,dict) and isinstance(r.get('name'),str) and r['name'] for r in rows))
    out={r['name']:r for r in rows};need(len(out)==len(rows));return out
def modules(rows):
    out={}
    for n,r in indexed(rows).items():
        need(r.get('content_type')=='application/javascript+module' and isinstance(r.get('content_base64'),str))
        try:b=base64.b64decode(r['content_base64'],validate=True)
        except (ValueError,TypeError):raise ValueError('BRIDGE_MODULE_ENCODING_UNVERIFIED') from None
        need(base64.b64encode(b).decode()==r['content_base64']);out[n]=b
    return out
def version_matches(detail,plan,vid):
    need(uuid(vid) and detail.get('id')==vid and detail.get('main_module')==plan['main_module'] and detail.get('compatibility_date')==plan['compatibility_date']=='2026-09-04' and detail.get('compatibility_flags',[])==[])
    need(modules(detail.get('modules'))==modules(plan['modules']))
    want,actual=indexed(plan['bindings']),indexed(detail.get('bindings'));need(set(want)==set(actual))
    for n,w in want.items():
        a=actual[n]
        if w.get('type')=='inherit':
            need(n=='BRIDGE_SIGNING_PKCS8_B64' and set(w)=={'name','type','version_id'} and uuid(w['version_id']) and a=={'name':n,'type':'secret_text'})
        else:
            need(w.get('type') in ('plain_text','d1','service') and binding_match([w],[a],''))
    return True
def expected_version_locator(detail,role,side,vid):
    need(isinstance(detail,dict) and role in ('issuer','resource') and side in ('origin','edge') and uuid(vid) and detail.get('id')==vid)
    suffix='mft-education-nexus-93f395f5' if side=='edge' else 'musitu-revenue-intelligence'
    return 'https://'+vid[:8]+'-musitu-revenue-v2-'+role+'-'+side+'.'+suffix+'.workers.dev'

def closed_preview_locator(detail,role,side,vid):
    """Planned locator only. Caller must separately verify closed ingress,
    exact history/pointer and candidate identity. Never establishes routability."""
    expected=expected_version_locator(detail,role,side,vid)
    need(detail.get('urls') in ([],[expected]))
    return expected

def preview_url(detail,role,side,vid):
    """Strict provider-advertised version URL; required for actual opening."""
    expected=expected_version_locator(detail,role,side,vid)
    need(detail.get('urls')==[expected])
    return expected
