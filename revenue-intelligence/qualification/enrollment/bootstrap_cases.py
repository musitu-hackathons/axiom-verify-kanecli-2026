"""Actual local workerd bootstrap and cutover, synthetic network and identities only."""
import base64,http.client,json,os,ssl,subprocess,sys,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from trust_boundary import canonical
from test_runtime_cli import fixture,shifted,NOW,stamp
f=json.loads((Path(os.environ['RUNNER_TEMP'])/'bootstrap-fixture.json').read_text())
anchor=f['genesis'];w={'stream':'stream-a','genesis':anchor};g={'tenant':'tenant-a','body':f['body']}
def request(path,body,token):
    c=http.client.HTTPSConnection('127.0.0.1',8787,timeout=30,context=ssl._create_unverified_context())
    try:
        c.request('POST',path,canonical(body),{'Content-Type':'application/json','Host':'127.0.0.1','Connection':'close','Authorization':'Bearer '+token})
        r=c.getresponse();return r.status,r.read()
    finally:c.close()
def expect(path,body,tok,status):
    s,r=request(path,body,tok);assert s==status,(path,s,r[:300]);return r
def rpc(method,params=None):return {'jsonrpc':'2.0','id':1,'method':method,'params':params or {}}
if sys.argv[1]=='bootstrap':
    expect('/__custodian_enroll',w,'a'*48,401)
    expect('/__custodian_enroll',{'stream':'stream-a','genesis':['c'*64,0]},'e'*48,409)
    expect('/__tenant_enroll',g,'f'*48,409)
    expect('/__custodian_enroll',w,'e'*48,200)
    expect('/__custodian_enroll',w,'e'*48,409)
    expect('/__tenant_enroll',g,'a'*48,401)
    expect('/__tenant_enroll',{'tenant':'tenant-b','body':f['body']},'f'*48,400)
    expect('/__tenant_enroll',g,'f'*48,200)
    expect('/__tenant_enroll',g,'f'*48,409)
    expect('/mcp',rpc('tools/list'),'b'*48,403)
    expect('/advance',{'before':anchor,'after':anchor},'a'*48,403)
    print('ACTUAL_WORKERD_ONE_TIME_GENESIS_AND_CLOSED_ADMISSION_PASS')
else:
    for path,body,tok in [('/__custodian_enroll',w,'e'*48),('/__tenant_enroll',g,'f'*48)]:
        s,raw=request(path,body,tok);print('REMOVED_BOOTSTRAP_ROUTE='+path+' STATUS='+str(s)+' BODY_PREFIX='+repr(raw[:300]),flush=True);assert s in (401,403,404),(path,s,raw[:300])
    expect('/advance',{'before':anchor,'after':anchor},'a'*48,200)
    now=datetime.now(timezone.utc);c,r=fixture()
    d={'schema':'musitu-review-v1','stream':'stream-a','sequence':1,'issued_at':(now-timedelta(minutes=1)).isoformat(),'expires_at':(now+timedelta(minutes=4)).isoformat(),'operation':'qualify','subject':{'buyer':c['buyer_id'],'project':c['project_id']},'payload':shifted({'candidate':c,'registry':r},now-stamp(NOW))}
    with tempfile.TemporaryDirectory() as td:
        msg=Path(td)/'msg';sig=Path(td)/'sig';msg.write_bytes(canonical(d))
        subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(Path(os.environ['RUNNER_TEMP'])/'bootstrap-key.pem'),'-in',str(msg),'-out',str(sig)],check=True,capture_output=True)
        env={'document':d,'signature':base64.b64encode(sig.read_bytes()).decode()}
    ans=json.loads(expect('/mcp',rpc('tools/call',{'name':'qualify','arguments':{'envelope':env}}),'b'*48,200))['result']['structuredContent']
    assert ans['status']=='REVIEW_SIGNATURE_VALID' and ans['result']['decision']=='VERIFIED_OPPORTUNITY',ans
    expect('/advance',{'before':anchor,'after':anchor},'a'*48,409)
    for path,body,tok in [('/__custodian_enroll',w,'e'*48),('/__tenant_enroll',g,'f'*48)]:
        s,raw=request(path,body,tok);print('REMOVED_BOOTSTRAP_ROUTE='+path+' STATUS='+str(s)+' BODY_PREFIX='+repr(raw[:300]),flush=True);assert s in (401,403,404),(path,s,raw[:300])
    print('ACTUAL_WORKERD_RESTART_CUTOVER_PERSISTENCE_AND_ROLLBACK_DENIAL_PASS')
