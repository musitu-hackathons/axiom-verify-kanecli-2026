"""Monotonic witness protocol prototype. Separate authority must protect its state.
Loopback service is for synthetic qualification; HTTPS client never follows redirects.
"""
import argparse, hashlib, hmac, http.client, json, os, re, sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HEX=re.compile(r'[0-9a-f]{64}')
TOKEN=re.compile(r'[A-Za-z0-9_-]{43,128}')


def valid(value):
    return (isinstance(value,(tuple,list)) and len(value)==2 and
            isinstance(value[0],str) and HEX.fullmatch(value[0]) and
            type(value[1]) is int and 0<=value[1]<=2**63-1)


class WitnessStore:
    def __init__(self,path): self.path=Path(path)
    def connect(self):
        return sqlite3.connect(self.path.resolve().as_uri()+'?mode=rw',uri=True,timeout=5,isolation_level=None)
    @classmethod
    def enroll(cls,path,initial):
        if not valid(initial): raise ValueError('invalid initial state')
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        store=cls(path)
        with closing(store.connect()) as db:
            db.execute('CREATE TABLE witness (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL, seq INTEGER NOT NULL)')
            db.execute('INSERT INTO witness VALUES (1,?,?)',initial)
        return store
    def advance(self,before,after):
        if not valid(before) or not valid(after) or after[1]<before[1]: return False
        try:
            with closing(self.connect()) as db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT digest,seq FROM witness WHERE id=1').fetchone()
                if row!=tuple(before): return False
                db.execute('UPDATE witness SET digest=?,seq=? WHERE id=1',after)
                db.commit();return True
        except (OSError,sqlite3.Error): return False


class RemoteWitness:
    def __init__(self,url,token,*,loopback_test=False):
        self.url=urlsplit(url);self.token=token
        u=self.url
        if not TOKEN.fullmatch(token) or u.username or u.password or u.query or u.fragment or u.path!='/advance' or not u.hostname:
            raise ValueError('invalid witness configuration')
        if u.scheme!='https' and not (loopback_test and u.scheme=='http' and u.hostname=='127.0.0.1'):
            raise ValueError('HTTPS witness required')
        self.port=u.port
    def advance(self,before,after):
        if not valid(before) or not valid(after): return False
        cls=http.client.HTTPSConnection if self.url.scheme=='https' else http.client.HTTPConnection
        c=cls(self.url.hostname,self.port,timeout=3)
        try:
            c.request('POST','/advance',json.dumps({'before':before,'after':after}),{'Authorization':'Bearer '+self.token,'Content-Type':'application/json'})
            r=c.getresponse();body=r.read(1025)
            return r.status==200 and body==b'{"committed":true}'
        except (OSError,http.client.HTTPException,ValueError): return False
        finally: c.close()


class Handler(BaseHTTPRequestHandler):
    def setup(self): self.request.settimeout(5);super().setup()
    def log_message(self,*args): pass
    def reply(self,status,body=b''):
        self.send_response(status);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
    def do_POST(self):
        auth=self.headers.get_all('Authorization') or []
        if len(auth)!=1 or not hmac.compare_digest(hashlib.sha256(auth[0].encode()).hexdigest(),self.server.auth_hash): self.reply(401);return
        lengths=self.headers.get_all('Content-Length') or []
        if self.path!='/advance' or self.headers.get_all('Transfer-Encoding') or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,4}',lengths[0]) or not 0<int(lengths[0])<=1024: self.reply(400);return
        try:
            from review_cli import unique
            p=json.loads(self.rfile.read(int(lengths[0])),object_pairs_hook=unique)
            if not isinstance(p,dict) or set(p)!={'before','after'}: raise ValueError('request')
        except (ValueError,RecursionError,OSError): self.reply(400);return
        if self.server.store.advance(p['before'],p['after']): self.reply(200,b'{"committed":true}')
        else: self.reply(409)


def main():
    p=argparse.ArgumentParser();p.add_argument('--state',required=True);p.add_argument('--auth-sha256',required=True);p.add_argument('--port',type=int,default=0);a=p.parse_args()
    if not Path(a.state).is_file() or not HEX.fullmatch(a.auth_sha256): p.error('unqualified witness configuration')
    with HTTPServer(('127.0.0.1',a.port),Handler) as server:
        server.store=WitnessStore(a.state);server.auth_hash=a.auth_sha256;print(server.server_port,flush=True);server.serve_forever()

if __name__=='__main__':main()
