"""Credential-free verification of separately reviewed public edge custody evidence.

This is a configuration preflight, not provider attestation, key possession
proof, admission authority, or an executable deployment manifest.
"""
import base64
import binascii
import hashlib
import hmac
import json
import re

ROLES={'issuer':'auth','resource':'stage'}
DB='93133f63-804d-4749-9a5a-684b2d9a19f8'
SPKI_PREFIX=bytes.fromhex('302a300506032b6570032100')
ROW_FIELDS={'worker','public_origin','upstream_origin','spki_b64','spki_sha256','state'}

def require(ok):
    if not ok:raise ValueError('PUBLIC_HANDOFF_UNVERIFIED')

def digest(value):
    return isinstance(value,str) and re.fullmatch('[a-f0-9]{64}',value) is not None

def object_pairs(pairs):
    out={}
    for key,value in pairs:
        require(key not in out)
        out[key]=value
    return out

def exact(obj,keys):
    require(isinstance(obj,dict) and set(obj)==set(keys))

def verify_handoff(raw,approved_sha256,approved_role_pins):
    require(isinstance(raw,bytes) and 0<len(raw)<=8192)
    require(digest(approved_sha256))
    require(hmac.compare_digest(hashlib.sha256(raw).hexdigest(),approved_sha256))
    exact(approved_role_pins,ROLES)
    require(all(digest(v) for v in approved_role_pins.values()))
    require(len(set(approved_role_pins.values()))==2)
    try:
        data=json.loads(raw.decode('utf-8'),object_pairs_hook=object_pairs)
    except (ValueError,UnicodeError,RecursionError):
        raise ValueError('PUBLIC_HANDOFF_UNVERIFIED') from None
    exact(data,{'status','roles'})
    require(data['status']=='DISABLED_FRONTS_VERIFIED')
    exact(data['roles'],ROLES)
    origins={}
    def plain(n,v):return {'name':n,'type':'plain_text','text':v}
    def database(n):return {'name':n,'type':'d1','id':DB}
    for role,host in ROLES.items():
        row=data['roles'][role]
        exact(row,ROW_FIELDS)
        worker='musitu-revenue-v2-'+role
        public='https://revenue-v2-'+host+'.mftintelligence.com'
        upstream='https://'+worker+'-origin.musitu-revenue-intelligence.workers.dev'
        require(row['worker']==worker+'-edge' and row['state']=='DISABLED_INGRESS_CLOSED')
        require(row['public_origin']==public and row['upstream_origin']==upstream)
        encoded=row['spki_b64']
        require(isinstance(encoded,str) and len(encoded)==60)
        try:der=base64.b64decode(encoded,validate=True)
        except (ValueError,binascii.Error):raise ValueError('PUBLIC_HANDOFF_UNVERIFIED') from None
        require(len(der)==44 and der.startswith(SPKI_PREFIX) and base64.b64encode(der).decode()==encoded)
        pin=hashlib.sha256(der).hexdigest()
        require(digest(row['spki_sha256']) and hmac.compare_digest(pin,row['spki_sha256']))
        require(hmac.compare_digest(pin,approved_role_pins[role]))
        bindings=[plain('BRIDGE_ENABLED','false'),plain('BRIDGE_ROLE',role),
                  plain('BRIDGE_PUBLIC_ORIGIN',public),plain('BRIDGE_UPSTREAM_ORIGIN',upstream),
                  plain('BRIDGE_VERIFY_SPKI_B64',encoded),plain('BRIDGE_VERIFY_SPKI_SHA256',pin),
                  database('REVENUE_BRIDGE_DB')]
        if role=='issuer':bindings.append(database('REVENUE_OAUTH_DB'))
        else:bindings.append({'name':'MCP_BACKEND','type':'service','service':'musitu-revenue-v2-resource-backend'})
        origins[role]={'worker':worker+'-origin','main_module':role+'_origin_worker.mjs',
                       'workers_dev':False,'previews_enabled':False,'bindings':bindings}
    return {'authority':'NONE','production_admission':False,'deployable':False,
            'handoff_sha256':approved_sha256,'origins':origins}
