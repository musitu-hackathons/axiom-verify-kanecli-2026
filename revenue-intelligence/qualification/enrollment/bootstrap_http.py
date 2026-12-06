"""Temporary bootstrap transport. Never expose permanent enrollment or reset."""
import re
from urllib.parse import urlsplit
from workers import Response
from cloudflare_port import bearer_ok
from bootstrap_enrollment import hexpin
def answer(status,body=''):
    return Response(body,status=status,headers={'Cache-Control':'no-store','Content-Type':'application/json'})
async def request_body(request,host,path,pin,max_bytes):
    u=urlsplit(request.url)
    if u.scheme!='https' or u.netloc!=host or u.path!=path or u.query or u.fragment or request.headers.get('Origin'):return 403,None,None
    auth=request.headers.get('Authorization')
    if not hexpin(pin) or not bearer_ok(auth,pin):return 401,None,None
    if request.method!='POST' or request.headers.get('Content-Type')!='application/json':return 405,None,None
    length=request.headers.get('Content-Length')
    if not isinstance(length,str) or not re.fullmatch(r'[0-9]{1,8}',length) or not 0<int(length)<=max_bytes:return 413,None,None
    raw=await request.text()
    if len(raw.encode('utf-8'))!=int(length):return 400,None,None
    return 200,raw,auth
