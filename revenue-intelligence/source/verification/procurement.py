"""Read-only OCDS candidate extraction. No crawler, no supplier enrollment.
Original implementation based on OCDS 1.1 field semantics; no upstream code copied.
Requires a compiled release, not arbitrary release merging. Never classifies funding.
"""
from evidence import stamp, money, key, url_ok, currency
from decimal import Decimal


def extract(release, source, as_of):
    out={'status':'HOLD','reason':[], 'candidate':None}
    def stop(reason, status='HOLD'):
        out['reason'].append(reason);out['status']=status;return out
    try:
        now=stamp(as_of)
        if not isinstance(release,dict) or not url_ok(source): return stop('INVALID_SOURCE')
        if not key(release.get('ocid')) or not key(release.get('id')): return stop('MISSING_RELEASE_ID')
        if stamp(release['date'])>now: return stop('FUTURE_RELEASE')
        if release.get('tag')!=['compiled']: return stop('COMPILED_RELEASE_REQUIRED')
        t=release.get('tender'); b=release.get('buyer')
        if not isinstance(t,dict) or not isinstance(b,dict): return stop('MISSING_TENDER_BUYER')
        if not key(t.get('id')) or not key(b.get('id')) or not key(b.get('name')): return stop('MISSING_BUYER_TENDER_IDENTITY')
        if t.get('status') in ('cancelled','complete','unsuccessful','withdrawn','planning','planned'): return stop('NOT_OPEN','REJECTED')
        if t.get('status')!='active': return stop('UNKNOWN_TENDER_STATUS')
        period=t.get('tenderPeriod')
        if not isinstance(period,dict) or not period.get('endDate'): return stop('DEADLINE_UNKNOWN')
        end=stamp(period['endDate'])
        if end<=now: return stop('DEADLINE_PASSED','REJECTED')
        if period.get('startDate') and stamp(period['startDate'])>now: return stop('NOT_YET_OPEN','REJECTED')
        awards=release.get('awards',[])
        if not isinstance(awards,list) or any(not isinstance(a,dict) for a in awards): return stop('MALFORMED_AWARDS')
        if any(a.get('status')=='active' for a in awards): return stop('AWARD_ALREADY_ACTIVE')
        contracts=release.get('contracts',[])
        if not isinstance(contracts,list) or any(not isinstance(c,dict) for c in contracts): return stop('MALFORMED_CONTRACTS')
        if any(c.get('status') in ('active','terminated','cancelled') for c in contracts): return stop('CONTRACT_HISTORY_REVIEW_REQUIRED')
        if not key(t.get('title')): return stop('TITLE_UNKNOWN')
        docs=t.get('documents',[])
        if not isinstance(docs,list) or any(not isinstance(d,dict) for d in docs): return stop('MALFORMED_DOCUMENTS')
        notices=[d['url'] for d in docs if d.get('documentType') in ('tenderNotice','biddingDocuments') and url_ok(d.get('url'))]
        if not notices: return stop('ORIGINAL_NOTICE_REQUIRED')
        value=t.get('value'); estimate=None
        if value is not None:
            if not isinstance(value,dict) or not currency(value.get('currency')): return stop('MALFORMED_TENDER_VALUE')
            # Source JSON may encode decimal numbers; convert strings, reject floats to avoid ambiguity.
            estimate={'amount':str(money(value['amount'])),'currency':value['currency'],'classification':'ESTIMATE_NOT_FUNDING'}
        out.update(status='DISCOVERED',candidate={'buyer_id':b['id'],'buyer_name':b['name'],'project_id':release['ocid'],'tender_id':t['id'],'release_id':release['id'],'source':source,'deadline':period['endDate'],'title':t['title'],'notice_urls':list(dict.fromkeys(notices)),'estimate':estimate,'funding':'UNKNOWN'})
        return out
    except (KeyError,TypeError,ValueError,OverflowError): return stop('INVALID_OR_INCOMPLETE_RELEASE')
