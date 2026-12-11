import json,hashlib,os,datetime,sys
R=(sys.argv[1] if len(sys.argv)>1 else '.').rstrip('/')+'/'
S=R+'data/'
META={
 'life.json':('Lifestyle maps',"2020 Religion Census; ACS college degrees 2019-23; DOE electric cars 2024; CDC births 2025 by mother's race",'Added births per 1,000 in 2025, by race'),
 'reg.json':('Voter registration by party','Each state\'s latest report, mostly Oct to Dec 2026',''),
 'pres.json':('Election results','President 1992 to 2024; U.S. House midterms 1994 to 2026','Added 2026 midterm results for 14 states'),
 'race.json':('Race and ethnicity','Census and SEER estimates for 1992, 2008 and 2024',''),
 'cities.json':('Largest city in each county','GeoNames gazetteer',''),
 'hunt.json':('Hunting licenses','USFWS license data for 2024; Virginia counties FY2026',''),
 'nfa.json':('Registered NFA items','ATF, data as of June 2026',''),
 'nics.json':('Gun sale background checks','FBI NICS Oct 2022 to Sep 2023; Utah counties 2025',''),
 'ov.json':('Overlay maps','NOAA weather and tornadoes, shark and bear attacks, CDC gun deaths 2024, sex offender registry counts','Added the sex offender registry map'),
 'counties-albers-10m.json':('County map shapes','U.S. Census boundaries (us-atlas)',''),
 'zips.txt':('ZIP code lookup','ZIP code centers for search',''),
}
old={}
if os.path.exists(S+'manifest.json'): old=json.load(open(S+'manifest.json')).get('files',{})
NOTES=json.loads(os.environ.get('NOTES','{}'))  # optional {file: note} for changed files
F={}
for n,(l,c,note) in META.items():
    b=open(S+n,'rb').read();v=hashlib.sha256(b).hexdigest()[:10]
    o=old.get(n,{})
    if o.get('v')==v: upd=o['updated'];note=o.get('note',note)
    else: upd=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ');note=NOTES.get(n,note)
    F[n]={'v':v,'updated':upd,'label':l,'covers':c,'note':note,'bytes':len(b)}
for k in ('reps.json','districts.json'):
    if k in old: F[k]=old[k]
M={'generated':max(x['updated'] for x in F.values()),'files':F}
json.dump(M,open(S+'manifest.json','w'),separators=(',',':'),ensure_ascii=False)
h=open(R+'web/index.html').read()
import re
h2=re.sub(r'const BUILT_MANIFEST=.*?;//END\n','const BUILT_MANIFEST='+json.dumps(M,separators=(',',':'),ensure_ascii=False)+';//END\n',h,flags=re.S)
open(R+'web/index.html','w').write(h2)
print(M['generated'],len(F))
