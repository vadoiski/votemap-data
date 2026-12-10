import json,hashlib,os,datetime,sys
S='/tmp/work/site/'
META={
 'life.json':('Lifestyle maps',"Trader Joe's and Cracker Barrel stores 2024; 2020 Religion Census; ACS college degrees 2019-23; DOE electric cars 2024",'Added four new overlays: stores, church membership, college degrees, electric cars'),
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
F={}
for n,(l,c,note) in META.items():
    b=open(S+n,'rb').read();v=hashlib.sha256(b).hexdigest()[:10]
    o=old.get(n,{})
    if o.get('v')==v: upd=o['updated'];note=o.get('note',note)
    else: upd=datetime.datetime.utcfromtimestamp(os.path.getmtime(S+n)).strftime('%Y-%m-%dT%H:%M:%SZ')
    F[n]={'v':v,'updated':upd,'label':l,'covers':c,'note':note,'bytes':len(b)}
M={'generated':max(x['updated'] for x in F.values()),'files':F}
json.dump(M,open(S+'manifest.json','w'),separators=(',',':'),ensure_ascii=False)
h=open(S+'index.html').read()
import re
h2=re.sub(r'const BUILT_MANIFEST=.*?;//END\n','const BUILT_MANIFEST='+json.dumps(M,separators=(',',':'),ensure_ascii=False)+';//END\n',h,flags=re.S)
open(S+'index.html','w').write(h2)
print(M['generated'],len(F))
