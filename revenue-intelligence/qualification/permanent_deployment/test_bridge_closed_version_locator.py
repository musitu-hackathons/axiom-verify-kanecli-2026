import unittest
from bridge_preview_provider import preview_url
from bridge_preview_open import OpenOnly
from test_bridge_post_expiry_readback import Opener
from test_bridge_preview_watchdog import A,C,D,ACCOUNT,TOKEN
class Tests(unittest.TestCase):
    def test_opening_remains_strict_when_routable_urls_empty(self):
        op=Opener();op.urls=[];op.reopen=True;op.samples=1
        api=OpenOnly(ACCOUNT,TOKEN,'origin','issuer',op)
        api._used=True
        lease={'side':'origin','role':'issuer','candidate_version':C,'active_version':A,'deployment_id':D,'history':[A,C]}
        with self.assertRaises(ValueError):api.verify_opened(lease)
        self.assertTrue(op.calls)
    def test_wrong_or_extra_routable_urls_never_accepted(self):
        from bridge_preview_provider import closed_preview_locator
        url='https://abcdef01-musitu-revenue-v2-issuer-origin.musitu-revenue-intelligence.workers.dev'
        for urls in (['https://unexpected.invalid'],[url,'https://unexpected.invalid'],None,''):
            with self.assertRaises(ValueError):closed_preview_locator({'id':C,'urls':urls},'issuer','origin',C)
        self.assertEqual(closed_preview_locator({'id':C,'urls':[]},'issuer','origin',C),url)
        self.assertEqual(closed_preview_locator({'id':C,'urls':[url]},'issuer','origin',C),url)
        with self.assertRaises(ValueError):preview_url({'id':C,'urls':[]},'issuer','origin',C)
if __name__=='__main__':unittest.main()
