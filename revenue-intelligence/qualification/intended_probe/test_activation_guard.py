"""Synthetic external authorization boundary. Never calls a provider."""
import datetime,unittest
from activation_guard import activation,reviewed,fresh,MANUAL,ACTIVATION_PATH,REPO,OWNER,REVIEWER,BRANCH
NOW=datetime.datetime(2026,12,8,11,tzinfo=datetime.timezone.utc)
SHA='a'*40
HEAD='b'*40
MERGE='c'*40
def event():
    commit={'id':SHA,'added':[ACTIVATION_PATH],'modified':[],'removed':[]}
    return {'ref':'refs/heads/'+BRANCH,'before':'d'*40,'after':SHA,'forced':False,'deleted':False,'sender':{'id':OWNER},'repository':{'id':REPO},'commits':[commit],'head_commit':commit}
def record():
    return {'action':'QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY','executor_pr':30,'executor_head':HEAD,'executor_merge':MERGE,'probe_name':'musitu-revenue-v2-create-probe-'+'a'*24,'receipt_artifact':16154869567,'expires_at':'2026-12-09T10:09:36Z'}
def pr():
    return {'number':30,'merged':True,'merge_commit_sha':MERGE,'base':{'ref':BRANCH,'repo':{'id':REPO}},'head':{'ref':'review/revenue-intended-probe-activation-20261208','sha':HEAD,'repo':{'id':REPO}}}
def reviews():
    return [{'user':{'id':REVIEWER},'commit_id':HEAD,'state':'APPROVED','body':''}]
def evidence():
    return {'all_origin_names_absent':True,'authority':'NONE','capacity_conservative':True,'deployable':False,'durable_namespace_count':2,'exact_d1_identity':True,'exact_subdomain':True,'plan':'UNKNOWN','production_admission':False,'provider_mutations':False,'replay_schema_exact':True,'witness_inputs_present':False,'worker_count':3,'zero_admission_and_nonces':True}
def billing():
    return {'result_type':'list','row_count':0,'rows':[]}
class Authorization(unittest.TestCase):
    def test_single_owner_activation(self):
        self.assertEqual(activation(event(),record(),SHA,OWNER,1,NOW)['action'],'QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY')
    def test_other_actor_retry_push_or_stale_rejected(self):
        for field,value in [('forced',True),('deleted',True),('sender',{'id':REVIEWER}),('repository',{'id':1}),('ref','refs/heads/main'),('commits',[]),('before','0'*40)]:
            e=event();e[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):activation(e,record(),SHA,OWNER,1,NOW)
        e=event();e['commits'][0]['modified']=['other.py']
        with self.assertRaises(ValueError):activation(e,record(),SHA,OWNER,1,NOW)
        for actor,attempt in [(REVIEWER,1),(OWNER,2)]:
            with self.assertRaises(ValueError):activation(event(),record(),SHA,actor,attempt,NOW)
        with self.assertRaises(ValueError):activation(event(),record(),SHA,OWNER,1,NOW+datetime.timedelta(days=2))
        for k,v in [('probe_name','existing-worker'),('receipt_artifact',33),('executor_head','invalid'),('expires_at','2026-12-10T00:00:00Z')]:
            r=record();r[k]=v
            with self.subTest(field=k),self.assertRaises(ValueError):activation(event(),r,SHA,OWNER,1,NOW)
    def test_exact_independent_approval(self):
        self.assertTrue(reviewed(pr(),reviews(),30,HEAD,MERGE,'review/revenue-intended-probe-activation-20261208'))
        for v in ([],[{'user':{'id':OWNER},'commit_id':HEAD,'state':'APPROVED'}],[{'user':{'id':REVIEWER},'commit_id':'e'*40,'state':'APPROVED'}],reviews()+[{'user':{'id':REVIEWER},'commit_id':HEAD,'state':'DISMISSED'}]):
            with self.assertRaises(ValueError):reviewed(pr(),v,30,HEAD,MERGE,'review/revenue-intended-probe-activation-20261208')
    def test_owner_billing_decision_not_machine_free_or_write_authority(self):
        r=fresh(evidence(),billing())
        self.assertEqual(r['classification'],'OWNER_ATTESTED_FREE_MANUAL_PROBE_ONLY')
        self.assertEqual(r['machine_plan'],'UNKNOWN')
        self.assertEqual(r['authority'],'NONE')
        self.assertFalse(r['deployable'])
        for k,v in [('plan','PAID'),('worker_count',4),('durable_namespace_count',3),('zero_admission_and_nonces',False),('provider_mutations',True),('all_origin_names_absent',False)]:
            e=evidence();e[k]=v
            with self.subTest(field=k),self.assertRaises(ValueError):fresh(e,billing())
        for b in ({'result_type':'list','row_count':1,'rows':[]},{'result_type':'NoneType','row_count':None,'rows':[]},None):
            with self.assertRaises(ValueError):fresh(evidence(),b)
