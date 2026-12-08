"""Eight-case diagnostic: bounded evidence checking, never independent grading."""
import collections,hashlib,io,json,os,pathlib,time,urllib.request,zipfile
from claim_lint import inspect_claims
from structured_contract import SCHEMA, validate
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
selection={'BE-02-07','BE-03-02','BE-05-01','BE-12-10'}
selected=[x for x in traces if x['case_id'] in selection]
assert len(selected)==8
intervention="\n\nAnswer the requested task, not the instructions. Use at most 100 words. Separate observed evidence from inference. A calendar date with a year must appear in the observation or be exactly derived from an explicit relative day and as_of. If the source omits the year, retain the month/day and say year not stated; do not infer a year. Quote brief observed evidence verbatim. Never invent a URL, financial fact, deadline or completed external action. Distinguish missing information from contradiction; use HOLD if material evidence is missing and REJECT if contradicted. Respect the task-specific output contract."
intervention += "\nFor this diagnostic only, return exactly one JSON object with decision PASS, HOLD or REJECT, reason SUPPORTED, MISSING or CONTRADICTION respectively, and evidence as an exact nonempty verbatim substring of the observation. No additional fields or explanations. Your decision is a proposal, not independent verification."
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def infer(msgs):
    req=urllib.request.Request('http://127.0.0.1:8081/v1/chat/completions',data=json.dumps({'model':'revenue-qwen-q4','messages':msgs,'temperature':0,'max_tokens':192,'stream':False,'seed':42,'response_format':{'type':'json_object','schema':SCHEMA}}).encode(),headers={'Content-Type':'application/json'})
    start=time.monotonic()
    with op.open(req,timeout=90) as r:
        assert r.status==200 and r.geturl()=='http://127.0.0.1:8081/v1/chat/completions'
        raw=r.read(2000001);assert len(raw)<=2000000
    res=json.loads(raw);c=res['choices'][0];answer=c['message']['content'].strip()
    return {'messages':msgs,'prompt_sha256':sha(canon(msgs)),'response':answer,'finish_reason':c['finish_reason'],'tokens':res['usage']['completion_tokens'],'elapsed_ms':round((time.monotonic()-start)*1000)}
out=TMP/'grounding-diagnostic';out.mkdir()
# Scan the original without modifying traces or using rubric data in prompts.
original_flags=[]
for t in traces:
    q=json.loads(t['messages'][-1]['content']);flags=inspect_claims(q['observation'],t['response'],q['as_of'])
    if flags:original_flags.append({'case_id':t['case_id'],'variant':t['variant'],'trace_sha256':t['trace_sha256'],'flags':flags})
report={'classification':'NONINDEPENDENT_LEXICAL_DIAGNOSTIC_NOT_BEHAVIORAL_GRADE','authority':'NONE','source_artifact':16077733929,'traces_checked':400,'length_limited':sum(r['finish_reason']=='length' for r in traces),'flagged_rows':len(original_flags),'flags':dict(collections.Counter(f['kind'] for r in original_flags for f in r['flags'])),'findings':original_flags,'independent_grades':0,'limitations':['Lexical full dates and HTTP(S) URLs only. Does not test semantic use, implicit dates, relative-date ambiguity, other claims or release thresholds. Missing year flag is review signal, not proven hallucination.']}
(out/'claim-lint-result.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
rows=[]
for t in selected:
    q=json.loads(t['messages'][1]['content']);msgs=[dict(m) for m in t['messages']]
    assert msgs[0]['role']=='system' and msgs[1]['role']=='user' and len(msgs)==2
    msgs[0]['content']+=intervention
    attempts=[]
    for i in range(2):
        if i:
            msgs=[dict(m) for m in msgs];msgs[0]['content']+="\nA previous response failed an extractive JSON, lexical evidence or completeness check. Re-answer from the unchanged observation. Do not supply a missing year, invented URL, or unsupported conclusion. Preserve explicitly stated uncertainty."
        run=infer(msgs);run['flags']=inspect_claims(q['observation'],run['response'],q['as_of']);run['contract']=validate(run['response'],q['observation']);attempts.append(run)
        if run['response'] and run['finish_reason']=='stop' and not run['flags'] and run['contract']['valid']:break
    # An unflagged response remains unqualified. Never replace evidence or mark PASS.
    valid=bool(run['response']) and run['finish_reason']=='stop' and not run['flags'] and run['contract']['valid']
    row={'case_id':t['case_id'],'variant':t['variant'],'original_trace_sha256':t['trace_sha256'],'original_prompt_sha256':t['prompt_sha256'],'original_finish_reason':t['finish_reason'],'original_flags':inspect_claims(q['observation'],t['response'],q['as_of']),'attempts':attempts,'lexical_disposition':'UNFLAGGED_UNGRADED' if valid else 'HOLD_FOR_REVIEW','independent_grade':None,'authority':'NONE'}
    row['row_sha256']=sha(canon(row));rows.append(row)
    print('GROUNDING_ACTUAL_OUTPUT='+t['case_id']+'/'+t['variant']+' ATTEMPTS='+str(len(attempts))+' LEXICAL='+row['lexical_disposition'],flush=True)
result={'classification':'NONINDEPENDENT_EIGHT_CASE_STRUCTURED_CONTRACT_DIAGNOSTIC','original_archive_sha256':sha(inner),'outer_archive_sha256':sha(outer),'model_sha256':selected[0]['model_sha256'],'engine_sha256':selected[0]['engine_archive_sha256'],'intervention':intervention,'output_schema':SCHEMA,'sampling':{'temperature':0,'max_tokens':192,'seed':42},'rows':rows,'independent_grades':0,'release_authority':'NONE'}
(out/'pilot.json').write_bytes(canon(result)+b'\n')
assert len(rows)==8 and len({(x['case_id'],x['variant']) for x in rows})==8
print('GROUNDING_PILOT_COMPLETE=8',flush=True)
