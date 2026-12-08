import unittest
from rollback_baseline import deployment_pointer
D='182bd5e5-6e1a-4fe4-a799-aa6d9a6ab26e'
V='023e105f-2a42-4f8b-a1c1-73f6a2a30c0f'
O='8f47aba5-960b-45af-ad06-cc17d06a71ac'
def row():
    return {'id':D,'strategy':'percentage','versions':[{'version_id':V,'percentage':100}]}
class RollbackPointer(unittest.TestCase):
    def test_exact_active_single_version(self):
        self.assertEqual(deployment_pointer({'deployments':[row()]}),{'deployment_id':D,'version_id':V})
    def test_ambiguous_or_malformed_distribution_denied(self):
        for value in (None,{}, {'deployments':[]},{'deployments':[dict(row(),strategy='unknown')]},{'deployments':[dict(row(),id='foreign')]},{'deployments':[dict(row(),versions=[{'version_id':V,'percentage':99},{'version_id':O,'percentage':1}])]},{'deployments':[dict(row(),versions=[{'version_id':V,'percentage':True}])]},{'deployments':[dict(row(),versions=[{'version_id':'foreign','percentage':100}])]}):
            with self.assertRaises(ValueError):deployment_pointer(value)
if __name__=='__main__':unittest.main(verbosity=2)
