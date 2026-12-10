"""Rebuild the 2026 U.S. House county margins in pres.json from public sources.

Sources (public, county or precinct aggregates):
  - OpenElections, collected in leospecks/observable-midterm-plot midterms.csv
  - MEDSL 2026-elections-official parquet files for states that file lacks
Margin = (D - R) / total votes * 100, rounded to 0.1; null when a county had no D or no R.
Usage: python3 -I midterms_2026.py /path/to/pres.json   (prints the states covered)
"""
import sys, json, csv, io, urllib.request, collections, subprocess, tempfile, os
import pandas as pd
P = sys.argv[1]
CSV = 'https://raw.githubusercontent.com/leospecks/observable-midterm-plot/main/midterms.csv'
agg = collections.defaultdict(lambda: [0, 0, 0])  # fips -> D, R, total
st_of = {}
rows = csv.DictReader(io.StringIO(urllib.request.urlopen(CSV, timeout=120).read().decode()))
csv_states = set()
for r in rows:
    if r['year'] != '2026': continue
    f = r['fips'].zfill(5); a = agg[f]
    a[0] += int(float(r['dem_votes'] or 0)); a[1] += int(float(r['rep_votes'] or 0)); a[2] += int(float(r['total_votes'] or 0))
    csv_states.add(f[:2]); st_of[f] = r['state']
tmp = tempfile.mkdtemp()
subprocess.run(['git', 'clone', '-q', '--depth', '1', 'https://github.com/MEDSL/2026-elections-official', tmp + '/m'], check=True)
med = []
d = tmp + '/m/individual_states'
for fn in sorted(os.listdir(d)):
    if not fn.endswith('.parquet'): continue
    x = pd.read_parquet(os.path.join(d, fn))
    x = x[(x.office == 'US HOUSE') & (x.stage == 'GEN')]
    if x.empty: continue
    sf = str(x.state_fips.iloc[0]).zfill(2)
    if sf in csv_states: continue
    if (x['mode'] == 'TOTAL').any(): x = x[x['mode'] == 'TOTAL']
    x = x.assign(v=pd.to_numeric(x.votes, errors='coerce').fillna(0))
    for (f, p), v in x.groupby([x.county_fips.astype(str).str.zfill(5), x.party_simplified]).v.sum().items():
        a = agg[f]; a[2] += int(v)
        if p == 'DEMOCRAT': a[0] += int(v)
        elif p == 'REPUBLICAN': a[1] += int(v)
    med.append(fn[:2].upper())
pres = json.load(open(P)); yi = pres['myears'].index(2026)
n = 0
for f, (D, R, T) in agg.items():
    if f not in pres['mm']: continue
    pres['mm'][f][yi] = round((D - R) / T * 100, 1) if D and R and T else None; n += 1
json.dump(pres, open(P, 'w'), separators=(',', ':'))
print('counties', n, 'csv states', sorted(csv_states), 'medsl', med)
