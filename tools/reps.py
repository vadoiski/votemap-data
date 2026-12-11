#!/usr/bin/env python3
"""Build data/reps.json and data/districts.json for the Representatives tab.

Runs weekly in GitHub Actions (.github/workflows/reps.yml). Sources (all free, no key):
  - Members of Congress: github.com/unitedstates/congress-legislators
  - Roll-call votes: Voteview (UCLA), voteview.com/data
  - Bill summaries: Congressional Research Service via GovInfo BILLSUM bulk data
  - Campaign money: FEC bulk files (weball, pas2, cm) for the current 2-year cycle
  - County and ZIP to district: Census 2020 relationship files for the 119th Congress
Usage: python3 tools/reps.py <repo_dir>
"""
import csv, io, json, os, re, sys, time, zipfile, datetime, urllib.request, hashlib
from collections import defaultdict
import xml.etree.ElementTree as ET

REPO = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT = os.path.join(REPO, 'data')
CONG = 119
CYCLE = 2026
NVOTES = 20
UA = {'User-Agent': 'votemap-data weekly refresh (github.com/vadoiski/votemap-data)'}


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            print('retry', url, e, flush=True)
            time.sleep(5 * (i + 1))


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


# ---------- members ----------
import yaml
leg = yaml.safe_load(get('https://raw.githubusercontent.com/unitedstates/congress-legislators/main/legislators-current.yaml'))
FIPS = {'AL':'01','AK':'02','AZ':'04','AR':'05','CA':'06','CO':'08','CT':'09','DE':'10','DC':'11','FL':'12','GA':'13','HI':'15','ID':'16','IL':'17','IN':'18','IA':'19','KS':'20','KY':'21','LA':'22','ME':'23','MD':'24','MA':'25','MI':'26','MN':'27','MS':'28','MO':'29','MT':'30','NE':'31','NV':'32','NH':'33','NJ':'34','NM':'35','NY':'36','NC':'37','ND':'38','OH':'39','OK':'40','OR':'41','PA':'42','RI':'44','SC':'45','SD':'46','TN':'47','TX':'48','UT':'49','VT':'50','VA':'51','WA':'53','WV':'54','WI':'55','WY':'56'}
members = {}
for p in leg:
    t = p['terms'][-1]
    if t['state'] not in FIPS:
        continue
    b = p['id']['bioguide']
    nm = p['name'].get('official_full') or (p['name']['first'] + ' ' + p['name']['last'])
    first = min(int(x['start'][:4]) for x in p['terms'] if x['type'] == t['type'])
    m = {'n': nm, 'p': t.get('party', '')[:1], 'pf': t.get('party', ''), 's': t['state'],
         'ch': 'H' if t['type'] == 'rep' else 'S', 'since': first,
         'url': t.get('url', ''), 'ph': t.get('phone', ''), 'end': t.get('end', '')}
    if t['type'] == 'rep':
        m['d'] = int(t.get('district', 0))
    else:
        m['cls'] = t.get('class')
    m['_fec'] = p['id'].get('fec', [])
    members[b] = m
print('members', len(members), flush=True)

# ---------- votes ----------
HQ = re.compile(r'^(On Passage|On Motion to Suspend the Rules and Pass|On Motion to Suspend the Rules and Agree|On Motion to Concur in the Senate Amendment|Passage, Objections|On Agreeing to the (Concurrent |Joint )?Resolution)')
SQ = re.compile(r'^(On Passage of the Bill|On the Joint Resolution|On the Concurrent Resolution|On the Resolution$|On the Motion to Concur|On Overriding the Veto)')
votes = []
for ch in ('H', 'S'):
    rc = rows(get(f'https://voteview.com/static/data/out/rollcalls/{ch}{CONG}_rollcalls.csv').decode('utf-8'))
    sel = [r for r in rc if r['bill_number'] and (HQ if ch == 'H' else SQ).match(r['vote_question'] or '')
           and not re.match(r'^Providing for (the )?consideration', r['vote_desc'] or '', re.I)
           and not re.search(r'en bloc consideration in Execu', r['vote_desc'] or '', re.I)]
    sel.sort(key=lambda r: -int(r['rollnumber']))
    sel = sel[:NVOTES]
    mem = rows(get(f'https://voteview.com/static/data/out/members/{ch}{CONG}_members.csv').decode('utf-8'))
    ic = {m['icpsr']: m['bioguide_id'] for m in mem if m.get('bioguide_id')}
    want = {r['rollnumber']: {} for r in sel}
    vt = get(f'https://voteview.com/static/data/out/votes/{ch}{CONG}_votes.csv').decode('utf-8')
    for line in vt.split('\n')[1:]:
        f = line.split(',')
        if len(f) < 5 or f[2] not in want:
            continue
        b = ic.get(f[3])
        if not b:
            continue
        c = int(float(f[4]))
        want[f[2]][b] = 'Y' if c <= 3 else 'N' if c <= 6 else 'P' if c <= 8 else '0'
    for r in sel:
        votes.append({'ch': ch, 'roll': int(r['rollnumber']), 'date': r['date'], 'bill': r['bill_number'],
                      'q': r['vote_question'], 'res': r['vote_result'], 'y': int(r['yea_count']), 'n': int(r['nay_count']),
                      'desc': r['vote_desc'] or '', 'v': want[r['rollnumber']]})
