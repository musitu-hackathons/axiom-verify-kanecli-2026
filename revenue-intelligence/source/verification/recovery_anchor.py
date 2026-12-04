"""Offline logical state fingerprint; pin independently, never beside untrusted state.

This detects rollback to a state different from the operator's current pin. It
cannot detect rollback of both state and pin, and is not an external anchor.
Stop all writers while computing or checking a recovery fingerprint.
"""
import argparse
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import re
import sqlite3
import sys

from review_history import SCHEMA_VERSION
from evidence import key, stamp

HEX = re.compile(r'[0-9a-f]{64}')
TABLES = {
    'review_head': ('stream', 'signer', 'seq', 'digest', 'checked_at'),
    'review_history': ('stream', 'operation', 'subject', 'snapshot'),
    'review_binding': ('stream', 'kind', 'identifier', 'subject'),
}


def fingerprint(path, *, stream, signer):
    if not key(stream) or not isinstance(signer, str) or not HEX.fullmatch(signer):
        raise ValueError('invalid operator identity')
    # Never create, repair, enroll or modify the supplied database.
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro',
                                 uri=True, isolation_level=None, timeout=5)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        return fingerprint_db(db, stream=stream, signer=signer)


def fingerprint_db(db, *, stream, signer):
    """Commit to the caller's existing transaction; never opens another connection."""
    if not key(stream) or not isinstance(signer, str) or not HEX.fullmatch(signer):
        raise ValueError('invalid operator identity')
    if db.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
        raise ValueError('state integrity failed')
    if db.execute('PRAGMA user_version').fetchone() != (SCHEMA_VERSION,):
        raise ValueError('unqualified state schema')
    schema = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
    if {r[1] for r in schema if r[0] == 'table'} != set(TABLES):
        raise ValueError('unexpected state tables')
    if any(r[0] not in ('table', 'index') for r in schema):
        raise ValueError('unexpected schema object')
    rows = {}
    for table, cols in TABLES.items():
        if tuple(r[1] for r in db.execute('PRAGMA table_info(' + table + ')')) != cols:
            raise ValueError('unexpected state columns')
        rows[table] = db.execute('SELECT ' + ','.join(cols) + ' FROM ' + table +
                                 ' ORDER BY ' + ','.join(cols)).fetchall()
        if any(r[0] != stream for r in rows[table]):
            raise ValueError('foreign stream state')
    heads = rows['review_head']
    if len(heads) != 1 or heads[0][1] != signer:
        raise ValueError('unqualified state identity')
    _, _, seq, digest, checked_at = heads[0]
    if type(seq) is not int or seq < 0 or (digest != '' and not HEX.fullmatch(digest)):
        raise ValueError('invalid review head')
    stamp(checked_at)
    state = {'format': 'musitu-recovery-anchor-v1', 'version': SCHEMA_VERSION,
             'schema': schema, 'rows': rows}
    data = json.dumps(state, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')
    return hashlib.sha256(data).hexdigest(), seq


def verify(path, *, stream, signer, expected):
    if not isinstance(expected, str) or not HEX.fullmatch(expected):
        return False
    try:
        actual, _ = fingerprint(path, stream=stream, signer=signer)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, OSError, sqlite3.Error):
        return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=('fingerprint', 'verify'))
    p.add_argument('--state', required=True)
    p.add_argument('--stream', required=True)
    p.add_argument('--expected-key-sha256', required=True)
    p.add_argument('--expected', help='independently stored current fingerprint')
    a = p.parse_args()
    try:
        if a.operation == 'verify':
            ok = verify(a.state, stream=a.stream, signer=a.expected_key_sha256, expected=a.expected)
            print(json.dumps({'status': 'MATCH' if ok else 'HOLD', 'authority': 'NONE'}))
            return 0 if ok else 2
        if a.expected is not None:
            raise ValueError('unexpected pin')
        digest, seq = fingerprint(a.state, stream=a.stream, signer=a.expected_key_sha256)
        print(json.dumps({'status': 'FINGERPRINT_ONLY', 'sha256': digest, 'sequence': seq, 'authority': 'NONE'}))
        return 0
    except (ValueError, TypeError, OSError, sqlite3.Error):
        print(json.dumps({'status': 'HOLD', 'authority': 'NONE'}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
