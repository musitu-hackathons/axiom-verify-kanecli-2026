"""Portable, read-only staging adapter. Cloudflare runtime is separately qualified.
No user-controlled identity, key, clock, state, witness URL or enrollment.
"""
import base64, hashlib, hmac, json, sqlite3
from trust_boundary import TrustBoundary, canonical, valid_config, utc_now
from review_history import initialize as initialize_history
from recovery_anchor import fingerprint_db, TABLES

LIMIT=240_000  # Single snapshot row; fail closed instead of truncation.

def hold(reason):return {'status':'HOLD','reason':reason,'authority':'NONE'}

def export_state(db,stream,signer):
    fingerprint_db(db,stream=stream,signer=signer)
    rows={t:db.execute('SELECT '+','.join(cols)+' FROM '+t+' ORDER BY '+','.join(cols)).fetchall() for t,cols in TABLES.items()}
    body=canonical(rows).decode('ascii')
    if len(body)>LIMIT:raise ValueError('state too large')
    return body

def load_state(body,stream,signer):
    if not isinstance(body,str) or not 0<len(body)<=LIMIT:raise ValueError('missing or oversized state')
    rows=json.loads(body)
    if set(rows)!=set(TABLES):raise ValueError('state schema')
    db=sqlite3.connect(':memory:',isolation_level=None)
    try:
        db.execute('CREATE TABLE review_head (stream TEXT PRIMARY KEY, signer TEXT NOT NULL, seq INTEGER NOT NULL, digest TEXT NOT NULL, checked_at TEXT NOT NULL)')
        initialize_history(db)
        for table,cols in TABLES.items():
            db.executemany('INSERT INTO '+table+' VALUES ('+','.join('?' for _ in cols)+')',rows[table])
        if export_state(db,stream,signer)!=body:raise ValueError('noncanonical state')
        return db
    except BaseException:db.close();raise

def public_der(pem):
    if not isinstance(pem,bytes) or len(pem)>8192:raise ValueError('invalid PEM')
    lines=pem.strip().splitlines()
    if len(lines)<3 or lines[0]!=b'-----BEGIN PUBLIC KEY-----' or lines[-1]!=b'-----END PUBLIC KEY-----':raise ValueError('invalid PEM')
    der=base64.b64decode(b''.join(lines[1:-1]),validate=True)
    if len(der)!=44 or not der.startswith(bytes.fromhex('302a300506032b6570032100')):raise ValueError('not Ed25519 SPKI')
    return der

class PortableBoundary(TrustBoundary):
    def __init__(self,pin,body,*,stream,expected_key_sha256,minimum_sequence,clock=utc_now):
        if not valid_config(stream,expected_key_sha256,minimum_sequence):raise ValueError('invalid configuration')
        super().__init__('.', '.',stream=stream,expected_key_sha256=expected_key_sha256,minimum_sequence=minimum_sequence,clock=clock,witness=True)
        self.pin=pin;self.body=body
    def read_pin(self):return self.pin
    def open_state(self):return load_state(self.body,self.stream,self.expected_key_sha256)
    async def review(self,envelope,verify,witness,commit):
        steps=self.evaluate_steps(envelope)
        try:
            request=next(steps)
            while True:
                kind=request[0]
                if kind=='signature':
                    try:der=public_der(request[1])
                    except ValueError:answer='PIN_ALGORITHM_INVALID'
                    else:answer=None if await verify(der,*request[2:]) is True else 'SIGNATURE_REJECTED'
                elif kind=='witness':answer=await witness(*request[1:])
                elif kind=='persist':answer=commit(self.body,export_state(request[1],self.stream,self.expected_key_sha256))
                else:raise ValueError('unexpected step')
                request=steps.send(answer)
        except StopIteration as done:return done.value
        except Exception:return hold('VALIDATOR_UNAVAILABLE_OR_INVALID')
        finally:steps.close()


def bearer_ok(header,expected):
    import re
    return isinstance(header,str) and bool(re.fullmatch(r'Bearer [A-Za-z0-9_-]{43,128}',header)) and isinstance(expected,str) and hmac.compare_digest(hashlib.sha256(header[7:].encode()).hexdigest(),expected)