print('votes', len(votes), flush=True)

# ---------- bill summaries (CRS via GovInfo) ----------
def summary(bill):
    m = re.match(r'^([A-Z]+)(\d+)$', bill)
    if not m:
        return None
    t, n = m.group(1).lower(), m.group(2)
    try:
        x = get(f'https://www.govinfo.gov/bulkdata/BILLSUM/{CONG}/{t}/BILLSUM-{CONG}{t}{n}.xml', tries=2)
    except Exception:
        return None
    root = ET.fromstring(x)
    title = (root.findtext('.//title') or '').strip()
    ss = root.findall('.//summary')
    if not ss:
        return {'title': title}
    last = ss[-1]
    html = last.findtext('summary-text') or ''
    paras = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', p)).strip() for p in re.split(r'</p>|</li>|<br\s*/?>', html)]
    paras = [p.replace('&amp;', '&').replace('&quot;', '"').replace('&#39;', "'").replace('&lt;', '<').replace('&gt;', '>') for p in paras if p]
    if paras and (paras[0] == title or (len(paras[0]) < 90 and not paras[0].endswith('.'))):
        paras = paras[1:]
    keep, n = [], 0
    for p in paras:
        if n + len(p) > 1400 and keep:
            break
        keep.append(p)
        n += len(p)
    return {'title': title, 'sum': '\n'.join(keep), 'ver': last.findtext('action-desc') or '', 'sd': last.get('update-date', '')[:10]}

cache = {}
for v in votes:
    if v['bill'] not in cache:
        cache[v['bill']] = summary(v['bill'])
    s = cache[v['bill']] or {}
    v.update({k: s[k] for k in ('title', 'sum', 'ver') if s.get(k)})
print('summaries', sum(1 for s in cache.values() if s and s.get('sum')), 'of', len(cache), flush=True)

# ---------- FEC money ----------
def fec_zip(name):
    z = zipfile.ZipFile(io.BytesIO(get(f'https://www.fec.gov/files/bulk-downloads/{CYCLE}/{name}{str(CYCLE)[2:]}.zip')))
    return z.read(z.namelist()[0]).decode('latin-1')

weball = {}
for line in fec_zip('weball').split('\n'):
    f = line.rstrip('\r').split('|')
    if len(f) >= 28:
        weball[f[0]] = {'r': round(float(f[5] or 0)), 'ind': round(float(f[17] or 0)), 'pac': round(float(f[25] or 0)),
                        'pty': round(float(f[26] or 0)), 'thru': f[27]}
cm = {}
for line in fec_zip('cm').split('\n'):
    f = line.rstrip('\r').split('|')
    if len(f) >= 14:
        cm[f[0]] = (f[1], f[9], f[13])  # name, type, connected org
cand2b = {}
for b, m in members.items():
    best = None
    for c in m['_fec']:
        if c in weball and (best is None or weball[c]['r'] > weball[best]['r']):
            best = c
    if best:
        cand2b[best] = b
        m['fec'] = weball[best]
        m['fid'] = best
