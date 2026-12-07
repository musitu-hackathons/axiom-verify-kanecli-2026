"""Offline public-only edge handoff validator; no provider operations or admission."""
import base64
import hashlib
import json
import re

ROLES = ('issuer', 'resource')
HOSTS = {'issuer': 'revenue-v2-auth', 'resource': 'revenue-v2-stage'}
SPKI_PREFIX = bytes.fromhex('302a300506032b6570032100')


def require(condition):
    if not condition:
        raise ValueError('INVALID_EDGE_PUBLIC_HANDOFF')


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def exact(obj, keys):
    return isinstance(obj, dict) and set(obj) == set(keys)


def pin(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def validate(raw, expected_sha256, expected_pins):
    """Require independently approved pins and exact artifact bytes; return disabled config only."""
    require(isinstance(raw, bytes) and 0 < len(raw) <= 8192)
    require(pin(expected_sha256) and hashlib.sha256(raw).hexdigest() == expected_sha256)
    require(exact(expected_pins, ROLES) and all(pin(v) for v in expected_pins.values()))
    require(len(set(expected_pins.values())) == len(ROLES))
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError('INVALID_EDGE_PUBLIC_HANDOFF') from None
    require(exact(data, ('status', 'roles')) and data['status'] == 'DISABLED_FRONTS_VERIFIED')
    require(exact(data['roles'], ROLES))
    output = {}
    for role in ROLES:
        row = data['roles'][role]
        require(exact(row, ('worker', 'public_origin', 'upstream_origin', 'spki_b64', 'spki_sha256', 'state')))
        public = f'https://{HOSTS[role]}.mftintelligence.com'
        upstream = f'https://musitu-revenue-v2-{role}-origin.musitu-revenue-intelligence.workers.dev'
        require(row['worker'] == f'musitu-revenue-v2-{role}-edge' and row['state'] == 'DISABLED_INGRESS_CLOSED')
        require(row['public_origin'] == public and row['upstream_origin'] == upstream)
        require(isinstance(row['spki_b64'], str) and len(row['spki_b64']) == 60)
        try:
            der = base64.b64decode(row['spki_b64'], validate=True)
        except ValueError:
            raise ValueError('INVALID_EDGE_PUBLIC_HANDOFF') from None
        require(len(der) == 44 and der.startswith(SPKI_PREFIX))
        require(base64.b64encode(der).decode() == row['spki_b64'])
        require(hashlib.sha256(der).hexdigest() == row['spki_sha256'] == expected_pins[role])
        output[role] = {
            'BRIDGE_ENABLED': 'false', 'BRIDGE_ROLE': role,
            'BRIDGE_PUBLIC_ORIGIN': public, 'BRIDGE_UPSTREAM_ORIGIN': upstream,
            'BRIDGE_VERIFY_SPKI_B64': row['spki_b64'],
            'BRIDGE_VERIFY_SPKI_SHA256': expected_pins[role],
        }
    return output
