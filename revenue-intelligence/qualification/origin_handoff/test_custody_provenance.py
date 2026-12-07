import copy, datetime, hashlib, io, json, unittest, zipfile
from custody_provenance import verify_receipt
from test_handoff import fixture

REPO=1356837528
OWNER=285482095
HEAD='858b274c4a7dc668512b558ceaefa8d0494533f5'
RUN=47930000001
ART=16100000001
def sha(b):return hashlib.sha256(b).hexdigest()
def archive(raw,name='PUBLIC-KEY-HANDOFF.json',extra=False):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(name,raw)
        if extra:z.writestr('unexpected.txt',b'unexpected')
    return buf.getvalue()

class CustodyReceipt(unittest.TestCase):
    def setUp(self):
        self.obj=fixture()
        self.raw=json.dumps(self.obj,sort_keys=True).encode()
        self.zip=archive(self.raw)
        self.approval={'run_id':RUN,'artifact_id':ART,'head_sha':HEAD,'archive_sha256':sha(self.zip),'manifest_sha256':sha(self.raw),'role_pins':{r:v['spki_sha256'] for r,v in self.obj['roles'].items()}}
        self.run={'id':RUN,'head_sha':HEAD,'head_branch':'main','event':'workflow_dispatch','repository':{'id':REPO},'head_repository':{'id':REPO},'actor':{'id':OWNER},'triggering_actor':{'id':OWNER},'run_attempt':1,'status':'completed','conclusion':'success','path':'.github/workflows/revenue-v2-edge-key-custody.yml@main'}
        self.jobs={'total_count':1,'jobs':[{'id':146000000001,'run_id':RUN,'head_sha':HEAD,'name':'provision','status':'completed','conclusion':'success'}]}
        self.art={'id':ART,'name':f'revenue-edge-public-key-handoff-{RUN}-1','size_in_bytes':len(self.zip),'expired':False,'expires_at':'2099-01-01T00:00:00Z','digest':'sha256:'+sha(self.zip),'workflow_run':{'id':RUN,'repository_id':REPO,'head_repository_id':REPO,'head_branch':'main','head_sha':HEAD}}
    def check(self):
        return verify_receipt(self.run,self.jobs,self.art,self.zip,self.approval)
    def test_exact_receipt_returns_only_disabled_public_configuration(self):
        out=self.check()
        self.assertEqual(out['authority'],'NONE')
        self.assertFalse(out['deployable'])
        self.assertEqual(out['run_id'],RUN)
        self.assertEqual(out['artifact_id'],ART)
        self.assertEqual(set(out['public_vars']),{'issuer','resource'})
        for row in out['public_vars'].values():self.assertEqual(row['BRIDGE_ENABLED'],'false')
    def test_wrong_owner_revision_attempt_or_workflow_rejected(self):
        for key,val in [('actor',{'id':2}),('triggering_actor',{'id':2}),('run_attempt',2),('head_sha','a'*40),('path','other.yml@main'),('repository',{'id':2}),('head_repository',{'id':2}),('conclusion','failure'),('status','in_progress')]:
            original=self.run[key]
            with self.subTest(key=key):
                self.run[key]=val
                with self.assertRaises(ValueError):self.check()
            self.run[key]=original
    def test_wrong_job_or_skipped_job_rejected(self):
        for k,v in [('run_id',2),('head_sha','a'*40),('name','other'),('conclusion','skipped'),('status','in_progress')]:
            row=self.jobs['jobs'][0];prior=row[k];row[k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):self.check()
            row[k]=prior
    def test_artifact_run_expiry_digest_and_identity_rejected(self):
        for key,val in [('id',2),('name','other'),('expired',True),('expires_at','2000-01-01T00:00:00Z'),('digest','sha256:'+'0'*64),('size_in_bytes',1),('workflow_run',{**self.art['workflow_run'],'head_repository_id':2})]:
            prior=self.art[key];self.art[key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):self.check()
            self.art[key]=prior
    def test_archive_mismatch_or_extra_members_rejected(self):
        self.zip+=b'x'
        with self.assertRaises(ValueError):self.check()
        for z in (archive(self.raw,extra=True),archive(self.raw,name='../PUBLIC-KEY-HANDOFF.json')):
            self.zip=z;self.art['size_in_bytes']=len(z);self.art['digest']='sha256:'+sha(z);self.approval['archive_sha256']=sha(z)
            with self.assertRaises(ValueError):self.check()
    def test_missing_independent_approval_or_role_pin_rejected(self):
        self.approval['role_pins']['issuer']='0'*64
        with self.assertRaises(ValueError):self.check()
        self.approval.pop('role_pins')
        with self.assertRaises(ValueError):self.check()
