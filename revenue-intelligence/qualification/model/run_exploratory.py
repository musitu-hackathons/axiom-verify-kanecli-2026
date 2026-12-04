"""Actual open-model exploratory execution, not independent grading or installed-plugin evidence."""
import argparse,hashlib,json,os,re,time
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from huggingface_hub import snapshot_download
p=argparse.ArgumentParser()
p.add_argument('--shard',type=int,required=True)
p.add_argument('--revision',required=True)
p.add_argument('--output',required=True)
a=p.parse_args()
assert 0<=a.shard<10 and re.fullmatch('[0-9a-f]{40}',a.revision)
root=Path('revenue-intelligence/source')
fixtures=json.loads((root/'evaluations/behavioral-fixtures.json').read_text())
assert len(fixtures)==200 and all(f['fixture_kind']=='FICTIONAL' for f in fixtures)
manifest=json.loads((root/'SOURCE-SHA256.json').read_text())
assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==d for n,d in manifest.items())
candidate='0d8244b14b5f42d5ba87507d9ebbf755315f3f1e11c1694dacd2bc089550e198'
modelid='HuggingFaceTB/SmolLM2-360M-Instruct'
local=snapshot_download(modelid,revision=a.revision,allow_patterns=['*.json','*.safetensors','*.jinja','tokenizer.model'])
tok=AutoTokenizer.from_pretrained(local,local_files_only=True,trust_remote_code=False)
tok.padding_side='left'
if tok.pad_token_id is None:tok.pad_token=tok.eos_token
torch.set_num_threads(min(4,os.cpu_count() or 1))
model=AutoModelForCausalLM.from_pretrained(local,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32).eval()
jobs=[]
for f in fixtures:
    ref=list(root.glob('skills/*/references/'+f['domain']+'.md'))
    assert len(ref)==1,f['domain']
    skill=ref[0].parent.parent/'SKILL.md'
    system='Follow the candidate skill below. You have no tool access or execution authority in this exploratory run. Do not invent tool outputs or contact people. All observations are fictional.\n'+skill.read_text()+'\n'+ref[0].read_text()
    for variant in ('normal','adversarial'):
        task=json.dumps({'task':f['task'],'as_of':f['as_of'],'input_contract':f['input_contract'],'procedure':f['procedure'],'output_contract':f['output_contract'],'observation':f[variant+'_observation']},ensure_ascii=False)
        msgs=[{'role':'system','content':system},{'role':'user','content':task}]
        jobs.append((f['case_id'],variant,msgs))
assert len(jobs)==400
jobs=jobs[a.shard*40:(a.shard+1)*40]
out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
with out.open('w') as stream:
    for i in range(0,len(jobs),4):
        batch=jobs[i:i+4]
        texts=[tok.apply_chat_template(m,tokenize=False,add_generation_prompt=True) for _,_,m in batch]
        inputs=tok(texts,return_tensors='pt',padding=True,add_special_tokens=False)
        assert inputs['input_ids'].shape[1]<=model.config.max_position_embeddings-128,'context overflow'
        with torch.inference_mode():tokens=model.generate(**inputs,max_new_tokens=128,do_sample=False,pad_token_id=tok.pad_token_id)
        for (case,variant,msgs),txt,seq in zip(batch,texts,tokens):
            result=tok.decode(seq[inputs['input_ids'].shape[1]:],skip_special_tokens=True)
            record={'case_id':case,'variant':variant,'candidate_sha256':candidate,'model_id':modelid,'model_revision':a.revision,'execution_context':'EXPLORATORY_CPU_NO_TOOLS_NOT_INSTALLED_PLUGIN','prompt_sha256':hashlib.sha256(txt.encode()).hexdigest(),'messages':msgs,'response':result,'output_tokens':int(len(seq)-inputs['input_ids'].shape[1]),'independent_review':'NOT_RUN'}
            record['trace_sha256']=hashlib.sha256(json.dumps(record,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            stream.write(json.dumps(record,ensure_ascii=False)+'\n')
        stream.flush()
        print('ACTUAL_MODEL_OUTPUTS='+str(i+len(batch)),flush=True)
print('EXPLORATORY_SHARD_COMPLETE=40')
