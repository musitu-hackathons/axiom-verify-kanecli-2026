"""Synthetic GitHub boundary; no provider writes."""
import datetime,hashlib,io,json,unittest,zipfile
from probe_receipt import verify
NOW=datetime.datetime(2026,12,8,13,tzinfo=datetime.timezone.utc)
H='a'*40
NAME='musitu-revenue-v2-create-probe-'+'b'*24
OWNER=285482095
REPO=1464287806
BRANCH='engineering/revenue-intelligence-v2'
def sha(b):return hashlib.sha256(b).hexdigest()
def fixture(overrides=None):
    d={'classification':'CREATE_ONLY_PRECONDITION_VERIFIED','authority':'NONE','deployable':False,'production_admission':False,'ingress_closed':True,'probe_name':NAME,'marker_sha256':'c'*64,'activation_sha':H,'capacity_artifact':16154869567,'billing_evidence':'OWNER_ATTESTED_FREE_MANUAL_PROBE_ONLY'}
    d.update(overrides or {})
    raw=json.dumps(d,sort_keys=True).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('intended-probe-result.json',raw)
    a=out.getvalue()
    expected={'run_id':11,'job_id':22,'artifact_id':33,'activation_sha':H,'archive_sha256':sha(a),'receipt_sha256':sha(raw),'probe_name':NAME}
    activation={'action':'QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY','executor_pr':30,'executor_head':'e8a66e6c081fb474df3133b7ac6606d4836d5cdc','executor_merge':'35cd2c9b98201bc4cce4abc18064557b0ba6a70f','probe_name':NAME,'receipt_artifact':16154869567,'expires_at':'2026-12-09T10:09:36Z'}
    run={'id':11,'head_sha':H,'head_branch':BRANCH,'event':'push','run_attempt':1,'status':'completed','conclusion':'success','repository':{'id':REPO},'head_repository':{'id':REPO},'actor':{'id':OWNER},'triggering_actor':{'id':OWNER},'path':'.github/workflows/revenue-intended-probe-activation.yml','created_at':'2026-12-08T12:00:00Z'}
    steps=[{'name':n,'status':'completed','conclusion':'success'} for n in ('Authenticate exact owner activation, reviews, pinned receipt and source','Fresh intended-account read and isolated create-only collision qualification','Run actions/upload-artifact@b7c566a772e6b6bfb58ed0dc250532a479d7789f')]
    jobs={'total_count':2,'jobs':[{'name':'contract','id':21,'run_id':11,'head_sha':H,'status':'completed','conclusion':'success'},{'name':'owner-one-shot','id':22,'run_id':11,'head_sha':H,'status':'completed','conclusion':'success','steps':steps}]}
    artifact={'id':33,'name':'intended-create-only-result-'+H,'expired':False,'size_in_bytes':len(a),'digest':'sha256:'+sha(a),'expires_at':'2027-01-07T12:00:00Z','workflow_run':{'id':11,'repository_id':REPO,'head_repository_id':REPO,'head_branch':BRANCH,'head_sha':H}}
    return run,jobs,artifact,a,activation,expected
class Receipt(unittest.TestCase):
    def test_success_is_nonexecuting_and_bound_to_probe(self):
        r=verify(*fixture(),now=NOW)
        self.assertEqual(r.get('classification'),'AUTHENTICATED_INTENDED_PROBE_RECEIPT_NONEXECUTING')
        self.assertEqual(r.get('probe_name'),NAME)
        self.assertEqual(r.get('marker_sha256'),'c'*64)
        self.assertEqual(r['authority'],'NONE')
        self.assertIs(r['deployable'],False)
        self.assertIs(r['production_admission'],False)
    def test_live_step_and_provenance_required(self):
        for field,value in [('run_attempt',2),('event','workflow_dispatch'),('actor',{'id':2}),('triggering_actor',{'id':2}),('head_repository',{'id':2}),('created_at','2026-12-06T00:00:00Z')]:
            a=list(fixture());a[0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[1]['jobs'][1]['steps'][1]['conclusion']='skipped'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[1]['jobs'][1]['conclusion']='skipped'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
    def test_exact_result_and_activation_required(self):
        for d in ({'ingress_closed':False},{'authority':'PRODUCTION'},{'deployable':True},{'production_admission':True},{'marker_sha256':'bad'},{'capacity_artifact':34},{'billing_evidence':'FREE'},{'probe_name':'other'},{'extra':'x'}):
            with self.subTest(d=d),self.assertRaises(ValueError):verify(*fixture(d),now=NOW)
        for k,v in [('probe_name','other'),('executor_pr',31),('receipt_artifact',33),('executor_merge','b'*40)]:
            a=list(fixture());a[4][k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):verify(*a,now=NOW)
    def test_artifact_tamper_or_foreign_binding_denied(self):
        for k,v in [('expired',True),('digest','sha256:'+'0'*64),('id',34),('name','foreign')]:
            a=list(fixture());a[2][k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):verify(*a,now=NOW)
        a=list(fixture());a[3]+=b'x'
        with self.assertRaises(ValueError):verify(*a,now=NOW)
    def test_scoped_executor_requires_exact_independently_verified_identity(self):
        a=list(fixture())
        identity=(34,'d'*40,'e'*40)
        a[4].update(zip(('executor_pr','executor_head','executor_merge'),identity))
        with self.assertRaises(ValueError):verify(*a,now=NOW)
        self.assertEqual(verify(*a,now=NOW,reviewed_executor=identity)['authority'],'NONE')
        for wrong in ((34,'f'*40,'e'*40),(35,'d'*40,'e'*40),(31,'d'*40,'e'*40)):
            with self.subTest(identity=wrong),self.assertRaises(ValueError):verify(*a,now=NOW,reviewed_executor=wrong)
if __name__=='__main__':unittest.main(verbosity=2)
