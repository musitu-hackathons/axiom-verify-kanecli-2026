"""Local-only combined acceptance: both signed bridges, actual D1 issuer and Python gateway."""
import base64,hashlib,json,os,pathlib,subprocess,uuid
ROOT=pathlib.Path(os.environ['GITHUB_WORKSPACE'])
TMP=pathlib.Path(os.environ['RUNNER_TEMP'])
SRC=ROOT/'revenue-intelligence/qualification'
def exact(path,sha):
    b=path.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha
    return b
def change(s,old,new):
    assert s.count(old)==1,'LOCKED_FIXTURE_TRANSFORM_MISMATCH'
    return s.replace(old,new)
def main():
    previous=SRC/'bridge_python/prepare.py'
    exact(previous,'94c87179844d01a29d342a43fbdd4cce8597e69b')
    subprocess.run(['python3',str(previous)],check=True)
    cases=TMP/'bridge_integrated_cases.py'
    s=cases.read_text()
    s=change(s,"    c=http.client.HTTPConnection('127.0.0.1',8788,timeout=20)","    c=http.client.HTTPConnection('127.0.0.1',8792 if path=='/__revenue_qualification' else 8788,timeout=20)")
    s=change(s,"        self.assertEqual(issuer('/.well-known/oauth-authorization-server')[0],503)","        self.assertEqual(issuer('/.well-known/oauth-authorization-server')[0],200)\n        self.assertEqual(issuer('/oauth/authorize?'+urlencode({'response_type':'code','client_id':CLIENT,'redirect_uri':CALLBACK,'resource':RESOURCE,'scope':'revenue.review','code_challenge':CHALLENGE,'code_challenge_method':'S256','state':'before-enrollment'}))[0],400)")
    # Additional operations are synthetic, using existing tested domain fixtures and a fresh token.
    extension="""            from test_runtime_cli import BASE,SOURCE,REQUIREMENTS,QUOTE,ACTION,GRANT,records,SEQUENCE
            c,r=fixture()
            buyer,project=c['buyer_id'],c['project_id']
            events=records(SEQUENCE[:2])
            invoice={'id':'i','merchant_id':'m','currency':'USD','amount':'100'}
            payment={'id':'p','invoice_id':'i','merchant_id':'m','currency':'USD','amount':'100','status':'settled'}
            receipts={'p':payment,'r':{**payment,'id':'r','status':'refunded','amount':'25','original_id':'p'}}
            operations=[
                ('procurement',{'buyer':'buyer-1','project':'ocds-test-001'},{'release':BASE,'source':SOURCE},'status','DISCOVERED'),
                ('dedupe',{'buyer':'b','project':'p'},{'buyer':'b','project':'p','alias':'alias-b','aliases':['alias-b'],'coverage_complete':True,'events':[]},'decision','CLEAR_LOCAL_ONLY'),
                ('offer',{'buyer':'b','project':'p'},{'buyer':'b','project':'p','requirements':REQUIREMENTS,'quote':QUOTE},'status','DRAFT_READY'),
                ('authorization_preview',{'buyer':buyer,'project':project},{'action':{**ACTION,'buyer':buyer,'project':project},'grant':{**GRANT,'buyer':buyer,'project':project},'candidate':c,'registry':r,'ledger_status':'RESERVED'},'decision','ELIGIBLE_FOR_OWNER_REVIEW_ONLY'),
                ('replay',{'buyer':'b','project':'p'},{'buyer':'b','project':'p','event_ids':list(events),'registry':events},'stage','DRAFT_READY'),
                ('settlement',{'invoice':'i','merchant':'m'},{'invoice':invoice,'receipt_ids':list(receipts),'registry':receipts},'net','75')
            ]
            for seq,(op,subject,payload,key,wanted) in enumerate(operations,2):
                d={'schema':'musitu-review-v1','stream':'stream-b','sequence':seq,'issued_at':(now-timedelta(minutes=1)).isoformat(),'expires_at':(now+timedelta(minutes=4)).isoformat(),'operation':op,'subject':subject,'payload':shifted(payload,now-stamp(NOW))}
                msg=root/'msg';sig=root/'sig';msg.write_bytes(canonical(d))
                subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(keys/'private.pem'),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
                q=rpc('tools/call',{'name':op,'arguments':{'envelope':{'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}}})
                answer=invoke(q,fresh)
                self.assertEqual((answer.get('status'),answer.get('authority'),answer.get('sequence')),('REVIEW_SIGNATURE_VALID','READ_ONLY',seq),op+':'+str(answer.get('reason')))
                self.assertEqual(answer['result'][key],wanted,op)
                if op=='authorization_preview':self.assertEqual(answer['result']['execution_authority'],'NONE')
                print('DUAL_BRIDGE_ACTUAL_VALIDATOR_PASS='+op,flush=True)
            print('DUAL_BRIDGE_ALL_SEVEN_VALIDATORS_PASS_SYNTHETIC_ONLY',flush=True)
"""
    s=change(s,"            self.assertEqual(fixture_op('disable_all')[0],200)\n",extension+"            self.assertEqual(fixture_op('disable_all')[0],200)\n")
    cases.write_text(s)
    root=TMP/'revenue-issuer-dual';root.mkdir()
    private=root/'synthetic-key.pem'
    subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(private)],check=True,capture_output=True)
    sk=subprocess.check_output(['openssl','pkey','-in',str(private),'-outform','DER'])
    pk=subprocess.check_output(['openssl','pkey','-in',str(private),'-pubout','-outform','DER'])
    private.unlink()
    b64=lambda b:base64.b64encode(b).decode()
    h=lambda v:hashlib.sha256(v.encode()).hexdigest()
    public='https://revenue-v2-auth.mftintelligence.com'
    upstream='https://musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev'
    common={'BRIDGE_ENABLED':'true','BRIDGE_ROLE':'issuer','BRIDGE_PUBLIC_ORIGIN':public,'BRIDGE_UPSTREAM_ORIGIN':upstream}
    dbid=str(uuid.uuid4())
    control="""
async function fixture(req,env){
 if(new URL(req.url).hostname!=='127.0.0.1'||req.method!=='POST'||req.headers.get('authorization')!=='Bearer '+'q'.repeat(64))return new Response(null,{status:403});
 const db=env.REVENUE_OAUTH_DB,op=await req.text();
 const now=Math.floor(Date.now()/1000);
 const sha=async s=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(x=>x.toString(16).padStart(2,'0')).join('');
 if(op==='enroll'){
  const n=await db.prepare('SELECT count(*) AS n FROM revenue_members').first();
  if(n.n!==0)return new Response(null,{status:409});
  const sql='INSERT INTO revenue_members(subject,tenant,key_hash,key_expires,enabled,generation) VALUES(?,?,?,?,1,1)';
  await db.batch([db.prepare(sql).bind('subject-a','tenant-a',await sha('a'.repeat(64)),now+590),db.prepare(sql).bind('subject-b','tenant-b',await sha('b'.repeat(64)),now+590),db.prepare('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)').bind('qual_integrated','https://chatgpt.com/connector/oauth/revenue-qualification')]);
 }else if(op==='rotate_client'){
  await db.prepare('UPDATE revenue_clients SET generation=generation+1 WHERE client_id=?').bind('qual_integrated').run();
 }else if(op==='disable_all'){
  await db.batch([db.prepare('UPDATE revenue_members SET enabled=0 WHERE enabled=1'),db.prepare('UPDATE revenue_clients SET enabled=0 WHERE enabled=1')]);
 }else return new Response(null,{status:400});
 return new Response(null,{status:200});
}
"""
    for role,name,vars,target in [
        ('front','revenue-local-integrated-issuer',dict(common,BRIDGE_SIGNING_PKCS8_B64=b64(sk)),public),
        ('origin','revenue-local-dual-issuer-origin',dict(common,BRIDGE_VERIFY_SPKI_B64=b64(pk),BRIDGE_VERIFY_SPKI_SHA256=hashlib.sha256(pk).hexdigest(),REVENUE_INTROSPECTION_CLIENT_ID='resource-client',REVENUE_INTROSPECTION_SECRET_SHA256=h('s'*64)),upstream)]:
        d=root/role;d.mkdir()
        for n,blob in [('bridge.mjs','fe1b1ec5eee5b822b3e7a5698ee0e6a1896c3d38'),('entrypoints.mjs','255e81e7ca94759aad3c1004993e834938d8dbc6')]:
            (d/n).write_bytes(exact(SRC/'cross_account'/n,blob))
        rewrite="const u=new URL(req.url);const b=req.body?await req.arrayBuffer():undefined;req=new Request("+json.dumps(target)+"+u.pathname+u.search,{method:req.method,headers:req.headers,...(b===undefined?{}:{body:b}),redirect:'manual'});"
        lines=['name = '+json.dumps(name),'main = "entry.mjs"','compatibility_date = "2026-09-04"','workers_dev = false','preview_urls = false','[vars]']+[k+' = '+json.dumps(v) for k,v in vars.items()]
        if role=='front':
            script="import {frontHandler} from './entrypoints.mjs';export default {async fetch(req,env){"+rewrite+"return frontHandler(req,env,r=>env.ORIGIN.fetch(r))}};"
            lines+=['[[services]]','binding = "ORIGIN"','service = "revenue-local-dual-issuer-origin"']
        else:
            (d/'issuer_origin_worker.mjs').write_bytes(exact(SRC/'cross_account/issuer_origin_worker.mjs','a788175ef7a2dbc6eaa5308ed88630677db47d9a'))
            (d/'issuer.mjs').write_bytes(exact(ROOT/'canonical-issuer/auth/revenue_v2_oauth_worker.mjs','a4efe7c5f0ca28b47a39c44ce25a5b8b7569cdf0'))
            script="import handler from './issuer_origin_worker.mjs';"+control+"export default {async fetch(req,env){if(new URL(req.url).pathname==='/__revenue_qualification')return fixture(req,env);"+rewrite+"return handler.fetch(req,env)}};"
            for binding in ('REVENUE_OAUTH_DB','REVENUE_BRIDGE_DB'):
                lines+=['[[d1_databases]]','binding = '+json.dumps(binding),'database_name = "dual-issuer-local-db"','database_id = '+json.dumps(dbid)]
            schema=exact(ROOT/'canonical-issuer/auth/revenue_v2_oauth_schema.sql','604353f5908c63bfdabdd8f9a5909831b705e12e')
            (d/'schema.sql').write_bytes(schema+b'\n'+(SRC/'cross_account/nonce_schema.sql').read_bytes())
        (d/'entry.mjs').write_text(script)
        (d/'wrangler.toml').write_text('\n'.join(lines)+'\n')
    print('DUAL_SIGNED_BRIDGE_ACTUAL_D1_FIXTURES_PREPARED_LOCAL_ONLY')
if __name__=='__main__':main()
