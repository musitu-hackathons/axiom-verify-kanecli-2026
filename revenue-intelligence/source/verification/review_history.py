"""Continuity of accepted signed snapshots, not original-source authentication.
Only hashes are stored. Caller owns the same SQLite transaction as review_head.
"""
import hashlib,json

SCHEMA_VERSION=2

def initialize(db):
    db.execute('CREATE TABLE review_history (stream TEXT NOT NULL, operation TEXT NOT NULL, subject TEXT NOT NULL, snapshot TEXT NOT NULL, PRIMARY KEY(stream,operation,subject))')
    db.execute('CREATE TABLE review_binding (stream TEXT NOT NULL, kind TEXT NOT NULL, identifier TEXT NOT NULL, subject TEXT NOT NULL, PRIMARY KEY(stream,kind,identifier))')
    db.execute('PRAGMA user_version=2')

def digest(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
    return hashlib.sha256(raw).hexdigest()

def retain(db,stream,op,p,answer):
    """Fail closed on an observed history deletion, mutation or identity reuse.
    Invalid commercial answers do not replace previously accepted history.
    """
    bindings=[]
    if op=='dedupe' and answer.get('decision') in ('CLEAR_LOCAL_ONLY','COVERAGE_UNKNOWN','IN_FLIGHT','ALREADY_CONTACTED_OR_UNCERTAIN','OPT_OUT'):
        subject=digest({'buyer':p['buyer']}) # Across all projects.
        aliases=sorted({digest(a) for a in p['aliases']+[p['buyer']]})
        snapshot={'aliases':aliases,'events':[digest(e) for e in p['events']],'decision':answer['decision']}
        bindings=[('buyer_alias',a) for a in aliases]
    elif op=='replay' and answer.get('status')=='REPLAYED':
        subject=digest({'buyer':p['buyer'],'project':p['project']})
        snapshot={'events':[digest(p['registry'][i]) for i in p['event_ids']]}
    elif op=='settlement' and answer.get('status') in ('SETTLED','PARTIAL','UNPAID'):
        i=p['invoice'];subject=digest({'invoice':i['id'],'merchant':i['merchant_id']})
        snapshot={'invoice':digest(i),'receipts':{digest(r):digest(p['registry'][r]) for r in p['receipt_ids']}}
        bindings=[('merchant_receipt',digest([i['merchant_id'],r])) for r in p['receipt_ids']]
    else:return True
    old=db.execute('SELECT snapshot FROM review_history WHERE stream=? AND operation=? AND subject=?',(stream,op,subject)).fetchone()
    if old:
        prev=json.loads(old[0])
        if 'events' in snapshot and snapshot['events'][:len(prev['events'])]!=prev['events']:return False
        if 'aliases' in snapshot and not set(prev['aliases']).issubset(snapshot['aliases']):return False
        if 'receipts' in snapshot and (prev['invoice']!=snapshot['invoice'] or any(snapshot['receipts'].get(k)!=v for k,v in prev['receipts'].items())):return False
    for kind,identifier in bindings:
        owner=db.execute('SELECT subject FROM review_binding WHERE stream=? AND kind=? AND identifier=?',(stream,kind,identifier)).fetchone()
        if owner and owner[0]!=subject:return False
    for kind,identifier in bindings:
        db.execute('INSERT OR IGNORE INTO review_binding VALUES (?,?,?,?)',(stream,kind,identifier,subject))
    db.execute('INSERT INTO review_history VALUES (?,?,?,?) ON CONFLICT(stream,operation,subject) DO UPDATE SET snapshot=excluded.snapshot',(stream,op,subject,json.dumps(snapshot,sort_keys=True,separators=(',',':'))))
    return True

def identities(db,stream,buyer):
    """Resolve known exact aliases, including claims recorded before binding."""
    alias=digest(buyer)
    binding=db.execute("SELECT subject FROM review_binding WHERE stream=? AND kind='buyer_alias' AND identifier=?",(stream,alias)).fetchone()
    subject=binding[0] if binding else digest({'buyer':buyer})
    aliases={alias}
    aliases.update(row[0] for row in db.execute("SELECT identifier FROM review_binding WHERE stream=? AND kind='buyer_alias' AND subject=?",(stream,subject)))
    return subject,aliases

def remember_suppression(db,stream,buyer):
    # Sticky, negative-only reviewed claim. No grant of authority.
    db.execute("INSERT OR IGNORE INTO review_history VALUES (?,?,?,?)",(stream,'suppression',digest(buyer),'true'))

def suppressed(db,stream,buyer):
    subject,aliases=identities(db,stream,buyer)
    row=db.execute("SELECT snapshot FROM review_history WHERE stream=? AND operation='dedupe' AND subject=?",(stream,subject)).fetchone()
    if row and json.loads(row[0])['decision'] in ('OPT_OUT','ALREADY_CONTACTED_OR_UNCERTAIN'):return True
    return any(db.execute("SELECT 1 FROM review_history WHERE stream=? AND operation='suppression' AND subject=?",(stream,a)).fetchone() for a in aliases)