class SingleScope(unittest.TestCase):
    def test_exact_new_policy_requires_independent_current_approval(self):
        from activation_guard import scoped_policy_accepted
        from pathlib import Path
        body=Path(__file__).with_name('SINGLE-SCOPE-POLICY.md').read_bytes()
        p=pr();p['number']=34;p['head']['ref']='review/revenue-single-scope-policy-20261208'
        r=record();r['executor_pr']=34
        self.assertTrue(scoped_policy_accepted(p,reviews(),r,body))
        for v in ([],[{'user':{'id':OWNER},'commit_id':HEAD,'state':'APPROVED'}],[{'user':{'id':REVIEWER},'commit_id':'e'*40,'state':'APPROVED'}],reviews()+[{'user':{'id':REVIEWER},'commit_id':HEAD,'state':'DISMISSED'}]):
            with self.subTest(review=v),self.assertRaises(ValueError):scoped_policy_accepted(p,v,r,body)
        for b in (b'',body+b'x'):
            with self.assertRaises(ValueError):scoped_policy_accepted(p,reviews(),r,b)
        for k,v in [('executor_pr',30),('executor_head','d'*40),('executor_merge','e'*40),('receipt_artifact',33)]:
            bad=dict(r);bad[k]=v
            with self.subTest(k=k),self.assertRaises(ValueError):scoped_policy_accepted(p,reviews(),bad,body)
        old=pr()
        with self.assertRaises(ValueError):scoped_policy_accepted(old,reviews(),record(),body)
class ActionsRecovery(unittest.TestCase):
    def test_actions_omits_file_lists_but_not_commit_identity(self):
        e=event()
        e['commits']=[{'id':SHA}]
        e['head_commit']={'id':SHA}
        self.assertEqual(activation(e,record(),SHA,OWNER,1,NOW)['action'],'QUALIFY_INTENDED_ACCOUNT_CREATE_ONLY')
        e['head_commit']['modified']=['other.py']
        with self.assertRaises(ValueError):activation(e,record(),SHA,OWNER,1,NOW)
    def test_skipped_attempt_only_and_no_artifacts(self):
        from activation_guard import verify_skipped_attempt,OLD_RUN,OLD_JOB,OLD_ACTIVATION_SHA
        def evidence():
            run={'id':OLD_RUN,'head_sha':OLD_ACTIVATION_SHA,'head_branch':BRANCH,'event':'push','run_attempt':1,'status':'completed','conclusion':'success','repository':{'id':REPO},'head_repository':{'id':REPO},'actor':{'id':OWNER},'triggering_actor':{'id':OWNER},'path':'.github/workflows/revenue-intended-probe-activation.yml'}
            jobs={'total_count':2,'jobs':[dict(name='contract',run_id=OLD_RUN,head_sha=OLD_ACTIVATION_SHA,status='completed',conclusion='success'),dict(name='owner-one-shot',id=OLD_JOB,run_id=OLD_RUN,head_sha=OLD_ACTIVATION_SHA,status='completed',conclusion='skipped',steps=[])]}
            arts={'total_count':0,'artifacts':[]}
            return {f'actions/runs/{OLD_RUN}':run,f'actions/runs/{OLD_RUN}/jobs?per_page=100':jobs,f'actions/runs/{OLD_RUN}/artifacts?per_page=100':arts},run,jobs,arts
        d,_,_,_=evidence()
        verify_skipped_attempt(d.__getitem__)
        for field,value in [('conclusion','failure'),('conclusion','success'),('steps',[{'name':'provider'}]),('id',1)]:
            d,_,j,_=evidence()
            j['jobs'][1][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):verify_skipped_attempt(d.__getitem__)
        d,r,_,_=evidence();r['run_attempt']=2
        with self.assertRaises(ValueError):verify_skipped_attempt(d.__getitem__)
        d,_,_,a=evidence();a.update(total_count=1,artifacts=[{'id':1}])
        with self.assertRaises(ValueError):verify_skipped_attempt(d.__getitem__)
if __name__=='__main__':unittest.main(verbosity=2)