giv = defaultdict(lambda: defaultdict(float))
for line in fec_zip('pas2').split('\n'):
    f = line.rstrip('\r').split('|')
    if len(f) < 17 or f[5] != '24K':
        continue
    b = cand2b.get(f[16])
    if not b:
        continue
    t = cm.get(f[0], ('', '', ''))[1]
    if t not in ('Q', 'N', 'V', 'W'):
        continue
    try:
        giv[b][f[0]] += float(f[14] or 0)
    except ValueError:
        pass
pacs, pidx = [], {}
for b, g in giv.items():
    lst = []
    for c, a in sorted(g.items(), key=lambda x: -x[1]):
        if a <= 0:
            continue
        if c not in pidx:
            pidx[c] = len(pacs)
            pacs.append([cm[c][0].title()[:90], ('' if (cm[c][2] or '').upper() in ('NONE', 'N/A', 'NA') else (cm[c][2] or '').title()[:70])])
        lst.append([pidx[c], round(a)])
    members[b]['pacs'] = lst
for m in members.values():
    m.pop('_fec', None)
print('fec matched', len(cand2b), 'with pac lists', len(giv), 'pacs', len(pacs), flush=True)

# ---------- districts ----------
def rel(kind):
    t = get(f'https://www2.census.gov/geo/docs/maps-data/data/rel2020/cd-sld/tab20_cd{CONG}20_{kind}20_natl.txt').decode('utf-8-sig')
    out = defaultdict(dict)
    for line in t.split('\n')[1:]:
        f = line.rstrip('\r').split('|')
        if len(f) < 17 or not f[1] or not f[8]:
            continue
        cd, g, area = f[1], f[8], int(f[15] or 0) + int(f[16] or 0) * 0
        if cd[2:] == 'ZZ':
            continue
        out[g][cd] = out[g].get(cd, 0) + int(f[15] or 0)
    return out

cty = rel('county')
county = {}
for g, d in cty.items():
    tot = sum(d.values()) or 1
    county[g] = sorted([[cd, round(a / tot * 100)] for cd, a in d.items()], key=lambda x: -x[1])
split = {g for g, d in county.items() if len(d) > 1}
zc = rel('zcta5')
zips = {}
for z, d in zc.items():
    tot = sum(d.values()) or 1
    ds = sorted(d.items(), key=lambda x: -x[1])
    st = ds[0][0][:2]
    zips[z] = ','.join(cd for cd, a in ds if a / tot >= 0.02) or ds[0][0]
print('counties', len(county), 'split', len(split), 'zips', len(zips), flush=True)

now = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
reps = {'asof': now, 'congress': CONG, 'cycle': CYCLE, 'members': members, 'votes': votes, 'pacs': pacs}
dist = {'asof': now, 'congress': CONG, 'county': county, 'zip': zips}


def write(name, obj):
    s = json.dumps(obj, separators=(',', ':'), ensure_ascii=False)
    p = os.path.join(OUT, name)
    old = open(p, encoding='utf-8').read() if os.path.exists(p) else None
    def strip(x):
        return re.sub(r'"asof":"[^"]*",', '', x) if x else x
    if strip(old) == strip(s):
        print(name, 'unchanged')
        return False
    open(p, 'w', encoding='utf-8').write(s)
    print(name, 'written', len(s))
    return True


ch1 = write('reps.json', reps)
ch2 = write('districts.json', dist)

# ---------- manifest ----------
mp = os.path.join(OUT, 'manifest.json')
man = json.load(open(mp)) if os.path.exists(mp) else {'files': {}}
META = {'reps.json': ('Representatives', 'Members of Congress, last 20 House and Senate bill votes, CRS summaries, FEC money for the 2025-26 cycle'),
        'districts.json': ('Congressional districts', 'Census 2020 county and ZIP relationship files for the 119th Congress')}
for n, changed in (('reps.json', ch1), ('districts.json', ch2)):
    b = open(os.path.join(OUT, n), 'rb').read()
    v = hashlib.sha256(b).hexdigest()[:10]
    old = man['files'].get(n, {})
    if old.get('v') == v:
        continue
    man['files'][n] = {'v': v, 'updated': now, 'label': META[n][0], 'covers': META[n][1],
                       'note': 'Weekly refresh' if old else 'New: Representatives tab', 'bytes': len(b)}
man['generated'] = now
json.dump(man, open(mp, 'w'), separators=(',', ':'), ensure_ascii=False)
print('done')
