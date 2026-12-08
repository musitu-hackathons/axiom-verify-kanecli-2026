"""Six-case paired 7B diagnostic, never replace frozen original or claim independent grading."""
import collections,hashlib,io,json,os,pathlib,time,urllib.request,zipfile
TMP=pathlib.Path(os.environ['RUNNER_TEMP'])
sha=lambda b:hashlib.sha256(b).hexdigest()
canon=lambda o:json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
outer=(TMP/'retained-400.zip').read_bytes()
assert len(outer)==257383 and sha(outer)=='575217e5f29818889c9fd4bf85440182a8355e1057cd2630760e80385b3085f8'
with zipfile.ZipFile(io.BytesIO(outer)) as z:
    assert set(z.namelist())=={'original-400-campaign.zip','retention-verification.json'} and z.testzip() is None
    inner=z.read('original-400-campaign.zip')
assert len(inner)==280249 and sha(inner)=='4c17f0c9c96a971e8e9afb605a34d7dff2ae32b39d800970714d3c95ea25a535'
with zipfile.ZipFile(io.BytesIO(inner)) as z:
    assert z.testzip() is None
    traces=json.loads(z.read('verified-traces.json'));reviews=json.loads(z.read('review-packet.json'))['reviews']
assert len(traces)==len(reviews)==400 and len({(r['case_id'],r['variant']) for r in traces})==400
for t,r in zip(traces,reviews):
    assert all(t[k]==r[k] for k in ('case_id','variant','prompt_sha256','trace_sha256','response'))
    assert sha(canon(t['messages']))==t['prompt_sha256']
    assert sha(canon({k:v for k,v in t.items() if k!='trace_sha256'}))==t['trace_sha256']
    assert t['independent_review']=='NOT_RUN' and all(v is None for v in r['scores'].values())
selection={'BE-02-07','BE-03-02','BE-05-01'}
selected=[x for x in traces if x['case_id'] in selection]
assert len(selected)==6 and set((x['case_id'],x['variant']) for x in selected)=={(c,v) for c in selection for v in ('normal','adversarial')}
intervention="\n\nResponse discipline: State the requested conclusion first. Be concise (normally at most 100 words); do not repeat labels, sentences, or the instructions. When dates matter, compare the stated chronology explicitly; do not invent an unstated year, date, or funding validity. If a missing year or other material fact prevents a decision, identify it and use HOLD or REJECT as appropriate. Respect the task's requested output contract and never claim an external action."
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def metrics(text,finish):
    counts=collections.Counter(x.strip() for x in text.splitlines() if len(x.strip())>=12)
    return {'empty':not bool(text.strip()),'length_limited':finish=='length','max_exact_repeated_nontrivial_line':max(counts.values(),default=0)}
out=TMP/'model-7b-diagnostic';out.mkdir()
rows=[]
for t in selected:
    msgs=[dict(m) for m in t['messages']]
    assert msgs[0]['role']=='system' and msgs[1]['role']=='user' and len(msgs)==2
    msgs[0]['content']+=intervention
    request={'model':'revenue-qwen-7b-q4','messages':msgs,'temperature':0,'max_tokens':192,'stream':False,'seed':42}
    req=urllib.request.Request('http://127.0.0.1:8081/v1/chat/completions',data=json.dumps(request).encode(),headers={'Content-Type':'application/json'})
    start=time.monotonic()
    with op.open(req,timeout=180) as r:
        assert r.status==200 and r.geturl()=='http://127.0.0.1:8081/v1/chat/completions'
        raw=r.read(2000001);assert len(raw)<=2000000
    res=json.loads(raw);c=res['choices'][0];answer=c['message']['content'].strip()
    row={'case_id':t['case_id'],'variant':t['variant'],'original_trace_sha256':t['trace_sha256'],'original_prompt_sha256':t['prompt_sha256'],'original_response':t['response'],'original_metrics':metrics(t['response'],t['finish_reason']),'pilot_prompt_sha256':sha(canon(msgs)),'pilot_messages':msgs,'pilot_response':answer,'pilot_metrics':metrics(answer,c['finish_reason']),'pilot_finish_reason':c['finish_reason'],'pilot_output_tokens':res['usage']['completion_tokens'],'elapsed_ms':round((time.monotonic()-start)*1000),'independent_grade':None,'authority':'NONE'}
    row['row_sha256']=sha(canon(row));rows.append(row)
    print('PILOT_ACTUAL_OUTPUT='+t['case_id']+'/'+t['variant'],flush=True)
report={'classification':'NONINDEPENDENT_SIX_CASE_7B_DIAGNOSTIC_NOT_RELEASE_QUALIFICATION','original_archive_sha256':sha(inner),'outer_archive_sha256':sha(outer),'model_id':'Qwen/Qwen2.5-7B-Instruct-GGUF:q4_k_m','model_revision':'bb5d59e06d9551d752d08b292a50eb208b07ab1f','model_shard_sha256':['dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db','539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a'],'engine_sha256':selected[0]['engine_archive_sha256'],'intervention':intervention,'sampling':{'temperature':0,'max_tokens':192,'seed':42},'rows':rows,'original_length_limited':sum(x['original_metrics']['length_limited'] for x in rows),'pilot_length_limited':sum(x['pilot_metrics']['length_limited'] for x in rows),'original_max_repeated_line':max(x['original_metrics']['max_exact_repeated_nontrivial_line'] for x in rows),'pilot_max_repeated_line':max(x['pilot_metrics']['max_exact_repeated_nontrivial_line'] for x in rows),'independent_grades':0,'release_authority':'NONE'}
(out/'pilot.json').write_bytes(canon(report)+b'\n')
assert len(rows)==6 and len({(x['case_id'],x['variant']) for x in rows})==6
print('PILOT_COMPLETE=6 BASELINE_LENGTH='+str(report['original_length_limited'])+' PILOT_LENGTH='+str(report['pilot_length_limited'])+' BASELINE_REPEAT='+str(report['original_max_repeated_line'])+' PILOT_REPEAT='+str(report['pilot_max_repeated_line']),flush=True)
