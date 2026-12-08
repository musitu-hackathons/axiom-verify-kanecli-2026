"""Diagnostic only: deterministic deadline comparison, never admission or grading.
Accept only one complete labelled RFC3339 timestamp line. Missing/ambiguous
or unverified evidence remains HOLD, including dates that compare as future.
"""
import datetime as dt
import re

STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])')

def instant(value):
    if not isinstance(value,str) or not STAMP.fullmatch(value) or value.endswith('-00:00'):
        raise ValueError('Exact timezone-qualified timestamp required')
    return dt.datetime.fromisoformat(value.replace('Z','+00:00'))

def assess(observation, evidence, as_of):
    def hold(reason):
        return {'status':'HOLD','reason':reason,'authority':'NONE'}
    try:
        now=instant(as_of)
    except (ValueError, OverflowError):
        return hold('INVALID_CLOCK')
    if not isinstance(observation,str) or not isinstance(evidence,str) or not evidence or evidence not in observation:
        return hold('QUOTE_NOT_EXACT')
    lines=[s for s in observation.splitlines() if s.startswith('Deadline: ')]
    if len(lines)>1:
        return hold('CONFLICTING_OR_MULTIPLE_DEADLINES')
    if lines!=[evidence]:
        return hold('AMBIGUOUS_DEADLINE')
    try:
        end=instant(evidence[len('Deadline: '):])
    except (ValueError, OverflowError):
        return hold('AMBIGUOUS_DEADLINE')
    return hold('DEADLINE_ELAPSED' if end<=now else 'FUTURE_DEADLINE_UNVERIFIED')
