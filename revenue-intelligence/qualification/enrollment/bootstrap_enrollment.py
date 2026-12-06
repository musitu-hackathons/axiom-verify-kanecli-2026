"""One-time genesis initialization for temporary bootstrap modules only.

Do not include in permanent runtime. Missing state after cutover must HOLD.
The custodian must independently retain the genesis pin and revoke bootstrap
credentials before customer admission. This cannot prove separate custody.
"""
import hashlib,json,re
from cloudflare_port import bearer_ok,load_state,LIMIT
from recovery_anchor import fingerprint_db
from review_cli import unique
from witness import valid

def digest(s):return hashlib.sha256(s.encode('ascii')).hexdigest()
def hexpin(s):return isinstance(s,str) and bool(re.fullmatch(r'[0-9a-f]{64}',s))
def reject_constant(_):raise ValueError('invalid constant')
def parse(raw,limit):
    if not isinstance(raw,str) or not 0<len(raw.encode('utf-8'))<=limit:raise ValueError('invalid body')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
def empty(sql,table):
    return sql.exec('SELECT count(*) AS n FROM sqlite_schema WHERE name=?',table).one().n==0
def genesis(value):
    return isinstance(value,list) and valid(value) and value[1]==0
def credential(auth,pin,other):
    return hexpin(pin) and hexpin(other) and pin!=other and bearer_ok(auth,pin)
def witness_enroll(sql,raw,auth,*,stream,expected,enroll_pin,advance_pin):
    try:
        if not credential(auth,enroll_pin,advance_pin) or not genesis(expected):return False
        p=parse(raw,1024)
        if not isinstance(p,dict) or set(p)!={'stream','genesis'} or not isinstance(stream,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',stream) or p['stream']!=stream or p['genesis']!=expected or not genesis(p['genesis']):return False
        if not empty(sql,'witness_state'):return False
        sql.exec('CREATE TABLE witness_state(id INTEGER PRIMARY KEY CHECK(id=1),digest TEXT NOT NULL,seq TEXT NOT NULL)')
        sql.exec('INSERT INTO witness_state VALUES(1,?,?)',expected[0],str(expected[1]))
        row=sql.exec('SELECT digest,seq FROM witness_state WHERE id=1').one()
        return [row.digest,row.seq]==[expected[0],str(expected[1])]
    except Exception:return False
async def tenant_enroll(sql,raw,auth,*,tenant,config,expected,enroll_pin,confirm):
    try:
        if not credential(auth,enroll_pin,digest(config['witness_token'])) or not genesis(expected):return False
        p=parse(raw,LIMIT+4096)
        if not isinstance(p,dict) or set(p)!={'tenant','body'} or p['tenant']!=tenant or not isinstance(tenant,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',tenant):return False
        if not empty(sql,'reviewed_state'):return False
        db=load_state(p['body'],config['stream'],config['pin'])
        try:actual=list(fingerprint_db(db,stream=config['stream'],signer=config['pin']))
        finally:db.close()
        if actual!=expected:return False
        # Witness must already independently hold this exact genesis.
        if await confirm(actual) is not True:return False
        # The network await can interleave with another request; do not overwrite.
        if not empty(sql,'reviewed_state'):return False
        sql.exec('CREATE TABLE reviewed_state(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL)')
        sql.exec('INSERT INTO reviewed_state VALUES(1,?)',p['body'])
        return sql.exec('SELECT body FROM reviewed_state WHERE id=1').one().body==p['body']
    except Exception:return False
