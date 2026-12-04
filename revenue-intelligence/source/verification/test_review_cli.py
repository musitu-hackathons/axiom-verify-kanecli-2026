import json,subprocess,sys,tempfile,unittest
from pathlib import Path
SCRIPT=Path(__file__).with_name('review_cli.py')
class CLITests(unittest.TestCase):
    def call(self,raw):
        with tempfile.TemporaryDirectory() as d:
            p=subprocess.run([sys.executable,str(SCRIPT),'--public-key',d+'/missing','--state',d+'/state','--stream','test','--expected-key-sha256','0'*64,'--minimum-sequence','1'],input=raw,capture_output=True)
            self.assertEqual(p.returncode,2);return json.loads(p.stdout)
    def test_missing_key(self):self.assertEqual(self.call(b'{"document":{},"signature":"abc"}')['authority'],'NONE')
    def test_duplicate_key(self):self.assertEqual(self.call(b'{"document":{},"document":{},"signature":"abc"}')['reason'],'INVALID_INPUT')
    def test_invalid_json(self):self.assertEqual(self.call(b'not-json')['status'],'HOLD')
    def test_tool_unavailable_cannot_promote(self):self.assertEqual(self.call(b'{"status":"VERIFIED_OPPORTUNITY"}')['status'],'HOLD')
