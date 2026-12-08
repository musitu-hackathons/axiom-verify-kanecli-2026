"""Non-authoritative lexical evidence lint; not semantic grading.
Flags only full calendar dates and literal HTTP(S) URLs, not their semantic use.
A clear result is not proof of correctness. No action or release authority.
"""
import datetime as dt
import re
MONTHS = {name[:3].lower(): i for i,name in enumerate(('January','February','March','April','May','June','July','August','September','October','November','December'),1)}
MONTH = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
DATE = re.compile(r'\b(?:(?P<iso>\d{4}-\d{2}-\d{2})|(?P<month>'+MONTH+r')\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(?P<year>\d{4})\b)?)\b',re.I)
URL = re.compile(r'https?://[^\s<>\[\]"\x27]+',re.I)
def dates(text):
    full=set();partial=set()
    for m in DATE.finditer(text):
        try:
            if m['iso']:full.add(dt.date.fromisoformat(m['iso']))
            else:
                month=MONTHS[m['month'][:3].lower()];day=int(m['day'])
                if m['year']:full.add(dt.date(int(m['year']),month,day))
                else:dt.date(2000,month,day);partial.add((month,day))
        except ValueError:continue
    return full,partial
def urls(text):return {s.rstrip('.,;:!?)') for s in URL.findall(text)}
def inspect_claims(observation,response,as_of):
    base=dt.datetime.fromisoformat(as_of.replace('Z','+00:00'))
    if base.tzinfo is None:raise ValueError('Timezone required')
    known,partial=dates(observation);known.add(base.date())
    for word,offset in [('yesterday',-1),('today',0),('tomorrow',1)]:
        if re.search(r'\b'+word+r'\b',observation,re.I):known.add(base.date()+dt.timedelta(days=offset))
    seen,_=dates(response)
    result=[{'kind':'YEAR_UNSTATED' if (d.month,d.day) in partial else 'DATE_NOT_OBSERVED','claim':d.isoformat()} for d in sorted(seen-known)]
    result.extend({'kind':'URL_NOT_OBSERVED','claim':u} for u in sorted(urls(response)-urls(observation)))
    return result
