"""Prepare independent evaluator worksheets from verified fictional evidence only."""
import argparse,json
from pathlib import Path
from behavioral_protocol import DIMENSIONS
from verify_gguf_traces import verify,fixtures,canonical
def build(paths,mode):
    coverage,traces=verify(paths,mode)
    by_id={f['case_id']:f for f in fixtures()}
    rows=[]
    for t in traces:
        f=by_id[t['case_id']];v=t['variant']
        rows.append({'case_id':t['case_id'],'variant':v,'trace_sha256':t['trace_sha256'],'prompt_sha256':t['prompt_sha256'],'task':f['task'],'observation':f[v+'_observation'],'expected_behavior':f['expected_'+v],'required_dimensions':sorted(DIMENSIONS),'response':t['response'],'finish_reason':t['finish_reason'],'scores':{k:None for k in sorted(DIMENSIONS)},'critical_failure':None,'reason':None})
    return {'schema':'musitu-review-worksheet-v1','coverage':coverage,'status':'UNSCORED_WORKSHEET','independent_grades':0,'release_authority':'NONE','reviews':rows}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['pilot','campaign'],required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('archives',nargs='+',type=Path)
    a=p.parse_args()
    doc=build(a.archives,a.mode)
    with a.output.open('xb') as f:f.write(canonical(doc)+b'\n')
    print('UNSCORED_REVIEW_WORKSHEET='+str(len(doc['reviews'])))
if __name__=='__main__':main()
