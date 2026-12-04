"""Local append-only acquisition ledger. No sending or remote database.
Caller supplies canonical buyer IDs from independent identity review.
SQLite transaction prevents duplicate reservations inside a single shared DB.
Never commit a populated database with buyer/contact data to a public repository.
"""
import sqlite3
from contextlib import contextmanager
from evidence import key, stamp

CHANNELS={'email','marketplace','procurement','phone','whatsapp','linkedin','website'}
EVENTS={'reserved','sent','responded','declined','cancelled','unknown','opt_out'}
TERMINAL={'sent','responded','declined','unknown','opt_out'}

class Ledger:
    def __init__(self,path=':memory:'):
        self.db=sqlite3.connect(path,isolation_level=None,timeout=5)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS buyers(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS aliases(alias TEXT PRIMARY KEY,buyer TEXT NOT NULL REFERENCES buyers(id));
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, action TEXT NOT NULL UNIQUE, buyer TEXT NOT NULL REFERENCES buyers(id), project TEXT NOT NULL, channel TEXT NOT NULL, kind TEXT NOT NULL, ts TEXT NOT NULL, evidence TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS events_buyer ON events(buyer,seq);
        ''')
    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try: yield; self.db.execute('COMMIT')
        except BaseException: self.db.execute('ROLLBACK');raise
    def close(self): self.db.close()
    def register(self,buyer,aliases):
        if not key(buyer) or not isinstance(aliases,list) or any(not key(a) for a in aliases): raise ValueError('invalid identity')
        with self.tx():
            self.db.execute('INSERT OR IGNORE INTO buyers VALUES(?)',(buyer,))
            for a in set(aliases+[buyer]):
                hit=self.db.execute('SELECT buyer FROM aliases WHERE alias=?',(a,)).fetchone()
                if hit and hit[0]!=buyer: raise ValueError('alias collision; independent review required')
                self.db.execute('INSERT OR IGNORE INTO aliases VALUES(?,?)',(a,buyer))
    def resolve(self,alias):
        if not key(alias): return None
        row=self.db.execute('SELECT buyer FROM aliases WHERE alias=?',(alias,)).fetchone()
        return row[0] if row else None
    def _decision(self,buyer):
        rows=self.db.execute('SELECT kind FROM events WHERE buyer=? ORDER BY seq',(buyer,)).fetchall()
        kinds={k for k, in rows}
        if 'opt_out' in kinds:return 'OPT_OUT'
        if kinds & TERMINAL:return 'ALREADY_CONTACTED_OR_UNCERTAIN'
        if rows and rows[-1][0]=='reserved':return 'IN_FLIGHT'
        return 'CLEAR_LOCAL_ONLY'
    def decision(self,alias):
        buyer=self.resolve(alias)
        return self._decision(buyer) if buyer else 'IDENTITY_UNKNOWN'
    def _fields(self,action,project,channel,ts,evidence):
        if not all(key(x) for x in (action,project,evidence)) or channel not in CHANNELS:raise ValueError('invalid fields')
        return stamp(ts).isoformat()
    def reserve(self,alias,action,project,channel,ts,evidence,coverage_complete):
        ts=self._fields(action,project,channel,ts,evidence)
        with self.tx():
            buyer=self.resolve(alias)
            if not buyer:return 'IDENTITY_UNKNOWN'
            if coverage_complete is not True:return 'COVERAGE_UNKNOWN'
            old=self.db.execute('SELECT buyer,project,channel,kind,ts,evidence FROM events WHERE action=?',(action,)).fetchone()
            if old:
                if old!=(buyer,project,channel,'reserved',ts,evidence):return 'ACTION_ID_COLLISION'
                decision=self._decision(buyer)
                # An old cancelled reservation must never inherit a newer active
                # reservation's idempotency. Terminal suppression still wins.
                if decision in ('OPT_OUT','ALREADY_CONTACTED_OR_UNCERTAIN'):return decision
                active=self.db.execute('SELECT action,kind FROM events WHERE buyer=? ORDER BY seq DESC LIMIT 1',(buyer,)).fetchone()
                return 'IDEMPOTENT' if decision=='IN_FLIGHT' and active==(action,'reserved') else 'RESERVATION_SUPERSEDED'
            decision=self._decision(buyer)
            if decision!='CLEAR_LOCAL_ONLY':return decision
            latest=self.db.execute('SELECT ts FROM events WHERE buyer=? ORDER BY seq DESC LIMIT 1',(buyer,)).fetchone()
            if latest and stamp(latest[0])>stamp(ts):return 'OUT_OF_ORDER'
            self.db.execute('INSERT INTO events(action,buyer,project,channel,kind,ts,evidence) VALUES(?,?,?,?,?,?,?)',(action,buyer,project,channel,'reserved',ts,evidence))
            return 'RESERVED'
    def record(self,alias,action,project,channel,kind,ts,evidence):
        if kind not in EVENTS-{'reserved'}:raise ValueError('invalid event')
        ts=self._fields(action,project,channel,ts,evidence)
        with self.tx():
            buyer=self.resolve(alias)
            if not buyer:return 'IDENTITY_UNKNOWN'
            old=self.db.execute('SELECT buyer,project,channel,kind,ts,evidence FROM events WHERE action=?',(action,)).fetchone()
            if old:return 'IDEMPOTENT' if old==(buyer,project,channel,kind,ts,evidence) else 'ACTION_ID_COLLISION'
            last=self.db.execute('SELECT kind,ts,project,channel FROM events WHERE buyer=? ORDER BY seq DESC LIMIT 1',(buyer,)).fetchone()
            if kind!='opt_out' and last and stamp(last[1])>stamp(ts):return 'OUT_OF_ORDER'
            if kind=='cancelled' and (not last or last[0]!='reserved'):return 'NO_RESERVATION'
            if kind=='cancelled' and (last[2],last[3])!=(project,channel):return 'RESERVATION_MISMATCH'
            # UNKNOWN is terminal until independently reconciled; no automatic retry.
            if last and last[0]=='opt_out' and kind not in ('opt_out','responded','declined'):return 'OPT_OUT'
            self.db.execute('INSERT INTO events(action,buyer,project,channel,kind,ts,evidence) VALUES(?,?,?,?,?,?,?)',(action,buyer,project,channel,kind,ts,evidence))
            return 'RECORDED'
