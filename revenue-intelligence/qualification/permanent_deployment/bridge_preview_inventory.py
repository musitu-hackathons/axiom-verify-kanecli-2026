"""Origin version history qualification, no mutations."""
from rollback_baseline import need,uuid
def verify_inventory(api,role,expected,record):
    need(role in ('issuer','resource','backend') and isinstance(expected,set) and len(expected)==1 and all(uuid(v) for v in expected))
    ids=[];pages=[];total=None;total_pages=None
    for page in (1,2):
        rows,info=api.history_page(role,page)
        need(isinstance(rows,list) and len(rows)<=100 and isinstance(info,dict) and all(isinstance(x,dict) and uuid(x.get('id')) for x in rows))
        values=[x['id'] for x in rows]
        meta={k:info[k] for k in ('page','per_page','count','total_count','total_pages') if k in info}
        need(all(type(v) is int and 0<=v<=1000000 for v in meta.values()))
        ids.extend(values);pages.append({'ids':values,'metadata':meta})
        record({'pages':list(pages),'exact':False})
        need(len(ids)==len(set(ids)) and set(ids)<=expected and meta.get('page',page)==page and meta.get('count',len(rows))==len(rows) and meta.get('per_page',100)==100)
        if 'total_count' in meta:
            need(total in (None,meta['total_count']));total=meta['total_count']
        if 'total_pages' in meta:
            need(total_pages in (None,meta['total_pages']));total_pages=meta['total_pages']
        need(total in (None,1) and total_pages in (None,1))
        if page==1:
            need(set(ids)==expected)
            if total==1 or total_pages==1:break
        else:
            need(not rows)
            break
    need(set(ids)==expected)
    record({'pages':pages,'exact':True})
    return set(ids)
