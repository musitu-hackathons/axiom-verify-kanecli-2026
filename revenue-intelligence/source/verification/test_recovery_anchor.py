"""Synthetic state tests and actual gateway startup after destructive restore."""
import hashlib
from pathlib import Path
import secrets
import select
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from recovery_anchor import fingerprint, verify
from trust_boundary import initialize_state

GATEWAY = Path(__file__).with_name('mcp_gateway.py')


class RecoveryAnchorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / 'state.db'
        self.pin = hashlib.sha256(b'synthetic key').hexdigest()
        self.public = self.root / 'public.pem'
        self.public.write_bytes(b'synthetic key')
        initialize_state(self.state, stream='test-stream', expected_key_sha256=self.pin, minimum_sequence=1)

    def fingerprint(self):
        return fingerprint(self.state, stream='test-stream', signer=self.pin)[0]

    def verify(self, expected):
        return verify(self.state, stream='test-stream', signer=self.pin, expected=expected)

    def insert_suppression(self):
        with closing(sqlite3.connect(self.state)) as db:
            db.execute('INSERT INTO review_history VALUES (?,?,?,?)', ('test-stream', 'suppression', 'synthetic', 'true'))
            db.execute('UPDATE review_head SET seq=1,digest=?', ('a'*64,))
            db.commit()

    def gateway(self, anchor):
        args = [sys.executable, str(GATEWAY), '--port', '0', '--public-key', str(self.public),
                '--state', str(self.state), '--stream', 'test-stream', '--expected-key-sha256', self.pin,
                '--minimum-sequence', '1', '--token-sha256', hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
                '--recovery-anchor-sha256', anchor]
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def cleanup():
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()
            proc.stdout.close(); proc.stderr.close()
        self.addCleanup(cleanup)
        self.assertTrue(select.select([proc.stdout], [], [], 10)[0])
        return proc, proc.stdout.readline().strip()

    def test_exact_copy_matches(self):
        self.insert_suppression()
        pin = self.fingerprint()
        backup = self.root / 'backup.db'
        shutil.copyfile(self.state, backup)
        self.assertTrue(verify(backup, stream='test-stream', signer=self.pin, expected=pin))

    def test_whole_file_rollback_rejected(self):
        old = self.root / 'old.db'
        shutil.copyfile(self.state, old)
        self.insert_suppression()
        latest = self.fingerprint()
        shutil.copyfile(old, self.state)
        self.assertFalse(self.verify(latest))
        proc, line = self.gateway(latest)
        self.assertEqual(line, '')
        self.assertEqual(proc.wait(timeout=5), 2)
        self.assertIn('recovery anchor mismatch', proc.stderr.read())

    def test_current_anchor_allows_listen(self):
        self.insert_suppression()
        proc, line = self.gateway(self.fingerprint())
        self.assertTrue(line.isdigit())
        self.assertIsNone(proc.poll())

    def test_same_head_history_tampering_rejected(self):
        self.insert_suppression()
        latest = self.fingerprint()
        with closing(sqlite3.connect(self.state)) as db:
            db.execute('DELETE FROM review_history')
            db.commit()
        self.assertFalse(self.verify(latest))

    def test_wrong_stream_and_signer_rejected(self):
        pin = self.fingerprint()
        self.assertFalse(verify(self.state, stream='other', signer=self.pin, expected=pin))
        self.assertFalse(verify(self.state, stream='test-stream', signer='b'*64, expected=pin))

    def test_missing_database_not_created(self):
        pin = self.fingerprint()
        self.state.unlink()
        self.assertFalse(self.verify(pin))
        self.assertFalse(self.state.exists())

    def test_schema_modification_rejected(self):
        pin = self.fingerprint()
        with closing(sqlite3.connect(self.state)) as db:
            db.execute('CREATE TRIGGER shadow AFTER INSERT ON review_history BEGIN DELETE FROM review_history; END')
            db.commit()
        self.assertFalse(self.verify(pin))

    def test_invalid_pin_rejected(self):
        self.assertFalse(self.verify(''))
        self.assertFalse(self.verify('not-a-digest'))


if __name__ == '__main__':
    unittest.main()
