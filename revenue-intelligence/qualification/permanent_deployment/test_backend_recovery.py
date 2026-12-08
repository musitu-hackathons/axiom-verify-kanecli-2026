import unittest,urllib.request
from backend_recovery import namespace_inventory,read_only_request
class RecoveryBoundary(unittest.TestCase):
    def test_total_and_count_only_terminal_page(self):
        rows=[{'id':'one'},{'id':'two'},{'id':'three'}]
        for info in ({'page':1,'per_page':100,'count':3,'total_count':3},{'page':1,'per_page':100,'count':3}):
            calls=[]
            def fetch(page):
                calls.append(page)
                return (rows,info) if page==1 else ([],{'page':2,'per_page':100,'count':0})
            self.assertEqual(namespace_inventory(fetch),rows)
            self.assertEqual(calls,[1] if 'total_count' in info else [1,2])
    def test_incomplete_duplicate_or_wrong_page_rejected(self):
        rows=[{'id':'one'},{'id':'two'},{'id':'three'}]
        for first,second in [
            ((rows,{'page':2,'per_page':100,'count':3,'total_count':3}),None),
            ((rows,{'page':1,'per_page':100,'count':3,'total_count':4}),None),
            ((rows+[rows[0]],{'page':1,'per_page':100,'count':4,'total_count':4}),None),
            ((rows,{'page':1,'per_page':100,'count':3}),([{'id':'four'}],{'page':2,'per_page':100,'count':1})),
            ((rows,{'page':1,'per_page':100,'count':2}),None),
        ]:
            with self.assertRaises(ValueError):namespace_inventory(lambda p:first if p==1 else second)
    def test_transport_only_exact_read_endpoints(self):
        base='https://api.cloudflare.com/client/v4/accounts/'+'a'*32+'/workers'
        def req(path,method='GET',data=None):return urllib.request.Request(base+path,method=method,data=data)
        self.assertTrue(read_only_request(req('/scripts')))
        self.assertTrue(read_only_request(req('/scripts/musitu-revenue-v2-resource-backend/content/v2')))
        self.assertTrue(read_only_request(req('/durable_objects/namespaces?page=2&per_page=100')))
        for r in (req('/scripts','POST',b'x'),req('/scripts/musitu-revenue-v2-resource-backend','PUT',b'x'),req('/scripts/musitu-revenue-v2-resource-backend/settings','GET',b'x'),req('/scripts/foreign/settings'),req('/scripts/musitu-revenue-v2-resource-backend/subdomain','POST'),urllib.request.Request('https://example.com/')):
            self.assertFalse(read_only_request(r))
class ExplicitSqliteEvidence(unittest.TestCase):
    def test_live_shape_without_export_object_requires_explicit_sqlite_and_exact_binding(self):
        from disabled_deploy import sqlite_match,NAMES
        name=NAMES['backend'];entry={'id':name,'migration_tag':'v1'}
        binding={'name':'REVIEW_STATE','type':'durable_object_namespace','class_name':'TenantReviewState','namespace_id':'n'}
        row={'id':'n','script':name,'class':'TenantReviewState','use_sqlite':True}
        self.assertTrue(sqlite_match(entry,[binding],[row]))
        for bad in (dict(row,use_sqlite=False),dict(row,use_sqlite=None),{k:v for k,v in row.items() if k!='use_sqlite'},dict(row,id='foreign'),dict(row,script='foreign'),dict(row,**{'class':'Other'})):
            self.assertFalse(sqlite_match(entry,[binding],[bad]))
        self.assertFalse(sqlite_match(entry,[binding],[row,row]))
        self.assertFalse(sqlite_match(dict(entry,migration_tag='v0'),[binding],[row]))
        self.assertFalse(sqlite_match(entry,[dict(binding,namespace_id='foreign')],[row]))
        self.assertFalse(sqlite_match(dict(entry,exports={'TenantReviewState':{'type':'durable-object','storage':'kv'}}),[binding],[row]))
class OwnerAuthorization(unittest.TestCase):
    def test_exact_owner_merge_without_reviewer(self):
        from backend_recovery import owner_merged,REPO,OWNER,BRANCH,REVIEW_BRANCH
        h='a'*40;m='b'*40
        p={'number':38,'merged':True,'merge_commit_sha':m,'merged_by':{'id':OWNER},'head':{'sha':h,'ref':REVIEW_BRANCH,'repo':{'id':REPO}},'base':{'ref':BRANCH,'repo':{'id':REPO}}}
        self.assertTrue(owner_merged(p,38,h,m,REVIEW_BRANCH))
        for change in ({'merged':False},{'merged_by':{'id':362307020}},{'merged_by':None},{'merge_commit_sha':'c'*40},{'head':dict(p['head'],sha='c'*40)},{'head':dict(p['head'],repo={'id':1})},{'base':dict(p['base'],ref='main')}):
            self.assertFalse(owner_merged(dict(p,**change),38,h,m,REVIEW_BRANCH))
if __name__=='__main__':unittest.main(verbosity=2)
