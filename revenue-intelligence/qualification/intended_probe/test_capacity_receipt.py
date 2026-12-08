"""Synthetic GitHub boundary, no provider writes or approval claims."""
import copy,datetime,hashlib,io,json,unittest,zipfile
from capacity_receipt import verify
NOW=datetime.datetime(2026,12,8,5,tzinfo=datetime.timezone.utc)
REPO=1464287806
HEAD='a'*40
def sha(b):return hashlib.sha256(b).hexdigest()
def fixture(overrides=None):
    result={'worker_count':4,'durable_namespace_count':2,'capacity_conservative':True,'plan':'FREE','witness_inputs_present':False,'deployable':False,'production_admission':False,'authority':'NONE','exact_d1_identity':True,'exact_subdomain':True,'all_origin_names_absent':True,'replay_schema_exact':True,'zero_admission_and_nonces':True,'provider_mutations':False}
    result.update(overrides or {})
    raw=(json.dumps(result,sort_keys=True)+'\n').encode()
    f=io.BytesIO()
    with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('origin-capacity.json',raw)
    b=f.getvalue()
    p={'run_id':11,'job_id':22,'artifact_id':33,'head_sha':HEAD,'archive_sha256':sha(b),'receipt_sha256':sha(raw)}
    run={'id':11,'head_sha':HEAD,'head_branch':'engineering/revenue-intelligence-v2','event':'push','run_attempt':1,'status':'completed','conclusion':'success','repository':{'id':REPO},'head_repository':{'id':REPO},'actor':{'id':285482095},'triggering_actor':{'id':285482095},'path':'.github/workflows/revenue-origin-capacity.yml','created_at':'2026-12-08T04:55:00Z'}
    steps=[{'name':n,'status':'completed','conclusion':'success'} for n in ('Verify exact associated merged PR and independent approval before reading provider','Read exact intended-account capacity and budget posture only','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f')]
    jobs={'total_count':2,'jobs':[{'name':'contract','id':21,'run_id':11,'head_sha':HEAD,'status':'completed','conclusion':'success'},{'name':'live-readonly','id':22,'run_id':11,'head_sha':HEAD,'status':'completed','conclusion':'success','steps':steps}]}
    artifact={'id':33,'name':'intended-origin-capacity-'+HEAD,'expired':False,'size_in_bytes':len(b),'digest':'sha256:'+sha(b),'expires_at':'2027-01-07T05:00:00Z','workflow_run':{'id':11,'repository_id':REPO,'head_repository_id':REPO,'head_branch':'engineering/revenue-intelligence-v2','head_sha':HEAD}}
    return run,jobs,artifact,b,p
class Receipt(unittest.TestCase):
    def test_genuine_shape_is_only_nonexecuting_preflight(self):
        r=verify(*fixture(),now=NOW)
        self.assertEqual(r.get('classification'),'FREE_CAPACITY_RECEIPT_VERIFIED_NONEXECUTING')
        self.assertEqual(r['authority'],'NONE')
        self.assertIs(r['deployable'],False)
        self.assertIs(r['production_admission'],False)
        self.assertIs(r['requires_fresh_read_before_provider_write'],True)
        self.assertEqual(r['remaining_worker_slots_after_probe_and_origins'],92)
    def test_unknown_paid_or_unsafe_capacity_never_authorizes(self):
        for overrides in ({'plan':'UNKNOWN'},{'plan':'PAID'},{'worker_count':97},{'worker_count':True},{'durable_namespace_count':100},{'zero_admission_and_nonces':False},{'all_origin_names_absent':False},{'provider_mutations':True},{'deployable':True},{'unexpected':'x'}):
            with self.subTest(overrides=overrides),self.assertRaises(ValueError):verify(*fixture(overrides),now=NOW)
    def test_wrong_run_or_skipped_live_job_never_authorizes(self):
        for field,value in [('event','workflow_dispatch'),('run_attempt',2),('actor',{'id':362307020}),('triggering_actor',{'id':362307020}),('head_repository',{'id':1}),('conclusion','failure'),('created_at','2026-12-06T00:00:00Z')]:
            a=list(fixture());a[0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[1]['jobs'][1]['conclusion']='skipped'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[1]['jobs'][1]['steps'][1]['conclusion']='skipped'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
    def test_tamper_and_wrong_artifact_denied(self):
        for field,value in [('id',34),('expired',True),('digest','sha256:'+'0'*64),('name','wrong')]:
            a=list(fixture());a[2][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[3]+=b'x'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[4]['receipt_sha256']='0'*64
        with self.assertRaises(ValueError):verify(*a,now=NOW)
if __name__=='__main__':unittest.main(verbosity=2)
