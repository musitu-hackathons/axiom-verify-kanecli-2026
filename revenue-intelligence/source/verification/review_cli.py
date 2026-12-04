"""Read-only entry point; configuration must be supplied by a trusted operator.
Do not expose config choice, signing key, state path or executable control to agent.
Exit 0 means signature checked, not that the result passed commercial gates.
"""
import argparse,json,sys
from trust_boundary import TrustBoundary,MAX_BYTES

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key')
        d[k]=v
    return d

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--public-key',required=True);parser.add_argument('--state',required=True);parser.add_argument('--stream',required=True);parser.add_argument('--expected-key-sha256',required=True);parser.add_argument('--minimum-sequence',type=int,required=True)
    args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError('input too large')
        envelope=json.loads(raw,object_pairs_hook=unique)
        result=TrustBoundary(args.public_key,args.state,stream=args.stream,expected_key_sha256=args.expected_key_sha256,minimum_sequence=args.minimum_sequence).evaluate(envelope)
    except (ValueError,TypeError,RecursionError,OSError):result={'status':'HOLD','reason':'INVALID_INPUT','authority':'NONE'}
    print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='REVIEW_SIGNATURE_VALID' else 2
if __name__=='__main__':sys.exit(main())
