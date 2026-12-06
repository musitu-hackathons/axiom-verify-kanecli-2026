import asyncio, hashlib, json, sqlite3, tempfile, unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from cloudflare_port import export_state
from recovery_anchor import fingerprint_db
from trust_boundary import initialize_state
from bootstrap_enrollment import witness_enroll, tenant_enroll

def sha(s):return hashlib.sha256(s.encode()).hexdigest()
TOKEN='e'*48;ADVANCE='a'*48;PIN='b'*64;TENANT='tenant-a';STREAM='stream-a'
AUTH='Bearer '+TOKEN
class SQL:
    def __init__(self):self.db=sqlite3.connect(':memory:',isolation_level=None)
    def exec(self,sql,*args):
        c=self.db.execute(sql,args)
        rows=[SimpleNamespace(**dict(zip([d[0] for d in c.description or []],row))) for row in c.fetchall()]
        def one():
            if len(rows)!=1:raise ValueError('expected one row')
            return rows[0]
        return SimpleNamespace(one=one,rowsWritten=max(0,c.rowcount))
class Enrollment(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup)
        p=Path(self.dir.name)/'state'
        initialize_state(p,stream=STREAM,expected_key_sha256=PIN,minimum_sequence=1)
        with closing(sqlite3.connect(p)) as db:
            self.body=export_state(db,STREAM,PIN);self.genesis=list(fingerprint_db(db,stream=STREAM,signer=PIN))
        self.w=SQL();self.r=SQL()
        self.wdoc=json.dumps({'stream':STREAM,'genesis':self.genesis})
        self.rdoc=json.dumps({'tenant':TENANT,'body':self.body})
        self.cfg={'stream':STREAM,'pin':PIN,'witness_token':ADVANCE}
    def wcall(self,raw=None,auth=AUTH,**kwargs):
        opts={'stream':STREAM,'expected':self.genesis,'enroll_pin':sha(TOKEN),'advance_pin':sha(ADVANCE),**kwargs}
        return witness_enroll(self.w,self.wdoc if raw is None else raw,auth,**opts)
    async def confirm(self,anchor):
        self.confirmed=anchor
        row=self.w.exec('SELECT digest,seq FROM witness_state WHERE id=1').one()
        return [row.digest,int(row.seq)]==anchor
    async def rcall(self,raw=None,auth=AUTH,**kwargs):
        opts={'tenant':TENANT,'config':self.cfg,'expected':self.genesis,'enroll_pin':sha(TOKEN),'confirm':self.confirm,**kwargs}
        return await tenant_enroll(self.r,self.rdoc if raw is None else raw,auth,**opts)
    async def test_witness_exact_pinned_genesis_once_no_reset(self):
        self.assertFalse(self.wcall(auth='Bearer '+ADVANCE))
        self.assertFalse(self.wcall(raw=json.dumps({'stream':STREAM,'genesis':['c'*64,0]})))
        self.assertFalse(self.wcall(enroll_pin=sha(ADVANCE)))
        self.assertTrue(self.wcall())
        row=self.w.exec('SELECT digest,seq FROM witness_state WHERE id=1').one();self.assertEqual([row.digest,int(row.seq)],self.genesis)
        self.w.exec('UPDATE witness_state SET digest=?,seq=? WHERE id=1','d'*64,'1')
        self.assertFalse(self.wcall())
        row=self.w.exec('SELECT digest,seq FROM witness_state WHERE id=1').one();self.assertEqual([row.digest,row.seq],['d'*64,'1'])
    async def test_gateway_requires_actual_matching_witness_and_denies_reenrollment(self):
        self.assertFalse(await self.rcall(auth='Bearer '+ADVANCE))
        self.assertFalse(await self.rcall())
        self.assertTrue(self.wcall())
        self.assertFalse(await self.rcall(raw=json.dumps({'tenant':'tenant-b','body':self.body})))
        self.assertFalse(await self.rcall(expected=['c'*64,0]))
        self.assertTrue(await self.rcall());self.assertEqual(self.confirmed,self.genesis)
        self.assertEqual(self.r.exec('SELECT body FROM reviewed_state WHERE id=1').one().body,self.body)
        self.r.exec('UPDATE reviewed_state SET body=? WHERE id=1','advanced')
        self.assertFalse(await self.rcall());self.assertEqual(self.r.exec('SELECT body FROM reviewed_state WHERE id=1').one().body,'advanced')
    async def test_existing_empty_storage_is_corruption_not_enrollment(self):
        self.w.exec('CREATE TABLE witness_state(id INTEGER PRIMARY KEY,digest TEXT,seq TEXT)')
        self.assertFalse(self.wcall())
        self.r.exec('CREATE TABLE reviewed_state(id INTEGER PRIMARY KEY,body TEXT)')
        self.assertFalse(await self.rcall())
    async def test_recheck_after_async_witness_ack(self):
        self.assertTrue(self.wcall())
        async def race(anchor):
            self.r.exec('CREATE TABLE reviewed_state(id INTEGER PRIMARY KEY,body TEXT)')
            self.r.exec('INSERT INTO reviewed_state VALUES(1,?)','concurrent')
            return True
        self.assertFalse(await self.rcall(confirm=race))
        self.assertEqual(self.r.exec('SELECT body FROM reviewed_state WHERE id=1').one().body,'concurrent')
if __name__=='__main__':unittest.main(verbosity=2)
