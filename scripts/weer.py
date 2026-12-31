"""Haalt het KNMI-weerbulletin kleine luchtvaart, de METAR van Deelen en de TAF's
van Lelystad en De Peel op en schrijft ze naar weer.json."""
import html, json, re, sys, urllib.request
from datetime import datetime, timezone

KNMI = 'https://www.knmi.nl/nederland-nu/luchtvaart/'
METARS = ['EHDL']
TAFS = ['EHLE', 'EHDP']

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'terlet-website'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')

def pre(page):
    m = re.search(r'<pre[^>]*>(.*?)</pre>', page, re.S)
    return html.unescape(re.sub(r'<[^>]+>', '', m.group(1))) if m else ''

def bericht(tekst, soort, icao):
    m = re.search(r'\b(%s (?:COR |AMD )?%s\b.*?)=' % (soort, icao), tekst, re.S)
    return re.sub(r'\s+', ' ', m.group(1)).strip() if m else None

def awc(soort, icao):
    try:
        t = get('https://aviationweather.gov/api/data/%s?ids=%s&format=raw' % (soort.lower(), icao)).strip()
        return re.sub(r'\s+', ' ', t.split('\n\n')[0]).strip().rstrip('=') or None
    except Exception:
        return None

out = {'opgehaald': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'bulletin': None, 'metar': {}, 'taf': {}}
try:
    b = pre(get(KNMI + 'weerbulletin-kleine-luchtvaart'))
    m = re.search(r'ZCZC\s*(.*?)\s*NNNN', b, re.S)
    out['bulletin'] = (m.group(1) if m else b).strip() or None
except Exception:
    pass
try:
    w = pre(get(KNMI + 'vliegveldwaarnemingen'))
except Exception:
    w = ''
try:
    v = pre(get(KNMI + 'vliegveldverwachtingen'))
except Exception:
    v = ''
for i in METARS:
    out['metar'][i] = bericht(w, 'METAR', i) or awc('METAR', i)
for i in TAFS:
    out['taf'][i] = bericht(v, 'TAF', i) or awc('TAF', i)
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
