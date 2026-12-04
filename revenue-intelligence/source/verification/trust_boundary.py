"""Optional read-only verifier for independently signed reviewer snapshots.
Operator must protect pinned public key, stream, clock and SQLite state outside
agent control. Signatures authenticate reviewer bytes, not truth of claims.
No network, dispatch, signing key generation, or production trust enrollment.
"""
import base64,binascii,hashlib,json,os,re,sqlite3,subprocess,tempfile
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone,timedelta
from evidence import assess,reconcile,key,stamp
from commercial import offer
from pipeline import replay,authorization
from procurement import extract
from ledger import Ledger
from review_history import initialize as initialize_history, retain as retain_history, suppressed as persisted_suppression, remember_suppression, SCHEMA_VERSION

MAX_BYTES=2_000_000

def canonical(doc):
    return json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')

def utc_now():return datetime.now(timezone.utc).isoformat()

def valid_config(stream,expected_key_sha256,minimum_sequence):
    return key(stream) and isinstance(expected_key_sha256,str) and bool(re.fullmatch(r'[0-9a-f]{64}',expected_key_sha256)) and type(minimum_sequence) is int and 1<=minimum_sequence<=2**63-1

def initialize_state(state,*,stream,expected_key_sha256,minimum_sequence):
    """Explicit offline operator enrollment. Never called by evaluate or CLI.
    Operator must not initialize again after state loss without external recovery.
    """
    if not valid_config(stream,expected_key_sha256,minimum_sequence):raise ValueError('invalid operator configuration')
    state=Path(state)
    fd=os.open(state,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    try:
        with closing(sqlite3.connect(state.resolve().as_uri()+'?mode=rw',uri=True)) as db:
            db.execute('CREATE TABLE review_head (stream TEXT PRIMARY KEY, signer TEXT NOT NULL, seq INTEGER NOT NULL, digest TEXT NOT NULL, checked_at TEXT NOT NULL)')
            db.execute('INSERT INTO review_head VALUES (?,?,?,?,?)',(stream,expected_key_sha256,minimum_sequence-1,'','1970-01-01T00:00:00+00:00'))
            initialize_history(db)
            db.commit()
    except Exception:
        # Keep a failed bootstrap file; require operator investigation.
        raise

def contact_snapshot(payload,now):
    """Replay reviewer-signed contact history in memory only; never reserve real outreach."""
    def result(decision):return {'decision':decision,'execution_authority':'NONE','scope':'REVIEWED_SNAPSHOT_ONLY'}
    if not isinstance(payload['events'],list) or len(payload['events'])>10000 or not isinstance(payload['aliases'],list):return result('HISTORY_INVALID')
    ledger=Ledger()
    try:
        ledger.register(payload['buyer'],payload['aliases'])
        if ledger.resolve(payload['alias'])!=payload['buyer']:return result('IDENTITY_UNKNOWN')
        actions=set()
        for e in payload['events']:
            if not isinstance(e,dict) or set(e)!={'action','project','channel','kind','ts','evidence'} or not key(e['action']) or e['action'] in actions or stamp(e['ts'])>now:return result('HISTORY_INVALID')
            actions.add(e['action'])
            if e['kind']=='reserved':
                status=ledger.reserve(payload['buyer'],e['action'],e['project'],e['channel'],e['ts'],e['evidence'],True)
                if status!='RESERVED':return result('HISTORY_INVALID')
            else:
                status=ledger.record(payload['buyer'],e['action'],e['project'],e['channel'],e['kind'],e['ts'],e['evidence'])
                if status!='RECORDED':return result('HISTORY_INVALID')
        decision=ledger.decision(payload['alias'])
        if decision=='CLEAR_LOCAL_ONLY' and payload['coverage_complete'] is not True:decision='COVERAGE_UNKNOWN'
        return result(decision)
    except (ValueError,TypeError,KeyError,sqlite3.Error):return result('HISTORY_INVALID')
    finally:ledger.close()

class TrustBoundary:
    def __init__(self,public_key,state,*,stream,expected_key_sha256,minimum_sequence,clock=utc_now,witness=None):
        self.public_key=Path(public_key);self.state=Path(state);self.stream=stream;self.clock=clock
        self.expected_key_sha256=expected_key_sha256;self.minimum_sequence=minimum_sequence;self.witness=witness
    def open_state(self):
        return sqlite3.connect(self.state.resolve().as_uri()+'?mode=rw',uri=True,timeout=5,isolation_level=None)
    def read_pin(self):
        with self.public_key.open('rb') as pin:return pin.read(8193)
    def evaluate(self,envelope):
        steps=self.evaluate_steps(envelope)
        try:
            request=next(steps)
            while True:
                if request[0]=='signature':
                    answer=openssl_verify(*request[1:])
                elif request[0]=='witness':answer=self.witness.advance(*request[1:])
                elif request[0]=='persist':answer=True
                else:raise ValueError('unexpected step')
                request=steps.send(answer)
        except StopIteration as done:return done.value
        except Exception:return {'status':'HOLD','reason':'VALIDATOR_UNAVAILABLE_OR_INVALID','authority':'NONE'}
        finally:steps.close()
    def evaluate_steps(self,envelope):
        def hold(reason):return {'status':'HOLD','reason':reason,'authority':'NONE'}
        try:
            if not isinstance(envelope,dict) or set(envelope)!={'document','signature'}:return hold('ENVELOPE_INVALID')
            d=envelope['document'];raw=canonical(d)
            if len(raw)>MAX_BYTES or not isinstance(d,dict):return hold('DOCUMENT_INVALID')
            if not isinstance(envelope['signature'],str) or len(envelope['signature'])!=88:return hold('SIGNATURE_INVALID')
            sig=base64.b64decode(envelope['signature'],validate=True)
            if len(sig)!=64:return hold('SIGNATURE_INVALID')
            # Only operator-provisioned public key is used. No key or clock in request.
            if not valid_config(self.stream,self.expected_key_sha256,self.minimum_sequence):return hold('PIN_INVALID')
            pinned=self.read_pin()
            fingerprint=hashlib.sha256(pinned).hexdigest()
            if len(pinned)>8192 or fingerprint!=self.expected_key_sha256:return hold('PIN_INVALID')
            signature_error=yield ('signature',pinned,raw,sig)
            if signature_error is not None:return hold(signature_error)
            if set(d)!={'schema','stream','sequence','issued_at','expires_at','operation','subject','payload'} or d['schema']!='musitu-review-v1' or d['stream']!=self.stream or not key(self.stream):return hold('SCHEMA_OR_STREAM_INVALID')
            n=d['sequence'];now=stamp(self.clock());start=stamp(d['issued_at']);end=stamp(d['expires_at'])
            if type(n) is not int or not self.minimum_sequence<=n<=2**63-1 or not start<=now<end or end-start>timedelta(minutes=15):return hold('SEQUENCE_OR_FRESHNESS_INVALID')
            p=d['payload'];s=d['subject'];op=d['operation'];as_of=now.isoformat();qualification=None
            if not isinstance(p,dict) or not isinstance(s,dict):return hold('SUBJECT_INVALID')
            if op=='qualify' and set(p)=={'candidate','registry'}:
                c=p['candidate']
                if not isinstance(c,dict) or s!={'buyer':c.get('buyer_id'),'project':c.get('project_id')}:return hold('SUBJECT_MISMATCH')
                answer=qualification=assess(c,p['registry'],as_of)
            elif op=='procurement' and set(p)=={'release','source'}:
                r=p['release']
                if not isinstance(r,dict) or not isinstance(r.get('buyer'),dict) or s!={'buyer':r['buyer'].get('id'),'project':r.get('ocid')} or not all(map(key,s.values())):return hold('SUBJECT_MISMATCH')
                answer=extract(r,p['source'],as_of)
            elif op=='dedupe' and set(p)=={'buyer','project','alias','aliases','coverage_complete','events'}:
                if s!={'buyer':p['buyer'],'project':p['project']} or not all(map(key,s.values())):return hold('SUBJECT_MISMATCH')
                answer=contact_snapshot(p,now)
            elif op=='authorization_preview' and set(p)=={'action','grant','candidate','registry','ledger_status'}:
                a=p['action'];c=p['candidate']
                if not isinstance(a,dict) or not isinstance(c,dict) or s!={'buyer':a.get('buyer'),'project':a.get('project')} or s!={'buyer':c.get('buyer_id'),'project':c.get('project_id')} or not all(map(key,s.values())):return hold('SUBJECT_MISMATCH')
                # The same signer cannot establish independent owner authority. Recompute
                # qualification but return a non-executing eligibility preview only.
                qualification=assess(c,p['registry'],as_of)
                decision=authorization(a,p['grant'],qualification,p['ledger_status'],as_of)
                answer={'decision':'ELIGIBLE_FOR_OWNER_REVIEW_ONLY' if decision['decision']=='ALLOW_ONE' else 'DENY','reason':decision['reason'],'execution_authority':'NONE'}
            elif op=='settlement' and set(p)=={'invoice','receipt_ids','registry'}:
                i=p['invoice']
                if not isinstance(i,dict) or s!={'invoice':i.get('id'),'merchant':i.get('merchant_id')}:return hold('SUBJECT_MISMATCH')
                answer=reconcile(i,p['receipt_ids'],p['registry'])
            elif op=='offer' and set(p)=={'buyer','project','requirements','quote'}:
                if s!={'buyer':p['buyer'],'project':p['project']} or not all(map(key,s.values())):return hold('SUBJECT_MISMATCH')
                answer=offer(p['requirements'],p['quote'],as_of)
            elif op=='replay' and set(p)=={'buyer','project','event_ids','registry'}:
                if s!={'buyer':p['buyer'],'project':p['project']} or not all(map(key,s.values())):return hold('SUBJECT_MISMATCH')
                answer=replay(p['buyer'],p['project'],p['event_ids'],p['registry'],as_of)
            else:return hold('OPERATION_NOT_SUPPORTED')
            digest=hashlib.sha256(raw).hexdigest()
            # Do not create missing state, accept another stream, or enroll a key at request time.
            with closing(self.open_state()) as db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('PRAGMA user_version').fetchone()!=(SCHEMA_VERSION,):
                    db.rollback();return hold('STATE_SCHEMA_UNQUALIFIED')
                prev=db.execute('SELECT signer,seq,digest,checked_at FROM review_head WHERE stream=?',(self.stream,)).fetchone()
                if not prev or prev[0]!=fingerprint or prev[1]<self.minimum_sequence-1 or now<stamp(prev[3]) or n<prev[1] or (n==prev[1] and digest!=prev[2]):
                    db.rollback();return hold('ROLLBACK_OR_EQUIVOCATION')
                if self.witness is not None:
                    from recovery_anchor import fingerprint_db
                    before=fingerprint_db(db,stream=self.stream,signer=fingerprint)
                if op in ('qualify','authorization_preview') and persisted_suppression(db,self.stream,s.get('buyer')):
                    db.rollback();return hold('PERSISTED_CONTACT_SUPPRESSION')
                if not retain_history(db,self.stream,op,d['payload'],answer):
                    db.rollback();return hold('HISTORY_CONTINUITY_CONFLICT')
                if qualification and 'G07:DURABLE_SUPPRESSION' in qualification.get('reasons',[]):
                    remember_suppression(db,self.stream,s['buyer'])
                if op=='dedupe' and persisted_suppression(db,self.stream,s['buyer']) and answer.get('decision') not in ('OPT_OUT','ALREADY_CONTACTED_OR_UNCERTAIN'):
                    answer={'decision':'ALREADY_CONTACTED_OR_UNCERTAIN','execution_authority':'NONE','scope':'REVIEWED_SNAPSHOT_ONLY'}
                db.execute('UPDATE review_head SET seq=?,digest=?,checked_at=? WHERE stream=?',(n,digest,as_of,self.stream))
                if self.witness is not None:
                    after=fingerprint_db(db,stream=self.stream,signer=fingerprint)
                    if (yield ('witness',before,after)) is not True:
                        db.rollback();return hold('WITNESS_NOT_COMMITTED')
                db.commit()
                if (yield ('persist',db)) is not True:return hold('STATE_NOT_COMMITTED')
            return {'status':'REVIEW_SIGNATURE_VALID','authority':'READ_ONLY','document_sha256':digest,'signer_key_sha256':fingerprint,'sequence':n,'result':answer}
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError,OSError,sqlite3.Error,subprocess.SubprocessError,binascii.Error):return hold('VALIDATOR_UNAVAILABLE_OR_INVALID')


def openssl_verify(pinned,raw,sig):
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);(p/'key').write_bytes(pinned);(p/'msg').write_bytes(raw);(p/'sig').write_bytes(sig)
        der=subprocess.run(['openssl','pkey','-pubin','-in',str(p/'key'),'-outform','DER'],capture_output=True,timeout=5)
        if der.returncode or len(der.stdout)!=44 or not der.stdout.startswith(bytes.fromhex('302a300506032b6570032100')):return 'PIN_ALGORITHM_INVALID'
        result=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-rawin','-inkey',str(p/'key'),'-in',str(p/'msg'),'-sigfile',str(p/'sig')],capture_output=True,timeout=5)
        if result.returncode:return 'SIGNATURE_REJECTED'
    return None
