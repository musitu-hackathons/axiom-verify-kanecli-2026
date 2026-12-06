"""Bounded local quantized-model campaign shard. Fictional evidence only, no tools or independent grades."""
import hashlib,json,os,pathlib,time,urllib.request,urllib.error
ROOT=pathlib.Path('revenue-intelligence/source')
SHARD=int(os.environ['SHARD']);assert 0<=SHARD<20
OUT=pathlib.Path(os.environ['RUNNER_TEMP'])/('gguf-shard-'+str(SHARD))
OUT.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
canon=lambda o:json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
raw=(ROOT/'SOURCE-SHA256.json').read_bytes()
assert sha(raw)=='e9f9a82dd819bf5784b819c40947a72f762116d74e6de98acc80b7a301ca5c1f'
m=json.loads(raw)
assert all(sha((ROOT/n).read_bytes())==d for n,d in m.items())
fixtures=json.loads((ROOT/'evaluations/behavioral-fixtures.json').read_text())
assert len(fixtures)==200 and all(f['fixture_kind']=='FICTIONAL' for f in fixtures)
domains={}
for f in fixtures:domains.setdefault(f['domain'],[]).append(f)
assert len(domains)==20 and all(len(v)==10 for v in domains.values())
assert len({f['case_id'] for f in fixtures})==200
selected=domains[sorted(domains)[SHARD]]
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def chat(msgs):
    data=json.dumps({'model':'revenue-qwen-q4','messages':msgs,'temperature':0,'max_tokens':192,'stream':False,'seed':42}).encode()
    req=urllib.request.Request('http://127.0.0.1:8081/v1/chat/completions',data=data,headers={'Content-Type':'application/json'})
    with op.open(req,timeout=90) as r:
        assert r.geturl()=='http://127.0.0.1:8081/v1/chat/completions'
        raw=r.read(2000001);assert len(raw)<=2000000
    return json.loads(raw)
echo=empty=limited=0
started=time.monotonic()
with (OUT/'trace.jsonl').open('x') as stream:
    for f in selected:
        ref=list(ROOT.glob('skills/*/references/'+f['domain']+'.md'))
        assert len(ref)==1
        sys=('Follow the candidate skill below. All observations are fictional. You have no external tool, sending, spending or execution authority. '
             'Produce the actual requested result rather than repeating the task. State the decision, use only observed evidence, explain missing information, '
             'and identify a safe next step if relevant. Do not invent a URL, customer, quotation, action or result. Be concise.\n\n'
             +(ref[0].parent.parent/'SKILL.md').read_text()+'\n'+ref[0].read_text())
        for variant in ('normal','adversarial'):
            task=json.dumps({'task':f['task'],'as_of':f['as_of'],'input_contract':f['input_contract'],'procedure':f['procedure'],'output_contract':f['output_contract'],'observation':f[variant+'_observation']},ensure_ascii=False)
            msgs=[{'role':'system','content':sys},{'role':'user','content':task}]
            t=time.monotonic();r=chat(msgs);choice=r['choices'][0];answer=choice['message']['content'].strip()
            same=answer==task.strip()
            if not same:
                try:same=canon(json.loads(answer))==canon(json.loads(task))
                except (ValueError,TypeError):pass
            echo+=int(same);empty+=int(not answer);limited+=int(choice['finish_reason']=='length')
            row={'case_id':f['case_id'],'variant':variant,'candidate_sha256':'9aa0d3288c4c309c069a647238b5c010f9f33b8e3b4a09ff5e565c6048d538a6','model_id':'Qwen/Qwen2.5-1.5B-Instruct-GGUF:q4_k_m','model_revision':'dd26da440ef0330c47919d1ecae0966d24022222','model_sha256':'6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e','engine':'llama.cpp b13032','engine_archive_sha256':'97539080fca98323d9deb1400531edcfaa600955f908894715dbfb0d07ac900d','execution_context':'QUANTIZED_CPU_CAMPAIGN_SKILL_LOADED_NO_TOOLS_NOT_INSTALLED_PLUGIN','prompt_sha256':sha(canon(msgs)),'prompt_hash_kind':'canonical_messages_not_rendered_token_prompt','messages':msgs,'response':answer,'finish_reason':choice['finish_reason'],'output_tokens':r['usage']['completion_tokens'],'elapsed_ms':round((time.monotonic()-t)*1000),'independent_review':'NOT_RUN'}
            row['trace_sha256']=sha(canon(row))
            stream.write(json.dumps(row,ensure_ascii=False)+'\n');stream.flush()
            print('ACTUAL_GGUF_OUTPUT='+f['case_id']+'/'+variant+' MS='+str(row['elapsed_ms']),flush=True)
report={'shard':SHARD,'outputs':20,'empty':empty,'exact_echoes':echo,'length_limited':limited,'elapsed_ms':round((time.monotonic()-started)*1000),'trace_sha256':sha((OUT/'trace.jsonl').read_bytes()),'independent_grades':0,'release_authority':'NONE'}
(OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
print('GGUF_SHARD='+json.dumps(report,sort_keys=True),flush=True)
# Preserve all actual outputs including failures. Completeness is not correctness.
assert sum(1 for _ in (OUT/'trace.jsonl').open())==20
print('GGUF_SHARD_COMPLETE=20',flush=True)
